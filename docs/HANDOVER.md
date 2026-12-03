# AI News Radar 交接摘要

更新：2026-12-03（臺北）。本頁保留目前有效狀態與 2026-11-24 起的交接紀錄。任務清單以 [TASK_LEDGER](TASK_LEDGER.md) 為準，產品、來源與操作細節分別依 README、SOURCE_COVERAGE 與 OPERATIONS。

## 12/03 AWS 英文 RSS 定向試行

12/01–12/03 的公開快照比較顯示，英文定向收錄會新增四張一般卡片。逐件覆核為兩件獨有事件及兩件既有事件的官方補證。維護者已核准定向試行。保留中文，英文使用相同的 AWS 原廠 RSS、每輪一次直連，逾時跳過。Bedrock／AgentCore、SageMaker 模型入口與其餘窄範圍公告僅進一般新聞，沿用原有來源及 AI 相關度門檻。Daybreak 與 AI Factories 的已確認同事件，將 AWS 公告放在原卡；同出版者身分共用 Amazon 的資格。

實作版以相同三段窗口重播實抓 RSS。每輪英文請求各一次，候選 1／10／1 筆，合格一般新聞 0／3／1 筆。Claude Managed Agents 與 AgentCore 保留為獨有卡片，Daybreak 與 AI Factories 各合入原卡。既有一般卡片及順序保留，全量、事件、重點、模型雷達與市場資料一致。最近窗口模擬英文逾時後，六份讀者 JSON 都與基準相同，中文來源正常。完整 Python 2,493 項、讀者資產版本與 JS 語法檢查通過。

試行程式 `224d5af71374` 與同網址保護 `d10bd1ce0040` 已發布。Linux 離線測試因 Node 單一參數大小限制失敗，`0b7241edb5ce` 改由標準輸入傳遞測試快照後通過，前端資產檢查亦通過。例行刷新未在預期時段啟動，首輪驗收透過既有新鮮度檢查觸發。臺北 12:38:35 的正式快照 `f671a76d7a77`，中、英子來源各收 100／1 筆且皆成功。唯一合格英文公告合入原有 TechCrunch 的 AI Factories 卡片，一般新聞 172 篇，新增英文卡 0，重點與雷達各 0。首頁、讀者程式及七份公開 JSON 共九檔與生成提交一致，治理為 ready。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036014950) · [資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47035151177) · [正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036695040) · [資料部署](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47036943274)

依維護者裁決撤銷臺北 12/11 00:00 的自動停用，正式刷新持續收件，累積足夠資料後再決定是否取消。下一步建議 GPT-6.2 Sol／Medium，以 `source-status.json` 的 `official_ai/aws_news_en` 及 `aws_english_trial` 核對日常刷新，再按公告網址合併跨輪重複計數，評估平日新增事件、補證及收件穩定性。發布前的比較樣本集中於 re:Invent，無法用以估計平日收錄增益。[試行範圍](SOURCE_COVERAGE.md#2026-12-03-aws-英文-rss-定向試行)

臺北 12/03 13:05:35 `c718ef115815` 期中讀回。12:38、13:05 兩輪中英文子來源均成功，英文每輪 1 筆。按官方網址去重後共 0 件新事件、1 件 AI Factories 官方補證，兩輪均連回同一篇 TechCrunch 原卡。正式七份資料同代，事件與發布者治理正常，英文試行文章未進全量、重點、事件或模型雷達。兩輪相隔約 27 分鐘。[13:05 正式刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/47039977739)

## 12/02 P1 與 P2 正式發布

Claude Code Releases `f4e2fde7d1c8` 與 OpenRouter 模型市場動態 `2d194f43c99e` 分別提交並推送 master。整合候選 2,485 項測試通過。臺北 09:49:49 快照 `197f10b65df2` 共 213 篇一般 AI 新聞，15 個來源成功，失敗及降級皆 0。P1 收到 `v2.1.334` 與 `v2.1.333`，其中較新的 `v2.1.334` 進 24 小時一般清單，兩版各自有永久連結。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46789843505) · [正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46790259472) · [資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46790520570)

