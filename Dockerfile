# 公開上架用（Google Cloud Run；也可用於 Hugging Face Spaces）。本機開發不需要這個檔。
FROM python:3.12-slim

# Hugging Face Spaces 用 uid 1000 執行
RUN useradd -m -u 1000 user
ENV HOME=/home/user \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1 \
    RAG_PUBLIC=1
WORKDIR /home/user/app

# 先裝 CPU 版 PyTorch（免費主機沒有 GPU，CPU 版小很多），再裝其他套件
COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

USER user
# 建置時先下載 embedding 與重排序模型（約 4.5GB），之後每次重新啟動就不用再下載
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('BAAI/bge-m3'); CrossEncoder('BAAI/bge-reranker-v2-m3')"

COPY --chown=user . .

EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=7860", "--server.headless=true"]
