#!/bin/bash
# 把網站重新上架到 Google Cloud Run（改了程式或資料後執行）。
#
#     bash scripts/deploy_cloudrun.sh
#
# 需要先安裝 gcloud 並登入（gcloud auth login）。
# 上傳的檔案由 .gcloudignore 決定：.env（金鑰）、對話紀錄不會上傳。
set -e
cd "$(dirname "$0")/.."

PROJECT=biosafety-rag-121512489
REGION=asia-east1
IMAGE=$REGION-docker.pkg.dev/$PROJECT/web/biosafety-rag
G=$(command -v gcloud || echo ~/google-cloud-sdk/bin/gcloud)

echo "▶ 在 Google 雲端打包（約 10 分鐘）…"
"$G" builds submit --project=$PROJECT --region=$REGION --tag "$IMAGE" --timeout=3600s --quiet .

echo "▶ 上線…"
"$G" run deploy biosafety-rag --project=$PROJECT --region=$REGION --image "$IMAGE" \
  --port=7860 --cpu=2 --memory=8Gi --min-instances=0 --max-instances=1 \
  --timeout=3600 --session-affinity --cpu-boost --allow-unauthenticated --quiet
