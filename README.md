# 台股每日儀表板

每個交易日傍晚（台北時間，約 17:00～18:30）自動抓取證交所、櫃買中心與期交所的盤後資料，跑三種篩選（價值、動能、成長），更新 GitHub Pages 上的儀表板。同一個排程也會把上市＋上櫃的完整資料寫進私人 repo `tw-stock-data`，作為回測資料庫。

## 一次性設定（約 10 分鐘）

1. **建立 repo**：在 GitHub 新增一個 repo（例如 `tw-stock-dashboard`），把這個資料夾的所有檔案上傳（包含隱藏的 `.github` 資料夾）。
   - 免費帳號只有 **public repo** 能開 GitHub Pages，自選股清單會是公開的。不想公開的話需要 GitHub Pro。
2. **開啟 Actions 寫入權限**：Settings → Actions → General → Workflow permissions → 選「Read and write permissions」→ Save。
3. **開啟 GitHub Pages**：Settings → Pages → Source 選「Deploy from a branch」→ Branch 選 `main`、資料夾 `/docs` → Save。
4. **第一次手動執行**：Actions → 「每日台股篩選」→ Run workflow。第一次會往回補 70 個交易日的歷史，大約 8–10 分鐘。
5. 跑完後打開 `https://<你的帳號>.github.io/<repo 名稱>/` 就能看到儀表板。

之後每個交易日會自動執行三次，休市日不會更新。排程設在台北 16:17、19:47（補跑）、21:47（保底，確保有融資資料），但 GitHub 排程實際常晚 50 分鐘到 2 小時以上，所以時間刻意往前設。排程如果拖到台北時間隔天 14:00 前才開始（曾經延遲 10 小時以上），會自動改抓前一個交易日，不會漏掉一天。同一天補跑時，這次抓不到的資料（上櫃、期貨、本益比、融資等）會沿用稍早那次的數值，不會被清空；「注意事項」會標示「沿用本日稍早的數值」。自動 commit 訊息用的是資料日期。

## 日常調整

| 想做的事 | 怎麼做 |
|---|---|
| 增刪自選股 | 儀表板「編輯自選股」（或直接改 `config/watchlist.csv`） |
| 調整篩選門檻 | 儀表板「調整篩選條件」（或直接改 `config/strategies.json`） |
| 補跑某一天 | Actions → Run workflow → 填日期 |

### 在儀表板上編輯（一次性設定）

儀表板右上角「連線設定」→ 依畫面步驟到 GitHub 建立 fine-grained token：
只勾選這個 repo，權限 `Contents` 與 `Actions` 設為 Read and write，貼回儀表板即可。
權杖只存在該裝置的瀏覽器；換電腦或手機要再貼一次。儲存後會自動觸發排程重算（週末也可以），約 3–5 分鐘後重新整理頁面。

## 啟用成長型

成長型篩選用 FinMind 的月營收資料，程式已經寫好，只要設定 token：

1. 註冊 FinMind，取得 API token。
2. Settings → Secrets and variables → Actions → New repository secret，名稱 `FINMIND_TOKEN`。

沒設定時，儀表板的成長型會顯示「尚未啟用」。免費帳號每小時有 600 次的查詢額度，程式只查通過流動性門檻且站上 60 日均線的候選股，並會快取結果；額度用完時，下次排程會接著補。

## 啟用回測資料庫（選用）

1. 建立一個私人 repo，名稱 `tw-stock-data`（要和這個 repo 在同一個帳號底下）。
2. 建立 fine-grained token：只勾選 `tw-stock-data`，權限 `Contents` 設為 Read and write。
3. 在這個 repo 的 Settings → Secrets and variables → Actions 新增 secret，名稱 `DATA_REPO_TOKEN`，貼上 token。

之後每次排程都會寫入資料庫，資料全部是 parquet 格式（上市＋上櫃的行情、三大法人、本益比，以及除權息事件），存的是原始價。這個步驟失敗也不會影響儀表板。

## 資料夾結構

```
config/                    設定（自選股、分組、篩選門檻）
src/main.py                儀表板排程進入點
src/twse.py                證交所（上市）資料抓取與解析
src/tpex.py                櫃買中心（上櫃）大盤數據
src/taifex.py              期交所：台指期、法人未平倉、P/C 比、散戶多空比
src/analysis.py            指標、篩選、成效追蹤
src/store.py               歷史資料存取
src/datalake.py            回測資料庫（tw-stock-data）寫入
src/providers/finmind.py   FinMind 月營收（成長型用）
docs/index.html            儀表板頁面
docs/data/latest.json      儀表板讀取的資料（排程產生）
docs/data/history/         歷史行情、法人、大盤、選股紀錄
docs/data/history/sameday/ 當日稍早抓到的本益比、融資（只留最新一天，同日補跑抓不到時沿用）
tests/mock_run.py          用模擬資料離線測試：python tests/mock_run.py 2026-11-17
tests/mock_datalake.py     離線測試回測資料庫：python tests/mock_datalake.py /tmp/lake 2026-11-18 2026-11-19 2026-11-20
CLAUDE.md                  給 Claude Code 的專案說明
```

## 已知限制

- 篩選與自選股只涵蓋上市股票；上櫃股票放進自選股會顯示「無資料」（上櫃只用在大盤數據與回測資料庫）。
- 尚未排除全額交割股（流動性門檻通常已濾掉大部分）。
- 證交所有頻率限制，程式每次請求間隔 3.5 秒；若 GitHub 的機器被證交所擋住，Actions 紀錄會顯示「抓取失敗」。

本專案的篩選結果僅供參考，不構成投資建議。