OpenRouter 初次刷新拒收型錄。重跑確認官方型錄與總數同為 469，建立 439 模型基線，其中 18 個有預定到期日，首輪目錄異動 0。正式站 20 檔與生成提交逐位元一致，Chrome 桌機及手機通過。當期價格與目錄異動均為 0，板塊依設計隱藏。以固定資料驗證兩組異動可同時呈現與鍵盤操作。證據存於 `/Users/lordmi/Downloads/ai-news-radar-p1-p2-release-20261202/`。例行讀回建議 GPT-6.2 Sol／Medium。[首次刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46789867523) · [資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46789843445)

## 12/02 官方材料入口正式發布

程式 `e0fba4c9a73b` 整合最新 master，沿用正常刷新啟用三個固定官方入口，每輪最多兩頁。發布候選 2,452 項測試通過，Claude Code Releases 與 OpenRouter 候選另留本機。第一輪正常刷新產生 `4d9088046c6d`，臺北 07:42:38 快照共 202 篇一般 AI 新聞、14 個來源成功、失敗及降級皆 0。正式站 14 檔與生成提交逐位元一致。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46772249387)、[正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46772275048)、[資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46772518616)

Chrome 桌機及手機實際開啟 Amazon Ergo 的「官方材料」，核對 AWS 授權與新聞原文，事件資料各請求一次。讀回雜湊、瀏覽器結果與截圖位於 `/Users/lordmi/Downloads/ai-news-radar-official-reader-20261202/release/`。例行讀回建議 GPT-6.2 Sol／Medium。[正式站](https://seisyuku.github.io/ai-news-radar_zhtw/)

## 11/28 全系統狀態機重構 R12 正式發布驗收

`6914f48cc0e2` 後端、`aca6e13bab42` 正常刷新、`a2b936eaf015` 前端依序發布。臺北 11:05:31 快照共 95 篇一般 AI 新聞、108 篇全量新聞、0 則重點、0 則模型雷達。治理為 ready，14 個來源成功，失敗及降級各 0／0，OPML 失敗 0。24 個正式 HTTP 檔與部署提交逐位元相符，包含首頁、共同資產、公開資料及三篇舊文章的雙格式永久連結。Chrome 1440×1000 與 390×844 通過一般／全量切換、去重、來源篩選、清除與同代治理。正式驗收已完成。[後端離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101020209)、[後端 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101019558)、[正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101142952)、[資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101277612)、[前端離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101403543)、[資產版本](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101403526)、[前端 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101402847)均成功。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r12-20261128/HANDOFF.md`。例行讀回建議 GPT-6.2 Sol／Medium。

## 11/28 全系統狀態機重構 R11 已驗收

在本機依序提交後端、生成快照、換版前端。後端搭配舊前端通過 2,403 項測試，完整候選版通過 2,422 項。R01 兩輪回放共 32,836 檔逐檔相符。新舊前端皆可讀相容資料，混代時保留一般新聞。來源探測與觀察、SMTP、私人校稿及獨立工具均以模擬服務驗證。

注入 daily 寫入故障後，發布分支保有最後成功快照。先退前端再退生成器，沿用並行發布保護及較新資料。重新生成後保有 8,205 個文章 ID、407 篇文章的修訂歷史、3,627 個事件的階段與時鐘，兩種永久連結共 16,410 檔一致。模擬價格依序從 2 到 1.25，再從 1.25 到 0.75。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r11-20261128/HANDOFF.md`。分段候選與回退演練供日後維護參考。[實作計畫](STATE_MACHINE_REFACTOR_PLAN.md)

## 11/28 全系統狀態機重構 R10 已驗收

以同一計時入口更新 2／6 小時橫幅及事件、模型到期。分頁恢復立即重算，畫面重建取消舊動效。全量三次切換共用一次請求。1440×1000 及 390×844 Chrome 驗收、完整 2,422 項測試均通過，兩輪回放與 R01 共 32,836 檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r10-20261128/HANDOFF.md`。

## 11/28 全系統狀態機重構 R09 已驗收

主快照與輔助檔到達時更新治理狀態。正常、降級及修訂衝突三種情境各驗 24 種順序，重點與雷達讀取相同結果。159 項聚焦、2,415 項完整測試通過；額度中斷後重跑全套與相容性比對亦通過。兩輪回放與 R01 共 32,836 檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r09-20261128/HANDOFF.md`。

## 11/28 全系統狀態機重構 R08 已驗收

重播正式 heartbeat 成功但更新 job 跳過的案例。現以 Git 發布分支的快照時間判定 25 分鐘門檻。Watchdog 仍依排程觸發時間判定，整分鐘商大於 90 時代觸發。聚焦 46 項、完整 2,411 項通過，兩輪回放與 R01 逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r08-20261128/HANDOFF.md`。

## 11/28 全系統狀態機重構 R07 已驗收

本機雙 clone 重現並修復舊快照覆蓋較新 archive 的競態。20 項 Git 發布案例及完整 2,385 項測試通過，兩輪與 R01 逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r07-20261128/HANDOFF.md`。

## 11/28 全系統狀態機重構 R06 已驗收

事件歷史寫入結果決定各公開檔的治理版本。故障輪仍能讀一般新聞和價格，下一輪可恢復重點與雷達。完整 2,370 項通過，兩輪輸出與 R01 逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r06-20261128/HANDOFF.md`。

## 11/28 全系統狀態機重構 R05 已驗收

封存紀錄與時間取自同次讀取，事件歷史區分續用、重建及不可用。完整 2,368 項通過，兩輪輸出與 R01 逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r05-20261128/HANDOFF.md`。

## 11/27 全系統狀態機重構 R04 已驗收

價格基線遇讀取失敗、損壞或目錄縮水時保留原檔。既有價格訊號照常到期，恢復後沿用最後有效基線計算價差。完整 2,366 項測試通過，兩輪 16,434／16,402 檔與 R01、R03 逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r04-20261127/HANDOFF.md`。

## 11/27 全系統狀態機重構 R03 已驗收

翻譯與 Groq 的未來拒絕時間視為無效，翻譯 429 重試受剩餘時間及請求額度限制，導言在同輪每個網址只嘗試一次。完整 2,358 項測試通過，兩輪 16,434／16,402 檔與 R01、R02 均逐檔一致。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r03-20261127/HANDOFF.md`。

## 11/27 全系統狀態機重構 R02 已驗收

翻譯與 Groq 快取的壞版本、壞紀錄及異常來源連敗值已在本機隔離。生成入口測試確認有效的相鄰紀錄可續用，壞 archive 仍會中止並保護既有輸出。完整 2,346 項測試通過，兩輪回放與 R01 比較 16,434／16,402 檔，均零差異。

交接位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r02-20261127/HANDOFF.md`。

## 11/27 全系統狀態機重構 R01 已驗收

R01 以 11/20 的三份連續正式快照固定種子和兩輪時鐘。兩組離線回放每輪均走生成入口，16,434／16,402 個輸出逐檔一致。重點 1 → 0 與當時正式選集相符。收件與供應商使用固定條件；公開資料與模擬差異見證據目錄的 comparison.json。11/27 21:35:35 正式快照的首頁、健康檔和 daily brief 與 GitHub 提交一致。

交接及比較命令位於 `/Users/lordmi/Downloads/ai-news-radar-refactor-r01-20261127/HANDOFF.md`。[交接模板](TASK_HANDOFF_TEMPLATE.md)

## 人工查漏參考

阿梨 AI 早晚報保留為人工找線索的參考，原始文字與來源仍逐則回查。評估依據見[來源覆蓋](SOURCE_COVERAGE.md)。

## 下次接手

先讀任務台帳的目前待辦，再核對實際Git、工作目錄及來源健康。公開新聞維持24小時窗口與現行來源／用途資格；實作新的來源、評分或產品能力時，依相關權威文件另行處理。

更新本頁時以臺北日期計算十天窗口，只保留目前有效狀態、近期完成結果與必要入口，刪除超期項目和被取代的接續步驟。當前規則依權威文件維護，不藉由保留整串舊歷程傳遞。
