# AI News Radar 交接摘要

更新：2027-01-01（臺北）。本頁只保留未結案工作的續接資訊。任務清單以 [TASK_LEDGER](TASK_LEDGER.md) 為準，產品、來源與操作細節分別依 README、SOURCE_COVERAGE 與 OPERATIONS。

## 1/1 數位時代已發布，七天比對進行中

程式 `a5b79b7a5c54`。[首輪](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/53058386592) `8030478413e6` 於臺北 07:55:06 取得原站 5 篇、Google News 補入 3 篇。[第二輪](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/53058645064) `02dd8830694d` 於 07:57:20 取得原站 2 篇，補漏標示 bnext_six_hours、attempted=false。全站 Google News 首請從 6 次降到 5 次，兩輪皆無 429、503，治理與編輯候選同代 ready。

[七天比對](OPERATIONS.md#數位時代七天比對) 自臺北 2027/1/1 07:55:06 起，1/8 07:55:06 後首輪結算。首輪既有文章不計入試期新稿。首次補漏到期門檻為 1/1 13:55:06，到期前後已用正式狀態離線回放，待例行刷新驗證實際補查與下一次到期時間。

## 1/1 Google News P1～P3 已發布，持續觀察

程式 `0b75ebad5160`、資料 `4abe1cc4dc0e`。[離線 CI](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/53056153631)、[例行刷新](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/53056257065)與[資料部署](https://github.com/seisyuku/ai-news-radar_zhtw/actions/runs/53056433787)成功。臺北 07:35:26 正式快照與公開站 22 份檔案逐位元相符，治理與編輯候選同代 ready。Google Cloud、The Information、Epoch AI 各取得 6、6、8 篇，24 小時全量池各 0、4、0 篇。Google Cloud 與 Epoch AI 仍待新稿檢查時效與涵蓋。

原有六個查詢在 12/31 07:10 至 1/1 07:10 共 50 輪 300 次，最終 429 共 13 次、503 共 6 次。新版首輪 6 次皆成功，安排等待 3.789 秒，無補試或延後。七日比較須沿用相同入口，以實際嘗試為分母，另列延後數。數位時代原站另案。詳見[操作紀錄](OPERATIONS.md#共用來源及摘要補試)。

## 1/1 正式環境驗證基準

截至臺北 12/31 23:05（`c1255efb17cf`）。前版程式 `435ec3470af1`。本輪以正式刷新樣本核對下列修正，完整離線測試 2,636 項通過。

- 36氪沿用 Google News 單次請求與五篇上限。在去重、限量前優先處理 24 小時內的合格項目。已用亂序及重複樣本驗證。未保存歷史原始 RSS 排序，不能推估實際救回篇數。
- v0.9 依模型類型、實測條件及參數規模判定。14 天 693 輪全量資料 92,553 筆次，使用標題及摘要前 400 字等欄位做 v0.8／v0.9 對照，新增 8 篇共 339 筆次。生成時重用已計算的相關度。12/28 10:48 正式快照完整離線重播，兩份清單、候選、今日重點及封存 ID 集合相同。
- 7 天 346 輪的 257 種摘要中，發現 FBI 調查報導漏掉 reportedly。新增轉述提示，尚未呼叫供應商驗證。既有摘要未重寫。

## 持續觀察與暫緩項目

- 36氪 20 輪失敗，次輪均取得 5 筆。近 14 天可比較的 102 個公開 ID 收錄延遲中位數 16.69 小時。其他來源恢復後有無漏收仍需原始清單。
- 七天內 338 個已過時窗且符合翻譯條件的 AI 文章 ID，有 3 個在可見期間未找到中文標題。來源為 DeepSeek、Reuters AI、Meta AI 的 Google News 路線。不能據此認定供應商失敗。
- B02、B05 已發布後 18 輪沒有摘要補試。沿用原基準 7／39，待自然樣本。
- B07 保留既有監測，B06 空白原因調查依指示暫緩。
- B10-D 的 Proofpoint／Varonis 案例有交割金額，摘要未交代具體技術整合，維持現行評分。

## 下次接手

先讀[任務台帳](TASK_LEDGER.md)，核對 Git、工作目錄與來源健康。發布時保留同期正式快照，依 [OPERATIONS](OPERATIONS.md) 核對部署及公開資料。
