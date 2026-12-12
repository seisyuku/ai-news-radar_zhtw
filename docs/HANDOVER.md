# AI News Radar 交接摘要

更新：2026-12-12（臺北）。本頁保留目前有效狀態與 2026-12-03 起的交接紀錄。任務清單以 [TASK_LEDGER](TASK_LEDGER.md) 為準，產品、來源與操作細節分別依 README、SOURCE_COVERAGE 與 OPERATIONS。

## 12/12 IPEC R08 正式發布

[程式 ad95fa220d56](https://github.com/seisyuku/ai-news-radar_zhtw/commit/ad95fa220d562241aced0402f7f64b2cb26d0583) 採用 `impact-v6.6-funding-evidence`，共同資產 `20261212-funding-evidence`。[正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48988081024) 後驗證[快照 76dd8819aabc](https://github.com/seisyuku/ai-news-radar_zhtw/commit/76dd8819aabcc9f2e3e288ae2989770fc877b142) 與 [Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48988228000)。臺北 22:54:08 的一般 AI 新聞 80 則，主要 1 則、候補 0 則。首頁、六份資產與七份 JSON 逐位元一致，治理、狀態版本、桌機與手機同代驗證通過。該輪 13 個來源成功，OpenRouter 模型目錄自 12/08 起持續出現 `catalog_count_mismatch`，本次未變動來源政策或抓取邏輯。

R08 修正營運合約與融資分類、已生效變更歸屬及中文空格辨識。保留純募資上限、人事級距與各項門檻。[正式規格與回退](FEATURED_IMPACT_20261031.md#契約與發布)。218 份歷史快照中，新增一件合約事件共五次，沒有原入選事件退出。否認、跨主體與中文空格差異由控制案例重現。正式版完整回歸 2,647 項通過，另驗證 149 個案例、13 份舊快照與 6 個錯誤版本。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48988050636) · [資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48988050503)

本輪審查結案。R01、R02、R05 已發布。R03、R04 完成 63 份歷史快照比較，維持影響途徑、權重及門檻。R06 依 B1 封存，盲測嚴格子集的實質資訊識別從 19/40 降至 17/40，未採用原型。R07 依 A 維持現行衰減，123 個時點中較緩曲線均未改變首則。未變更其他產品、排程或來源治理。

## 12/12 IPEC R05 正式發布

程式提交 `906862e5414f` 快轉進入 `master`，正式刷新產生 `5433a4f03f0a`，臺北 13:35:33。發布政策為 `impact-v6.5-rollout-plans`，共同資產版號為 `20261212-rollout-plans`。首頁、六份資產與七份公開 JSON 和生成提交逐位元一致。保留事件狀態與公開投影的 revision 一致，Python 與正式讀者端同代驗證通過。桌面與手機 Chrome 皆顯示主要 1 則與候補 0 則，無 JavaScript 例外或頁面橫向溢出。正式快照共 106 則一般 AI 新聞。[程式提交](https://github.com/seisyuku/ai-news-radar_zhtw/commit/906862e5414f67bfc21d1dc10c74e1faaeec1c96) · [正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48936986401) · [資料部署](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48937134966)

14 個固定快照共 2,343 筆事件觀測，選集及順序與封存原型一致。Dots 連續三輪各保留一則，到期後退出。跨輪測試驗證原文離開輸入後，補齊付費方案仍保有原 ID 與到期時間。完整 Python 測試 2,641 項通過，並通過 [GitHub 離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48936986616) 與本機五項資產版本檢查。辨識及相容回退見[契約與發布](FEATURED_IMPACT_20261031.md#契約與發布)。

本輪 OpenRouter 模型型錄仍有既有的計數不符，來源健康記錄其餘 13 個來源成功。[排隊的手動刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48937002001) 遇到另一輪先提交新快照，依並行保護停止推送。

## 12/12 IPEC R02、R01 正式發布

R02 先將非併購 I 的資本、財務、監控、實現節省與發布鏈實害連到原文所述事件。接著 R01 移除候補保護，使同階候補依新鮮度、發布者扣分及事件 ID 決定席次。舊政策各按原規則驗證。正式規格、驗收與結果見[契約與發布](FEATURED_IMPACT_20261031.md#契約與發布)。

97 份固定快照共 15,694 筆事件、592 筆支持文章評分。R02 只調整兩筆文章的 I，P／E／C 逐篇一致。歷史 Amazon 財報預告退出，Microsoft 籌債計畫降低 I 但原本就未入選。R01 在這 97 份未改變選集，三則同分的固定對照確認新舊版選入差異。Python 與讀者端均接受配對資料，讀者拒收跨代資料。

程式提交 `332eb37a155b` 由最新 `master` 快轉發布，保留原有自動快照。正常刷新產生 `7626c10e2e28`，臺北 11:18:04。政策為 `impact-v6.3-fallback-ranking`，共同資產版號為 `20261212-fallback-ranking`。首頁、六份資產、七份公開 JSON 均與生成提交逐位元相符，Python 與正式讀者端同代驗證通過。正式站桌面與手機 Chrome 均顯示同一則 GPT‑6.3 Astra 主要重點（75 分），候補 0 則，一般 AI 新聞 118 則。兩種尺寸均無執行錯誤或頁面橫向溢出。[程式提交](https://github.com/seisyuku/ai-news-radar_zhtw/commit/332eb37a155bcdf370dd961780d605844229f0d1) · [正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48924238264) · [資料部署](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48924378395)

最新 master 整合版完整離線測試 2,613 項通過，有 109 則既有 feedparser 棄用警告。發布時 OpenRouter 維持原有型錄計數不符，Claude Code Releases 此輪擷取失敗，產品與材料評分使用其餘可用來源。驗收雜湊與 Chrome 結果存於 `/Users/lordmi/Downloads/radar-ipec-review.ivCLBT/release.pULhUi/`。[GitHub 離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48924070710) · [資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48924070720)

## 12/11 評分與併購辨識正式發布

程式提交 `72eea69e2f78` 推送至 master，納入既有自動快照。正式刷新產生 `d418b727728d`，臺北 08:08:21。首頁、六份共用資產及七份生成檔與各自提交逐位元相符，資產版號為 `20261210-transaction-consideration`，評分政策為 `impact-v6.1-transaction-consideration`。Python 與正式讀者 JavaScript 同代驗證通過。[程式提交](https://github.com/seisyuku/ai-news-radar_zhtw/commit/72eea69e2f782c05af54f45cd9ef9c8dd80f5fba) · [程式 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48678499963) · [正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48678806658) · [資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48679085398)

正式快照共 167 則一般 AI 新聞、193 則全量、169 個事件候選。Adobe FY26 財報及 Muse 台灣開放註冊同為 80 分主要重點，候補 0 則。來源成功 13，OpenRouter 型錄維持刷新前已有的計數不符，其他來源未降級。整合版完整測試 2,591 項通過，GitHub 離線測試成功。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48678502350) · [資產版本檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/48678502428)

## 12/11 交易對價後續驗收

維持單篇原文對價歸屬。在既有材料判定中，把「斥資／斥资＋金額＋併購」視為「以＋金額＋併購」的同義句型。疑問、否認、洽談或計畫仍經原有排除。P／E／C 及門檻沿用既有規則。另做 P 改用已歸屬金額的唯讀試算，在原 146 筆可用快照回放、868 筆支持文章分數中無差異，現有 P 無需為這次修正調整。

把原快照清單統一為完整 SHA 後，有 145 份不同快照。扣除 2 份缺治理資料，回放 143 份共 20,407 筆事件觀測。相對只修對價的版本，兩件已公告交易各在三輪進入主要，沒有擠出或新增重複。Palo Alto Networks 收購 Applied Compute 改由標的完整的 iThome 原文入選，I=40、P=20、總分 90（`49400a766fa3`、`078e4825457e`、`eb9268adc627`）。F5 併購 Zenity 由同篇完整資料入選，I=30、P=20、總分 80（`0ed60e5d2483`、`2f462607d165`、`670e718ef004`）。

全部六個變動窗口的讀者端與 Python 選集一致。完整測試 2,591 項通過，另有既有 feedparser 棄用警告 109 項。正式發布結果見上方章節。

## 12/10 交易對價歸屬本機驗收

候選政策 `impact-v6.1-transaction-consideration` 用同篇原始標題與摘要綁定買方、標的、併購動作及階段。I 使用可歸屬的對價。千分位、完整美元和 B／M／億／萬支援一致。保留 P 的原財務訊號、P／E／C 算法、材料資格與入選門檻。以原政策和新政策對照，兩版讀者端各自重算。完整測試 2,586 項通過。[本機評分規格](FEATURED_IMPACT_20261031.md#契約與發布)

Oura 合格原文維持 I=30、P=20、總分 90、主要。加入同公司另一筆 IPO 或跨公司交易，舊版 I=40／100 分，新版回到 I=30／90 分，仍為主要。5,000 萬美元或金額未明的收購，加上另一家公司交易的兩組控制，I 40 → 15，總分 90 → 65 且退出選集，P=20。Marvell 只擷取 1,150 億美元收購對價；不以 5,500 億美元市場推估計分。歷史報導自身材料資格未過，這筆金額為評分器診斷。

凍結案例窗口的 28 份可回放快照中，188 筆支持文章的 P／E／C 相同。唯一選集差異是 Palo Alto Networks 收購稿，標題有 45 億美元，摘要的標的截為 `Applied Compu […]`。I 40 → 15，總分 90 → 65，因 E=10 未遞補。同期有其他報導寫全標的和對價，但各入不同事件記錄且未取得材料資格。要允許以同事件的合格原文補足截斷標的，須另行裁決事件配對與引用範圍。Oura 的中文截斷版本也有類似界線，歷史上該版本並未進入評分。

最終版擴大回放 146 份快照（另 2 份缺治理資料），共 20,848 筆事件觀測及 868 筆支持文章評分。P／E／C 均相同。同一篇 Palo Alto 報導在臺北 11/19 17:35、11/20 01:35 及 09:35 三輪退出。新增 0 筆。30 份含全部變動的快照通過新版 JavaScript 對新舊政策的驗證，選集與 Python 一致。對照明細為 `historical-final.jsonl`、`frozen-final.jsonl` 及 `controls-final.jsonl`。

本階段保留 P 的舊金額訊號，待決是否讓僅靠旁支金額成立的 P 後續也使用新歸屬。明確宣布／簽約與交割分開綁金額，兩階段仍使用同一 I 級距。是否分級及 IPO、純募資、投資額等非併購的歸屬檢查另案決定。逐份結果、工具與評分前版本封存於 `/Users/lordmi/Downloads/pulse-impact-transaction-20261210`。

## 12/10 第三階段歷史案例校準

在同一隔離工作樹唯讀驗證第二階段政策。本階段從臺北 10/24 至 12/10 的 148 份快照擷取 9,463 個原文版本，凍結 37 份來源材料與 33 個事件／狀態後才讀取程式分數。凍結檔 SHA-256 為 `8b1b7656c8d04e63012b104b924a77aff6e9d509b588160efa3884221c8d8d18`。四途徑都有非 Muse 的 20／30 分案例及低分或排除對照；40 分有商業兩件、產品與安全各一件，技術仍缺足夠原文。案例由單一審查者標註，以歷史收件原文為準，未估計全站精度。

凍結的 37 份材料只有 10 份是重點決策的評分支持文章。其中 6 份 I 與人工相同、4 份較低、0 份較高，7 份入選。人工 I≥20 但未評分的 16 份中，12 份缺當期合格材料，3 份受來源用途限制，1 份缺歷史治理資料。8 份技術材料在選定快照均未進評分。Gemini Tasks 全球免費為人工 30、程式 5、總分 65 候補。Anything 退場為人工 20、程式 15、總分 75 主要。LiteLLM 發布鏈實害人工與程式皆為 40、總分 100 主要。

Oura 6.25 億美元收購報導真實樣本中，附帶 22 億美元舊 IPO 資訊的稿件材料未通過。The Verge 同題版本通過，I=30、總分 90。將另外一筆同公司 IPO 或另一家公司收購的金額接到可評分原文，兩種受控重組皆升至 I=40、總分 100。這是誤綁機制驗證，未見摘錄中相應歷史稿件因此誤入選。Marvell 稿件同時出現 1,150 億交易對價及 5,500 億市場預估，另揭露逗點分組會被截讀。本階段只記錄，正式評分規格待核准。

146 份快照可用現行政策重播，共 20,848 筆事件觀測；2 份缺當期治理資料。28 份案例快照的 JavaScript 接受現行重播且選集一致。32 份第一、第二階段直接對照只有已知 Muse 的兩輪選集差異，兩輪各新增 Messenger，無退出或擠出。額外三輪有 6／8／8 件主要候選，兩版排序及前五件相同。歷史發布政策跨數版本，避免把與歷史選集的差異直接歸因於第二階段。

先裁決證據歸屬修正是否只觸及 I，並確認已簽署與已交割是否按不同事件階段看待。技術／研究材料資格與產品主要市場屬分開的政策裁決。凍結案例、逐份回放與受控重組腳本位於 `/Users/lordmi/Downloads/pulse-impact-phase3-20261210`。

## 12/10 四途徑影響評分本機驗收

同一隔離分支的 `impact-v6-impact-pathways` 與第一階段 `impact-v5.2-product-access` 以相同原始標題、摘要、事件階段和生成時鐘對照。六份快照共 742 筆事件觀測，材料資格逐筆相同，所有取得評分的支持文章 P、E、C 相符。入選門檻沿用主要 70 分及 I≥30 或 P=20，候補 65 分及 P=E=20。[四途徑原文證據](FEATURED_IMPACT_20261031.md#第二階段原文影響證據本機候選-v6)

臺北 12/10 07:05（`f663925a`）的 Messenger 渠道由 55 升至 70 分並進入主要，選集由 0 增為 1。09:35（`11437c51`）台灣註冊由候補 65 升至主要 80 分，Messenger 同為主要 70 分，選集由 1 增為 2。兩件 I 均為 20，分別依據原文的市場註冊可用性與免另裝應用程式。兩輪均無其他升降分、合併或擠出。

規則凍結後回放 12/08 09:35、17:35（`670e718ef004`、`5bed41db7f60`），另驗 12/06 09:35（`a7d7dbbd2847`）及 12/07 09:28（`92a67116a30d`）。合計 392 筆事件觀測，11 筆取得評分。沒有升降分、新增入選或新增誤收。唯一入選事件是 Anything 關閉 AI app builder，兩版均為 75 分。四輪未出現新規則升到 30／40 的自然案例。合成正反例覆蓋高分級距，尚無高分命中率估計。

完整回歸 2,557 項通過。兩代選稿與讀者端 JavaScript 重算一致，混代 daily brief 被拒收。Python 評分程式 SHA-256 前 16 碼 `bb0cc7d59b7e58bf`，讀者端驗證程式 `d8129d32e62fe5bc`。本機重播腳本與第一階段對照檔保存在 `/Users/lordmi/Downloads/pulse-impact-phase2-752yrte5`。本階段止於本機驗收。

## 12/10 產品取得條件第一階段本機驗收

工作分支 `codex/pulse-product-access`，基線 `79e5bc49f85b`，候選政策 `impact-v5.2-product-access`。具名 AI 產品的原文開放條件已接入材料資格與既有影響評分。臺北 07:05 的 179 個事件中，取得評分由 9 增為 10，選集仍為空。09:35 的 171 個事件中，取得評分由 8 增為 10。Muse 台灣註冊得 65 分，選入一則候補。Messenger 渠道兩輪皆為 55 分。兩份快照的既有事件、階段與時鐘逐筆相符。Python 與讀者端 JavaScript 接受同代資料，混代重點資料遭拒。

固定快照 [07:05](https://github.com/seisyuku/ai-news-radar_zhtw/tree/f663925a49e74d72ef30b75843b1a2b52abc13e8/data) 與 [09:35](https://github.com/seisyuku/ai-news-radar_zhtw/tree/11437c512ffde10e3c5e776b35f505a923ab7383/data)。本階段為本機候選版。完整測試 2,535 項通過。第二階段結果見上方四途徑影響評分驗收。

## 12/04 今日重點與來源治理

今日重點依收件原文辨認已開放的 AI 功能、部署與產品用途；主要不足三席時補至多兩則候補。OpenRouter 清單與計數不一致時保留最後有效基線，原因記於來源健康。AWS 英文 RSS 維持正式收件。

## 12/04 隱式狀態機正式發布

S00–S06 已部署到正式站。保留驗收基準之後的 34 筆自動快照，依序發布後端 `ba9b3a7a96e4`、正常刷新資料 `cdf7419341a5` 與前端 `467bbf315fbb`。六份共同資產版本為 `20261203-reader-retry`。[後端 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47220464826) · [正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47220503601) · [資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47220848607) · [前端 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47221071807) · [資產版本](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47221071825) · [前端 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47221067871)

臺北 12/04 06:44:48 快照有 195 篇一般 AI 新聞、237 篇全量新聞。前端換版前後各從正式站讀回 22 檔，首頁、資產、公開資料與兩篇文章的雙格式永久連結均與各自部署提交逐位元一致。桌面與手機尺寸 Chrome 切換一般及全量新聞均成功，各取全量資料一次，無頁面執行錯誤。本機完整離線測試 2,515 項通過。刷新有 13 個來源成功、2 個失敗、0 個降級；發布前已出現的 AIBase 雙語索引缺清單與 OpenRouter 型錄驗證失敗持續出現。

本次發布完成。重現命令及檔案雜湊保存在 `/Users/lordmi/Downloads/ai-news-radar-refactor-release-20261204/HANDOFF.md`。

## 12/04 S06 整合與回退

S00–S06 本機驗收完成。從 S01 固定種子重生兩輪，16,327 與 16,321 檔分別和 S01、S05 對照，各輪只有來源健康檔的耗時差異。完整離線測試 2,515 項通過。新舊讀者五組驗收中，混代時一般與全量新聞仍可讀，重點與雷達依治理狀態收起。桌面及手機尺寸的 Chrome 共通過 12 案。

雙 clone 執行實際刷新工作流的發布步驟。另一份 clone 單獨推進 OpenRouter 狀態時，舊候選遭拒，新提交保留。另驗 daily 寫入中斷，以及事件狀態失敗時先保留兩種永久連結、成功輪再清理。從最後成功快照先回退前端、再回退生成器後重跑，8,153 篇文章 ID、436 篇的修訂歷史、3,380 個事件及 3,382 個階段的時間均保留，價格基線由 2.50 接到 2.75。

完整交接、候選差異、重現命令及回退證據在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s06-20261204/HANDOFF.md`。正式發布結果見本頁的[發布交接](#1204-隱式狀態機正式發布)。

## 12/03 S05 全量載入與官方材料

全量資料成功取得後，通知失敗會顯示重試提示。實際首頁重按全量後，累計取件一次、通知兩次，回到可操作的新聞卡。並行重試共用同一次通知。官方材料晚到時原文可先閱讀，材料到期會關窗。手動關閉回到原按鈕，原按鈕因重畫消失則回到所屬區塊標題。

完整本機交接與請求、通知、畫面時間線在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s05-20261203/HANDOFF.md`。

## 12/03 S04 市場面板到期

長開頁面以 `detected_at` 判斷價格，恰滿 24 小時仍保留，下一毫秒隱藏。目錄依 `observed_at` 滿 24 小時即隱藏。桌面及手機尺寸的 Chrome 共驗 12 案，涵蓋單組、兩組並存、舊資料、分頁恢復及 persisted pageshow。到期重繪沒有新增資料請求。共用資產版號為 `20261203-market-expiry`。

本機交接、時鐘腳本及驗證證據在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s04-20261203/HANDOFF.md`。

## 12/03 S03 OpenRouter 跨輪一致性

移出自確認時間起滿 21 天仍記得該模型，超過後再現產生一則上架訊號。第 21 天前一秒、恰滿、後一秒與第 22 天，有無中間刷新均得相同結果。另一輪在解鎖後寫入時，本輪的來源健康與公開目錄訊號仍對應。成功、重複回應與限流皆由生成器入口驗收。

以 S02 的 v1 狀態跑 34 次模擬刷新，保留每次狀態雜湊、新增量與可見訊號。完整離線 2,511 項通過，兩輪 32,648 檔除來源耗時外與 S02 一致。本機證據在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s03-20261203/HANDOFF.md`。

## 12/03 S02 OPML 收件與封存

OPML 並行收件後按訂閱順序合併，後列訂閱決定同 ID 的最終內容。固定正逆兩種完成順序各跑兩輪，文章 ID、摘要、修訂、兩種 resolver、讀者清單與健康結果一致。AWS 試行切換與 Claude Code 草稿轉正式已驗收。S01 兩輪共 32,648 檔只有來源健康的耗時差異，兩輪讀者端治理正常。

本機完整交接在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s02-20261203/HANDOFF.md`。

## 12/03 S01 兩輪離線基準

從公開種子 `c718ef115815` 經生成器同時啟用 AWS 英文、官方材料和 OpenRouter。兩組各連續跑兩輪，固定臺北 13:35:47、14:05:47 的生成時鐘，感測器和材料檢查各另有固定時間。逐檔比對 16,327／16,321 檔，扣除來源健康 13 個耗時欄位後全數一致。第二輪保留當輪新增的文章修訂歷史、事件與階段身分，AWS 英文逾時後仍顯示封存卡片，OpenRouter 從首次未見進到確認移出。四份快照用出貨 JavaScript 核對同代治理與官方材料到期。64 項相關測試通過。

本機交接與重跑命令在 `/Users/lordmi/Downloads/ai-news-radar-refactor-s01-20261203/HANDOFF.md`。

## 12/03 隱式狀態機盤點與重構交接

S00 在 `b190951be880` 完成本機全碼掃描。逐檔清冊涵蓋 173 個程式、測試、介面及工作流檔，另解析 8,159 個生成 HTML。[30 組狀態清單](STATE_MACHINES.md#2026-12-03-全碼盤點)涵蓋前輪已驗收契約與後續增量。固定資料重現 OPML 完成順序改寫同 ID 摘要、OpenRouter 移出 22 天後再現的結果受中間觀測影響、長開頁面保留過期價格，以及全量載入回呼例外後的重試落差。完整離線 2,493 項通過。

S00 本機證據在 `/Users/lordmi/Downloads/ai-news-radar-state-audit-20261203-b190951/HANDOFF.md`。原 AWS 正式收件觀察照既有入口續接。

## 12/03 AWS 英文 RSS 定向試行

12/01–12/03 的公開快照比較顯示，英文定向收錄會新增四張一般卡片。逐件覆核為兩件獨有事件及兩件既有事件的官方補證。維護者已核准定向試行。保留中文，英文使用相同的 AWS 原廠 RSS、每輪一次直連，逾時跳過。Bedrock／AgentCore、SageMaker 模型入口與其餘窄範圍公告僅進一般新聞，沿用原有來源及 AI 相關度門檻。Daybreak 與 AI Factories 的已確認同事件，將 AWS 公告放在原卡；同出版者身分共用 Amazon 的資格。

實作版以相同三段窗口重播實抓 RSS。每輪英文請求各一次，候選 1／10／1 筆，合格一般新聞 0／3／1 筆。Claude Managed Agents 與 AgentCore 保留為獨有卡片，Daybreak 與 AI Factories 各合入原卡。既有一般卡片及順序保留，全量、事件、重點、模型雷達與市場資料一致。最近窗口模擬英文逾時後，六份讀者 JSON 都與基準相同，中文來源正常。完整 Python 2,493 項、讀者資產版本與 JS 語法檢查通過。

試行程式 `224d5af71374` 與同網址保護 `d10bd1ce0040` 已發布。Linux 離線測試因 Node 單一參數大小限制失敗，`0b7241edb5ce` 改由標準輸入傳遞測試快照後通過，前端資產檢查亦通過。例行刷新未在預期時段啟動，首輪驗收透過既有新鮮度檢查觸發。臺北 12:38:35 的正式快照 `f671a76d7a77`，中、英子來源各收 100／1 筆且皆成功。唯一合格英文公告合入原有 TechCrunch 的 AI Factories 卡片，一般新聞 172 篇，新增英文卡 0，重點與雷達各 0。首頁、讀者程式及七份公開 JSON 共九檔與生成提交一致，治理為 ready。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036014950) · [資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47035151177) · [正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036695040) · [資料部署](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036943274)

依維護者裁決撤銷臺北 12/11 00:00 的自動停用，正式刷新持續收件，累積足夠資料後再決定是否取消。下一步建議 GPT-6.2 Sol／Medium，以 `source-status.json` 的 `official_ai/aws_news_en` 及 `aws_english_trial` 核對日常刷新，再按公告網址合併跨輪重複計數，評估平日新增事件、補證及收件穩定性。發布前的比較樣本集中於 re:Invent，無法用以估計平日收錄增益。[試行範圍](SOURCE_COVERAGE.md#2026-12-03-aws-英文-rss-定向試行)

臺北 12/03 13:05:35 `c718ef115815` 期中讀回。12:38、13:05 兩輪中英文子來源均成功，英文每輪 1 筆。按官方網址去重後共 0 件新事件、1 件 AI Factories 官方補證，兩輪均連回同一篇 TechCrunch 原卡。正式七份資料同代，事件與發布者治理正常，英文試行文章未進全量、重點、事件或模型雷達。兩輪相隔約 27 分鐘。[13:05 正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47039977739)

## 人工查漏參考

阿梨 AI 早晚報保留為人工找線索的參考，原始文字與來源仍逐則回查。評估依據見[來源覆蓋](SOURCE_COVERAGE.md)。

## 下次接手

先讀任務台帳的目前待辦，再核對實際Git、工作目錄及來源健康。公開新聞維持24小時窗口與現行來源／用途資格；實作新的來源、評分或產品能力時，依相關權威文件另行處理。

更新本頁時以臺北日期計算十天窗口，只保留目前有效狀態、近期完成結果與必要入口，刪除超期項目和被取代的接續步驟。當前規則依權威文件維護，不藉由保留整串舊歷程傳遞。
