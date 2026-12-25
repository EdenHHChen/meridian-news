#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$HOME/.local/node/bin:$PATH"

echo "🌍 啟動 MERIDIAN 子午線日報..."
echo "👉 本機開啟：http://127.0.0.1:8030"

cd "$ROOT_DIR/backend"
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8030
