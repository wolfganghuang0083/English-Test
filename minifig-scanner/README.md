# 積木人偶掃描器

用手機相機或照片辨識積木人偶、零件與套組，並管理自己的收藏。整個工具是一個靜態網頁，不用安裝 App、不用後端、不用帳號。

合併到 `main` 之後的網址：`https://wolfganghuang0083.github.io/English-Test/minifig-scanner/`

它放在獨立資料夾，和 repo 裡的英文單字小考互不影響。

## 功能

| 分頁 | 可以做什麼 |
|---|---|
| 掃描 | 開相機拍照，或選照片／貼上／拖曳圖片；可選辨識「自動／人偶／零件／套組」；照片裡有好幾個時，可拖曳框選（或直接選左半／右半／上半／下半／正中間）只掃其中一個 |
| 收藏 | 加入收藏、調整數量、填單價與備註、搜尋／篩選／排序、手動新增 |
| 統計 | 總件數、種類、估值、類型與各分類件數、單價最高的項目 |
| 紀錄 | 最近 30 次掃描的結果 |

匯出格式：CSV（Excel、Google 試算表）、BrickLink XML（BrickStore 可匯入）、JSON 完整備份（可還原）。手機上會開啟分享選單，可以存到「檔案」或傳給自己；存不了檔案的環境可以改用「複製備份文字」與「貼上文字還原」。

## 在手機上使用

1. 用 Safari（iPhone）或 Chrome（Android）打開網址。LINE、Facebook 等 App 的內建瀏覽器通常開不了相機，也常存不了匯出檔。
2. 按「開啟相機」並允許相機權限；不想給權限就按「選照片」。
3. 一次拍一個，放在畫面中間，背景越單純越準。
4. 建議「加入主畫面」，用起來像 App，資料也比較不會被瀏覽器清掉。

收藏只存在這台裝置的瀏覽器裡。iPhone 的 Safari 會清掉一週以上沒打開的網站資料，所以請定期用「匯出完整備份」存一份。收藏有變動而還沒備份時，收藏頁上方會出現提醒。

相似度的讀法：80% 以上是「很有把握」，65% 以上是「可能是這個」，更低是「不太確定」。這個門檻是用實際回傳的分數校準的（正確答案多半落在 67%～92%）。第一、二名分數很接近時，通常是同一個角色的不同版本，畫面會提醒你對照圖片。

## 參考的 App：BrickScan 解析

這個工具參考的是 BrickScan: AI Minifig Scanner（原名 BrickMonkey，開發者 BrickMonkey LLC）。以下資料來自開發者自己的網站、商店頁面與第三方報導，查詢時間為 2026 年 12 月。App Store 頁面與開發者網站無法從這個開發環境直接開啟，內容是透過搜尋引擎的摘要讀到的，逐字引文與個別日期建議以原頁面為準。

### 它做什麼

- 拍照辨識人偶與零件。對外宣稱可辨識 16,000 多款人偶、76,000 多種零件。早期只能辨識人偶身體，2024 年 1 月起可辨識任何零件與人偶，並能一次辨識多個。
- 收藏管理，並顯示估值。
- 匯出 XML 或 CSV；匯入只收 BrickLink XML 格式（每次最多 5,000 筆、每個帳號最多 20,000 筆）。
- 使用者可上傳物品照片，其他人投票排序。開發者頁面寫的用途是讓資料庫有最好的圖片。
- 辨識不判斷顏色（開發者 2026 年 1 月的更新說明）。

### 它怎麼收費

免費版每天有掃描次數上限（使用者評論說大約 5 次），Premium 是 App 內購（商店列出 7.99 與 54.99 美元兩種）。開發者說明的理由是：辨識要用的神經網路太大，手機跑不動，必須租 GPU 伺服器，成本很高。

### 它的架構（可以確定的部分）

| 部分 | 放在哪裡 | 依據 |
|---|---|---|
| 影像辨識模型 | 開發者的 GPU 伺服器 | 開發者 2024 年的 FAQ 與公告 |
| 型錄資料庫（名稱、編號、圖片） | 下載到 App 裡 | 2025 年 11 月的更新說明 |
| 使用者的收藏 | 伺服器 | 2024 年 4 月一次「只在伺服器調整資料」的修正 |
| 編號系統 | BrickLink 的物品編號 | 更新紀錄多次跟著 BrickLink 改編號 |

