#!/usr/bin/env python3
"""Build the small catalogue files the page reads (data/fig/*.json, data/set/*.json and data/browse/*.json).

Source: the public daily CSV files from Rebrickable (https://rebrickable.com/downloads/).
Nothing else is contacted. Each file is downloaded at most once per run and kept in
DOWNLOAD_DIR, so a second run on the same day does not download again.

Output:
  data/fig/<prefix>-<n>.json   figures, keyed by the BrickLink minifigure number (the id the recognition
                               service returns); numbers that start with <prefix>, 250 numbers per file
  data/set/n-<n>.json          sets, keyed by set number (75810-1); 250 numbers per file
  data/set/a-<abc>.json        sets whose number starts with a letter, by its first three letters
  data/meta.json               how many figures and sets are covered and when the data last changed
  data/browse/index.json       what the search page shows before any list is read: the list files, how many
                               figures, sets and parts each year has, and the themes, part categories and colours
  data/browse/<kind>-<when>.json   the lists the search page filters (kind: fig, set or part), one file per
                               year from BROWSE_SPLIT_YEAR on, one per decade before (2000s), and 0 for no year
The page loads only the files it needs.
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
    'colors': ['id', 'name', 'rgb'],
    'parts': ['part_num', 'name', 'part_cat_id'],
    'sets': ['set_num', 'name', 'year', 'theme_id', 'num_parts', 'img_url'],
    'minifigs': ['fig_num', 'name', 'img_url'],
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
MIN_SETS = 5000
MIN_SET_BL = 5000                                    # sets with a BrickLink number in set_mappings (5,701 in 2026-12)
SET_FIGS_MAX = 100                                   # figures listed for one set
KEY_OK = r'^[a-z0-9][a-z0-9._-]{0,39}$'              # the page asks only for numbers of this shape
BROWSE_SPLIT_YEAR = 2010                             # search lists: one file per year from here on, one per decade before
PART_OK = r'^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$'       # part numbers the search page lists
MIN_PARTS = 40000                                    # fewer parts than this means a source file changed shape (62,264 in 2026-12; the figures alone hold 22,822)
SOURCE_DAYS = []                                     # the day each source file was downloaded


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
        with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as f:      # -sig: a byte order mark would become part of the first column's name
            rows = list(csv.DictReader(f))
        SOURCE_DAYS.append(time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(path))))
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


def set_shard_of(set_id):
    """File a set number belongs to. The page has the same rule in setShard()."""
    m = re.match(r'([a-z]*)(\d{0,7})', set_id)
    if m.group(1):
        return 'a-' + m.group(1)[:3]
    if m.group(2):
        return 'n-%d' % (int(m.group(2)) // BUCKET)
    return '_'


def media_path(url):
    """An image address as the path after IMG_BASE; anything else is left out."""
    url = url or ''
    path = url[len(IMG_BASE):] if url.startswith(IMG_BASE) else ''
    # the whole text must fit: with match() and "$" a line break at the end would get through
    return path if re.fullmatch(r'[A-Za-z0-9._/-]{1,200}', path) and '..' not in path else ''


# characters that take no room on screen: control characters (those that are not white space), soft hyphen, zero-width space and
# joiners, direction marks and controls (also the Arabic letter mark), the Mongolian vowel separator, word joiner and friends, BOM
ZERO_WIDTH = re.compile('[\u0000-\u0008\u000e-\u001b\u007f-\u0084\u0086-\u009f\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]')


def clean_name(v, n):
    """A name as the page shows it: no invisible characters (see ZERO_WIDTH), single spaces, cut to n characters."""
    return ' '.join(ZERO_WIDTH.sub('', v or '').split())[:n].rstrip()


def whole(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError, OverflowError):      # OverflowError: "inf" and "1e999" are numbers to float()
        return default


def year_of_set(row):
    """The year of a sets.csv row, or 0. The page takes 1949 to 2100 (catYear()) and drops a list row outside that:
    without this one set with a wrong year would take every part first seen in it (the commonest ones) off the lists."""
    y = whole(row.get('year'))
    return y if 1949 <= y <= 2100 else 0


def natural(v):
    """Sort key that reads the digits in a number as a number: sw0002 before sw0010, 3001 before 30010.
    Only 0-9 are digits here: int() cannot read every character that isdigit() accepts (a superscript two).
    Two texts can have the same key (pln010 and pln0010): whoever sorts with it adds the text itself as the last word."""
    return [(0, int(x), '') if x[0] in '0123456789' else (1, 0, x) for x in re.findall(r'[0-9]+|[^0-9]+', v)]


def browse_file(year):
    """The list file a year belongs to: 2026, 2000s, or 0 when the year is not known. The page reads the names from index.json."""
    if not year:
        return '0'
    return str(year) if year >= BROWSE_SPLIT_YEAR else '%ds' % (year // 10 * 10)


def part_img_code(path, part_num, color_id):
    """A part picture in as few bytes as it takes; partImg() in the page turns it back into the path.
    0: no picture; a number: parts/elements/<number>.jpg; 1: parts/ldraw/<colour>/<part>.png;
    36 characters: the last piece of parts/photos/<colour>/<part>-<colour>-<36 characters>.jpg; '/' + path: anything else."""
    if not path:
        return 0
    m = re.match(r'^parts/elements/([1-9]\d{3,11})\.jpg$', path)
    if m:
        return int(m.group(1))
    if path == 'parts/ldraw/%s/%s.png' % (color_id, part_num):
        return 1
    head = 'parts/photos/%s/%s-%s-' % (color_id, part_num, color_id)
    if path.startswith(head) and re.match(r'^[0-9a-f-]{36}\.jpg$', path[len(head):]):
        return path[len(head):-4]
    return '/' + path


def main():
    if not OFFLINE:      # with OFFLINE nothing is put there, so the folder is not made either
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
    set_nums = {r['set_num'] for r in t['sets']}
    cands = {}
    set_bl = {}      # Rebrickable set number -> the numbers BrickLink files it under, when they differ
    systems = {}
    for r in t['set_mappings']:
        system = (r.get('ext_system') or '').strip().upper()
        systems[system] = systems.get(system, 0) + 1
        rb = (r.get('set_num') or '').strip()
        ext = (r.get('ext_id') or '').strip().lower()
        if system in ('BL', 'BRICKLINK') and rb in known and re.match(KEY_OK, ext):
            cands.setdefault(ext, set()).add(rb)
        elif system in ('BL', 'BRICKLINK') and rb in set_nums and ext:
            set_bl.setdefault(rb, set()).add(ext)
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
            name = clean_name(themes[tid]['name'], 120)
            if name:      # a theme without a name is left out of the path: no " / " with nothing before or after it
                names.append(name)
            tid = themes[tid].get('parent_id', '')
        return ' / '.join(reversed(names))[:120].rstrip()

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
    part_use = {}      # part -> colour -> [the sets and figures it is in, its pictures]; spare parts count as well
    for r in t['inventory_parts']:
        if r['inventory_id'] not in newest_ids:
            continue
        owner = inv_owner.get(r['inventory_id'], '')
        if owner in sets or owner in known:
            use = part_use.setdefault(r['part_num'], {}).setdefault(r['color_id'], [set(), {}])
            use[0].add(owner)
            img = media_path(r.get('img_url'))
            if img:
                use[1][img] = use[1].get(img, 0) + 1
        if owner not in known or str(r.get('is_spare', '')).lower() in ('t', 'true', '1'):
            continue
        fig_parts.setdefault(owner, []).append(r)

    fig_sets, set_figs = {}, {}
    for r in t['inventory_minifigs']:
        if r['inventory_id'] not in newest_ids:
            continue
        owner = inv_owner.get(r['inventory_id'], '')
        if owner in sets:
            fig_sets.setdefault(r['fig_num'], {})[owner] = whole(r.get('quantity'), 1)
            if r['fig_num'] in known:
                set_figs.setdefault(owner, {})[r['fig_num']] = whole(r.get('quantity'), 1)

    # shared number: name and parts come from the figure found in the most sets (on a tie the lowest figure
    # number, whatever the row order); the sets are those of every figure that shares the number
    bl = {ext: min(fs, key=lambda f: (-len(fig_sets.get(f, {})), f)) for ext, fs in cands.items()}
    shards = {}
    for ext, rb in bl.items():
        sh = shards.setdefault(shard_of(ext), {'colors': {}, 'parts': {}, 'figs': {}})
        merged = {}
        for p in fig_parts.get(rb, []):
            key = (p['part_num'], p['color_id'])
            if key in merged:
                merged[key][2] += whole(p.get('quantity'), 1)
            else:
                merged[key] = [p['part_num'], p['color_id'], whole(p.get('quantity'), 1), media_path(p.get('img_url'))]
        plist = sorted(merged.values(), key=lambda p: (body_order(p[0]), p[0], p[1]))[:100]
        for p in plist:
            sh['colors'][p[1]] = clean_name(colors.get(p[1], ''), 60)
            sh['parts'][p[0]] = clean_name(part_name.get(p[0], ''), 120)
        slist, own = [], {}
        for f in cands[ext]:
            for sn, qty in fig_sets.get(f, {}).items():
                own[sn] = own.get(sn, 0) + qty
        for sn, qty in sorted(own.items(), key=lambda kv: (year_of_set(sets[kv[0]]), kv[0])):
            s = sets[sn]
            slist.append([sn, clean_name(s['name'], 120), year_of_set(s), qty])
        years = [s[2] for s in slist if s[2]]
        # the theme most of its sets belong to; on a tie, the earliest set's
        tally = {}
        for s in slist:
            name = theme_name(sets[s[0]].get('theme_id', ''))
            if name:
                tally[name] = tally.get(name, 0) + 1
        theme = max(tally, key=lambda k: tally[k]) if tally else ''
        sh['figs'][ext] = {'rb': rb, 'name': clean_name(fig_row[rb]['name'], 200), 'year': min(years) if years else 0,
                           'theme': theme, 'parts': plist, 'nsets': len(slist), 'sets': slist[:40]}
        img = media_path(fig_row[rb].get('img_url'))
        if img:
            sh['figs'][ext]['img'] = img

    # sets: name, year, theme, piece count, picture and the figures inside.
    # Left out: a Rebrickable "set" that BrickLink files under a number without a "-1" style ending (gear or a
    # book there, not a set), and a number of eight digits or more (a barcode). Everything else is kept, also the
    # gear and books for which Rebrickable knows no other BrickLink number (most have neither parts nor figures).
    fig_bl = {}      # Rebrickable figure -> its BrickLink number (the lowest when it has several)
    for ext, fs in cands.items():
        for f in fs:
            if f not in fig_bl or ext < fig_bl[f]:
                fig_bl[f] = ext
    set_shards, skipped = {}, {'not a set on BrickLink': 0, 'barcode': 0, 'odd number': 0}
    # first pass: the sets that are kept, and the number BrickLink files each one under (its own when there is no other)
    kept = {}
    for sn in sorted(sets):
        key = sn.lower()
        bls = sorted(b for b in set_bl.get(sn, ()) if re.search(r'[a-z0-9]', b))      # a "?" in the source is not a number
        if bls and not any(re.search(r'-\d+$', b) for b in bls):
            skipped['not a set on BrickLink'] += 1
            continue
        # ... unless BrickLink files it under an ordinary set number (the sealed box 648663888-1 is its 71048-3)
        if re.match(r'\d{8}', key) and not any(re.match(r'\d{1,7}-[1-9]\d?$', b) for b in bls):
            skipped['barcode'] += 1
            continue
        if not re.fullmatch(KEY_OK, key):      # fullmatch: with match() a line break at the end would get through
            skipped['odd number'] += 1
            continue
        other = [b for b in bls if re.search(r'-\d+$', b) and b != key and re.match(KEY_OK, b)]
        kept[sn] = other[0] if other else key
    # second pass: a key belongs to the set BrickLink files under that number (the page's numbers are BrickLink's);
    # a Rebrickable number is a second key only where no set's BrickLink number is the same
    owner = {}
    # several Rebrickable sets under one BrickLink number (variants BrickLink does not tell apart): the one whose own
    # number it is keeps it, otherwise the lowest
    shared = []
    for sn in sorted(kept, key=lambda n: (kept[n] != n.lower(), n)):
        if kept[sn] in owner:
            shared.append('%s (%s is %s)' % (sn, kept[sn], owner[kept[sn]]))
        owner.setdefault(kept[sn], sn)
    print('%d sets share their BrickLink number with another set and stay under their own number unless another set holds it (next line), e.g. %s' % (
        len(shared), ', '.join(shared[:6])))
    # a BrickLink number of a set that is left out is never handed to another set: better not found than the wrong set
    gone = {b for sn, bls in set_bl.items() if sn not in kept for b in bls if re.search(r'-\d+$', b)}
    for sn in sorted(kept):
        if sn.lower() not in gone:
            owner.setdefault(sn.lower(), sn)
    reach = {}      # kept set -> a key that finds it (BrickLink's number first), or nothing
    for sn in kept:
        reach[sn] = kept[sn] if owner[kept[sn]] == sn else sn.lower() if owner.get(sn.lower()) == sn else ''
    print('sets no key reaches: %s' % ', '.join(sorted(sn for sn in kept if not reach[sn])))
    recs = {}
    for sn in sorted(kept):
        key = sn.lower()
        s = sets[sn]
        flist = []
        rows = {}
        for f, qty in sorted(set_figs.get(sn, {}).items()):
            no = fig_bl.get(f, '')
            shown = bl.get(no, f)      # the figure that number shows on its own page
            if (no or f) in rows:
                rows[no or f][2] += qty
            else:
                rows[no or f] = [no, clean_name(fig_row[shown]['name'], 200), qty, media_path(fig_row[shown].get('img_url'))]
        flist = sorted(rows.values(), key=lambda r: (r[1].lower(), r[0]))
        rec = {'name': clean_name(s['name'], 200), 'year': year_of_set(s), 'theme': theme_name(s.get('theme_id', '')),
               'np': max(0, whole(s.get('num_parts'))), 'figs': flist[:SET_FIGS_MAX]}
        if len(flist) > SET_FIGS_MAX:
            rec['nfigs'] = len(flist)
        img = media_path(s.get('img_url'))
        if img:
            rec['img'] = img
        # BrickLink's own number for it, when it is a different one (col04-10 for 8804-10) and that key holds this
        # very set: the page shows and links with it
        if kept[sn] != key and owner[kept[sn]] == sn:
            rec['bl'] = kept[sn]
            rec['rb'] = sn
        elif kept[sn] != key:
            rec['blx'] = kept[sn]      # BrickLink files it under a number that shows another set here: only for the link
        recs[sn] = rec
    for key, sn in owner.items():
        set_shards.setdefault(set_shard_of(key), {'sets': {}})['sets'][key] = recs[sn]
    total_sets = sum(len(sh['sets']) for sh in set_shards.values())
    aliases = total_sets - len(set(owner.values()))
    # a figure's set that is left out of the set files (gear, a book) gets a 0 after it,
    # so that the page does not offer to look that number up
    unlisted = 0
    for sh in shards.values():
        for f in sh['figs'].values():
            for st in f['sets']:
                if reach.get(st[0]):
                    st[0] = reach[st[0]] if owner.get(st[0].lower()) != st[0] else st[0]      # a key that finds this very set
                else:
                    st.append(0)
                    unlisted += 1
    print('sets in the figures\' lists that are not in the set files: %d' % unlisted)
    print('sets: %d in %d files (%d of them a second number for the same set); left out: %s' % (
        total_sets, len(set_shards), aliases, json.dumps(skipped, sort_keys=True)))
    for probe in ('75810-1', '8804-10', 'col04-10'):
        print('sample %s: %s' % (probe, json.dumps(set_shards.get(set_shard_of(probe), {}).get('sets', {}).get(probe), ensure_ascii=False)[:700]))

    # ---- the lists the search page filters: every figure, set and part in one line each, newest first ----
    browse = {}      # file name -> its contents
    summary = {'v': 1}

    def columns(kind, rows, year_of, cols, tables, bare=lambda r: False):
        """Split rows over the list files and note what index.json says about them. cols: (name, value of a row);
        tables: (column, name in the file, how a value is written in the table) for columns that hold an index into a table of their own file;
        bare: rows without a picture, which come after the others of their year (the page's first screen is the top of the newest year)."""
        by_file, years = {}, {}
        # the number itself comes last in every key: natural() cannot tell pln010 from pln0010, and without it their order
        # would follow the row order of the source files (and, for the tables below, change from one run to the next)
        for row in sorted(rows, key=lambda r: (-year_of(r), bare(r), natural(r['id']), r['id'])):
            by_file.setdefault(browse_file(year_of(row)), []).append(row)
            years[year_of(row)] = years.get(year_of(row), 0) + 1
        order = sorted(by_file, key=lambda n: (n == '0', -int(n.rstrip('s'))))      # newest first, the ones without a year last
        for name in order:
            body = {}
            local = {}
            for col, table, write in tables:
                values = sorted({v for row in by_file[name] for v in ([row[col]] if not isinstance(row[col], list) else row[col])},
                                key=lambda v: (natural(str(v)), str(v)))
                local[col] = {v: i for i, v in enumerate(values)}
                body[table] = [write(v) for v in values]
            for col, value in cols:
                body[col] = [value(row, local) for row in by_file[name]]
            browse['%s-%s' % (kind, name)] = body
        summary[kind] = {'n': len(rows), 'files': [[name, len(by_file[name])] for name in order],
                         'years': [[y, years[y]] for y in sorted(years) if y], 'none': years.get(0, 0)}

    def tally(rows, col):
        counts = {}
        for row in rows:
            for v in (row[col] if isinstance(row[col], list) else [row[col]]):
                counts[v] = counts.get(v, 0) + 1
        return counts

    fig_rows = [{'id': ext, 'name': f['name'], 'year': f['year'], 'theme': f['theme'], 'np': sum(p[2] for p in f['parts']),
                 'ns': f['nsets'], 'img': f.get('img', '')} for sh in shards.values() for ext, f in sh['figs'].items()]
    # figures stay in plain number order: for one without a picture here the page shows the recognition service's
    columns('fig', fig_rows, lambda r: r['year'], [
        ('id', lambda r, loc: r['id']), ('name', lambda r, loc: r['name']), ('year', lambda r, loc: r['year']),
        ('theme', lambda r, loc: loc['theme'][r['theme']]), ('np', lambda r, loc: r['np']), ('ns', lambda r, loc: r['ns']),
        ('img', lambda r, loc: r['img'])], [('theme', 'themes', lambda v: v)])
    summary['fig']['themes'] = [[k, v] for k, v in sorted(tally(fig_rows, 'theme').items()) if k]

    # a set is listed once, under the number that finds it; its Rebrickable number is a second way to type it
    set_rows = []
    for sn in sorted(kept):
        if not reach[sn]:
            continue
        rec = recs[sn]
        alt = sn.lower() if sn.lower() != reach[sn] and owner.get(sn.lower()) == sn else ''
        set_rows.append({'id': reach[sn], 'alt': alt, 'name': rec['name'], 'year': rec['year'], 'theme': rec['theme'], 'np': rec['np'],
                         'nf': rec.get('nfigs', len(rec['figs'])), 'img': rec.get('img', '')})
    columns('set', set_rows, lambda r: r['year'], [
        ('id', lambda r, loc: r['id']), ('alt', lambda r, loc: r['alt']), ('name', lambda r, loc: r['name']), ('year', lambda r, loc: r['year']),
        ('theme', lambda r, loc: loc['theme'][r['theme']]), ('np', lambda r, loc: r['np']), ('nf', lambda r, loc: r['nf']),
        ('img', lambda r, loc: r['img'])], [('theme', 'themes', lambda v: v)], lambda r: not r['img'])
    summary['set']['themes'] = [[k, v] for k, v in sorted(tally(set_rows, 'theme').items()) if k]

    # parts: the years are those of the sets a part is in, directly or inside a figure of the set
    cat_name = {r['id']: clean_name(r['name'], 60) for r in t['part_categories']}
    # a colour goes to the page as a number, and the page makes picture addresses with that number: an id that is not
    # written as a plain whole number (05, 5.0) is not a colour the lists know
    color_row = {r['id']: r for r in t['colors'] if r['id'] == str(whole(r['id'], None))}

    def color_entry(cid):
        rgb = (color_row[cid].get('rgb') or '').upper()
        return [whole(cid), clean_name(color_row[cid].get('name', ''), 60), rgb if re.fullmatch('[0-9A-F]{6}', rgb) else '']

    part_rows, odd_parts = [], 0
    for pn in sorted(part_use):
        if not re.fullmatch(PART_OK, pn) or pn not in part_name:      # fullmatch: no line break after the number either
            odd_parts += 1
            continue
        in_sets, per_color = set(), []
        for cid, (owners, imgs) in part_use[pn].items():
            mine = set()
            for o in owners:
                mine.update([o] if o in sets else fig_sets.get(o, {}))
            in_sets |= mine      # the part is in those sets whatever the colour: one that colors.csv lacks is not listed, its sets and years count
            if cid not in color_row:
                continue
            img = min(imgs, key=lambda k: (-imgs[k], k)) if imgs else ''
            per_color.append((-len(mine), -len(owners), whole(cid), cid, img))
        if not per_color:
            odd_parts += 1
            continue
        per_color.sort()      # the colour found in the most sets first
        years = [y for y in (year_of_set(sets[sn]) for sn in in_sets) if y]
        part_rows.append({'id': pn, 'name': clean_name(part_name[pn], 200), 'cat': cat_name.get(part_cat.get(pn, ''), ''),
                          'y0': min(years) if years else 0, 'y1': max(years) if years else 0, 'ns': len(in_sets),
                          'col': [c[3] for c in per_color], 'ci': [part_img_code(c[4], pn, c[3]) for c in per_color]})
    columns('part', part_rows, lambda r: r['y0'], [
        ('id', lambda r, loc: r['id']), ('name', lambda r, loc: r['name']), ('cat', lambda r, loc: loc['cat'][r['cat']]),
        ('y0', lambda r, loc: r['y0']), ('y1', lambda r, loc: r['y1']), ('ns', lambda r, loc: r['ns']),
        ('col', lambda r, loc: [loc['col'][c] for c in r['col']]), ('ci', lambda r, loc: r['ci'])],
        [('cat', 'cats', lambda v: v), ('col', 'cols', color_entry)], lambda r: not r['ci'][0])
    summary['part']['cats'] = [[k, v] for k, v in sorted(tally(part_rows, 'cat').items()) if k]
    summary['part']['colors'] = [color_entry(c) + [n] for c, n in sorted(tally(part_rows, 'col').items(), key=lambda kv: whole(kv[0]))]
    browse['index'] = summary
    browse_bodies = {p: json.dumps(b, ensure_ascii=False, separators=(',', ':'), sort_keys=True) for p, b in browse.items()}
    for kind in ('fig', 'set', 'part'):
        sizes = sorted(((len(b.encode('utf-8')), p) for p, b in browse_bodies.items() if p.startswith(kind + '-')), reverse=True)
        print('search lists, %s: %d rows in %d files, %.1f MB (%.1f MB when sent compressed); largest: %s' % (
            kind, summary[kind]['n'], len(sizes), sum(s for s, _ in sizes) / 1048576,
            sum(len(gzip.compress(browse_bodies[p].encode('utf-8'), 6)) for _, p in sizes) / 1048576,
            ', '.join('%s %dKB' % (p, s // 1024) for s, p in sizes[:4])))
    print('parts left out of the search lists (odd number, not in parts.csv, or no known colour): %d' % odd_parts)
    # the page compares part numbers without regard to upper and lower case; two that differ only there would pass for one
    print('part numbers that differ from another one only in upper and lower case: %d' % (len(part_rows) - len({r['id'].lower() for r in part_rows})))
    for probe, rows in (('st003', fig_rows), ('75810-1', set_rows), ('col04-10', set_rows), ('3001', part_rows), ('973c28h02pr4830', part_rows)):
        print('search sample %s: %s' % (probe, json.dumps(next((r for r in rows if r['id'] == probe), None), ensure_ascii=False)[:400]))

    total = sum(len(sh['figs']) for sh in shards.values())
    for probe in ('st003', 'sw0002'):
        print('sample %s: %s' % (probe, json.dumps(shards.get(shard_of(probe), {}).get('figs', {}).get(probe), ensure_ascii=False)[:1500]))
    bodies = {p: json.dumps(sh, ensure_ascii=False, separators=(',', ':'), sort_keys=True) for p, sh in shards.items()}
    set_bodies = {p: json.dumps(sh, ensure_ascii=False, separators=(',', ':'), sort_keys=True) for p, sh in set_shards.items()}
    set_sizes = sorted(((len(b.encode('utf-8')), p) for p, b in set_bodies.items()), reverse=True)
    print('set files: %.1f MB in all; largest: %s' % (
        sum(s for s, _ in set_sizes) / 1048576, ', '.join('%s %dKB' % (p, s // 1024) for s, p in set_sizes[:8])))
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
            old_meta = json.load(f)
        before, sets_before = whole(old_meta.get('figs')), whole(old_meta.get('sets'))
    except Exception:  # noqa: BLE001
        before, sets_before = 0, 0
    # meta.json has no line for the parts: how many the search lists held is read from their own index. Half of
    # inventory_parts still gives all figures but one a (shorter) parts list and 39,811 parts: only the number of parts
    # gives it away, by this comparison and, when there is nothing to compare with, by MIN_PARTS
    try:
        with open(os.path.join(OUT_DIR, 'browse', 'index.json'), encoding='utf-8') as f:
            parts_before = whole(json.load(f)['part']['n'])
    except Exception:  # noqa: BLE001
        parts_before = 0
    no_parts, no_sets = sum(1 for f in figs if not f['parts']), sum(1 for f in figs if not f['sets'])
    # a themes.csv or part_categories.csv that holds only part of its rows leaves names empty, not rows out
    no_theme, sets_no_theme = sum(1 for f in figs if not f['theme']), sum(1 for r in set_rows if not r['theme'])
    parts_no_cat = sum(1 for r in part_rows if not r['cat'])
    thin = [why for bad, why in (
        (total < before * 0.9, '%d figures, %d before' % (total, before)),
        (no_parts > total * 0.05, '%d figures without a parts list' % no_parts),
        (no_sets > total * 0.1, '%d figures without a set' % no_sets),
        (no_theme > total * 0.05, '%d figures without a theme' % no_theme),
        (sets_no_theme > len(set_rows) * 0.05, '%d sets without a theme' % sets_no_theme),
        (parts_no_cat > len(part_rows) * 0.05, '%d parts without a category' % parts_no_cat),
        (total_sets < max(MIN_SETS, sets_before * 0.9), '%d sets, %d before' % (total_sets, sets_before)),
        (len(set_bl) < MIN_SET_BL, 'only %d sets have a BrickLink number' % len(set_bl)),
        (len(part_rows) < max(MIN_PARTS, parts_before * 0.9), '%d parts in the search lists, %d before' % (len(part_rows), parts_before))) if bad]
    if thin and not FORCE:
        print('The result looks incomplete (%s). Nothing written; set FORCE=1 to write it anyway.' % '; '.join(thin))
        return 1
    if DRY_RUN:
        print('DRY_RUN: nothing written.')
        return 0

    # every changed file is first written in full under a temporary name; only when all of them are there are they
    # put in place and the files that are no longer needed removed. A run that fails while writing changes nothing.
    parts, stale = [], []
    meta_path = os.path.join(OUT_DIR, 'meta.json')
    try:
        for sub, files in (('fig', bodies), ('set', set_bodies), ('browse', browse_bodies)):
            out_dir = os.path.join(OUT_DIR, sub)
            os.makedirs(out_dir, exist_ok=True)
            for name, body in sorted(files.items()):
                path = os.path.join(out_dir, name + '.json')
                old = None
                if os.path.exists(path):
                    with open(path, 'rb') as f:      # as bytes: a damaged file that is not even text is simply written again
                        old = f.read()
                if old != body.encode('utf-8'):
                    parts.append((path + '.part', path))
                    with open(path + '.part', 'w', encoding='utf-8') as f:
                        f.write(body)
            stale += [os.path.join(out_dir, name) for name in os.listdir(out_dir) if name.endswith('.json') and name[:-5] not in files]
        changed = len(parts) + len(stale)
        meta = {}
        if os.path.exists(meta_path):
            try:
                with open(meta_path, encoding='utf-8') as f:
                    meta = json.load(f)
            except Exception:  # noqa: BLE001
                meta = {}
        if not isinstance(meta, dict):      # [] or null is valid JSON and no meta.json: write it again
            meta = {}
        if changed or meta.get('figs') != total or meta.get('sets') != total_sets or not meta.get('updated'):
            # the date is the day the source files were downloaded (today, unless the run is OFFLINE on older files), and it
            # moves only when the contents did, so an unchanged day makes no commit. meta.json is written like the
            # other files and put in place first: when a later step fails, the next run still finds files to change and
            # writes the date again (the page reads meta.json first; half a file there would mean no catalogue at all)
            meta = {'source': 'Rebrickable', 'figs': total, 'files': len(bodies), 'sets': total_sets, 'set_files': len(set_bodies),
                    'updated': max(SOURCE_DAYS)}
            parts.insert(0, (meta_path + '.part', meta_path))
            with open(meta_path + '.part', 'w', encoding='utf-8') as f:
                json.dump(meta, f, ensure_ascii=False, sort_keys=True)
        for tmp, path in parts:
            os.replace(tmp, path)
    except BaseException:
        for tmp, _ in parts:      # also when putting them in place stops half way: no file is left under its temporary name
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise
    for path in stale:
        os.remove(path)
    for sub in ('', 'fig', 'set', 'browse'):
        for name in os.listdir(os.path.join(OUT_DIR, sub)):
            if name.endswith('.part'):      # left behind by a run that was killed
                os.remove(os.path.join(OUT_DIR, sub, name))
    print('wrote %d figures in %d files, %d sets in %d files and the search lists in %d files (%d files changed)' % (
        total, len(bodies), total_sets, len(set_bodies), len(browse_bodies), changed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
