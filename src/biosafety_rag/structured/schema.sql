-- 結構化層：從條文整理出來的資料表（傳統關聯式資料庫）
-- 擅長：檢核表、「全部列出來」的題目、數值比對

CREATE TABLE IF NOT EXISTS documents (
    doc_id     TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    lang       TEXT NOT NULL,          -- zh / en
    authority  TEXT NOT NULL,          -- 強制 / 採用之標準 / 指引
    version    TEXT
);

-- 要求清單：一條一個要求
CREATE TABLE IF NOT EXISTS requirements (
    req_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id        TEXT NOT NULL REFERENCES documents(doc_id),
    clause        TEXT NOT NULL,       -- 例如 3.2.15
    topic         TEXT,                -- 例如 門禁、通風、除汙
    text          TEXT NOT NULL,       -- 原文
    applies_to    TEXT,                -- 適用等級，例如 "CL3,CL4" 或 "BSL-3"
    page          INTEGER,
    chunk_id      TEXT                 -- 對回原文層，方便引用
);

-- 數值參數：壓差、換氣次數、溫度……
CREATE TABLE IF NOT EXISTS parameters (
    param_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id        TEXT NOT NULL REFERENCES documents(doc_id),
    clause        TEXT,
    name          TEXT NOT NULL,       -- 例如 "室間壓差"
    value         REAL,
    value_max     REAL,                -- 範圍上限（沒有就 NULL）
    unit          TEXT,                -- 例如 Pa、ACH、°C
    condition     TEXT,                -- 適用條件
    page          INTEGER,
    chunk_id      TEXT
);

-- 條文對應關係：台灣規範某條 ↔ CBS 某條；Desk Guide ↔ DRM
CREATE TABLE IF NOT EXISTS clause_links (
    from_doc      TEXT NOT NULL,
    from_clause   TEXT NOT NULL,
    to_doc        TEXT NOT NULL,
    to_clause     TEXT NOT NULL,
    relation      TEXT NOT NULL,       -- cites / explains / equivalent / conflicts
    note          TEXT,
    PRIMARY KEY (from_doc, from_clause, to_doc, to_clause)
);

CREATE INDEX IF NOT EXISTS idx_req_doc ON requirements(doc_id, clause);
CREATE INDEX IF NOT EXISTS idx_param_name ON parameters(name);