## BrickScan 的資料庫怎麼保持更新

它其實有三樣東西要更新，做法各不相同。

### 1. 型錄（有哪些人偶、零件、套組）

開發者的說法是：資料庫會定期更新，與 bricklink.com、brickowl.com、rebrickable.com 等線上市集保持同步。原文用的是「例如」，不是完整清單，也沒有說明是用官方 API、下載檔還是其他方式取得。

更新頻率的演變：

| 時期 | 做法 |
|---|---|
| 2024 年 6 月以前 | 不定期。例如 2023 年 2 月一次、2024 年 1 月一次 |
| 2024 年 6 月～2025 年 10 月 | 每月一次，大約在每月 2～5 日，以「某月資料庫更新」的名義發布新版 App，要等商店審核 |
| 2025 年 11 月底起 | 資料庫在 App 內自動下載更新，不用再更新 App。開發者說新品因此出現得快很多 |
| 2026 年 | 沒有公開說明更新頻率 |

開發者 FAQ 對新品上架時間的唯一承諾是「幾週內會自動加入」。

它也會跟著 BrickLink 改動：BrickLink 改編號時（例如 sh124 改成 sh0124）跟著改，並標示出 BrickLink 上被標記為待刪除的項目。資料變動影響到使用者收藏時，會在收藏畫面顯示通知。

### 2. 價格

估值是 BrickLink 過去 6 個月的成交均價，全新與二手分開，並顯示成交數量。App 用的欄位名稱（Qty Avg Price、Total Qty）和 BrickLink 價格指南一樣。

沒有公開的部分：價格多久更新一次、用什麼方式從 BrickLink 取得。唯一寫明「每天更新」的是匯率。

### 3. 辨識模型（新品怎麼學會認）

這是最不透明的部分。可以確定的只有：

- 模型跑在伺服器上，所以換模型不需要更新 App（這是推論，開發者沒有明說）。
- 開發者提過最早的訓練資料是自己把實體零件放在轉盤上拍攝的影片與照片。

沒有公開的部分：模型多久重新訓練一次、新品的訓練圖片從哪裡來、使用者掃描的照片或上傳的圖片是否拿來訓練。

### 業界的通用做法（供自己開發參考）

有文獻記載的做法是「向量比對」：把每個物品的參考圖轉成向量存進索引，辨識時找最接近的向量。這樣新增物品只要加一筆向量，不用重新訓練整個模型。這是通用設計，沒有證據顯示 BrickScan 用的是這種做法。

反例是 Rebrickable 的 RebrickNet：靠使用者投稿影片分批訓練，2022 年做到約 300 種零件後就因為人力不足停止更新。

## 這個網頁版怎麼保持更新

這個網頁版自己不存型錄也不存模型，所以要維護的東西很少。

| 項目 | 來源 | 你要做什麼 |
|---|---|---|
| 辨識模型與型錄 | Brickognize 的公開服務，更新在它的伺服器上發生 | 不用做事 |
| 縮圖、名稱、分類、BrickLink 連結 | 每次辨識由 Brickognize 回傳 | 不用做事 |
| 價格 | 不存價格，每個項目都有連到 BrickLink 價格指南的連結，點開就是當下的行情 | 單價要自己填 |
| 已加入收藏的項目 | 加入當下的名稱與編號，存在瀏覽器裡 | BrickLink 改編號時，到編輯畫面手動改 |

Brickognize 的更新頻率沒有公開。可以觀察到的是它的型錄有版本號：官方文件範例的縮圖路徑是 `v2.22`，2026 年 12 月實測回傳的是 `v5.0`。它的網站自稱型錄約 12.5 萬項。剛上市的新品可能要等它更新後才認得出來。

### 為什麼不自動帶入價格

BrickLink 官方 API 的使用條款規定：顯示的價格資料不得比網站舊超過 6 小時、每天預設 5,000 次呼叫、要用 OAuth 並綁定 IP，而且不能對整合 API 的功能收費。這些條件純前端的網頁做不到，所以這裡改成直接連到 BrickLink 的價格頁。

### 如果之後想要自己的型錄

最省事的來源是 Rebrickable 的每日 CSV 下載檔：

