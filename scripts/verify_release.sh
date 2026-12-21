#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_DIR="$ROOT_DIR/services/api"
WEB_DIR="$ROOT_DIR/apps/web"
API_VENV="${MEETFLOW_API_VENV:-$API_DIR/.venv}"

if [[ ! -x "$API_VENV/bin/python" ]]; then
  echo "Missing backend environment: $API_VENV" >&2
  exit 1
fi

TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/meetflow-release.XXXXXX")"
trap 'rm -rf "$TEMP_DIR"' EXIT

echo "Checking shell scripts"
bash -n "$ROOT_DIR/scripts/start_local.sh" "$ROOT_DIR/scripts/reset_demo.sh" "$ROOT_DIR/scripts/verify_release.sh"

echo "Checking a fresh migration"
(
  cd "$API_DIR"
  MEETFLOW_DATABASE_URL="sqlite:///$TEMP_DIR/meetflow.db" "$API_VENV/bin/alembic" upgrade head
)

echo "Checking backend lint and tests"
(
  cd "$API_DIR"
  "$API_VENV/bin/ruff" check .
  "$API_VENV/bin/pytest" -q
)

echo "Checking frontend type safety and production build"
(
  cd "$WEB_DIR"
  npm run typecheck
  npm run build
)

echo "MeetFlow release checks passed."
