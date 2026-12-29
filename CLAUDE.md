# 台股每日儀表板：給 Claude 的專案說明

## 語言規則
- **所有輸出一律使用繁體中文**：回覆、文件、程式註解、commit 訊息、儀表板上的文字、Actions 紀錄訊息都是。
- 程式的變數、函式名稱沿用現有英文命名。

## 專案在做什麼
每個交易日由 GitHub Actions 自動執行：抓證交所、櫃買中心、期交所的盤後資料，跑三種選股篩選（價值、動能、成長），把結果寫進 `docs/data/latest.json`。GitHub Pages 上的 `docs/index.html` 會讀這個檔案，顯示成儀表板。

另有一個私人 repo `daniel0307-ai/tw-stock-data` 當作回測資料庫，由同一個排程寫入。

## 兩個 repo 的分工
| Repo | 用途 | 格式 |
|---|---|---|
| `tw-stock-dashboard`（公開） | 程式、設定、儀表板頁面、近期歷史資料 | CSV / JSON |
| `tw-stock-data`（私人） | 上市＋上櫃的完整歷史資料，供回測使用 | parquet |

- 這個 repo 是**公開**的，不要放入任何 token、帳號資訊或私人資料。
- 回測資料庫一律存**原始價**；還原股價在回測時才用 `events/adjust.parquet` 換算，所以舊檔不要改寫。

## 檔案結構
```
config/strategies.json   篩選門檻（成交量單位一律為「張」）；以 "_" 開頭的鍵是說明文字
config/watchlist.csv     自選股：代號,名稱,分組,備註
config/groups.json       自選股分組名稱
src/main.py              儀表板排程進入點：抓資料 → 補歷史 → 篩選 → 輸出 latest.json
src/twse.py              證交所（上市）抓取與解析；共用的 HTTP、欄位搜尋工具也在這裡
src/tpex.py              櫃買中心（上櫃）大盤數據（只用於大盤區，篩選仍只看上市）
src/taifex.py            期交所：台指期／小台／微台、法人未平倉、P/C 比、散戶多空比
src/analysis.py          指標計算、三種篩選、選股成效追蹤（5 日／20 日）
src/store.py             docs/data/history/ 的讀寫（每個交易日一個 CSV）
src/datalake.py          回測資料庫寫入（tw-stock-data），與主流程分開執行
src/providers/finmind.py FinMind 月營收（成長型篩選用，有快取與額度控制）
docs/index.html          儀表板（單一 HTML，含編輯自選股／篩選條件的功能）
docs/data/               排程產生的資料，平常不要手動改
tests/mock_run.py        用模擬資料離線跑完整流程
tests/mock_datalake.py   用模擬資料離線測試回測資料庫寫入
.github/workflows/daily.yml  排程設定
```

## 排程
- 每個交易日台北時間 16:17 執行，19:47 補跑，21:47 保底（cron 用 UTC：`17 8`、`47 11`、`47 13`）。分鐘刻意避開整點和半點。
- GitHub 排程實際常晚 50 分鐘到 2 小時以上，所以時間刻意往前設；上市融資約 21 點前後才公布，20:26 前抓不到。
- 延遲有時會超過 10 小時、拖過午夜：沒指定日期時，台北時間 14:00 前開始的執行改抓前一個交易日（`store.default_target()`，跳過週末與 `holidays.txt`）；儀表板與回測資料庫都用這個規則。
- 手動執行可以指定日期，或勾選 `latest`（用最近一個交易日重算，儀表板儲存設定後會自動觸發）。
- 回測資料庫步驟設了 `continue-on-error`，失敗也不會影響儀表板。
- 需要的 Secrets：`FINMIND_TOKEN`（成長型篩選）、`DATA_REPO_TOKEN`（寫入 tw-stock-data）。

## 開發原則
- **單一資料源失敗不能中斷主流程**：上櫃、期貨、FinMind 抓不到時，在 `warnings` 加一條中文說明（會顯示在儀表板「注意事項」），繼續執行。
- 拿不到當日行情時（休市或尚未公布）直接結束，不覆蓋舊資料。
- 證交所有頻率限制，請求間隔 `REQUEST_GAP = 3.5` 秒，不要調短。
- FinMind 免費額度是每小時 600 次，單次執行最多 `MAX_CALLS = 250` 次。
- 解析表格時用欄位名稱關鍵字找欄位（`_col`、`_find_table`），不要寫死欄位位置；交易所改版時才不會壞掉。
- 篩選規則改動時，要同步更新 `config/strategies.json` 的 `_說明`，以及 `docs/index.html` 的 `ruleText()`。
- `latest.json` 的欄位是儀表板在用的，改 `main.py` 輸出時要一起檢查 `docs/index.html`。

## 測試
不連網，用模擬資料跑：
```bash
pip install -r requirements.txt
python tests/mock_run.py 2026-11-17
python tests/mock_datalake.py /tmp/lake 2026-11-18 2026-11-19 2026-11-20
```
注意：`mock_run.py` 會寫入 `docs/data/`。測試完不要把這些變動 commit，可以用 `git checkout docs/data` 還原。

## 注意事項
- 篩選只涵蓋上市一般股（4 碼、非 0 開頭）；上櫃股票放進自選股會顯示「無資料」。
- 尚未排除全額交割股。
- 改了功能、設定或資料夾結構時，記得同步更新 `README.md`。
- 篩選結果僅供參考，不構成投資建議。
