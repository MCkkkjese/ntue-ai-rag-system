"""把網頁上架到 Hugging Face Spaces（免費，會得到一個公開網址）。

第一次：
    1. 到 https://huggingface.co/join 註冊帳號
    2. 到 https://huggingface.co/settings/tokens 建一個「Write」權限的 token
    3. 在終端機登入（會要你貼上 token）：  .venv/bin/hf auth login
之後每次要更新網站：
    .venv/bin/python scripts/deploy_hf.py                 # 預設 Space 名稱 biosafety-rag
    .venv/bin/python scripts/deploy_hf.py --name 我的名稱

上傳後 Hugging Face 會自動建置（第一次約 15～25 分鐘，要下載模型），
網址是 https://huggingface.co/spaces/<你的帳號>/<名稱>。
.env（金鑰）、對話紀錄、評測結果都不會上傳。
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
IGNORE = [".env", ".env.*", "**/.env", ".venv/**", "venv/**", ".git/**", ".claude/**",
          "data/chats/**", "eval/results/**", "**/__pycache__/**", "*.pyc", ".pytest_cache/**",
          ".DS_Store", "**/.DS_Store", "README.md"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="biosafety-rag", help="Space 名稱（網址的最後一段）")
    args = ap.parse_args()

    api = HfApi()
    user = api.whoami()["name"]          # 沒登入會在這裡報錯：先執行 hf auth login
    repo_id = f"{user}/{args.name}"
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True)

    print(f"上傳到 {repo_id} …（第一次約 260MB，要幾分鐘）")
    api.upload_folder(folder_path=str(ROOT), repo_id=repo_id, repo_type="space",
                      ignore_patterns=IGNORE, commit_message="更新網站")

    # Space 的 README 開頭要有一段設定（用 Docker、port 7860），接著放專案說明
    readme = (ROOT / "deploy" / "space_header.md").read_text(encoding="utf-8") + \
        (ROOT / "README.md").read_text(encoding="utf-8")
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(readme)
    api.upload_file(path_or_fileobj=f.name, path_in_repo="README.md", repo_id=repo_id,
                    repo_type="space", commit_message="更新說明")

    print(f"完成！建置進度與網址：https://huggingface.co/spaces/{repo_id}")


if __name__ == "__main__":
    main()
