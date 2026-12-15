#!/bin/bash
# 用自己的電腦當主機，開一個公開網址給別人用（免費，不用註冊）。
#
#     bash scripts/start_public.sh
#
# 會做兩件事：
#   1. 用「公開模式」開網站（port 8502）：不讀 .env、不記金鑰，對話紀錄只存在訪客瀏覽器
#   2. 用 Cloudflare 免費通道把它變成 https://xxxx.trycloudflare.com 網址
# 網址每次啟動都不一樣；按 Ctrl-C 就全部關掉。電腦睡眠或關機時網站就連不上。
set -e
cd "$(dirname "$0")/.."

CF=.venv/bin/cloudflared
if [ ! -x "$CF" ]; then
  CF=$(command -v cloudflared || true)
fi
if [ -z "$CF" ]; then
  echo "找不到 cloudflared。請先安裝：brew install cloudflared"
  exit 1
fi

LOG=$(mktemp -t biosafety-tunnel)
echo "▶ 啟動網站（公開模式）…"
RAG_PUBLIC=1 .venv/bin/streamlit run app.py --server.port 8502 --server.headless true > /dev/null 2>&1 &
APP=$!
echo "▶ 開啟公開通道…"
"$CF" tunnel --no-autoupdate --url http://localhost:8502 > "$LOG" 2>&1 &
TUN=$!
trap 'kill $APP $TUN 2>/dev/null; echo; echo "已關閉網站與通道。"' EXIT

URL=""
for _ in $(seq 1 60); do
  URL=$(grep -oE "https://[a-z0-9-]+\.trycloudflare\.com" "$LOG" | head -1 || true)
  [ -n "$URL" ] && grep -q "Registered tunnel connection" "$LOG" && break
  sleep 1
done
if [ -z "$URL" ]; then
  echo "通道開不起來，訊息如下："; tail -20 "$LOG"; exit 1
fi

echo
echo "✅ 公開網址：$URL"
echo "   （剛開的網址約需 30 秒～1 分鐘才連得上；第一次載入模型約 30 秒）"
echo "   保持這個視窗開著，網站就一直在。按 Ctrl-C 關閉。"
wait $TUN
