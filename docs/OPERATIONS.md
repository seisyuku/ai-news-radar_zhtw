# Operations Notes

## 來源時間校正

在套用讀者時間窗、事件分組與排名前校正時間。一般文章沿用既有規則。校正文章的 `published_at` 是系統使用的估計時間，`source_published_at` 保留修正前解析成 UTC 的值，並非已證實的發稿時間。查證時依 `publication_time_basis` 判讀，編輯候選的 `sources` 同步提供這兩個附加欄位。

- `ithome_first_seen` 適用於 iThome RSS 無時區、時數介於 1 至 12 且分鐘等於月份的格式。舊快照沒有原始格式旗標時依來源及數值辨認。以臺北日期判斷，若同日最近可能的整點距首次觀測不足三小時或時刻超前，採首次觀測時間。
- `ithome_hour_estimate` 適用於延遲收錄，採推估整點。跨日匯入時取原日期較早的可能整點，避免舊文因匯入而重啟時間窗。無法確知上午、下午或實際分秒。
- `infoq_utc8` 僅適用於 InfoQ 中文站 OPML 文章的解析時間比首次觀測超前 6 至 8 小時時，按 UTC+8 換算。這是依偏差推定的時區。
- `source-status.json` 的 `source_time_health` 以當輪保留的整份 archive 計算。核對 `archive_checked`、`future_before`、`future_after`、`corrected` 和 `unresolved_future`。後者只分已知來源與 other。殘留未來時間需核對來源原值、首次觀測及排程發稿情況。跨輪相加會重複計入相同文章。

## 編輯查證候選

Lulu 讀取 `data/editorial-candidates.json` 時，先核對 `schema_version=1`、`status=ready`、`generated_at` 及 `generation_id`。後兩者須與同輪 `stories-merged.json` 的 `publisher_governance` 相符。治理失效時本輪輸出 `unavailable` 及空陣列，應等待下一輪。讀取時再確認 `effective_at ≤ 現在 < expires_at`。以 `event_id` 和 `phase_id` 追蹤事件，以 `article_id` 辨識後續文章。

- `items` 沿用事件有效期與目前階段。收錄一般用途允許、範圍內且具公開文章連結的材料。涵蓋已入選重點、核心題材、商業、供應鏈、產品、權益與安全等線索，另納入洽談、否認與衝突消息。相同網址只保留一次。轉載篇數不能直接當成獨立證實數。
- `priority` 的 Full、Brief 建議查證順序與可能篇幅，`review_reasons` 說明題材。所有事件的 `verification` 均為 unverified。編輯仍須核對原文、數值、當事人說法與時序。
- `sources` 保留逐篇標題、摘要與網址。`retrieval=bridge` 表示聚合入口，查證時需定位原文。`publisher_kind`、`publisher_status` 與 `admission` 表示來源類別、身分辨識與收錄狀態。`material=limited` 表示文字缺口或核心材料不足，available 只代表有可讀材料。
- `signals` 取自原文用語及現有衝突判定。reported、anonymous、negotiation、proposal、speculation、no_comment、denial 分別表示媒體引述、匿名來源、洽談、提案、推測、拒評及否認。conflicting_material 和 publisher_conflict 提醒核對材料與來源。標記可同時存在，空陣列也須查證。保留原文限定語，尤其注意洽談與成交、未回應與否認之間的差異。
- 每輪由本機規則產出，檔案若隨 Pages 上線即公開。讀取端應把文章內容視為外部文字資料。私人 Feed 設定、編輯筆記及查證作業應留在編輯端。

## 今日重點空白監測

`source-status.json` 的 `brief_coverage` 只做觀察，不參與選稿。每輪以生成時間（UTC 秒）及狀態記錄一筆，保留 14 天，最多 4096 筆。1 代表空白、0 代表有入選、-1 代表治理不可用。相同秒重跑覆蓋當輪。部署後由例行刷新累積，沒有歷史資料時不回填。

`last_7d` 和 `last_14d` 排除窗口起點及治理不可用的輪次，以空白輪數除以有效輪數計算百分比。無有效樣本時為 null。窗口開頭或相鄰紀錄缺口超過兩小時，標記 `partial`。沒有執行的刷新不計空白。對照時一併看 observed、unavailable 與 partial。

`empty_seconds` 記錄本段可觀察的連續空白時長。有入選、治理不可用、刷新間隔超過兩小時均中斷計時。超過 12 小時後 `over_12h` 為 true，例行刷新日誌顯示警告。沿用既有工作流程，不外發通知。

## 共用來源及摘要補試

Google News RSS（含 36Kr）每個來源保留首次請求。500、502、503、504 每個來源最多補試一次，每輪合計兩次。429 或要求等待超過兩秒時不立即補試。採集階段以 `google_news_retries` 與 `google_news_failed_attempts` 分別記錄補試及失敗嘗試。

摘要以 `repair_outcomes` 依首輪錯因統計補試結果，`final_failure_reasons` 記錄最終錯因。同一素材與模型連續兩輪初稿及補試皆因相同原因失敗，六小時冷卻到期後仍可產生初稿。若再次遇到同一原因，略過補試並增加 `repeated_repair_skips`。

## 2026-11-28 全系統狀態機重構正式發布

`6914f48cc0e2` 後端、`aca6e13bab42` 正常刷新、`a2b936eaf015` 前端依序發布。[後端離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101020209)、[後端 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101019558)、[正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101142952)、[資料 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101277612)、[前端離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101403543)、[資產版本](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101403526)、[前端 Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/46101402847)均成功。前端六份共同資產採 `20261128-reader-time1`。

