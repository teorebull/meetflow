#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT_DIR/services/api"
WEB_DIR="$ROOT_DIR/apps/web"
API_VENV="${MEETFLOW_API_VENV:-$API_DIR/.venv}"
DATABASE_PATH="${MEETFLOW_DATABASE_PATH:-$API_DIR/data/meetflow.db}"
RECORDINGS_DIR="${MEETFLOW_RECORDINGS_DIR:-$API_DIR/data/recordings}"

if [[ ! -x "$API_VENV/bin/python" ]]; then
  echo "Missing backend environment: $API_VENV" >&2
  echo "Create it with: cd services/api && uv venv .venv && uv pip install --python .venv/bin/python -e '.[dev]'" >&2
  exit 1
fi

if [[ ! -d "$WEB_DIR/node_modules" ]]; then
  echo "Missing frontend dependencies: $WEB_DIR/node_modules" >&2
  echo "Install them with: cd apps/web && npm install" >&2
  exit 1
fi

mkdir -p "$(dirname "$DATABASE_PATH")" "$RECORDINGS_DIR"

export MEETFLOW_DATABASE_URL="sqlite:///$DATABASE_PATH"
export MEETFLOW_RECORDINGS_DIR="$RECORDINGS_DIR"

(
  cd "$API_DIR"
  "$API_VENV/bin/alembic" upgrade head
  exec "$API_VENV/bin/uvicorn" app.main:app --reload --host 127.0.0.1 --port "${MEETFLOW_API_PORT:-8000}"
) &
API_PID=$!

cleanup() {
  kill "$API_PID" 2>/dev/null || true
  wait "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "MeetFlow API: http://127.0.0.1:${MEETFLOW_API_PORT:-8000}"
echo "MeetFlow web: http://127.0.0.1:${MEETFLOW_WEB_PORT:-5173}"
echo "SQLite data: $DATABASE_PATH"
echo "Recordings: $RECORDINGS_DIR"

cd "$WEB_DIR"
npm run dev -- --host 127.0.0.1 --port "${MEETFLOW_WEB_PORT:-5173}"
