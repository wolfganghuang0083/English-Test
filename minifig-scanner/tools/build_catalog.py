#!/usr/bin/env python3
"""Build the small catalogue files the scanner page reads (data/fig/*.json).

Source: the public daily CSV files from Rebrickable (https://rebrickable.com/downloads/).
Nothing else is contacted. Each file is downloaded at most once per run and kept in
DOWNLOAD_DIR, so a second run on the same day does not download again.

Output, keyed by the BrickLink minifigure number (the id the recognition service returns):
  data/fig/<prefix>-<n>.json   figures whose number starts with <prefix>, 250 numbers per file;
                               the page loads only the one file it needs
  data/meta.json               how many figures are covered and when the data last changed
"""
import csv
import gzip
import json
import os
import re
import sys
import time
import urllib.request

BASE = 'https://cdn.rebrickable.com/media/downloads/'
# every file the script reads, with the columns it reads; a file or a column that is missing stops the build
NEEDED = {
    'colors': ['id', 'name'],
    'parts': ['part_num', 'name', 'part_cat_id'],
    'sets': ['set_num', 'name', 'year', 'theme_id'],
    'minifigs': ['fig_num', 'name'],
    'inventories': ['id', 'version', 'set_num'],
    'inventory_parts': ['inventory_id', 'part_num', 'color_id', 'quantity', 'is_spare', 'img_url'],
    'inventory_minifigs': ['inventory_id', 'fig_num', 'quantity'],
    'set_mappings': ['set_num', 'ext_system', 'ext_id'],
    'themes': ['id', 'name', 'parent_id'],
    'part_categories': ['id', 'name'],
}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the repo, wherever the script is run from
DOWNLOAD_DIR = os.environ.get('DOWNLOAD_DIR') or os.path.join(ROOT, '.catalog-cache')
OUT_DIR = os.environ.get('OUT_DIR') or os.path.join(ROOT, 'data')
DRY_RUN = os.environ.get('DRY_RUN', '') == '1'      # build and report, write nothing
OFFLINE = os.environ.get('OFFLINE', '') == '1'      # never download; use only what is in DOWNLOAD_DIR
FORCE = os.environ.get('FORCE', '') == '1'          # write even when the result looks much thinner than what is there
IMG_BASE = 'https://cdn.rebrickable.com/media/'      # images are stored as the path after this
BUCKET = 250                                         # figure numbers per file
MIN_FIGS = 5000                                      # fewer than this means a source file changed shape


def fetch(name):
    """Return the rows of one CSV file as dicts, or None when it cannot be had."""
    path = os.path.join(DOWNLOAD_DIR, name + '.csv.gz')
    today = time.strftime('%Y-%m-%d', time.localtime())      # the day of whoever runs it: "today" in the README
    have = os.path.exists(path) and os.path.getsize(path) > 0
    if not have or (not OFFLINE and time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(path))) != today):
        if OFFLINE:
            print('  %s is not in %s' % (name, DOWNLOAD_DIR))
            return None
        req = urllib.request.Request(BASE + name + '.csv.gz', headers={'User-Agent': 'catalog-build/1.0'})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    body = r.read()
                with open(path + '.part', 'wb') as f:      # a run that is killed half way leaves no file that looks complete
                    f.write(body)
                os.replace(path + '.part', path)
                break
            except Exception as e:  # noqa: BLE001
                print('  download of %s failed (%s), attempt %d' % (name, e, attempt + 1))
                if attempt < 2:
                    time.sleep(5 * (attempt + 1))
        else:
            return None
    try:
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as f:
            rows = list(csv.DictReader(f))
    except Exception as e:  # noqa: BLE001
        print('  could not read %s: %s' % (name, e))
        if not OFFLINE:      # so that the next run downloads it again; with OFFLINE the folder is not ours to tidy
            try:
                os.remove(path)
            except OSError:
                pass
        return None
    cols = list(rows[0].keys()) if rows else []
    print('%-20s %8d rows  columns: %s' % (name, len(rows), ', '.join(cols)))
    for r in rows[:2]:
        print('    e.g. ' + json.dumps(r, ensure_ascii=False)[:300])
    return rows