- 每天自動更新，允許自動下載（一天最多一次），可商用，但要註明資料來源是 Rebrickable。
- `minifigs.csv` 有人偶清單與圖片網址，`set_mappings.csv` 有對應的 BrickLink 編號。2026 年 12 月實測，約 98% 的人偶有 BrickLink 編號，缺的主要是最新的款式。
- 做法：用 GitHub Actions 排程每天下載、縮成小的 JSON 檔、提交到 repo，網頁再讀這個檔。
- 限制：沒有價格；條款禁止把 Rebrickable 的內容拿去訓練 AI 模型。

## 和原 App 的差異

| 項目 | BrickScan | 這個網頁版 |
|---|---|---|
| 安裝 | App | 不用安裝，打開網址就能用 |
| 掃描次數 | 免費版每天有上限 | 沒有自設上限 |
| 一次辨識多個 | 可以 | 不行，要用框選一次掃一個 |
| 自動估值 | 有（BrickLink 6 個月成交均價） | 沒有，連到 BrickLink 查，單價自己填 |
| 收藏同步 | 帳號＋雲端 | 只存在這台裝置，靠匯出備份 |
| 零件顏色 | 辨識不判斷顏色 | 同樣不判斷顏色 |

## 隱私與使用條款

- 照片會上傳到 Brickognize 進行辨識。依它的服務條款，上傳的內容它可以保存與使用，包含用來訓練模型。請不要上傳含有個人資訊的照片。
- 收藏、掃描紀錄與設定只存在使用者自己裝置的瀏覽器裡，不會傳到任何地方。
- Brickognize 沒有公布流量限制。如果要公開給很多人用，建議先寫信徵求作者同意（聯絡方式在它的 API 文件裡），並保留頁面上的出處連結。
- 這是玩家自製的工具，與 LEGO 集團無關，也未獲其贊助或認可。LEGO® 是 LEGO 集團的商標。

## 測試狀況

- 自動檢查 83 項全數通過：無頭瀏覽器搭配模擬相機與模擬辨識服務，涵蓋掃描、框選、收藏、匯出匯入、統計、紀錄、設定，以及相機開啟途中切換分頁、辨識途中改類型、兩個分頁同時操作、儲存空間寫入失敗、惡意或損壞的匯入檔與辨識回應等情況。
- 真實瀏覽器直接呼叫真實的辨識服務：辨識、縮圖、框選重掃（同一張照片框左半與右半得到不同的人偶）、連線測試都正常。
- 20 張合成測試圖有 19 張第一名就正確。合成圖是把型錄圖貼到木紋、深色、雜物背景上，不是實拍，實拍會比較難。
- 程式經過獨立審查，查出的 50 個問題已全部處理。
- 還沒有在實體 iPhone 或 Android 手機上測過。相機、分享選單、加入主畫面這幾項只有實機才能確認。

## 資料來源

BrickScan 開發者頁面：

- [Database Update Information](https://brickscan.com/database-update-information)
- [Updates（更新紀錄）](https://brickscan.com/updates/)
- [FAQ](https://brickscan.com/brickmonkey-faq-how-to/)
- [Pricing Information](https://brickscan.com/pricing-information)
- [Premium Version & Survey Results](https://brickmonkey.app/premium-version-survey-results/)
- [Information Image Upload](https://brickscan.com/information-image-upload)
- [Import Collection](https://brickscan.com/import-collection/)
- [App Store 頁面](https://apps.apple.com/us/app/brickscan-ai-minifig-scanner/id1602067461)

型錄與價格來源：

- [Rebrickable Downloads](https://rebrickable.com/downloads/)
- [Rebrickable API v3](https://rebrickable.com/api/v3/docs/)
- [BrickLink API Terms of Use](https://www.bricklink.com/v3/terms_of_use_api.page)
- [BrickLink 型錄投稿說明](https://www.bricklink.com/help.asp?helpID=71)

辨識技術：

- [Brickognize](https://brickognize.com/)
- [Brickognize 服務條款](https://brickognize.com/terms-of-service)
- [The Magic of Brickognize（第三方對其技術的介紹）](https://casadebricks.com/the-magic-of-brickognize-for-automatic-lego-sorting-machines/)
- [RetailKLIP（向量比對不需重新訓練的論文）](https://arxiv.org/abs/2312.10282v2)
- [RebrickNet 進度公告](https://rebrickable.com/blog/497/rebricknet-now-recognising-200-parts/)
- [awesome-lego-machine-learning](https://github.com/360er0/awesome-lego-machine-learning)