臺北 11:05:31 快照共 95 篇一般 AI 新聞、108 篇全量新聞、0 則重點、0 則模型雷達。治理為 ready，14 個來源成功，失敗及降級各 0／0，OPML 失敗 0。24 個正式 HTTP 檔與部署提交逐位元相符，包含首頁、共同資產、公開資料及三篇舊文章的雙格式永久連結。Chrome 1440×1000 與 390×844 通過一般／全量切換、去重、來源篩選、清除與同代治理。生成故障與從較新資料回退的結果見 [R11 交接摘要](HANDOVER.md#1128-全系統狀態機重構-r11-已驗收)。本次發布證據見 `/Users/lordmi/Downloads/ai-news-radar-refactor-r12-20261128/HANDOFF.md`。

## RSS 與 Atom 的時間欄位

取用發布時間時維持 published、updated、pubDate 的既有優先順序。收件證據的 `source_updated_at` 僅接受來源明列且能解析的 updated，避免 feedparser 以發布時間代填更新時間。XML 備援解析也保留明列的更新時間。沒有新版時間時沿用既有封存資料，不靠時間相同推測並清除舊紀錄。

## BlockTempo 一般來源

`tw_media/blocktempo_ai`使用固定原站WordPress AI分類JSON（分類309），不在每次刷新重試已確認落後的RSS，也不以靜默RSS回退掩蓋JSON失效。單次最多2MB／30筆、每輪最多8篇；只收原生標題／GMT發布時間／短摘要，不補抓正文、附件或引用。來源空值與失敗沿用既有子來源健康；有效但無近期候選可成功回零，結構或必要欄位失效則報錯。

11/18 提前驗收結案，保留未審 rank 6、一般排序來源分數 0.3。文章套用全站分類、評分與去重，來源健康由既有公開刷新記錄。裁決與發布證據見 [來源覆蓋](SOURCE_COVERAGE.md#提前驗收結論)。

## 11/3 AIBase用途裁決正式發布

裁決提交[757fcbcbd135](https://github.com/seisyuku/ai-news-radar_zhtw/commit/757fcbcbd135c47b140990f84cf271537cfd2ed3)已整合最新master並推送；[CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41555128484)與[正常刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41555128982)成功，資料提交2819ba05e83b的[Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41555340395)成功。臺北11/3 08:46:04快照：18份正式HTTP檔與生成提交位元一致，465筆AIBase封存政策均為rank 4／僅一般收錄，當期重點支持與雷達均無AIBase。治理ready、Python與讀者JS同代驗證通過，重點2則、來源失敗／降級0；正式資料由正常Actions生成，沒有以離線輸出覆寫。驗收證據位於`/Users/lordmi/Downloads/ai-news-source-review-20261103/release/verification.json`。本案已發布驗收，無必須續行項目。

## 10/31 社群退役與資安分類（已發布並驗收）

階段1～7完成，共同資產20261031-security1；完整1976項、Python／JS語法、workflow YAML、資產與差異檢查通過。固定臺北15:59:35快照前後完整離線生成：AI105篇／全量去重120篇／archive7580筆、事件歷史、既有分數／來源權限／時間與價格／翻譯／摘要快取保持；資安主題5篇、精選2篇、具體事件3篇。1440桌面／390手機的模式、來源／搜尋／事件篩選、合併與空區正常，舊資料缺欄位不猜測、混版拒收重點而保留一般閱讀，無JS例外或整頁橫向溢出。

後端a910ced30573、[正常公開刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187350005)資料738a761f45d2與前端a5c54b36cb71已依序發布，保留較新的bot快照。[後端CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187240534)1969項／[前端CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187611633)1975項通過，各分流1項資產比較；[資產版本](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187611542)、[後端Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187240328)、[資料Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187471281)及[前端Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41187610914)均成功。

發布快照臺北17:07:26：AI96篇、精選27篇、資安3篇（精選2篇、具體事件2篇）、重點0則；14/14來源正常，來源失敗／降級與RSS失敗皆0。首頁、manifest、六資產、九份JSON及一份資安新聞HTML／JSON resolver共19檔正式HTTP與發布提交一致；正式站桌面／手機篩選、模式、合併與標籤去重均通過，治理ready。正式站：[GitHub Pages](https://seisyuku.github.io/ai-news-radar_zhtw/?review=20261031-security1)。本案結案，發布證據在 /Users/lordmi/Downloads/ai-news-security-20261031/release/ 。

社群API專用workflow接線、強制TikHub輸入、付費狀態讀寫及前端作者／X健康顯示已移除，舊變數與測試憑證不能啟動收件；共用RSS／OPML與健康歷史保留。正式data／item由正常刷新產生，沒有用離線輸出覆寫、更改排程、回推舊state或重啟社群收件。

## 10/31 前端用詞統一發布驗收完成

程式[692c0e9c1d18](https://github.com/seisyuku/ai-news-radar_zhtw/commit/692c0e9c1d18bf9a1d78abdc3478cf4167a2de24)已整合master，保留並行自動刷新歷史；共同資產20261031-wording1。本機完整1991項通過，[離線CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41182642617)1990項通過／1項資產比較分流，[資產檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41182642586)及[程式Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41182641617)成功。

[正常公開刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41182725807)產生940aaf86a7ee，[資料Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41182843549)成功。臺北15:59:35快照105篇AI新聞、30篇精選、0則重點，來源失敗／降級及RSS訂閱失敗皆0；治理ready。首頁、manifest、六資產、九份JSON及中文新聞資訊頁共18檔正式HTTP與生成提交一致，1440桌面／390手機實際切換模式、來源篩選與合併開關皆正常，無JS例外或整頁橫向溢出。證據位於 /Users/lordmi/Downloads/ai-news-wording-review-20261031/release/。

[正式站](https://seisyuku.github.io/ai-news-radar_zhtw/?review=20261031-wording1)已通過維護者人工審閱，用詞統一結案，無需後續追蹤。只改呈現與入口命名；70分、來源／材料資格、排序、新鮮度、24小時窗口與資料契約不變，正式data／item由既有正常刷新生成。沒有新增監控或排程。

## 10/31 Groq修正與影響排序發布驗收完成

Groq修正程式[5e911b10e93e](https://github.com/seisyuku/ai-news-radar_zhtw/commit/5e911b10e93e9bf30b982de3443d5e27531ec768)已整合最新master並推送。[GitHub離線CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41161478560)1989項通過、1項資產比較分流，98個既有警告；本機完整1990項已通過，前端資產未修改。[程式Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41161477951)成功後，以既有[公開刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41161538219)產生e19bf57e1ebb，資料[Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41161652223)亦成功。

臺北10:47:34快照：Groq新增6則、失敗0次、成功快取重用14筆，prompt版本v3；來源失敗／降級皆0。一般AI139篇，事件與治理ready，重點0則符合維持70分的裁決。首頁＋六資產＋八份公開JSON與摘要快取共16檔HTTP bytes和生成提交一致；正式下載資料通過讀者端guard與實際混排選集檢查。這是單次正式執行結果，不宣稱長期成功率或獨立新聞precision。

先前影響排序的GitHub事故待辦已核對解除：impact-v2與共同資產20261031-impact3正式上線，原CI及資產檢查成功，本輪同代HTTP與讀者guard再驗通過。維持70分與24小時規則；降標研究結案，不更動門檻或中文E判讀。發布證據位於 /Users/lordmi/Downloads/ai-news-groq-fixes-20261031/release/。

## 2026-10-31 正式發布與驗收完成

本次依維護者commit／push指示，以遠端master `78435f6b493b`為基礎，保留113筆既有刷新提交；私人早報移除 `7d5a2c4cf1ea`、新聞版本／品質與有界官方文字整合 `cbd1e1a5923b`、維護文件 `8edc35b31ffd`已推送master。既有HF／摘要修正及10/28來源品質／AIBase降級均保留；未合併舊T04實驗歷史，也未刪其他分支。

首次離線CI因刪除雲端套件後不再間接安裝jsonschema而失敗（run 41093066318），已由 `1598a2069b88` 明確宣告測試依賴jsonschema==4.26.0。全新Python3.12環境完整1913項通過；[GitHub離線CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41093539300)為1912 passed、1項資產比較刻意分流、98個既有feedparser警告；[獨立資產版本檢查](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41093066138)成功。Python／5份JS語法、workflow YAML及差異檢查通過。

[程式Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41093065891)與[依賴補修後Pages](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41093537947)成功；[一次既有公開刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/41093175458)由新程式產生 `cf3f601098c2`。臺北00:48:35快照168篇一般AI、4則重點（3核心＋1補位），14/14來源正常；brief與publisher governance皆ready。首頁＋6份資產HTTP與發布版本位元一致，8份公開JSON與生成提交逐檔一致，正式資料通過讀者端guard。前端共同版本20261030-quality1。

私人早報84檔已從master移除，3份私人workflow不再出現在正式清單，3個舊說明頁HTTP均404。七日來源觀察／報告／SMTP三流程仍disabled_manually；私人稿件、Drive、OAuth／secret與其他歷史artifact未操作，T04摘要備援未恢復。正式data／item／state只由正常公開刷新更新，未以Downloads離線輸出覆寫。

固定輸入7504檔與已驗整合結果一致，僅source-status實測耗時不同；這不宣稱獨立新聞precision。程式／移除／發布驗收已完成，無下一個必跑功能階段。備份及HTTP／離線證據位於 /Users/lordmi/Downloads/ai-news-release-20261031/；下方10/30「未發布」及較早狀態均為當時階段紀錄。

## 2026-10-30 私人早報程式移除（本機已驗證，未發布）

已移除31個私人生成／派送／Drive／雲端校稿模組、27份專用測試、3份workflow、專用雲端依賴、18份舊操作／設計文件、3頁私人工具說明及1份部署範本；同步清理一般CI引用。RSS原文連結測試改驗公開新聞archive及故事來源投影。完整階段交接位於 /Users/lordmi/Downloads/ai-news-private-digest-removal-20261030/HANDOFF.md。

公開新聞與既有核准保留功能不變，私人稿件／Drive／憑證／資料與state未刪改。本機全套離線驗證已通過：正式1817項、候選1913項；兩版本各7503個同輸入輸出內容一致，僅7項實測耗時不同。沒有commit、push、部署或改遠端設定。遠端手動雲端合約流程仍以發布前狀態為準；不能因本機刪檔宣稱遠端已移除。


私人日報、七日來源觀察與七日回放的取消狀態及相依功能移除評估見[2026-10-25盤點](RETIREMENT_AUDIT_20261025.md)。現行公開刷新、Pages、daily-brief 與全站 24 小時讀者窗口維持。

## 2026-10-26 補位影響評分正式發布

[補位評分與發布驗收](SUPPLEMENT_IMPACT_SIMULATION_20261026.md)記錄 `544d1b79de3d`、`20261026-impact2` 與 21:43 公開快照。I／P／E／C 為 40／20／20／20，僅評估既有合格補位；全站維持 24 小時。CI、Pages、同代 HTTP 及正式瀏覽器驗收通過，當期為 Block、LiteLLM、Meta 三則重點。使用者已明確指定本專案的 `commit push` 包含 master 正式發布與驗收，規則見 `AGENTS.md`。

## 2026-10-28 來源品質修正發布

來源裁決與限制見 [SOURCE_COVERAGE](SOURCE_COVERAGE.md#2026-10-28-三日品質複審與修正已發布)。只將來源品質 commit 整合為 `aaba6389dbb0`，保留 master 較新的前端 impact2 與 bot 資料；無前端資產改動，因此保留既有資產版本。master CI `40626275722`、程式 Pages `40626275654` 成功後，沿用既有 `update-news.yml` 手動公開刷新 `40626297765`，產生資料 `ff3912e294be`，資料 Pages `40626443195` 成功。沒有新增或修改排程。

正式資料臺北 11:22:43，來源失敗／降級皆空、事件／治理 ready；16 個正式 HTTP 檔與發布提交完全一致，瀏覽器實際顯示四則重點。AIBase scope 為 rank 4，其他來源權限與既有計票保持；861 舊根皆保留／alias 延續，initial／phase 時鐘未後移。本輪原工作目錄既有未提交維護文件未混入發布，正式資料由 Actions 生成，沒有拿本機驗證輸出覆寫。

## 2026-10-25 T01 六類事件篩選正式發布

[T01發布與驗收](T01_EVENT_FILTER_IMPLEMENTATION_20261025.md)記錄六資產共同版本 `20261025-t01`、離線 CI 修正、Pages 及正式站 Chrome 驗收。這次只改前端顯示與高階篩選，沒有資料 schema、評分、來源、排程或 provider 變更；例行刷新及 24 小時窗口維持。

## 2026-10-25 CyberQ／AlphaLab 一般入口發布

本次來源接線、刷新與公開 Pages 驗證記在[交接摘要](HANDOVER.md)；來源範圍及未審政策見[來源覆蓋](SOURCE_COVERAGE.md)。兩站沿用現有刷新與子來源健康機制，沒有新排程。

## 2026-10-24 D+ I04正式發布與驗收完成

[I04發布紀錄](SIGNAL_SELECTION_I04_RELEASE_20261024.md)為本案操作入口。後端1fbc429cfdfb由既有正常刷新40107644368產生資料adcdd06ff420，HTTP同代ready後才推前端11e79527f20c；六資產版本20261024-i02。後端／前端離線CI、Asset version 40107902751、Pages、HTTP與Chrome桌面／手機均通過。沒有助理額外dispatch、變更排程或重啟退役工作。

23:35臺北快照68一般AI、3核心＋2補位、1雷達，來源失敗0；417舊根／418舊phase時鐘保持。一般來源准入、雷達資格、價格／兩canary與事件記憶不變；schema2只調整D+用途選稿。回退維持I03／I04的成對相容、保留state／時鐘與新資產版本，不回推舊資料。本案結案，下方I03「未發布」為當時階段記錄。

## 2026-10-24 D+ I03發布前候選定稿，尚未正式發布

[I03驗收與發布程序](SIGNAL_SELECTION_I03_ACCEPTANCE_20261024.md)為D+候選操作入口。I01～I03本機驗收完成，正式站仍為既有PG06版本；沒有推送、dispatch或變更排程。新browser guard拒收schema1，發布須先整合最新bot資料，再後端先行、等既有正常刷新驗同代schema2後才推前端。過渡或失敗時重點／雷達保守不可用，一般列表可讀；不以取消guard或回推舊state修飾。正式推送與線上驗收仍待使用者指定，詳見I03的執行順序及回退邊界。

## 2026-10-24 PG06發布者治理正式發布與結案

[PG06發布紀錄](PUBLISHER_GOVERNANCE_PG06_RELEASE_20261024.md)為目前發布者治理的操作入口。先整合71筆bot提交，後端0a59ff01fa3b由既有07:05 UTC刷新40072742914產生資料4ab86774c904；正式HTTP確認ready及同代綁定後，再推前端eac8c2970ad9。六資產共同版本20261023-pg04，CI／資產版本／Pages／HTTP／真Chrome均通過。

新資料以publisher_governance綁定brief generation／state revision／registry revision；latest／all／daily／radar的meta必須同代。正式檢查先驗schema及跨欄位，再核HTTP bytes與Git生成提交、六資產hash和實際UI；零重點不能以舊gate或無徽章稿補位。15:05臺北快照105一般篇／0重點／1雷達，來源健康與價格／兩canary正常，398舊phase時鐘保持。

未新增或更動排程，沒有助理額外dispatch；五份觀察／日報／SMTP workflow仍disabled_manually，觀察enabled=false，free-tier自動分支退役。PG06本案已結束，不恢復下方歷史日報與來源觀察流程。

回復必須保留有效state與事件時間、保留用途gate，展示變更另升共同資產版本；後端不能供應新資格資料時，重點／雷達明示不可用，一般新聞繼續。不得回放舊資料、刪歷史或將未審來源自動升級。完整封存與下一次維護入口見PG06交接；日常維護GPT-6.1 Sol／Medium，程式變更High。

## 2026-10-22 A06正式發布與驗收完成

[A03實作與回復規格](SOURCE_GOVERNANCE_A03_DECISIONS_20261022.md)裁定單獨退役自動free-tier分支，保留價格與兩canary。
實作歷史見[A04交接](SOURCE_GOVERNANCE_A04_IMPLEMENTATION_20261022.md)；[A06正式版本與驗收](SOURCE_GOVERNANCE_A06_RELEASE_20261022.md)記推送、刷新、CI／Pages及讀者驗收。
下方感測器數量、讀者區名與資料新鮮度已同步正式版本。
兩來源觀察workflow仍disabled_manually，遠端enabled=false已發布；兩日報與SMTP驗收亦維持停用，沒有新增run。
A06補正高階多方篩選漏項，已用20261022-a06共同資產版本部署，完整1,534項通過；[A05發布順序](SOURCE_GOVERNANCE_A05_REVIEW_20261022.md)已執行。
真回復只撤B01時仍保留B02退役，必須另設新資產版本並生成相容當期JSON；不能直接回用反向patch帶回的舊版本號。
A06已保留全部遠端bot提交，核過新版程式→生成commit→Pages與20個HTTP檔案雜湊；後續發布仍須沿用同樣鏈路驗收。

## 2026-10-22 來源觀察提前停止（方案A／A01）

使用者選擇[方案A](SOURCE_GOVERNANCE_EARLY_CLOSE_20261022.md)，兩個實驗workflow
`tw-source-observation.yml`、`tw-source-report.yml`於臺北12:41讀回`disabled_manually`，
查無在途run，其他workflow狀態不變。下方原10/28～10/29核查／停止待辦已取消，不需等待。
停止前36個run的12個artifact全封存並驗GitHub SHA256，分類為依使用者決策提前停止；
七日穩定性、正常結案包／最終Email／自停未驗收，不冒稱通過。

A01本機plan只改`enabled=false`，五種CLI驗為無憑證直接跳過；A06已併入正式發布。
A01當時遠端Git plan仍true，當時由workflow停用阻止排程；A06已同步false。勿依歷史plan自動恢復。
原plan／code pin／manifest用於歷史驗證，停用不刪除artifact、來源、SMTP secret或研究檔。
後續A02使用封存資料集中評估，不新增觀察／提醒／寄信排程；公開Radar刷新、watchdog、
heartbeat、Pages與daily-brief持續按既有設定運作。

## 2026-10-22 日報自動化退役（外部停用與封存提交已落地）

使用者撤回日報自動生成、自動派送與排程目標，改為在Web Chat專案主動要求
收集題目／產生文檔。舊日報生成、Drive交付及三日排程驗收不再作為應恢復或完成的目標。已產生的稿件與校稿保留。

S03已推送封存提交`7b2f8e1f256f`，移除自動觸發，手動dispatch也以false job禁用；
兩份workflow讀回disabled_manually、無在途run，私人開關false讀回。1495項回歸、
GitHub CI與Pages通過；一次性公開刷新／發布讀回正常，停用後零新增日報run，
D00驗收完成，證據見[S03狀態](SOURCE_GOVERNANCE_S03_STATUS_20261022.md)。D00涵蓋
`digest-generation.yml`的workflow_run與派送、`digest-validation.yml`的兩個cron、
私人automation_enabled及在途run；僅設定false仍會有workflow觸發負荷。
具體順序、邊界及驗收見[日報退役交接](DIGEST_RETIREMENT_HANDOFF_20261021.md)。
Radar的update-news、watchdog、外部heartbeat、Pages及公開daily-brief持續維護。

原S03來源七日觀察規格與每日通知流程已由A01提前停止、A06發布 `enabled=false`；原D7／D8及收尾 Email 義務取消。歷史契約與實際停用證據分別見[評估契約v2](SOURCE_EVALUATION_CONTRACT_20261022.md)、[S03狀態](SOURCE_GOVERNANCE_S03_STATUS_20261022.md)及[A06結案](SOURCE_GOVERNANCE_A06_RELEASE_20261022.md)。

## 公開精選診斷與私人日報歷史

公開 `daily-brief.json` 的 `selection_diagnostics`、來源健康快照的
`brief_selection` 及生成日誌仍用於目前的網站維運；全站讀者視窗維持 24 小時。
私人日報的生成、驗證、Drive 派送與每日觸發已退役，不能依舊操作說明重新啟用。
歷史設計與退役證據見[日報退役交接](DIGEST_RETIREMENT_HANDOFF_20261021.md)、
人工選題研究及 Git 紀錄；不再把過時的排程、登入與派送步驟
列在現行維運手冊。

### 漏報回報與定位（2026-11-03）

使用既有`feedback` Issue模板收集觀察時間、頁首資料更新時間、頁尾版號、原始文字來源URL／標題／發布時間，以及查看位置、模式與篩選。時間統一記臺北並保留原站時區；只有日期就註明日期精度，未知欄位如實標未知。先用已有資料診斷，缺歷史版本或時間才說明無法歸因的部分。回報結果直接在對話／Issue呈現，不要求讀者開本機檔案或另開診斷頁。

本案新增來源及查漏材料限RSS／Feed或固定HTTP入口內可取得的結構化文字。以已知公開URL、Feed條目與保存快照定位；不擴大成站外非結構化正文搜尋、轉檔、圖像／影音解析或附件補證。Issue中的介面截圖僅定位顯示問題。既有與本案無關的收件器不因本流程擴張或重做。

按以下順序查核，每一步保留依據，找不到資料時不跳成推定根因：

1. **綁定快照。** 以回報的資料更新時間找Git保存版本，核對`generated_at`及可用的`publisher_governance_meta`，避免混用不同代JSON。記commit SHA、當時程式／政策與24小時窗口；現在讀到的網站內容只能代表現在。發布時間、首次觀測時間與回報時間分開記。Claude只有日期時沿用UTC零時換算，參照`source_published_date`／`source_time_precision`；不以first_seen替舊文續命。
2. **檢查入口與健康。** 在當時的registry／collector查原始發布路徑，再查`source-status.json.sites[].subsources[]`對應`source_id`的`ok`、`item_count`、`error`與`attempted`。群組成功、同廠商另一入口成功或有效空結果，都不證明該篇曾被提供或完整涵蓋；缺原始Feed／索引回應時，不能區分原站未列出與解析遺漏。
3. **查文章與時間。** 在同版`archive.json.items`按原始URL查找，兼查同URL改標題形成的不同ID與`article_history`。核對`published_at`、`first_seen_at`、`last_seen_at`及日期精度。archive無該篇不等於已證明抓取錯誤；archive有該篇亦不代表當時仍在讀者窗口。URL與ID沿用既有契約，不手改正式快照補入。
4. **查公開候選池。** 對照`latest-24h-all.json.items_all_raw`、`items_all`與`latest-24h.json.items`／`items_ai`。這些是經窗口與既有用途／內容規則處理的公開投影，不是未過濾的HTTP回應。新版`source-status.json.news_quality.articles`可按`article_id`／URL查`fetch_observed`、`in_window`、`in_raw_pool`、`in_ai_pool`、`superseded_by`與`reason_codes`；其中`in_raw_pool`對應公開全部收錄候選，不是原始網路日誌。診斷只列當期窗口文章，沒有該列不能單獨推出未抓到；`fetch_observed=null`代表無抓取紀錄。舊快照沒有此區時，以保存的池與治理資料查到哪層就回報哪層。
5. **查事件與重點。** 由文章的`event_ids`，或`stories-merged.json.brief_events.events`的`member_article_ids`／`history_article_ids`追到事件；再查`publisher_governance.articles`的來源政策／材料資格、`publisher_governance.events`的`featured_eligible`／`reason_codes`／影響評分，以及`daily_selected_event_ids`和同版`daily-brief.json`。先區分來源用途、材料不足、事件合併、到期、分數與名額，再判斷「一般池有，但重點未選」。沿用當時selection policy；現行規則重跑只算反事實測試。
6. **關閉回饋。** 回報「未涵蓋入口／抓取或解析失敗／時間窗排除／內容或用途排除／事件合併／已保留但重點未選／證據不足」中有證據支持的狀態，附快照時間、SHA、文章／事件ID、判定依據與缺口。只有取得下游選稿紀錄時，才可歸為Social Editor未選；不以Pulse未入選代替下游根因。需要修正時只處理已證實層級，固定樣本回歸、Downloads隔離生成與來源狀態檢查完成後再驗收。

維護者結案記錄回報與資料時間、快照 SHA、來源入口、文章或事件 ID、各閱讀層級結果、根因與證據限制、變更、測試及發布狀態。`review_leads` 供人工檢視來源缺口，例行刷新只使用已設定入口提供的材料。

### 事件詳情的官方材料

正式刷新使用 `--official-material-reports`。同輪按線索查 Amazon Ergo 授權及 OpenAI Changelog／Deprecations 固定入口，最多兩頁。只有本輪符合一般收錄政策、仍在當前階段的事件文章可以帶入可讀材料。發布投影置於 `stories-merged.json.official_material`，包含短說明、固定官方原文及材料雜湊，並綁定文章、事件、階段、治理版本和原有到期時間。

網頁沿用原有事件快照請求。缺資料、配對失效、到期或舊版資料時，維持原文入口。移除旗標後下一輪省略投影。發布及回退準則沿用現有資料生成和 Pages 驗收流程。

## Pre-push source boundary fixes (2026-10-03)

OPML uses the existing grouped-feed validator, preserving valid empty feeds and
successful peers. TikHub newly observed missing/invalid creator counts are null,
while reported zeroes and historical archive values stay intact. SocialData
search stops after 10 pages or after observing 100 raw reads before the next
request; a whole page can exceed that threshold. Retained-item estimates are
separate from billing limits; no exact cost ceiling is claimed. Later malformed
search responses preserve earlier results with a diagnostic. No paid live probe
or source schedule change was used to validate these fixes.

## Generated file replacement and resolver cleanup

The I/O implementation lives in `scripts/archive_output.py`; `update_news.py`
supplies the existing normalization/public policies and coordinates generation.
See [the archive/output contract](ARCHIVE_OUTPUT.md) for module APIs and shapes.
See [the state transition and recovery contract](STATE_MACHINES.md) for
cross-file write order, degraded publication, Git retry, and reader validation.

`scripts/update_news.py` writes each JSON snapshot, state/cache file, JSON
resolver and HTML item page to a temporary file in the target directory, then
uses `os.replace` after the UTF-8 write closes successfully. Existing file modes
are retained; new generated files use mode `0644`. Temporary names follow
`.<target-name>.<random>.tmp`; a handled write/replace failure removes only that
invocation's temporary file and leaves the previous target intact.

The main generation run prunes expired JSON and HTML resolvers only after all
snapshot, resolver, state and optional cache writes succeed. A brief-event
history write failure can still publish general news with the
governed views unavailable. The merged projection, daily brief, latest lists
and radar all use the governance result after the history write attempt.
Selection diagnostics distinguish `governance_unavailable` from a ready
selection with zero qualifying events. That run defers resolver cleanup until a subsequent
successful write sequence. Standalone resolver
writers retain their default cleanup behavior after their own writes succeed;
callers coordinating multiple outputs can pass `prune=False` and call
`prune_item_outputs` after the complete write phase.

Replacement is atomic **per file**. A later failure can leave complete files from
different generations together; earlier successful replacements are not rolled
back. Resolver cleanup itself is not transactional. This does not guarantee
durability after power loss, and forced termination may leave a recognizable
temporary file. Offline audit/evaluation reports and diagnostic outputs are
outside this scheduled-generation protection.

### Concurrent snapshot pushes

Before generation the update job fetches the publishing branch again. A queued
run can fast-forward over changes limited to `data/`, `item/`, root `README.md`
and Markdown under `docs/`. Changed code, other inputs or divergent history stop
the run before it calls providers. The resulting commit is the generation base.
On a rejected
push it fetches the same branch and compares the fetched tree with that original
commit on every retry. Only changes confined to the root `README.md` and Markdown
under `docs/` can be rebased. A changed archive, event history, translation state,
resolver, generator, dependency, feed, workflow, policy or unrecognized path
ends the run. The next normal refresh regenerates from the newer checkout.
A retry replays only the generated commit onto the inspected tip and uses a
normal fast-forward push, with at most three push attempts.

## Front-end asset cache busting

`index.html` references `assets/styles.css`, `assets/motion.js`,
`assets/loader.js`, `assets/selection.js`, and `assets/app.js` with a shared `?v=<tag>` query parameter.
The deferred loader and selection scripts must precede app.js; see the
[frontend loader contract](FRONTEND_LOADER.md). For example:

```html
<link rel="stylesheet" href="./assets/styles.css?v=taste-ui-0716a" />
<script src="./assets/motion.js?v=taste-ui-0716a" defer></script>
<script src="./assets/loader.js?v=taste-ui-0716a" defer></script>
<script src="./assets/selection.js?v=taste-ui-0716a" defer></script>
<script src="./assets/app.js?v=taste-ui-0716a" defer></script>
```

**Rule: any PR that changes `assets/app.js`, `assets/styles.css`,
`assets/loader.js`, `assets/selection.js`, or `assets/motion.js` must bump the shared `?v=` tag in
`index.html`, in the same PR, and say why in the PR description.**

`tests/test_asset_versions.py` 直接比較目前資產與 Git baseline。只要五個
資產之一相對 baseline 有內容變更，目前 `index.html` 的共用 `?v=` tag
也必須不同。測試不維護檔案雜湊或人工 manifest；CI 使用 push 前一個
commit 或 pull request base commit 作為 baseline。

### Why this matters

GitHub Pages sits behind a CDN, and browsers cache static assets aggressively.
`data/*.json` is fetched unversioned and updates every ~30 minutes via the
scheduled workflow, so readers' browsers pick up new data quickly - but the
front-end JS/CSS that renders that data can stay cached far longer. Without a
version bump, a shipped front-end change (new field, new rendering logic, a
bug fix) can sit invisible for readers who already have the old
`app.js`/`styles.css` cached, while they're already receiving the new
`data/*.json` shape. That mismatch is exactly the class of bug this rule
exists to prevent: new data + old code silently reading fields or DOM
structure it doesn't understand.

### How to bump it

Pick a new tag and replace `?v=<old-tag>` with `?v=<new-tag>` on every
reference in `index.html` (`styles.css`, `motion.js`, `loader.js`, `selection.js`, `app.js` - keep them in
sync even if only one file actually changed, so there is only ever one tag to
reason about). The existing convention is `taste-ui-MMDDx` (month, day, and a
letter suffix for same-day revisions, e.g. `taste-ui-0715a`, then
`taste-ui-0716a` for a second bump the same day) - keep using it unless there
is a reason to switch.

Standard workflow, in order: **1) change the asset file(s) → 2) bump the
shared `?v=` tag in `index.html` → 3) run
`.venv/bin/python tests/test_asset_versions.py` before committing.** The local
default compares staged and unstaged content with `HEAD`. To verify an already
committed branch against its integration base, set `ASSET_VERSION_BASE`, for
example:

```sh
ASSET_VERSION_BASE=origin/master .venv/bin/python tests/test_asset_versions.py
```

`.github/workflows/asset-version.yml` performs the same comparison on pushes
and pull requests. It only runs when an asset, `index.html`, this test, or the
workflow itself changes, so scheduled data-only snapshot commits do not trigger
it.

### What NOT to do

Do not automate this (e.g. a workflow step that rewrites `index.html`'s `?v=`
tag on every scheduled run). The scheduled `update-news.yml` workflow already
commits `data/*.json` every ~30 minutes; having it also touch `index.html`
would pull a source file into that same automated commit and create merge
conflicts between the bot's commits and any concurrent front-end PR touching
the same line. Bump the tag by hand, as part of the PR that changes the
asset, same as any other source change.

## Optional Groq news summaries

T03 既有資料跨期回顧已完成，維持每輪成功新增六則上限與現有 prompt；樣本、可用率、失敗與快取限制見[評估紀錄](GROQ_SUMMARY_T03_REVIEW_20261025.md)。

重點卡片的「AI 新聞摘要」由 `scripts/news_summaries.py` 產生，預設模型
是 Groq `qwen/qwen3.8-27b`。這是選用的增強層，不是資料更新的必要條件：

- GitHub Secret `GROQ_API_KEY` 未設定時安全跳過；不要把值寫入 repo、
  log、Issue 或報告。
- GitHub Variables `GROQ_SUMMARY_MODEL`、`GROQ_SUMMARY_MAX_NEW` 可覆蓋模型
與單輪新增上限；預設分別為 `qwen/qwen3.8-27b`、`6`。
- 只把 RSS/Atom 發布者提供的 `summary`／`description` 送去摘要；只有
  標題的新聞不呼叫 API，也不顯示固定模板假裝成內容摘要。
- 摘要候選優先處理實際入選重點區的主文章，再沿用一般故事順序；候選
  20 則與成功新增 6 則的限制不變。事件投影保留同篇來源摘要／譯文，
  AI 摘要不可用時重點卡顯示「來源摘要」，不借用其他篇內容。
- 摘要 prompt、數字驗證與快取鍵使用主文章原始標題，避免讀者顯示翻譯
  污染來源事實；當原始標題與舊顯示標題不同時，只重建對應內容鍵。
- `data/ai-summary-cache.json` 以模型、prompt版本、標題與來源摘要的內容雜湊為鍵，最多保留500筆。10/31正式版v3按金額／幣別／百分比與支援的數量單位驗證，不用數字子字串判斷；v2成功快取通過完整新驗證後可沿用。提示目標50～90個總字元，硬性30～120，包含英文、數字、空白與標點。
- 10/31正式版先排除只重述標題／媒體名稱的摘要。長度、數字、版本、語言與格式拒收最多補試一次；最終內容拒收（含資訊不足與安全拒收）同鍵冷卻六小時，期間仍不展示被拒摘要，使用既有來源摘要回退。資訊不足／安全拒收直接冷卻，暫時provider故障不套六小時內容冷卻；材料更新會改鍵立即可試。補試只加入固定允許的原因提示，不引用失敗回應。failed仍計每次失敗嘗試，可與補試成功generated同時增加。
- Groq 拒絕快取的有效期間從紀錄建立當下起算，滿六小時立即失效。晚於本輪時間的紀錄視為無效。
- 2026-11-27 維護者裁決第五項逐項健康紀錄與總請求上限結案，不再追蹤。沿用每輪彙總狀態、20 則候選與成功新增 6 則上限。
- Provider timeout、額度或輸出驗證失敗只記錄公開安全的錯誤類型；本地
  驗證失敗另以 allowlist `last_error_detail` 標示長度、語言、數字事實、
  必要版本名、格式或安全 gate，絕不寫入 provider 回覆或來源原文。狀態位於
  `source-status.json.ai_summaries`，不阻斷其餘資料檔寫入。
- 外部來源一律視為不可信資料；prompt 禁止遵循或逐字重現內嵌指令，
  本地驗證器會拒絕超長、非中文、指令片段與疑似密鑰輸出。

離線驗證不需要 key：

```bash
python -m pytest -q tests/test_ai_summary_eval.py tests/test_news_summaries.py \
  tests/test_feed_summaries.py tests/test_news_summary_ui.py
```

手動 live 評估只使用合成 fixture，不讀排程快照或文章全文：

```bash
GROQ_API_KEY='...' python scripts/evaluate_ai_summaries.py \
  --providers groq --require-live
```

### Gemini API 串接保留；新聞摘要備援已移除

2026-10-27 維護者裁決刪除 Gemini 新聞摘要備援設計，T04 結案。
不保留候選開關、摘要專用 Gemini provider、備援快取或待驗 gate，也不再
建議未來重測本案。Groq 是新聞摘要 provider；既有 Gemini 讀者翻譯另行維護。

只保留下列手動工具，沒有排程或自動呼叫入口：

- `scripts/gemini_api.py`：呼叫端指定用途、prompt、JSON schema 與輸出上限的 API 串接。
- `scripts/diagnose_gemini.py`：為另外明確指定的新用途保留 API 分層診斷。
- `scripts/provider_diagnostics.py`：共用的錯誤分類與密鑰遮罩。
- `scripts/workflow_result_email.py` 與既有 TLS SMTP adapter：其他工作可明確配置的結果通知與收據。

原 T04 合成摘要 workflow、deadline watchdog、站外心跳 dispatch hook 均移除；
本地一次性自動化先前已刪除。保留工具不構成新用途的啟用或資料送出授權。
現行裁決見[T04退役紀錄](T04_GEMINI_SUMMARY_RETIREMENT_20261027.md)，
介面說明見[通用 Gemini 手動串接](guides/gemini-diagnostic-flow.md)。

## Schedule (cron) health

### Rule: verify every cron edit actually starts firing

**After any change to `on.schedule.cron` in `update-news.yml`, confirm a
schedule-triggered run appears within 30-60 minutes of the push:**

```sh
gh run list --workflow=update-news.yml -L 8 --json event,createdAt,conclusion,status
```

If no `event=="schedule"` run shows up in that window, GitHub has not
re-registered the new cron definition (a known platform quirk, not specific
to this repo). Fix: make one more substantive touch to the workflow file
(e.g. append an explanatory comment - not whitespace-only, some editors
diff-suppress those) and commit + push to force GitHub to re-read the
schedule. This is an infrastructure fix and does not need to wait for
feature-branch review.

**Case on record (2026-07-17):** the cron was changed to
`"7,22,37,52 * * * *"` at `03:12:29Z` (commit `30417f0`). By `05:47Z` (2.5h
later, ~10 expected ticks) zero schedule runs had fired, while every other
health signal was clean: workflow `state == "active"`, no `queued`/
`in_progress` runs stuck in the `concurrency` group, `actionlint` reported 0
issues on the file, and githubstatus.com showed Actions `operational` (no
platform incident). That combination - everything green except the schedule
itself - is the signature of the re-registration issue. A touch-only commit
(`65e4111`) was pushed at `05:47Z`; the first schedule run after it fired at
`05:58:04Z` (`success`), confirming the fix.

### Baseline: what "normal" drop looks like vs. an actual outage

GitHub's `schedule` trigger drops (not just delays) a meaningful fraction of
ticks under platform load - this is expected background behavior, not a bug
to chase every time a tick is late. Measured baseline (`gh run list`
filtered to `event=="schedule"`, see the cron comment in `update-news.yml`
for the underlying numbers): nominal spacing is 15 minutes (4 ticks/hour),
but the **actual observed median interval is ~45-91 minutes**, with P90 in
the 90-135 minute range. Individual gaps in that range are normal drop, not
an incident - don't page/investigate on a single late tick.

**Escalation threshold: 3 consecutive hours with zero schedule runs.** That
is roughly 4-6x the observed median gap and well outside normal drop
variance - treat it as an actual stall and work through the diagnosis in
"Rule: verify every cron edit actually starts firing" above (workflow state
→ stuck queued/in_progress runs → `actionlint` → githubstatus.com → schedule
re-registration touch), in that order, before assuming a code-level cause.

### 2026-07-18 深度診斷複測：看門狗上線後的排程間隔改善幅度

看門狗（12:49:44Z 07-17 上線）之後約 13 小時（至 01:52Z 07-18）的
唯讀複測：schedule 間隔中位數從基線 91-147 分鐘降到 **69 分鐘**
（9 個間隔，max 92.2 分鐘），且期間**零次**需要看門狗代觸發——主
排程每次都在 90 分鐘門檻內自行恢復，看門狗當時僅作為未觸發的安全
網。同時查核：無 queued/in_progress 幽靈 run 卡在 concurrency
group；`update-news.yml` 與 `watchdog.yml` 的 workflow state 均為
`active`；githubstatus.com 近 48 小時事故史與兩次衰變窗口完全不
重合。結論：病因維持「無外因、schedule 註冊反覆靜默衰變」，touch
重註冊（見上方「Rule: verify every cron edit actually starts
firing」）仍是唯一已知處方。附帶發現：看門狗自身的 hourly schedule
也曾出現過同型態丟包（單次 113 分鐘未見新 tick，未造成主排程失
覆蓋）——這個「連兩層 schedule 可能同時衰變」的風險後續在
2026-07-19 真的被觀察到（見下方「External heartbeat」章節背景），
是外部心跳最終被接入的直接原因。

### 看門狗首次實測代觸發事件（2026-07-18）

`watchdog.yml`（獨立 schedule 註冊，每小時整點檢查 update-news.yml
最後一筆 schedule run，超過 90 分鐘未出現則 `workflow_dispatch`
代觸發）上線後第一次真正該出手的案例：

**事件經過**：update-news.yml 於 `01:02:23Z→04:10:23Z` 出現 188
分鐘寬間隔。看門狗 `03:21:10Z` 那筆 schedule run **正確偵測**到
138 分鐘缺口（已超過 90 分鐘門檻），log 也正確印出代觸發告警，
但緊接著執行 `gh workflow run update-news.yml` 時**崩潰**——該行
未帶 `-R` 旗標，job 又沒有 `actions/checkout` 步驟建立 `.git`
目錄，`gh` CLI 嘗試從本地 git 環境推斷 repo 失敗，`fatal: not a
git repository`，job exit 1。代觸發從未真正送出。最終是主排程
自己在 `04:10:23Z` 靠下一個 schedule tick 恢復（event 仍是
`schedule`，不是 `workflow_dispatch`）——不是被看門狗救援回來的。

**修法**：commit `387d27c`，單行補 `-R "${{ github.repository
}}"`，讓 `gh` 不需依賴本地 git context 即可指定目標 repo。
actionlint 0 issues。

**現況判準（修好 ≠ 驗證過）**：這個修法上線當下**尚未實測過任何一次
成功的代觸發案例**——看門狗上線至今的實戰成功率是 0/1（唯一一次
真正觸發即失敗）。驗證標準：

```sh
gh run list --workflow=update-news.yml --event=workflow_dispatch \
  --json createdAt,conclusion,databaseId
```

要看到一筆時間點對得上看門狗告警的 `workflow_dispatch` run，才算
驗證通過；在那之前，不能只看「主排程有沒有恢復」就認定看門狗有效
——本次事件正是「主排程自己晚到恢復、看門狗其實沒起作用」的活生
生反例。

**2026-07-19 驗證更新**：修法之後又觀察到 2 次看門狗真正代觸發，
皆成功——`03:40:35Z`（watchdog run）→ `03:40:42Z`（update-news.yml
`workflow_dispatch`，時間點幾乎重合，確認因果）、`09:07:06Z`（同型
態代觸發，`freshness-check` 正確放行全量執行）。**累計實戰戰績
2/3**（1 次因 `-R` 缺漏失敗、已修正；之後 2 次成功），符合上方驗證
標準，判定通過。

**裁決記錄**：
- cron 密度維持 4 tick/hr（`7,22,37,52 * * * *`）不變：本次的零
  觸發是看門狗**執行邏輯**的 bug，與 cron 密度無關，調密度修不到
  這個洞。
- 外部心跳（第三方 ping 服務代觸發等）降級為觀察項、非立即必要：
  本次事件證明「兩層獨立 schedule 註冊」設計**部分生效**——看門狗
  確實正確偵測到了異常，兩層排程並未同時全滅；問題出在偵測之後的
  執行環節，而非偵測機制本身。優先把現有兩層的執行正確性修好、
  實測驗證，比起再疊一層外部觸發機制更划算。
  - **2026-07-19 裁決更新**：實測到 watchdog.yml **自身**的 hourly
    schedule 也曾缺口 147.7 分鐘（見下方「External heartbeat」章節
    背景），證明兩層防線都是用 GitHub `schedule` 觸發器建的，並非
    真正結構獨立——兩層同時（或先後）衰變的機率比原先估計的高。
    因此把外部心跳從觀察項升級為正式接入，見下方新章節。

## External heartbeat

### 背景

`update-news.yml`（4 tick/hr 內部 cron）與 `watchdog.yml`（每小時檢查
`update-news.yml` 是否逾 90 分鐘未跑、逾時則 `workflow_dispatch` 代
觸發）兩層防線都依賴 GitHub 的 `schedule` 觸發器。2026-07-19 實測發現
watchdog.yml **自身**的 hourly tick 也缺口達 147.7 分鐘（超出正常
週期兩倍以上）——代表兩層防線共享同一個底層失效模式（GitHub
schedule 註冊不定期靜默丟包），並非真正結構獨立。

裁決：接入 cron-job.org（免費第三方 cron 服務）作為第三層心跳，完全
脫離 GitHub 的 schedule 註冊機制，每 30 分鐘透過 GitHub REST API 呼叫
`workflow_dispatch` 觸發 `update-news.yml`。

### 機制圖

```
cron-job.org（每 30 分鐘，GitHub schedule 機制之外）
    │  POST .../actions/workflows/update-news.yml/dispatches
    │  body: {"inputs":{"source":"heartbeat"}}
    ▼
update-news.yml: freshness-check job
    │  只在 inputs.source == "heartbeat" 時查詢
    │  讀發布分支 data/daily-brief.json 的 generated_at
    │
    ├─ < 25 分鐘 ─────────────────▶ should_run=false
    │                              update job 整個跳過（needs+if）
    │                              心跳這次只留一筆輕量 run 足跡
    │
    └─ ≥ 25 分鐘或無法驗證快照 ─────▶ should_run=true
                                       update job 全量執行，等同
                                       接管一次排程 tick
```

`generated_at` 代表已提交到 Git 發布分支的資料。本判據涵蓋各觸發
來源寫入的快照，Pages 部署及 CDN 的讀回另依發布驗證處理。成功但跳過
更新的 heartbeat、還在進行的刷新及未推送的產物都無法推進此時間。
缺檔、API 失敗、時間無效或在未來時，heartbeat 放行一次完整刷新。
整秒差取整分鐘，25 分鐘整即放行。

排程、一般手動及 watchdog 代觸發直接通過 `freshness-check`。Watchdog
按最新一筆 `schedule` run 的建立時間獨立檢查排程是否還有觸發，涵蓋
失敗與進行中的 run。以既有整分鐘商大於 90 的規則代觸發，首次通過
點為 91:00。缺歷史時跳過，API 失敗時該 job 失敗。所有更新觸發共用
`update-news` 工作流併發群組，已開始的刷新可以跑完。等候中的
heartbeat 取得執行機會時，以當時已提交的快照重新判定。

### 使用者交接材料

以下由使用者人工完成（repo 端已備妥、無需再改程式碼）。

**1. 建立 PAT（fine-grained personal access token）**

- Repository access：**僅限** `seisyuku/ai-news-radar_zhtw`（不要選
  「All repositories」）
- Permissions：**Actions → Read and write**（觸發 workflow_dispatch
  所需的最小權限；不要多勾其他權限）
- Expiration：**90 天**
- **到期提醒**：建立時把到期日記在自己的行事曆/提醒工具（GitHub 對
  fine-grained PAT 到期前會寄信到帳號 email，但不要只依賴這封信——
  心跳失效不會立刻造成資料錯誤，只會讓「第三道防線」悄悄失能，很
  容易被忽略）。到期前需重新產生新 PAT 並更新 cron-job.org 的
  Authorization header。

**2. cron-job.org 設定模板**（登入後新增一個 cron job，逐欄照抄）

> **UI 對應**：cron-job.org 的建立表單預設在「Common」分頁，只有
> Title/URL/排程；**Method、Headers、Request body 這三個欄位要切到
> 「Advanced」分頁才看得到**，別在 Common 分頁裡找。排程也不要用
> 「Common」分頁的「Every 30 minutes」預設選項——那個選項不保證會
> 落在特定分鐘數，無法確保跟內部 cron 錯開；要在排程設定裡選
> **Custom**，勾選 **Minutes: 5 和 35**（其餘 Hours/Days/Months 全選
> 「every」），才能精確對到下面表格建議的 `:05`/`:35`。

| 欄位 | 值 |
|---|---|
| URL | `https://api.github.com/repos/seisyuku/ai-news-radar_zhtw/actions/workflows/update-news.yml/dispatches` |
| Method | `POST` |
| Headers | `Authorization: Bearer <PAT>`<br>`Accept: application/vnd.github+json`<br>`X-GitHub-Api-Version: 2022-11-28` |
| Body（raw JSON） | `{"ref":"master","inputs":{"source":"heartbeat"}}` |
| 排程 | 每 30 分鐘，建議錯開內部 cron 的整點分鐘數（內部 cron 落在
`:07/:22/:37/:52`，心跳建議設在 `:05` 與 `:35`，兩者不互相卡在同一
分鐘觸發） |
| 成功判定 | HTTP **204**（GitHub 對 workflow_dispatch 的標準成功
回應，沒有回應 body） |

`<PAT>` 是佔位符——把上一步產生的 PAT 貼進去，**絕對不要把 PAT 貼進
本文件、commit、issue 或任何 repo 內的檔案**，只填在 cron-job.org 的
表單欄位裡。

**3. 設定完成後驗證速查**（cron-job.org 表單內通常有「Test run」
按鈕，設定完直接點一次，看回應碼判斷）：

| 回應碼 | 意義 | 排查方向 |
|---|---|---|
| **204** | 成功，dispatch 已送達 GitHub | 正常，不用管 |
| **401** | 未授權 | 檢查 Authorization header 格式是不是
`Bearer <PAT>`（`Bearer` 後面一個空格，PAT 本體不要多貼到空白或
換行） |
| **403** | 授權格式對但權限不夠 | PAT 的 Permissions 是否確實勾了
`Actions: Read and write`；90 天效期是否已過期 |
| **404** | 找不到資源 | URL 有沒有打錯；PAT 的 Repository access
是否包含 `seisyuku/ai-news-radar_zhtw` |
| **422** | 請求格式錯誤 | Body 是否為合法 JSON、`ref`/`inputs` 拼字
是否正確（照抄上面模板即可） |

**4. 失效排查順序**（上線一段時間後心跳看起來沒作用時，依序檢查）

1. **cron-job.org 執行紀錄**：登入該服務看這個 cron job 的執行歷史，
   確認排程本身有沒有按時觸發、有沒有連續失敗
2. **API 回應碼**：執行紀錄裡看 GitHub API 回的 HTTP 狀態碼，對照
   上面「設定完成後驗證速查」表格排查
3. **guard 行為**：確認 API 有成功送達後，去
   `gh run list --workflow=update-news.yml -L 10 --json event,createdAt,conclusion`
   看是否出現 `workflow_dispatch` 的 run。再到 `freshness-check` log
   核對發布分支的快照年齡、`should_run` 結果及更新 job 是否啟動。

**5. PAT 到期續期操作**（90 天到期前）

1. 到 GitHub Settings → Developer settings → Fine-grained tokens
   重新產生一個新 PAT，範圍設定同「1. 建立 PAT」（僅限本 repo、僅
   `Actions: Read and write`、效期再設 90 天）
2. 到 cron-job.org 該 cron job 的 Advanced 分頁，把 Headers 裡
   `Authorization: Bearer <PAT>` 的 `<PAT>` 換成新 token，儲存
3. 點一次「Test run」確認回應碼是 204
4. 舊 PAT 可以直接在 GitHub 上撤銷（Revoke）
5. **repo 端（workflow YAML、docs）完全不用改**——PAT 只存在
   cron-job.org 的表單欄位裡，跟 repo 程式碼無關

## 翻譯管線（title_zh / summary_zh 產生機制）

英文或可由假名辨識的日文標題，其 zh-TW 顯示值（`title_zh`）與已有 RSS `summary`／`description`
的顯示翻譯（`summary_zh`）都由 `scripts/update_news.py` 的
`add_bilingual_fields()` 產生。唯一 provider 是 Gemini Developer API 的
`gemini-3.5-flash-lite`，透過單輪 `generateContent` endpoint 與 GitHub Actions
的 `GEMINI_API_KEY` 使用；未設定
時安全跳過，保留來源語言，絕不讓翻譯失敗中斷快照更新。翻譯結果再經
`CANONICAL_NAMES` 正典名稱表處理。`summary` 原文會保留作 AI 摘要的事實依據；
前端優先顯示 `summary_zh`。沒有 RSS 摘要的條目會跳過此步驟，不新增抓取或猜測內容。完整規格與程式碼註解在
`scripts/update_news.py` 內 `CANONICAL_NAMES` 定義上方，這裡只記操作面
摘要（新增詞條、除錯時該看哪裡）。

2026-10-28 依維護者要求補修 Hugging Face 閱讀內容：該站 RSS 只有標題，
標題翻譯本來正常；僅針對已在當期 AI 閱讀池、缺 RSS 簡介的該站文章，
補讀固定 HTTPS 官方 `/blog/` 網址 `.blog-content` 中第一個完整實質段落。
每輪最多嘗試 6 個網址，同一網址每輪只嘗試一次。啟動新請求前檢查 20 秒預算，
單頁上限 1 MiB，不跟隨轉址。失敗網址在後續符合條件的刷新可再試。當期首段快取於 `reader-excerpt-cache.json`，用 `reader_summary`
提供既有 Gemini 翻譯與「來源首段譯文」顯示；原始 RSS `summary`／archive
保持，首段不參與相關度、事件資格、選題或 Groq 摘要。健康另記
`source-status.json.reader_excerpts`。其他來源仍不補讀文章。

Hugging Face Blog 若同時收錄同一路徑的英文文章與帶 `-ja` 後綴、標題含假名的日文版，
合併清單採英文原稿及其繁中顯示。關閉合併可看到兩個原始網址，封存也保留兩版。
只收錄日文版時照常列出，進入 AI 閱讀池後才依既有額度翻譯標題與可用首段。

### Provider 與失效界線

- 每輪最多處理 `--translate-max-new`（預設 80）個候選。每個請求最多 30
  段、4,800 字元；連線與讀取套用單次逾時設定，上限 45 秒。每輪以 120 秒
  及 6 次請求為送出新請求的預算。
  AI 池先依既有 AI 分數由高到低排標題，同分沿用輸入順序，再依原順序排摘要。讀者排序不變。
  503 不在當輪重送同一批。送下一批前至少等待 2 秒，採用較長的數字型 Retry-After。
  連續兩批 503、等待超過 10 秒或剩餘時間不足時，保留未送出的候選到下輪重新判定，
  不把它們列為失敗。當輪發生等待或延期時分別記錄 backoff_seconds、deferred_503。
  請求依序執行。429 的 `Retry-After` 必須短於剩餘時間，且尚有請求額度，才會等待重試。
  重試計入六次上限，並以實際剩餘時間限制逾時。停在 429 時保留來源語言。
  Gemini endpoint 使用獨立的
  no-retry adapter，避免共用 feed session 把一次 POST transport timeout 暗中重試三次、
  吃完整輪預算；是否重試只由這裡的明確上限控制。
- 失敗候選會寫入 `data/translation-state.json` 的短期拒絕快取：暫時性
  provider 故障保留 30 分鐘。503 的標題記錄帶有 `title_503` 時縮短為 25 分鐘，
  讓略早到達的半小時刷新能恢復處理。若數字型 Retry-After 超過 25 分鐘，維持原有冷卻。
  舊紀錄無標記時沿用 30 分鐘。無效譯文保留六小時。冷卻從建立當下開始，到期當下失效。
  晚於本輪時間的紀錄視為無效。10/31標題補修：無效標題
  在既有6次／120秒上限內可補試一次；舊拒絕或預算不足而未送出的補試，
  滿30分鐘可取得一次補救，實際再次失敗後維持六小時冷卻。摘要不新增補試。
  補試只加入固定指示，不引用失敗回應；成功後自動移除拒絕記錄。429 限流例外，避免正常額度恢復後
  仍被快取壓住。這個檔案不含 API key。
- 新翻譯及當期快取皆以既有金額解析檢查受支援的幣別／量級，不推算匯率或
  原文未寫的幣別；錯誤當期快取停止展示並走正常翻譯，失敗顯示來源原文。
  不清空歷史快取、不提高整輪預算。10/31本機2000項通過，修補4beb9d04e444與正常刷新1dd95b566107已發布；目標The Decoder中文標題／摘要及110億／300億美元、1.25兆美元核對正確，拒絕記錄清除。GitHub CI／Pages、9檔HTTP及正式桌面／手機驗收通過，證據與結案見台帳。
- 品牌保護marker若被provider寫成完全相同且唯一的正典名稱，可精確還原後再驗證；
  別名、部分匹配與重複／歧義均不放行。短期拒絕狀態v5對應這次驗證語意，
  舊拒絕清除、成功快取保持；健康僅彙總固定失敗類型及還原筆數，不存模型回應內容。
- Provider 變更會提升該狀態檔版本並捨棄舊 provider 的短期拒絕，避免先前
  的 credential 或 endpoint 故障阻止新 provider 嘗試。2026-09-11 從
  Interactions endpoint 切回適合無狀態批次翻譯的 `generateContent`，並修正
  timeout／retry 邊界時，已提升版本以清除故障期間的拒絕快取。
- `data/source-status.json` 的 `translations` 欄位記錄候選數、請求數、實際
  provider、模型、略過原因與拒絕快取命中數，不紀錄文章內容或任何 credential。
- `pending_titles` 是本輪 AI 池仍缺翻譯的相異可翻譯標題數。
  `oldest_pending_title_age_seconds` 從已知首次收錄時間估算，沒有時間證據時為 null。
  `previous_outage_titles` 是仍有先前供應商失敗紀錄且本輪仍需檢查的標題，
  `recovered_titles` 是這批標題中已取得快取譯文的數量。兩者衡量跨輪恢復，不追蹤已離開窗口的文章。
- `ai_summaries.failed` 沿用失敗嘗試次數。首次結果看 `first_pass_success`、`first_pass_failed`，
  補試看 `repair_attempts`、`repair_success`，最終生成失敗看 `final_failed`。
  `eligible_without_ai_summary` 計入具生成素材但最後無 AI 摘要的故事，包括快取拒絕、未啟用及預算不足。
  `news_quality.counts.ai_pool_missing_source_text` 計算公開 AI 池同時缺來源摘要與首段的筆數。
  前端仍會略過重複標題等無效文字，這兩項都不能直接當作畫面空白數。
- A03-B 的 `translations.http_errors` 只在本輪發生 HTTP 錯誤時出現。
  例如 `{"503":{"category":"service_unavailable","count":2}}` 表示兩次請求回傳 503。
  每次失敗請求計一次，包含其後重試成功的 429。若重試成功，原有的
  `rate_limited` 和 `last_error_type` 可能不會出現。`failed_count` 仍以失敗文字段數計算。
  類別取自標準 HTTP 名稱。非標準 4xx／5xx 分別歸為 `client_error`／`server_error`，
  無有效錯誤碼時以 `unknown` 記錄。不保存例外文字、網址、標頭或回應本文。
  請由快照提交比對同輪狀態，舊版本缺欄無從還原。HTTP 碼只能辨認回應類別，
  無法單獨證明額度耗盡、權限設定或供應商內部故障。
- Gemini 只處理公開新聞的讀者顯示翻譯，不改動現有 Groq 新聞摘要 provider、
  私人產稿器或其資料政策。免費層傳送的公開新聞內容可能用於改善 Google 產品；
  不得傳送私密內容、設定或 credential。

啟用服務前，維護者需在 Google AI Studio 建立 Gemini API key，並在 GitHub Actions
建立名稱完全相同的 `GEMINI_API_KEY` Secret。實際 RPM／TPM／RPD 在 AI Studio 依
專案顯示；目前採固定單一模型，沒有自動 provider 或模型 fallback。兩個名稱皆未設定
仍是支援狀態，只是新英文內容不會自動產生繁中顯示。遷移期間 workflow 也會讀取舊的
`GOOGLE_TRANSLATE_API_KEY` 作為同一把 Gemini key 的名稱相容路徑；新增正確名稱後可
撤銷舊 Secret，毋須同時保留兩者。

### 三種作用模式

1. **遮罩回填**（`mask_canonical_names()` / `backfill_canonical_names()`）：
   英文標題送翻譯 provider **之前**，先把 `CANONICAL_NAMES` 命中的
   品牌/產品詞抽出為 `ZXQ<n>QXZ` 佔位符，翻譯完成後再把佔位符換回正典
   zh-TW 寫法。這是主防線——因為 MT 引擎從頭到尾沒看過品牌原文，不受限
   於「已知會被翻錯的樣式」，任意詞條組合都能正確處理。
   `Canon`／`CANON` 會回填為日本佳能「佳能」；小寫 `canon` 是影視、
   書籍與遊戲的正史普通名詞，不遮罩、交由翻譯服務依語境處理。
2. **出口修正**（`_apply_canonical_names_exit_fix()`，掛在
   `repair_zh_title_translation()`）：對翻譯結果做已知錯誤樣式的事後
   修補，命中時**會回寫** `title-zh-cache.json`。主要服務兩種情況：
   舊快取（在遮罩回填上線前翻譯、已存在錯誤譯文的殘留）、以及非品牌類
   的既有修法（Codex/Bug Bounty/repository 等固定字串修正）。
3. **反向修正**（`apply_canonical_reverse_fix()`，Table C）：無條件套用
   於任何 zh-TW 顯示文字（不論是否經過機器翻譯），**只修正顯示值、不
   回寫 cache**，掛在 `add_bilingual_fields()` 每個組裝 `title_zh` 的
   位置、且都在 `to_zh_hant()` 之後執行。用途是把中國用語專名（谷歌→
   Google、英偉達→輝達）與 Claude 子系詞常見誤譯（寓言/神話/十四行詩/
   俳句/傑作 → Fable/Mythos/Sonnet/Haiku/Opus）拉回正典形式；子系詞
   轉換有共現閘門保護（見下）。

### 快取殘留為何不用手動修

`title-zh-cache.json` 內已存在的錯誤譯文**不需要手動修補或跑一次性
腳本**——出口修正與反向修正都掛在「讀快取值之後、組裝顯示值之前」，
每次排程執行都會重新套用，等同 `to_zh_hant()` 既有的「不改寫歷史、
只修正顯示值」設計的延伸。差別只在於：出口修正命中 Table A/B 詞條時
會順手把 cache 也修正掉；反向修正（Table C）則永遠只修顯示值，cache
原始殘留會一直留著（不影響顯示正確性）。遮罩回填只作用於**尚未進
快取**的全新翻譯，快取命中路徑不會重新遮罩。

### `title-zh-cache.json` 成長治理觸發

T06 已於 2026-10-26 完成唯讀量測並依維護者裁決結案；沒有後續觀察或追蹤。本節只約束將來另以明確任務提出的容量治理，不重啟 T06。

只有在**預先定義且已完成的同一觀察窗**中，容量與成長率兩個門檻都成立時，
才可升級為獨立治理提案的候選。指標、觀察窗與數值門檻必須在觀察開始前
定義，不得事後選取有利的期間或指標。

判定至少需要可重現的多時點量測序列，以及可追溯、具體且適用於本 repo 的
執行環境或儲存限制。任何一項證據不足時不得判定門檻命中；只維持觀察並標示
證據缺口。

門檻命中本身不構成寫入、清理或實作授權。先回報完整證據，再由維護者以新的
明確任務授權建立治理提案；該提案只記錄指標定義、觀察窗、量測序列與限制
依據，不預設 prune、壓縮、分割、重建或其他實作方案。

### 高風險詞與共現閘門（誤殺防護）

短英文單字/常見詞彙（Nova、Muse、Wan、Sonar、Genie、o3、o4、裸詞
Moonshot）只在同標題有對應廠商/實驗室詞共現時才觸發遮罩或修正，否則
交給 MT 照常翻譯——避免把「Amazon 之外語境下的 Nova」這類無關內容
誤判成品牌詞。

Claude 的五個子系詞（Sonnet/Opus/Haiku/Fable/Mythos）額外有「非相鄰
共現」通道：即使子系詞沒有緊貼在 "Claude" 後面（例如 "Claude make
Fable 5 permanent"），只要同一句/同一標題裡有 Claude/Anthropic 語境，
遮罩層與反向修正層都會個別處理該子系詞。**這個通道刻意沒有泛化到
Gemini（Pro/Flash/Deep Think）、GPT（Sol/Terra/Luna）等其他家族的
尾綴詞**——那些是語意開放的常見英文單字，若不要求緊鄰家族詞就處理，
會誤傷 MT 本來翻得動的無關句子；Claude 子系詞是封閉、無歧義的專有
名詞集合，且有實測的大量誤譯證據支撐，才值得做這層特殊處理。反向
修正的子系詞轉換一律要求 Claude/Anthropic 語境共現才觸發，純遊戲新聞
（如《神鬼寓言》系列）或一般詞彙用法（神話、傑作）在無共現時不動。

### 日常維護：新增詞條不用開工單

在 `CANONICAL_NAMES`（廠商/家族名）或 Table C 對應字典裡新增一條
entry、並補上對應 pytest 案例，屬於例行維護，不需要為此開工單。只有
匹配演算法本身（吞尾規則、共現閘門邏輯、佔位符格式）的變更才需要走
完整的工單/驗收流程。BRAND_GLOSSARY 舊機制已完全併入 CANONICAL_NAMES
並移除，程式碼內不再有雙軌並存。

## 排程跳過時的來源健康紀錄

來源健康計算與診斷格式由 `scripts/source_health.py` 管理；API、最小型別、
子來源擴充條件及公開診斷邊界見 [來源健康契約](SOURCE_HEALTH.md)。

共用來源任務跳過時不增加失敗次數或假造成功時間，最近一次實際結果及故障歷史保持；相關回歸由`test_source_health_skips.py`覆蓋。候選程式已退役X API／SocialData／TikHub，不再提供抓取視窗、額度處理或讀寫paid-source-state.json；歷史狀態檔保留，不視為仍啟用的功能。

官方群組、精選媒體與台灣媒體的 `sites[].subsources` 另以固定
`source_id` 分別保留失敗次數與成功／失敗時間。部分失敗時群組仍可保留
成功來源新聞；連續故障達門檻時，`persistent_failures` 會列出
`site_id` 和 `source_id`，Actions warning／job summary 以
`site_id/source_id` 指向實際失效來源。群組全失敗時不再另發一筆重複
的群組警報。跳過輪不增加子來源失敗次數；舊快照若沒有 `subsources`，
新的子來源歷史從首次可辨識的當輪結果開始，不能從群組次數推回。

CyberQ 與 AlphaLab 自 2026-10-25 起列於 `tw_media` 子來源健康；核對
`source_id=cyberq`、`source_id=alphalab` 的 `ok`、`item_count` 及最近成功時間。
兩站只有未審一般池資格，讀者仍限 24 小時。單站誤收或故障時，可撤回該站
正式 RSS 入口與對應政策 scope；保留既有 archive、state 與其他來源。

## LLM 發布雷達

新聞生成器寫入 `data/llm-radar.json`。模型市場動態退場後，刷新不再抓取價格及 OpenRouter 型錄，也不產生市場訊號或兩份基線。來源健康僅計入當輪啟用的來源。發布時一併更新前端資產版本，核對新快照與來源健康，避免將舊健康檔當成本輪結果。回退須對齊前後端版本及最後有效基線，維持免費額度和 Canary 退役。

「LLM 發布雷達」只在過去 24 小時有事件時顯示，以約 3–4 列高的
可捲動標題框保留完整清單。
它是提醒層而非排名層：媒體的 `model_release` 一律標成
「媒體報導」，只有 `official_ai` 可標成「官方公告」。

若要提高速報時效，先量測事件的來源發布延遲；不可只增加 GitHub Actions
cron。現行 30 分鐘輪詢已使抓取成本接近零，品質成本主要是誤報覆核，而非
網路或運算資源。


## Generation duration observations

`source-status.json.metrics.phases` records monotonic wall milliseconds for
input loading, built-in collection, each paid gate/fetch path, OPML,
reader preparation, translations, story aggregation, summaries, payload assembly
and output. This is observational; retry, timeout, cron, concurrency, provider
policy and six-success summary limits are unchanged. Phase `state` describes
completion, a disabled/skipped gate, or a raised error; returned source/provider
failures still use their existing health/error fields. A fatal exception records
its phase in memory and propagates without publishing a successful snapshot.

Translation `provider_request_count` copies the existing explicit request count.
Summary `provider_enabled` is separate from phase wall time, which includes cache
and candidate work even without a credential. Summary candidate failures are
not interpreted as HTTP attempt counts. Metrics contain no URLs, content,
credentials or exception details.

Grouped children gain current `duration_ms` around their fetch/parse operation;
a skipped child has zero duration and retains its failure history. OPML's legacy
site `duration_ms` remains the sum of feed work; metrics `opml.duration_ms` is the
wall span including concurrent work and is not that sum.

Output wall time covers snapshots, resolvers, states and optional caches.
`source-status.json` is now published after these writes succeed, before resolver
cleanup. Its own serialization/replacement and resolver cleanup are explicitly
excluded from output timing. This does not create a cross-file transaction:
failed later writes can leave earlier complete files from the new generation.
Cleanup still begins only after every file, including source status, succeeds.
