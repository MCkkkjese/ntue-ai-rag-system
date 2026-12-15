# 高防護實驗室法規問答系統（Biosafety RAG）

國北教大 人工智慧 期末專題。給高防護實驗室（BSL-3 這類處理高風險病原體的實驗室）人員使用的法規問答系統。
回答一定要標出 **哪份文件、哪一條、第幾頁**，可以點開看到原文；找不到依據時回覆 **「查無依據」**，不自己編。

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

PDF 太大不進版控，請自行放到 `data/raw/`，檔名要和 `config/documents.yaml` 一致。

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

`router.py` 依題型決定先走哪一層。

## 標準 RAG 流程（`pipeline.py`）

1. **切塊** `ingest/chunkers.py`
2. **建索引** `index/`：向量（Chroma）＋關鍵字（BM25，中文用 jieba 斷詞）
3. **檢索** `retrieval/hybrid.py`：兩邊各找一批，用 RRF 合併
4. **重排序** `retrieval/reranker.py`：cross-encoder 重新排名，只留前 5 段
5. **生成** `generation/`：交給 Claude，只能根據這 5 段回答
6. **引用檢查** `verify/citation_check.py`：逐一核對條號、頁碼、引述文字真的在那 5 段裡
7. **拒答** `verify/refusal.py`：相關程度太低或引用檢查沒過 → 「查無依據」

## 目錄

```
config/            settings.yaml（參數）、documents.yaml（六份文件與關係）
data/raw/          原始 PDF（不進版控）
data/processed/    pages.jsonl、chunks.jsonl
data/index/        Chroma、BM25
data/structured/   biosafety.db
src/biosafety_rag/ 主程式
scripts/           ingest / build_index / ask / evaluate / build_wiki
eval/questions.yaml 測試題（依題型分類，每類兩題）
wiki/              綜合層主題頁面
tests/             單元測試
```

## 使用方式

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ant auth login        # 或在 .env 設 ANTHROPIC_API_KEY

python scripts/ingest.py         # 解析＋切塊，印出統計表
python scripts/build_index.py    # 建向量／關鍵字索引與資料表
python scripts/ask.py "BSL-3 前室的阻隔門需要互鎖嗎？"
python scripts/evaluate.py       # 跑測試題
pytest
```

## 目前切塊結果

| 文件 | chunk 數 | 總字元數 | 中位數字元 |
|------|---------:|---------:|-----------:|
| 實驗室生物安全規範（台灣） | 669 | 68,303 | 64 |
| 實驗室生物安全指引（台灣） | 466 | 142,846 | 187 |
| CBS 第三版 | 488 | 329,226 | 723 |
| CBH | 844 | 784,580 | 1,139 |
| NIH DRM 2.1 | 5,470 | 3,579,110 | 765 |
| NIH DRM Desk Guide 1.0 | 160 | 158,600 | 1,169.5 |
| **合計** | **8,097** | **5,062,665** | |

## 待辦

- [ ] 補完 `eval/questions.yaml` 標 TODO 的題目與正確答案
- [ ] 結構化層：數值參數抽取（`structured/extract.py`）、條文對應關係
- [ ] 調整拒答門檻 `refusal.min_rerank_score`
- [ ] 比較固定長度切法與依條號切法的檢索命中率（`ingest.py --method fixed`）