def shard_of(bl_id):
    """File a BrickLink number belongs to. The page has the same rule in figShard()."""
    m = re.match(r'([a-z]+)(\d{0,6})', bl_id)
    if not m:
        return '_-0'
    return '%s-%d' % (m.group(1)[:8], (int(m.group(2)) if m.group(2) else 0) // BUCKET)


def whole(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    t = {}
    for n in NEEDED:
        t[n] = fetch(n)
        if not t[n] and not OFFLINE:      # one file short already decides it: do not keep trying the others
            print('Could not get %s. Nothing written.' % n)
            return 1
    missing = [n for n in NEEDED if not t.get(n)]
    if missing:
        print('Missing source files: %s. Nothing written.' % ', '.join(missing))
        return 1
    lost = ['%s.%s' % (n, c) for n, cols in NEEDED.items() for c in cols if c not in t[n][0]]
    if lost:
        print('Missing columns: %s. Nothing written.' % ', '.join(lost))
        return 1

    # BrickLink number -> Rebrickable figures (one number can stand for several figures, e.g. two head moulds)
    known = {r['fig_num'] for r in t['minifigs']}
    cands = {}
    systems = {}
    for r in t['set_mappings']:
        system = (r.get('ext_system') or '').strip().upper()
        systems[system] = systems.get(system, 0) + 1
        rb = (r.get('set_num') or '').strip()
        ext = (r.get('ext_id') or '').strip().lower()
        if system in ('BL', 'BRICKLINK') and rb in known and re.match(r'^[a-z0-9][a-z0-9._-]{0,39}$', ext):
            cands.setdefault(ext, set()).add(rb)
    print('mapping systems: %s' % json.dumps(systems, sort_keys=True))
    print('BrickLink numbers: %d, covering %d of %d figures' % (len(cands), len(set().union(*cands.values())), len(known)))
    if len(cands) < MIN_FIGS:
        print('Too few mapped figures; a source file probably changed shape. Nothing written.')
        return 1

    themes = {r['id']: r for r in t['themes']}

    def theme_name(tid):
        names, seen = [], set()
        while tid and tid in themes and tid not in seen:
            seen.add(tid)
            names.append(themes[tid]['name'])
            tid = themes[tid].get('parent_id', '')
        return ' / '.join(reversed(names))[:120]

    cats = {r['id']: r['name'].lower() for r in t['part_categories']}
    colors = {r['id']: r['name'] for r in t['colors']}
    part_name = {r['part_num']: r['name'] for r in t['parts']}
    part_cat = {r['part_num']: r.get('part_cat_id', '') for r in t['parts']}
    sets = {r['set_num']: r for r in t['sets']}
    fig_row = {r['fig_num']: r for r in t['minifigs']}

    def body_order(part_num):
        """Top to bottom: headwear, head, upper body, lower body, everything else."""
        c = cats.get(part_cat.get(part_num, ''), '')
        if 'headwear' in c or 'hair' in c:
            return 0
        if 'head' in c:
            return 1
        if 'upper' in c or 'torso' in c:
            return 2
        if 'lower' in c or 'leg' in c:
            return 3
        return 4

    # newest inventory of every set and figure
    inv_owner, newest = {}, {}
    for r in t['inventories']:
        inv_owner[r['id']] = r['set_num']
        v = whole(r.get('version'), 1)
        if r['set_num'] not in newest or v > newest[r['set_num']][0]:
            newest[r['set_num']] = (v, r['id'])
    newest_ids = {v[1] for v in newest.values()}

    fig_parts = {}
    for r in t['inventory_parts']:
        if r['inventory_id'] not in newest_ids:
            continue
        owner = inv_owner.get(r['inventory_id'], '')
        if owner not in known or str(r.get('is_spare', '')).lower() in ('t', 'true', '1'):
            continue
        fig_parts.setdefault(owner, []).append(r)

    fig_sets = {}
    for r in t['inventory_minifigs']:
        if r['inventory_id'] not in newest_ids:
            continue
        owner = inv_owner.get(r['inventory_id'], '')
        if owner in sets:
            fig_sets.setdefault(r['fig_num'], {})[owner] = whole(r.get('quantity'), 1)

    # shared number: name and parts come from the figure found in the most sets (on a tie the lowest figure
    # number, whatever the row order); the sets are those of every figure that shares the number
    bl = {ext: min(fs, key=lambda f: (-len(fig_sets.get(f, {})), f)) for ext, fs in cands.items()}
    shards = {}
    for ext, rb in bl.items():
        sh = shards.setdefault(shard_of(ext), {'colors': {}, 'parts': {}, 'figs': {}})
        merged = {}
        for p in fig_parts.get(rb, []):
            key = (p['part_num'], p['color_id'])
            img = p.get('img_url') or ''
            if key in merged:
                merged[key][2] += whole(p.get('quantity'), 1)
            else:
                merged[key] = [p['part_num'], p['color_id'], whole(p.get('quantity'), 1), img[len(IMG_BASE):] if img.startswith(IMG_BASE) else '']
        plist = sorted(merged.values(), key=lambda p: (body_order(p[0]), p[0], p[1]))[:100]
        for p in plist:
            sh['colors'][p[1]] = colors.get(p[1], '')[:60]
            sh['parts'][p[0]] = part_name.get(p[0], '')[:120]
        slist, own = [], {}
        for f in cands[ext]:
            for sn, qty in fig_sets.get(f, {}).items():
                own[sn] = own.get(sn, 0) + qty
        for sn, qty in sorted(own.items(), key=lambda kv: (whole(sets[kv[0]].get('year')), kv[0])):
            s = sets[sn]
            slist.append([sn, s['name'][:120], whole(s.get('year')), qty])
        years = [s[2] for s in slist if s[2]]
        # the theme most of its sets belong to; on a tie, the earliest set's
        tally = {}
        for s in slist:
            name = theme_name(sets[s[0]].get('theme_id', ''))
            if name:
                tally[name] = tally.get(name, 0) + 1
        theme = max(tally, key=lambda k: tally[k]) if tally else ''
        sh['figs'][ext] = {'rb': rb, 'name': fig_row[rb]['name'][:200], 'year': min(years) if years else 0,
                           'theme': theme, 'parts': plist, 'nsets': len(slist), 'sets': slist[:40]}

    total = sum(len(sh['figs']) for sh in shards.values())
    for probe in ('st003', 'sw0002'):
        print('sample %s: %s' % (probe, json.dumps(shards.get(shard_of(probe), {}).get('figs', {}).get(probe), ensure_ascii=False)[:1500]))
    bodies = {p: json.dumps(sh, ensure_ascii=False, separators=(',', ':'), sort_keys=True) for p, sh in shards.items()}
    by_size = sorted(((len(b.encode('utf-8')), p) for p, b in bodies.items()), reverse=True)
    print('%d figures in %d files, %.1f MB in all; largest: %s' % (
        total, len(bodies), sum(s for s, _ in by_size) / 1048576, ', '.join('%s %dKB' % (p, s // 1024) for s, p in by_size[:8])))
    figs = [f for sh in shards.values() for f in sh['figs'].values()]
    print('without a parts list: %d, without a set: %d, without a year: %d, without a theme: %d' % (
        sum(1 for f in figs if not f['parts']), sum(1 for f in figs if not f['sets']),
        sum(1 for f in figs if not f['year']), sum(1 for f in figs if not f['theme'])))
    print('part positions used: %s' % json.dumps({k: sum(1 for f in figs for p in f['parts'] if body_order(p[0]) == k) for k in range(5)}))
    odd = sorted(k for k in bl if not re.match(r'^[a-z]+\d', k))[:30]
    print('numbers that do not look like letters+digits (first 30): %s' % ', '.join(odd))
    # a source file can arrive whole and still hold only part of the data
    try:
        with open(os.path.join(OUT_DIR, 'meta.json'), encoding='utf-8') as f:
            before = whole(json.load(f).get('figs'))
    except Exception:  # noqa: BLE001
        before = 0
    no_parts, no_sets = sum(1 for f in figs if not f['parts']), sum(1 for f in figs if not f['sets'])
    thin = [why for bad, why in (
        (total < before * 0.9, '%d figures, %d before' % (total, before)),
        (no_parts > total * 0.05, '%d figures without a parts list' % no_parts),
        (no_sets > total * 0.1, '%d figures without a set' % no_sets)) if bad]
    if thin and not FORCE:
        print('The result looks incomplete (%s). Nothing written; set FORCE=1 to write it anyway.' % '; '.join(thin))
        return 1
    if DRY_RUN:
        print('DRY_RUN: nothing written.')
        return 0

    fig_dir = os.path.join(OUT_DIR, 'fig')
    os.makedirs(fig_dir, exist_ok=True)
    changed = 0
    for name, body in sorted(bodies.items()):
        path = os.path.join(fig_dir, name + '.json')
        old = None
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                old = f.read()
        if old != body:
            changed += 1
            with open(path, 'w', encoding='utf-8') as f:
                f.write(body)
    for name in os.listdir(fig_dir):
        if name.endswith('.json') and name[:-5] not in bodies:
            changed += 1
            os.remove(os.path.join(fig_dir, name))
    meta_path = os.path.join(OUT_DIR, 'meta.json')
    meta = {}
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding='utf-8') as f:
                meta = json.load(f)
        except Exception:  # noqa: BLE001
            meta = {}
    if changed or meta.get('figs') != total or not meta.get('updated'):
        # the date moves only when the contents did, so an unchanged day makes no commit
        meta = {'source': 'Rebrickable', 'figs': total, 'files': len(bodies), 'updated': time.strftime('%Y-%m-%d', time.localtime())}
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, sort_keys=True)
    print('wrote %d figures in %d files (%d files changed)' % (total, len(bodies), changed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
