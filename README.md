# 🧪 高防護實驗室法規問答系統

給 BSL-3 實驗室人員用的法規問答。每句回答都標出 **哪份文件、哪一條、第幾頁**，找不到依據就回 **「查無依據」**。

<sub>國北教大 人工智慧 期末專題</sub>

---

## 🚀 怎麼使用

### 1. 打開網站

👉 **https://biosafety-rag-880734231834.asia-east1.run.app**

<sub>放在 Google Cloud（台灣機房），24 小時都連得上。太久沒人用會自動休眠，第一次打開請等 1～2 分鐘載入。</sub>

### 2. 跟著導覽走

第一次進網站會有 **一步一步的導覽**，跟著按「下一步」就會用。重點只有三步：

1. 左側 **選模型、貼上自己的 API 金鑰**（Claude／Gemini／GPT 都可以）
2. 下方 **輸入問題**，例如「CBS 3.2.15 規定什麼？」
3. 點回答裡的 **[1]、[2]**，看 PDF 原頁和黃色標示的原文

<sub>沒有金鑰：[Anthropic](https://console.anthropic.com/)、[Google AI Studio](https://aistudio.google.com/apikey)、[OpenAI](https://platform.openai.com/api-keys) 申請。金鑰不會存到伺服器；對話紀錄只存在你自己的瀏覽器。</sub>

---

## 🖥️ 自己架網站

**在自己電腦用**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py          # 打開 http://localhost:8501
```

**上架到網路**（Google Cloud Run，偶爾使用幾乎免費）

```bash
bash scripts/deploy_cloudrun.sh   # 改了程式後重新上架，約 10 分鐘
```

**臨時開放**（用自己電腦當主機，電腦要開著）

```bash
brew install cloudflared          # 第一次才需要
bash scripts/start_public.sh      # 畫面會印出公開網址，Ctrl-C 關閉
```

<sub>網站以公開模式執行：不會讀任何人電腦上的金鑰，訪客要貼自己的；`.env` 不會上傳。
GitHub Pages、Vercel、Firebase Hosting 只能放靜態網頁或小型程式，跑不了 4GB 的搜尋模型。</sub>

---

## 🛠️ 使用的工具

| 用途 | 工具 |
|------|------|
| 網頁介面 | Streamlit |
| PDF 解析、表格讀取 | PyMuPDF |
| 向量檢索 | BAAI/bge-m3（中英文同一個向量空間）＋ Chroma |
| 關鍵字檢索 | BM25（rank-bm25）＋ jieba 中文斷詞 |
| 重新排序 | BAAI/bge-reranker-v2-m3 |
| 結構化資料 | SQLite |
| 產生回答 | Claude／Gemini／GPT（使用者自選） |
| 網站主機 | Google Cloud Run（Docker） |

---

## 🏗️ 系統架構

**三層架構**：底下的原文層不動，往上疊。

| 層 | 內容 | 適合的問題 |
|----|------|-----------|
| 原文層 | 照條號切好的段落、關鍵字＋向量檢索、引用核對 | 查某一條、查數值、該拒答的題目 |
| 結構化層 | SQLite：條文要求 1,155 條、數值參數 165 筆、條文對應 229 筆 | 檢核表、全部列出、數值比對 |
| 綜合層 | LLM 整理的 7 個主題頁（Wiki） | 跨文件的整體性問題 |

**一題的處理流程**

```
問題 → 分流（判斷題型）→ 關鍵字＋向量檢索 → 重新排序
     → 補資料庫／對應條文／Wiki → LLM 回答 → 逐字核對引用 → 回答或「查無依據」
```

<sub>
設計重點：每份文件設檢索上限，避免 DRM（佔七成段落）擠掉台灣規範；中文問題自動翻成英文再搜一次；
從 PDF 表格讀出每條的適用等級（BSL-2～4）；引用核對是純程式比對，模型編的引文過不了。
</sub>

---

## 📚 知識來源

| 文件 | 語言 | 效力 |
|------|------|------|
| 實驗室生物安全規範（台灣） | 中 | 強制 |
| 實驗室生物安全指引（台灣） | 中 | 指引 |
| Canadian Biosafety Standard 3rd ed.（CBS） | 英 | 採用之標準 |
| Canadian Biosafety Handbook 2nd ed.（CBH） | 英 | 指引 |
| NIH Design Requirements Manual 2.1（DRM） | 英 | 採用之標準 |
| NIH DRM Desk Guide 1.0 | 英 | 指引 |

<sub>共切成 8,109 段。引用的頁碼是 PDF 檔案的第幾頁。</sub>

---

## 📊 評測結果

15 題測試題、10 種題型（`eval/questions.yaml`），用 GPT 實際回答：

| | 改進前 | 改進後 |
|---|---:|---:|
| 正確條文有交給模型 | 70% | 96～100% |
| 該拒答的有拒答 | 80% | 100% |
| 回答涵蓋重點 | 74% | 87～98% |
| 引用核對正確 | 100% | 100% |

<sub>每一步的改進與分數見 [ROADMAP.md](ROADMAP.md)；思考題草稿見 [docs/想一想.md](docs/想一想.md)。</sub>

---

## 📁 專案結構

```
app.py               網頁介面
src/biosafety_rag/   主程式（ingest 切塊、index 索引、retrieval 檢索、generation 生成、
                     verify 引用核對與拒答、structured 資料庫、synthesis Wiki）
config/              參數與文件設定
data/                原始 PDF、切塊結果、索引、資料庫（已建好，拿到就能用）
wiki/                綜合層主題頁
eval/                測試題
scripts/             建索引、評測、上架等指令
tests/               單元測試
```

<details>
<summary><sub>進階指令（重建索引、評測、命令列發問）</sub></summary>

```bash
python scripts/ingest.py               # 重新切塊
python scripts/build_index.py          # 重建索引（約 17 分鐘）
python scripts/build_structured.py     # 重建數值參數與條文對應（會呼叫 LLM）
python scripts/build_wiki.py           # 重新產生 Wiki 主題頁
python scripts/evaluate.py             # 評測（只測檢索，免費）
python scripts/evaluate.py --full      # 評測（實際回答，會用 API 額度）
python scripts/ask.py "BSL-3 前室的門要互鎖嗎？"
pytest
```

命令列使用的金鑰放在 `.env`（複製 `.env.example`）；網頁上勾「記住金鑰」也會存到這裡。`.env` 不會上傳 GitHub。

</details>
