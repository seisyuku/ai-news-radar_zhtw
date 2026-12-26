# 狀態機與恢復契約

## A0 現行盤點

2026-12-26 臺北，master `3fa3fb551f98`。本節取代後方 12/03 表作為本輪索引。[分步驗收](STATE_MACHINE_REFACTOR_PLAN.md#a0-嚴格等價計畫)以本節為準。市場感測、型錄生命週期及價格計時已退出，舊表 08～10 不排入。啟動時實際有四個輔助請求，全部模式另按需載入。

按「前序事件會改變後續結果或副作用」分組，I 為狀態散在旗標、閉包、檔案、宿主或執行順序，P 為已有具名狀態、仍有隱式交界。各列可含多個子流程。U 代表 scripts/update_news.py，A 代表 assets/app.js。單次純解析、單筆評分、無歷史的分類和排序不另計。測試替身是對照，平台及第三方函式庫只追到呼叫邊界。

| ID | 所有者與位置 | 記憶、轉移與不能改的觀察點 |
|---|---|---|
| 01 I | U:69、6541 main | 固定本輪時間，依 inputs、collect、opml、preparation、translations、aggregation、summaries、payloads、output 前進。分開觀察略過、失敗、耗時計量與例外傳播。 |
| 02 P | publisher_policy:109、119，U:975、1157，news_summaries:73 | registry 內容快取及 ContextVar 入棧、退出復原。三處轉換器各自延遲載入，失敗記憶影響同程序下次呼叫。 |
| 03 I | U:1766、3128，來源 adapters | session 掛載順序選定重試策略。一般 GET/POST 與專用零重試路徑不同。逐站成功、零筆、部分失敗及整組失敗影響後續狀態與計數，保留串流上限及關閉位置。 |
| 04 I | U:1736、6597 GoogleNewsAdapter | 每請求最多兩次，共享兩次額外機會。429 直接回傳，指定 5xx 只接受單字元 0～2 的延遲。先 close 再加計再 sleep，連線錯誤計次後拋出。 |
| 05 P | U:2674、2695、2719，claude_code_source:116 | 前輪失敗且 failed ≤ now < retry_at ≤ failed + 1h 才冷卻。到點再試。串流時鐘超過 16 秒才觸發該截止，保留 finally。 |
| 06 I | U:3199、3390、3639 | 訂閱解析、橋接、限量、並發、依訂閱及 feed 原序套用。同 ID 依序修訂，不可依完成順序收斂。 |
| 07 P | source_health._apply_attempt_history、U:3827、4156 | 群組與子來源各自沿用實測。失敗累加、成功重置、略過保留。持續失敗經遮蔽再報告。另有 brief_coverage:341 獨立累積空白／有稿／不可用，最多 4096 筆，7／14 日統計左端開區間，間隔 >7200 秒中斷，連空 >12 小時才警告。 |
| 08 P | aws_english_trial.enabled、U:2781、6477、6564 | 旗標或臺北日期嚴格早於 until 才啟用。串流到 8 秒即截止。歷史另分流、同 URL／同事件補證／獨有分開，關閉後不可混入。 |
| 09 P | archive_output、U:3639、3791、6634，article_versions | 缺檔初始化、壞檔停止。初見、再見、修訂、格式註記、依 last_seen 裁切、校時、版本投影。修訂史上限 16，保留截斷標誌。歷史 ID、AIBase 跨語言鍵與 resolver 可見性連動。 |
| 10 I | U:5466、5536、5964、6740，signal_selection | 同批前項影響後項的去重、代表、故事合併、名額與排除紀錄。AI 用確定選擇，全部模式消耗全域亂數。兩輪分組與抽取次序都可觀察。 |
| 11 I | U:4192、4206、4438、5237 | 標題命中／舊值修復、負快取、候選排隊、批次拆分與補試、拒絕到期、429 等候、退避和整輪截止。保留請求次數、額度及標題優先序。 |
| 12 I | reader_excerpts.enrich:53 | URL 命中或本輪嘗試一次，失敗也佔額度。6 次或 20 秒即停止新增嘗試，快取先查。回寫本輪使用的文本。 |
| 13 P | news_summaries.load_summary_cache、summarize_stories | 版本載入、命中重驗、拒絕冷卻、首試、格式重送、內容修復與成功額度分開，跨輪沿用紀錄。 |
| 14 P | brief_events:609、625，publisher_governance，U:6161 | 舊史可用、重建、不可用。別名合併、成員與階段推進、重述、過期再投影。有效零件與不可用分流。 |
| 15 I | review_official_material:215、271，U:6296 | 每輪入口記憶、嘗試與頁面預算、成功及失敗占用、文章修訂與階段綁定、到期省略。 |
| 16 P | U:6273、6938，archive_output | archive 後才嘗試事件歷史。該寫入 OSError 轉不可用並禁止清舊檔。無 next_state 不等於寫失敗。其他未處理錯誤保留已完成部分。 |
| 17 I | U:6948–7010 | latest → all → 覆蓋率及條件警告 → 品質 → 可選材料 → 編輯候選 → merged → daily → JSON resolver → HTML → radar → 持續失敗通知 → 標題 → 導言 → 按條件翻譯及摘要快取 → status → 有條件清舊 → stdout。逐檔替換，保留每個中斷點。 |
| 18 I | loader.fetchJson、A:3117 | 主檔 12 秒，先畫面與 ready 再啟四輔檔，各 8 秒。回應、解析、逾時、abort、清 timer、各自失敗與重畫的先後均有差。 |
| 19 I | loader.loadAllModeData、A:3262 | 首按、共用進行中 Promise、資料就緒待通知、通知成功或失敗、finally 清鎖。重按可能只補通知。請求序號及模式決定是否改畫面。 |
| 20 P | publisher-governance.js:853–924 | 看過的最新時間及政策版本、同時戳衝突、混代清快取、同代重用、有效零件與不可用分流。雷達另核對。 |
| 21 I | A:1774、3317 | 清舊 timer，隱頁停排。過時提醒、事件、材料與模型各提供期限，只排最近未來點。可見性及 persisted pageshow 觸發重算。 |
| 22 I | A:2418、3088、3311，governance:931 | 材料按鈕點擊重讀，版本替換或逾期關窗，關閉後依原節點存續恢復焦點。 |
| 23 I | A:2035、2807、2880、3201–3299，index.html | 模式、查詢、來源、分區、訊號、商業事件、去重、熱門／時間軸及展開各有重設範圍。閉包與原生 details 隨節點重建失效。 |
| 24 I | A:2365–2417 | 複製停用、Clipboard 或備用路徑、成功／失敗提示、延遲復原。保留焦點與臨時節點副作用。 |
| 25 I | A:2698，motion.js | 新 render token 令舊影格失效，willRender 撤銷動畫，Rendered 重建。首次可見解除觀察，保留減少動態及缺少依賴路徑。 |
| 26 P | update-news.yml:92，watchdog.yml:49 | heartbeat 依生成時間整分鐘 <25 略過；watchdog 依排程建立時間 >90 代觸發。兩種查詢的失敗、無紀錄、未來時間分支分開。 |
| 27 I | update-news.yml:156–260 | OPML 選取、基準與遠端核對、生成、暫存檢查、無差異停止、提交、推送最多三次。已被接納、僅文件前進及資料競爭各自處置。 |
| 28 P | asset-version.yml:37，offline-tests.yml:47 | 事件決定版本比較基準，六資產共用版本。離線工作排除 Git 基準測試，步驟結果控制後續執行。 |
| 29 I | evaluate_tw_source_admission.ProbeClient:135 | 主機 robots、上次時間、停止名單和請求紀錄影響下一次探測，候選依先見 URL 去重。 |
| 30 I | replay_news_quality:19，primary_evidence:83 | 已有目的地拒絕。複製種子、可選離線補讀、固定環境與亂數、退出復原。失敗後殘留目錄影響重跑。 |
| 31 I | backtest_scoring:36、158，audit_news_quality:13，evaluate_source_overlap、evaluate_ai_summaries | 回測從 Git 載入舊評分器，暫存清理後先 JSON 後 Markdown。審計沿用保存品質或重建，查無再查封存。評估 CLI 保留逐例結果、條件輸出與退出碼。 |
| 32 P | diagnose_gemini、workflow_result_email:60、smtp_delivery | 休眠入口僅靜態列管。分段停止、讀取執行結果、SMTP 連線／信封／DATA、接受／拒絕／結果未知、quit 或 close、收據寫入。禁止以重送驗證。 |

### 孤立與七日判定

- 47 個 scripts Python 檔，從 U 保守追蹤靜態 import 可達 34 個（含條件分支）。其餘為套件入口 __init__、8 個獨立 CLI（29～32）及 primary_evidence、gemini_api、provider_diagnostics、smtp_delivery 四個支援模組。未證實任何整檔可安全刪除。audit_news_quality 沒有找到其他檔案直接引用，但以查無 ID 實跑成功。AWS 仍由兩條正式命令啟用。AIBase 保留封存鍵。
- 排除生成內容後，全庫程式、測試與 Markdown 僅見一次的頂層名稱，U:1791 extract_next_f_merged、1802 extract_balanced_json、5717 recency_score。A:264 fmtDate、663 itemSourceType、1206 excludedStoryKeySet、1620 renderBriefFallback、1686 mergedStories、1695 uniqueStories、1956 rankedBriefRows、2119 pickTopHeadlineClusters、2290 buildIntelCard。Python 可匯入，首頁用 classic script 暴露全域名稱，均保留。
- 另有非測試程式中只見定義、測試有提及的 feed_entry_summary、source_tier_for_site、write_brief_event_bundle、generate_json、validBriefProjection、isCopyableNewsItemId。名稱搜尋不能證明實際覆蓋率或外部無人使用。
- 臺北 2026-12-26 09:15:43 往前 168 小時，嚴格早於 12/19 09:15:43。依觀測期辨識歷史量測，T02 模型 10/11～25、T03 摘要 10/18～25、T06 翻譯快取 10/01～26，均為 docs 內的結果與決策。T04 是退役裁決。舊契約與內嵌驗收數字也保留。未發現獨立可丟棄的原始實驗輸出。
- tests/fixtures 依最後 Git 提交，ai_summary_cases（8/17）、tw_source_admission 的 atom、rss（10/21）、brief_events_development（10/23）、dplus-user-cases（10/24）、pulse-quality（10/31）、publisher-governance-cases（11/03）、claude-product-announcements-message-threads（11/18）均有測試讀取。日期僅代表檔案版本。data 下 13 個頂層 JSON、7,721 對 resolver 是正式輸出或續跑狀態。即使空快取也保留，無時間戳不推估年齡。
- 快照 12/26 01:57:59 臺北，早於切點的正式紀錄按欄位分計，archive.last_seen_at 3,758／7,721、events.last_mentioned_at 2,175／3,156、摘要 entries 與 rejections 的 created_at 各 308／500、480／499。brief_coverage 的 70 筆均未超期。這些數字不可相加作為清除量。
- 掃描涵蓋 Git 追蹤的 15,682 檔，153 Python 經 AST、5 JS、3 CJS、4 workflow、首頁及 CSS 經文字索引。7,721 個生成頁未命中 script、事件屬性或 javascript: 模式，檔名 ID 與 JSON 相符。未納入私人輸入、虛擬環境、庫外輸出或 Git 已刪版本。靜態分析無法排除動態名稱、外部使用者與未觸發時序。

生成器、瀏覽器與 Actions 各自擁有狀態。這裡記錄跨操作會被沿用的資料、由誰更新，以及如何恢復。資料欄位以既有 [事件 schema](contracts/brief-events-v1.schema.json)、[治理 schema](contracts/publisher-governance-v2.schema.json) 和各領域契約為準。分數、主題、來源資格與精選候選是當輪投影結果。

## 生成、發布與讀回

| 觸發 | 下一步 | 保留與恢復 |
| --- | --- | --- |
| 開始生成 | `update_news.main` 讀前一輪檔案，固定本輪時鐘與發布者政策修訂，再收件、投影、寫入。 | archive 缺失可初始化；既有 archive 損壞時停止。各快取與事件歷史依下表個別恢復。 |
| 生成有效事件歷史 | 先寫 archive 和事件歷史，再以最終事件結果寫一般列表、全部列表、合併投影及 daily brief。隨後寫 resolver、雷達、狀態與快取，最後寫來源健康。 | 每檔以同目錄暫存檔替換。檔案群可能暫時混代，讀者端驗證治理版本。 |
| 事件歷史寫入失敗 | 保留舊歷史，輸出 `state_write_failed`。當輪一般新聞照常發布，重點與雷達不可用。一般列表、全部列表、daily brief 與雷達帶同一份不可用治理 metadata，來源狀態記錄寫入錯誤與降級後的選稿診斷。 | 當輪保留舊 JSON／HTML resolver。下一輪成功完成相關寫入後，按當輪 archive 清理。 |
| 事件產生不可用投影，且未嘗試寫事件歷史 | 繼續一般新聞，發布不可用投影。 | 此分支沿用既有清理規則。不可用投影本身不等於寫檔失敗。 |
| 其他未處理的寫入錯誤 | 中止生成，保留已替換的完整檔案；尚未執行舊 resolver 清理。 | 已替換的檔案由下一輪生成接續。工作流在生成失敗時不進入提交。 |
| 生成完成 | 完成來源狀態寫入後，按 archive 清理過期 JSON／HTML resolver。Actions 有差異才提交、推送。 | 清理本身逐檔執行。最多推送三次。遭拒後，每次均比較生成前的提交與本次取得的遠端版本。只有同一歷史上文件範圍內的差異可重用產物。生成輸入或輸出根目錄前進即中止，由下一次正常刷新重新生成。 |
| 頁面取得資料 | 相符的治理修訂與 generation 可顯示重點／雷達。混代、衝突、明示不可用時拒收治理區塊。 | 一般新聞保持可讀。修正或回退依 [OPERATIONS](OPERATIONS.md) 保留當前歷史，以正常刷新重建相容資料，讀回核對 Pages 資產與公開 JSON。 |

實作入口為 [生成器](../scripts/update_news.py)、[單檔替換及 resolver](../scripts/archive_output.py)、[發布 workflow](../.github/workflows/update-news.yml) 與 [讀者守門](../assets/publisher-governance.js)。故障驗收見 [寫檔與清理](../tests/test_atomic_output.py)、[跨層投影](../tests/test_signal_integration.py) 與 [Git 歷史守門](../tests/test_brief_state_guard.py)。

## 跨輪資料

| 狀態與負責模組 | 轉移、保留與恢復 | 驗收 |
| --- | --- | --- |
| **新聞封存** · `archive.json` · [生成器](../scripts/update_news.py) | 首見建立 ID 與初見時間，再見更新最後見到時間。預設依最後見到時間保留 21 天。例行刷新依已設定入口收件。缺可用公開文章網址、格式不合或已被取代的紀錄保留於封存，閱讀投影使用可追溯的原始資料。 | [封存與清理](../tests/test_atomic_output.py) |
| **文章版本與 AIBASE** · archive 紀錄 · [版本模組](../scripts/article_versions.py)、[AIBASE](../scripts/aibase_source.py) | 同 ID 內容修訂保留最多 16 份舊內容。符合修訂條件的同 URL 文章在投影中指向新版，舊 ID 仍可解析。AIBASE 沿用既有 Radar ID，英文只補未取得繁中的欄位。 | [AIBASE 封存](../tests/test_aibase_archive.py) |
| **事件身分、階段與恢復** · `brief-event-state.json` · [事件模組](../scripts/brief_events.py) | 新證據可補入既有事件、合併別名或形成新階段。重述同一階段不延後其有效時間；實質新階段才可能重開 24 小時讀者窗口。歷史保留 21 天。有效狀態續用，缺失或損壞且 archive 具足夠證據才重建；不支援版本、未來異常、容量或證據不足時輸出不可用。 | [事件回歸](../tests/test_brief_events.py) |
| **來源健康** · `source-status.json` · [健康模組](../scripts/source_health.py) | 依來源及其子來源身分延續。成功清零，失敗累加，預設第 3 次進入持續故障；跳過保留最後實際結果與連敗，不重發故障紀錄。舊格式只用既有連敗、成功時間或 `ok` 補足上次結果。 | [健康契約](SOURCE_HEALTH.md) · [跳過回歸](../tests/test_source_health_skips.py) |
| **讀者翻譯** · `title-zh-cache.json`、`translation-state.json` · [生成器](../scripts/update_news.py) | 通過驗證存正快取；內容拒絕保留 6 小時，供應商不可用保留 30 分鐘。標題有一次有界修復，若本輪未送出，可在條件滿足時補做。429 依 `Retry-After` 與剩餘預算決定，限流本身不留下拒絕項。 | [翻譯恢復](../tests/test_reader_translation_recovery.py) |
| **Groq 摘要** · `ai-summary-cache.json` · [摘要模組](../scripts/news_summaries.py) | 正快取重驗後可使用；適用的驗證錯誤修復一次，特定拒絕 6 小時後到期。供應商 JSON 模式的格式重試仍屬同一供應商。 | [摘要回歸](../tests/test_news_summaries.py) |
| **導言快取** · `reader-excerpt-cache.json` · [導言模組](../scripts/reader_excerpts.py) | 符合條件才命中舊導言或在本輪預算內擷取。只保存當輪用到的導言，失敗可於後續符合條件時再試。 | [讀者補讀回歸](../tests/test_reader_translation_gaps.py) |

## 頁面生命週期

| 狀態與負責模組 | 轉移與邊界 |
| --- | --- |
| **主快照與輔助請求** · [載入模組](../assets/loader.js)、[app](../assets/app.js) | 主快照成功後渲染清單，四份輔助資料各自完成或失敗，全部模式另按需載入。請求逾時會取消；單一輔助檔失敗由各區塊處理。 |
| **閱讀模式、全量請求及清單** · [app](../assets/app.js) | 精選、全部 AI、全部收錄各自套用現行篩選。首次全量請求共用同一 Promise，失敗清 Promise，重點擊可再試。僅當仍在全量模式且請求編號相符，回應才可改畫面。載入中和錯誤提示與清單走同一渲染入口，任何新渲染都會使舊動畫影格失效。 |
| **治理版本與頁內快取** · [治理模組](../assets/publisher-governance.js) | 主快照、daily、merged、雷達或全量資料抵達時，更新頁內治理結果。重點、雷達與模型分區讀取該結果，並依顯示時間排除過期項目。保存見過的最新時間與政策修訂，同一時間不同修訂會保持衝突，直到出現更新時間。通過同代檢查才採用或更新快取；相容快取僅在新投影缺席時沿用有效主要精選。有效零則與資料不可用分開處理。 |
| **重點與模型到期** · [app](../assets/app.js) | 重點排序可在重要性與時間線切換；候選不足時切時間線。單一計時器排程下一個重點、模型或橫幅門檻。開頁、跨過 2／6 小時門檻、分頁恢復可見或瀏覽器還原頁面時，依目前時鐘重新判斷。 |
| **局部介面** · [app](../assets/app.js)、[動效](../assets/motion.js)、[首頁](../index.html) | 清除篩選重設查詢、分區及展開，保留閱讀模式。局部發布者及文章的展開隨 DOM 重建歸零；原生面板由 `details` 持有。複製按鈕成功或失敗後重設，重建清單與重點區前還原舊動效，延遲的清單影格以渲染序號守門。 |

驗收使用 [載入與競態](../tests/test_frontend_loader.py)、[版本不相容](../tests/test_publisher_governance_ui.py) 和 [空白候補](../tests/test_empty_fallback_ui.py)。資產變更沿用 [共同版本檢查](../tests/test_asset_versions.py)。

## 排程、短期狀態與獨立入口

| 範圍 | 所有者與邊界 |
| --- | --- |
| **定時刷新與補跑** | [Heartbeat](../.github/workflows/update-news.yml) 讀發布分支的 `data/daily-brief.json.generated_at`。未滿 25 分鐘跳過，缺檔、時間無效或查詢失敗時執行刷新。[Watchdog](../.github/workflows/watchdog.yml) 看最近一筆排程 run 的建立時間，整分鐘商大於 90 才代觸發。缺歷史時跳過，查詢失敗時回報 job 失敗。 |
| **單輪或程序內部** | [生成器](../scripts/update_news.py) 的 HTTP 退避、生成階段紀錄、轉換器延遲初始化及失敗旗標；[摘要模組](../scripts/news_summaries.py) 的轉換器旗標；[政策模組](../scripts/publisher_policy.py) 的每輪固定修訂與按內容快取。這些狀態不新增跨輪檔案。 |
| **人工維護工具** | [來源准入評估](TW_SOURCE_ADMISSION.md)獨立於正式刷新。[通知傳輸](../scripts/smtp_delivery.py)僅供既有的休眠工作結果通知輔助工具使用。 |

## 變更驗收

先使用固定的公開快照、時間及模擬回應做至少兩輪離線比較。比較 ID、事件時間、來源資格、排序、各 JSON 內容和 resolver，排除實測耗時等非決定性欄位。重跑、亂序與部分寫入用現有測試入口補對應情境。共享生成及發布行為改動時，執行完整 Python 測試、JS 語法與資產版本檢查。發布與回退依 [OPERATIONS](OPERATIONS.md)，由正常刷新產出正式資料。

## 2026-12-03 全碼盤點

以下為盤點當時的實作。A01-C 已移除第 08、09 項和第 20 項的市場計時，讀者更新計時仍供新聞、重點與雷達使用。

表內 S00–S06 的處置均已完成本機驗收。12/04 的[整合與回退交接](HANDOVER.md#1204-s06-整合與回退)記錄兩輪比對、並行提交、混代讀取及回退後歷史續接的實測結果。

基準為工作樹 `b190951be880`。盤點單位為同一所有者、狀態壽命及可觀察的轉移。同一輸入因前一次收件、舊資料、回應順序、時間經過、使用者動作或外部副作用而有不同結果，才列為狀態。表內「隱式」表示須跨旗標、檔案、回呼或 DOM 才能還原轉移。「部分」表示已有具名決策，仍有跨邊界協定。「明示」列為相鄰契約及回歸對照。有界解析、同批排序、打分及無歷史的欄位分類屬純投影。

掃描當時 Git 管理及未忽略的路徑共 16,627 個。逐檔掃描 50 個 Python 專案檔、103 個測試／測試工具、7 個 Actions、2 個 workflow 範例、7 個公開資產原始檔、首頁及 3 個私人預覽檔，共 173 檔。Python 含 AST 符號，YAML 包含內嵌 shell／Python。另逐頁解析 8,159 個生成 HTML，均無 script、事件處理屬性或 JavaScript URL。追蹤生成 JSON 的讀寫端點、政策與觀察設定。外部 CDN、平台內部與未納入本庫的私人服務止於呼叫邊界。逐檔 SHA、符號與候選行收在 S00 的 `scan.json`。新舊輪次差異與四個離線重播見[接續計畫](STATE_MACHINE_REFACTOR_PLAN.md#2026-12-03-接續規劃)。

| 編號／型態 | 狀態所有者與程式入口 | 觀察到的轉移、故障與恢復 | 處置 |
|---|---|---|---|
| 01 部分 | `update_news.main / record_generation_phase` | 讀前輪、收件、投影、寫檔、完結；略過及例外寫入階段計量。執行耗時與新聞判定時鐘各有用途。 | S01/S06 回放 |
| 02 隱式 | `update_news.create_session / collect_all`、來源 adapters | 每次請求開始、重試或直接失敗、收件結束；群組可部分成功或零筆。Claude Code 讀單頁、限 bytes／截止時間、finally 關閉；解析後透過既有封存續接。 | S01 契約，保留各來源重試政策 |
| 03 隱式 | `update_news.fetch_opml_rss → merge_raw_items_into_archive` | 訂閱仍並行抓取，結果按 OPML 訂閱順序及各 feed 原順序合併。同 ID 的資料依序套用，由排在後面的訂閱決定最終內容，既有修訂記錄照常保留。 | **S02 已驗收** |
| 04 明示 | `source_health._apply_attempt_history`、群組及子來源 | 同一身分成功清零、失敗累計、跳過沿用上次實測，父層與子層各持歷史。 | S02 回歸 |
| 05 部分 | `archive_output.load_archive_generation`、`update_news.merge_raw_items_into_archive / prune_archive_records`、`article_versions.project` | 初見、再見、內容修訂、同 URL 新版、舊 ID 仍可解析、到期清除；壞 archive 中止。AIBASE 跨繁英沿用同 ID，繁中晚到可以補正。 | S02/S06 比對 ID、修訂與 resolver |
| 06 部分 | `brief_events.load_state / recover_history / build_brief_events` | 歷史可續用／可重建／不可用；成員新增、別名合併、階段推進、重述、到期。有效零件數可正常發布。 | S06 保留事件時鐘 |
| 07 隱式 | `update_news.finalize_brief_event_result / main`、`archive_output.atomic_write_text / prune_item_outputs` | 歷史落盤後才確定治理；事件寫檔故障降級並保留 resolver；其他致命故障中斷，多檔已完成的前綴可存在。 | S03/S06 中斷重跑 |
| 08 部分 | `market_sensors.load_market_sensor_state / run_market_sensors / _kept_signals` | 首次基線、有效差分、失敗保留、恢復差分。生成器與讀者頁都依 detected_at 保留價格至恰滿 24 小時。 | S04 已核對前後端 |
| 09 部分 | `openrouter_models.refresh_with_signals / state_lock / observe`、`update_news.main` | 鎖內讀取 v1 基線並核對型錄。成功回傳本輪寫入的狀態，重複回應或目錄、寫入失敗沿用已讀的基線。生成器用同一結果產生健康與市場清單。爭鎖失敗可讀一次已落盤狀態。 | S03 已驗交錯寫入與故障恢復 |
| 10 部分 | `openrouter_models.transition / signals_from_state` | 首次未見記入 missing，至少 15 分鐘後才確認移出。從確認時間起算，恰滿 21 天再現仍沿用移出記憶，超過才算新增。到期日缺欄保留舊值，明示 null 可撤回。公開訊號按首次觀測滿 24 小時隱藏。 | S03 已驗直接再現及有中間觀測的四個時間點 |
| 11 隱式 | `update_news.load_translation_state / translate_candidate_batches / add_bilingual_fields` | 正負快取、供應商暫時失敗、內容拒絕、標題補試、429 等候及本輪截止，跨輪依時間重開。 | S01/S06 回歸 |
| 12 部分 | `news_summaries.summarize_stories / make_groq_generator` | 命中須重驗、負快取冷卻、內容修復、同供應商格式重試；候選與成功額度隨輪歸零。 | S01 使用離線回應 |
| 13 隱式 | `reader_excerpts.enrich` | 命中直接供讀；未命中在配額內每 URL 試一次，失敗本輪跳過，下一輪可再試。只保存本輪用到的導言。 | S01 固定 URL／時鐘 |
| 14 部分 | `publisher_policy.generation / current_registry`、生成器與摘要 OpenCC 初始化 | 每輪進入／復原 ContextVar 並按內容快取 registry。各轉換器首次需要時載入，失敗旗標影響後續呼叫。 | S01 隔離輪次與程序 |
| 15 隱式 | `review_official_material.review_payloads / reader_projection`、生成器 `attach_official_material` | 每輪每入口只試一次，成功及失敗都佔頁預算；可用材料綁事件、階段、文章、修訂與期限，缺失僅省略該投影。 | S05 已驗限額、錯代與到期 |
| 16 部分 | `aws_english_trial.enabled`、`update_news.collect_aws_english_trial / main / apply_aws_trial_to_general` | 旗標決定該輪收件與歷史試行列可見性；限期選項按臺北零時。活躍時另投影，再分獨有、同事件補證、同網址不補。跨輪記憶在 archive／健康，補證與計數每輪重算。正式設定為持續收件。 | S02 驗多輪開關 |
| 17 隱式 | `assets/loader.js:createLoader`、`app.js:init` | 主檔等待／失敗／呈現，五輔檔各自完成、失敗或逾時取消；個別區塊恢復由相應載入入口控制。 | S05 已驗抵達順序 |
| 18 隱式 | `loader.js:loadAllModeData`、`app.js` 全量按鈕 | 未載／共用 Promise／完成／失敗可重試；mode 和 requestId 守門畫面。資料到手後另記待通知。通知失敗可從快取重試，成功後重按可直接重畫。 | S05 已驗併發、失敗重試與亂序 |
| 19 部分 | `publisher-governance.js:update / currentBundle / read / readRadarEvents` | 主輔版本相符才可讀；見過較新版本、同時戳修訂衝突、有效零則、不可用、快取回退分開。 | S05 已回歸 |
| 20 部分 | `app.js:scheduleReaderRefresh / refreshReaderTime / renderMarketSignals` | 價格以同一截止時間過濾與排程。價格在 24 小時又 1 毫秒隱藏，目錄在滿 24 小時隱藏。分頁隱藏取消計時，恢復可見或 persisted pageshow 時重算。 | S04 已驗兩組顯隱、計時與恢復 |
| 21 隱式 | `publisher-governance.js:readOfficialMaterial`、`app.js:buildOfficialMaterialButton / renderGovernedViews` | 材料從缺席至可見，點開時重讀，已開 dialog 遇資料替換或過期會關閉；按 article ID 和項目比對控制清單重繪。 | S05 已驗關閉及開窗跨期，原按鈕移除時回到區塊標題 |
| 22 隱式 | `app.js` 的模式、篩選、排序、去重與展開 handlers；`index.html` 的 details | 切模式或篩選重設對應展開；清除保留閱讀模式。部分展開由 closure／原生 DOM 持有，重建節點後歸零。 | S05 已驗桌面與手機尺寸 |
| 23 隱式 | `app.js:buildCopyNewsUrlButton`、`motion.js`、清單 render token | 複製中停用，成功／失敗回饋後重開；新繪製取消舊動畫，舊影格失效，首次進入視窗後停止觀察。 | S05 已回歸 |
| 24 部分 | `.github/workflows/update-news.yml`、`watchdog.yml` | heartbeat 讀已生成時間，整分鐘未滿 25 跳過；watchdog 讀排程觸發，整分鐘超過 90 才代觸發。無歷史及 API 故障判據各異。 | S06 離線邊界 |
| 25 部分 | `.github/workflows/update-news.yml` 的 generation base、stage／push；`asset-version.yml` | 無變更停步，有變更才提交；被拒後按基準、並行差異及次數重試或停止。資產 CI 按事件選比較基準。 | S06 雙 clone |
| 26 隱式 | `evaluate_tw_source_admission.ProbeClient` | robots 快取、主機停止名單、上次請求時間及配額限制後續請求。 | S06 模擬探測 |
| 30 部分 | `replay_news_quality.replay`、`primary_evidence.recover`、獨立診斷及結果通知 CLI | 回放複製種子、固定時鐘與亂數、離開時復原環境；反事實來源補讀按已封存 URL 及嘗試額度。手動診斷分階段停止，結果通知讀既有執行紀錄。 | S01/S06 守住獨立入口 |

其餘評分、治理資格、選稿、來源交疊與回測的暫存集合，以同一輸入重算即可。例子有 `signal_selection.py` 的候選迴圈、`assets/selection.js` 的排序、Claude Code 的同頁版本去重及 AWS 的公告匹配。這些是依賴上述狀態的投影。生成 resolver、測試替身、CI 安裝步驟及兩份 workflow 範例也不另計一台產品狀態機。
