#!/usr/bin/env bash

set -euo pipefail

if [[ "${1:-}" != "--yes" ]]; then
  echo "This removes the default local MeetFlow database and recordings."
  echo "Run again with --yes to confirm: ./scripts/reset_demo.sh --yes"
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATABASE_PATH="${MEETFLOW_DATABASE_PATH:-$ROOT_DIR/services/api/data/meetflow.db}"
RECORDINGS_DIR="${MEETFLOW_RECORDINGS_DIR:-$ROOT_DIR/services/api/data/recordings}"

rm -f "$DATABASE_PATH"
rm -rf "$RECORDINGS_DIR"
echo "Removed local demo data:"
echo "  database: $DATABASE_PATH"
echo "  recordings: $RECORDINGS_DIR"
echo "Run ./scripts/start_local.sh to recreate the seeded synthetic demo."
