# 高防護實驗室法規問答系統（Biosafety RAG）

國北教大 人工智慧 期末專題。給高防護實驗室（BSL-3 這類處理高風險病原體的實驗室）人員使用的法規問答系統。
回答一定要標出 **哪份文件、哪一條、第幾頁**，可以點開看到原文；找不到依據時回覆 **「查無依據」**，不自己編。

## 快速上手

### 🌐 網站

**網址：** 尚未上架（照下面「部署到網路」做完後，把網址填在這裡）

打開網站後會有 **一步一步的導覽**，跟著按「下一步」就會用了。之後想再看，按左上角的「教學」。

### 💬 怎麼用（3 步）

1. **左側選模型供應商**（Claude／Gemini／GPT），**貼上自己的 API 金鑰**。
   沒有金鑰：[Anthropic](https://console.anthropic.com/)、[Google AI Studio](https://aistudio.google.com/apikey)、[OpenAI](https://platform.openai.com/api-keys) 申請。
2. **在下方輸入問題**，例如「CBS 3.2.15 規定什麼？」「BSL-3 前室的門要互鎖嗎？」。
3. **看回答**：[1]、[2] 是出處，點開會看到 PDF 原頁、引文標黃色；找不到依據會回「查無依據」。

左側還有：**新對話**、**對話紀錄**（點一下回到以前的對話）、**📚 Wiki 主題頁**（各主題的跨文件整理）。

### 💻 在自己電腦執行

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt     # 第一次約 10 分鐘
streamlit run app.py                # 瀏覽器打開 http://localhost:8501
```

自己電腦上可以勾「在這台電腦記住金鑰」；對話紀錄存在 `data/chats/`。

### 🚀 部署到網路（Hugging Face Spaces，免費）

GitHub Pages 只能放靜態網頁，跑不了這套系統（要在伺服器上執行 Python 和約 4GB 的模型），所以放在 Hugging Face Spaces。

1. 到 [huggingface.co/join](https://huggingface.co/join) 註冊帳號。
2. 到 [Settings → Access Tokens](https://huggingface.co/settings/tokens) 建一個 **Write** 權限的 token。
3. 在專案資料夾執行（第一行會要你貼上 token）：

   ```bash
   .venv/bin/hf auth login
   .venv/bin/python scripts/deploy_hf.py
   ```

4. 等 Hugging Face 建置完成（第一次約 15～25 分鐘），網址是
   `https://huggingface.co/spaces/<你的帳號>/biosafety-rag`。之後改了程式，再執行第 3 步的第二行就會更新。

公開網站的安全設計（`Dockerfile` 裡設定 `RAG_PUBLIC=1`）：
- 訪客的金鑰只用在當次瀏覽，**不會存到伺服器**；也沒有「記住金鑰」選項。
- 對話紀錄 **只存在訪客自己的瀏覽器**，伺服器不保留任何人的對話。
- 你的 `.env`、本機對話紀錄、評測結果都 **不會上傳**。

## 知識來源

| id | 文件 | 語言 | 效力 | 切法 |
|----|------|------|------|------|
| `tw_norm` | 實驗室生物安全規範（台灣） | 中 | 強制 | 依條號 |
| `tw_guide` | 實驗室生物安全指引（台灣） | 中 | 指引 | 依條號 |
| `cbs` | Canadian Biosafety Standard 3rd ed. | 英 | 採用之標準 | 依條號 |
| `cbh` | Canadian Biosafety Handbook 2nd ed. | 英 | 指引 | 依章節 |
| `drm` | NIH Design Requirements Manual 2.1 | 英 | 採用之標準 | 依章節 |
| `drm_guide` | NIH DRM Desk Guide 1.0 | 英 | 指引 | 依章節 |

文件關係：台灣規範引用 CBS；Desk Guide 是 DRM 的說明手冊；CBH 是 CBS 的說明手冊（見 `config/documents.yaml`）。

原始 PDF 放在 `data/raw/`，檔名要和 `config/documents.yaml` 一致。引用裡的「頁碼」是 **PDF 檔案的第幾頁**（用 PDF 閱讀器跳頁用），不一定等於文件上印的頁碼。

## 設計重點（對應講義的觀察）

| 觀察 | 處理方式 |
|------|----------|
| 分布很偏：DRM 佔大多數 chunk，台灣規範很少 | 檢索時每份文件設上限（`per_doc_cap`），並依效力加權 |
| 寫法不同：規範／CBS 一條一個要求，DRM／CBH 是章節說明 | 兩種切法：`clause_chunker`、`section_chunker` |
| 中文問、英文答 | 多語言 embedding（bge-m3）＋中文問題自動翻成英文再搜一次 |
| 文件之間有固定關係 | 結構化層的 `clause_links` 表 |
| 一定要能引用、要會拒答 | 第 6 步引用檢查（純程式字串比對）＋第 7 步拒答 |

## 三層架構（底下那層不動，往上疊）

| 層 | 放什麼 | 擅長的問題 | 程式 |
|----|--------|-----------|------|
| 原文層 | 照條號切好的 chunk、關鍵字＋向量檢索、重排序、引用檢查 | 查某一條、查數值、指定文件比較、該拒答的題目 | `ingest/` `index/` `retrieval/` `verify/` |
| 結構化層 | 要求清單、數值參數、條文對應關係（SQLite） | 檢核表、「全部列出來」、數值比對 | `structured/` |
| 綜合層 | LLM 整理、人可以審閱的主題頁面（LLM Wiki） | 跨文件、跨階段的整體性問題 | `synthesis/` `wiki/` |

`router.py` 依題型決定先走哪一層，`pipeline.gather_evidence` 依層收集證據：

| 題型 | 怎麼找證據 |
|------|-----------|
| 查某一條、查數值、該拒答 | 原文層前 5 段 |
| 檢核表、全部列出、數值比對 | 前 8 段 ＋ 資料庫撈出所有符合的條文（requirements）與數值參數（parameters） |
| 跨文件、整體性 | 前 8 段 ＋ 對應的 Wiki 主題頁（只當參考筆記，不能當引用） |
| 問題指名兩份以上文件 | 每份文件至少 2 段 |
| 任何題型 | 證據中的條文若有對應關係（台灣規範 ↔ CBS、Desk Guide → DRM），一起帶出對應條文 |

結構化層資料（`python scripts/build_structured.py` 產生，可人工修改 JSON 後用 `--reload` 重新載入）：
- `requirements`：台灣規範、CBS 每一條要求與適用等級，1,155 列
- `parameters`：LLM 抽出的數值參數 165 筆（引述須能在原文逐字找到才收）→ `data/structured/parameters.json`
- `clause_links`：條文對應 229 筆 → `data/structured/clause_links.json`

綜合層：`python scripts/build_wiki.py` 產生 7 個主題頁到 `wiki/`，網頁側邊欄可切到「📚 Wiki 主題頁」瀏覽。

## 標準 RAG 流程（`pipeline.py`）

1. **切塊** `ingest/chunkers.py`
2. **建索引** `index/`：向量（Chroma）＋關鍵字（BM25，中文用 jieba 斷詞）
3. **檢索** `retrieval/hybrid.py`：兩邊各找一批，用 RRF 合併
4. **重排序** `retrieval/reranker.py`：cross-encoder 重新排名，依題型留 5～8 段，再補資料庫／對應條文（見上表）
5. **生成** `generation/`：交給 LLM（Claude／Gemini／GPT 擇一），只能根據這些段落回答
6. **引用檢查** `verify/citation_check.py`：逐一核對條號、頁碼、引述文字真的在證據段落裡
7. **拒答** `verify/refusal.py`：相關程度太低或引用檢查沒過 → 「查無依據」

## 網頁介面（`app.py`）

- 像一般聊天機器人：下方輸入問題，回答依序顯示在對話中。
- 第一次打開會有 **一步一步的導覽**（把每個按鈕框起來說明）；之後可以從左側「教學」按鈕再看一次。
- 左側 **新對話** 開始新的對話；**對話紀錄** 列出以前的對話，點一下回到該對話、垃圾桶可刪除。
  紀錄存在本機 `data/chats/`（已列在 `.gitignore`，不會上傳 GitHub）。
- 左側選 **模型供應商**（Anthropic Claude／Google Gemini／OpenAI GPT）、填自己的 API 金鑰，再從清單挑 **模型**。
  清單是向供應商查到這把金鑰能用的模型，也可以直接輸入模型名稱。金鑰錯誤會在發問前就提示。
- 預設金鑰只存在這次瀏覽；勾「在這台電腦記住金鑰」會存到本機 `.env`（權限只有自己可讀、已列在 `.gitignore`，不會上傳 GitHub），下次打開自動填入，命令列的 `ask.py`、`evaluate.py --full` 也會沿用同一把金鑰和模型。取消勾選就刪除。
- 回答內文用 [1]、[2] 標註出處；點開每個引用會顯示 **PDF 原頁，並把引述文字標成黃色**。
- 每個回答下方顯示這題走了哪一層（原文層／結構化層／綜合層）、補了哪些資料。
- 「檢索到的原文」可以展開，看系統是根據哪些段落回答的。
- 查無依據時會說明原因（找不到相關段落／引用核對失敗）。
- 只在本機開放（`.streamlit/config.toml`），同網路的其他人連不進來。

## 目錄

```
config/            settings.yaml（參數）、documents.yaml（六份文件與關係）
data/raw/          原始 PDF（不進版控）
data/processed/    pages.jsonl、chunks.jsonl
data/index/        Chroma、BM25
data/structured/   biosafety.db、parameters.json、clause_links.json
app.py             網頁聊天介面
src/biosafety_rag/ 主程式
scripts/           ingest / build_index / build_structured / build_wiki / ask / evaluate
eval/questions.yaml 測試題 15 題（10 種題型，附標準答案、條號、必含重點）
docs/想一想.md     講義思考題草稿
wiki/              綜合層主題頁面
tests/             單元測試
```

## 使用方式

切塊結果、向量索引、BM25 索引和資料庫都已經建好放在 `data/` 裡，**拿到資料夾後只要建虛擬環境就能直接問答**，不用重建索引。

```bash
# 1. 建虛擬環境並安裝套件（約 1.6GB，第一次執行會再下載約 4GB 的 embedding／reranker 模型）
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. 開啟網頁聊天介面（瀏覽器打開 http://localhost:8501，在左側選供應商、填入自己的 API 金鑰）
streamlit run app.py

# 或用命令列發問：先複製 .env.example 成 .env，填入你有的那一家金鑰
cp .env.example .env
python scripts/ask.py "BSL-3 前室的阻隔門需要互鎖嗎？"                       # 預設供應商（settings.yaml）
python scripts/ask.py --provider google "生物安全櫃多久要驗證一次？"            # 用 Gemini
python scripts/ask.py --provider openai --model gpt-5 "CBS 3.2.15 規定什麼？"  # 用 OpenAI
python scripts/evaluate.py       # 跑測試題（只測檢索，不花 API 額度）
python scripts/evaluate.py --full --provider google --model gemini-3.5-flash-lite  # 完整流程
pytest                           # 單元測試
```

只有改了切法或換了文件才需要重建：

```bash
python scripts/ingest.py         # 解析＋切塊，印出統計表（約 5 秒）
python scripts/build_index.py    # 建向量／關鍵字索引與資料表（Apple M 系列約 17 分鐘；加 --annotated-only 只更新有適用等級／圖提示的段落，約 1 分鐘）
```

> 繳交壓縮時可以不包含 `.venv/`（1.6GB，每台電腦要自己建）。

## 目前切塊結果

| 文件 | chunk 數 | 總字元數 | 中位數字元 |
|------|---------:|---------:|-----------:|
| 實驗室生物安全規範（台灣） | 669 | 68,303 | 64 |
| 實驗室生物安全指引（台灣） | 466 | 142,846 | 187 |
| CBS 第三版 | 488 | 329,226 | 723 |
| CBH | 814 | 778,987 | 1,141.5 |
| NIH DRM 2.1 | 5,514 | 3,578,858 | 735 |
| NIH DRM Desk Guide 1.0 | 158 | 158,521 | 1,168.5 |
| **合計** | **8,109** | **5,056,741** | |

每段前面另外加上「出處路徑」（例如「CBS＞3.2 Access＞3.2.15」）與表格讀出的「適用等級」，
搜尋和交給 LLM 時都會看到；引用核對只比對原文。只有標題、沒有內文的目錄段落檢索時會略過。

## 檢索測試（不經過 LLM，只看檢索＋重排序）

| 問題 | 最相關的段落 | 重排序分數 | 判斷 |
|------|-------------|-----------:|------|
| BSL-3 前室的阻隔門需要互鎖嗎？ | 台灣規範 2.12／3.3.12 | 0.999 | 回答 |
| 生物安全櫃多久要驗證一次？ | 台灣規範 5.1.5（每年檢測 BSC） | 0.975 | 回答 |
| CBS 3.2.15 規定什麼？ | CBS 3.2.15 | 0.649 | 回答 |
| DRM 對 BSL-3 排氣 HEPA 的要求 | DRM 6.6.18 | 0.991 | 回答 |
| 本校 2025 年的實驗室預算是多少？ | — | 0.003 | 拒答 ✓ |
| 今天台北天氣如何？ | — | 0.005 | 拒答 ✓ |

拒答門檻 0.30，相關與不相關的分數差距很大。

## 待辦

改進步驟與進度見 [ROADMAP.md](ROADMAP.md)。
