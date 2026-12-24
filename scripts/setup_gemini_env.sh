#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${MEETFLOW_ENV_FILE:-$ROOT_DIR/.env}"

if [[ -e "$ENV_FILE" ]]; then
  echo "Refusing to overwrite existing file: $ENV_FILE" >&2
  echo "Choose another path with MEETFLOW_ENV_FILE or edit it manually." >&2
  exit 1
fi

cat > "$ENV_FILE" <<'EOF'
# Local MeetFlow configuration. This file is ignored by Git.
MEETFLOW_MODEL_PROVIDER=fixture
MEETFLOW_ALLOW_REMOTE_INFERENCE=false

# Add your Gemini key only when you explicitly enable the Gemini provider.
GOOGLE_API_KEY=REPLACE_WITH_YOUR_GOOGLE_GEMINI_API_KEY
MEETFLOW_GEMINI_MODEL=gemini-3.5-flash-lite
MEETFLOW_GEMINI_TRANSCRIPTION_MODEL=gemini-transcribe-1
# MEETFLOW_MODEL_PROVIDER=gemini
# MEETFLOW_ALLOW_REMOTE_INFERENCE=true
EOF

chmod 600 "$ENV_FILE"
echo "Created $ENV_FILE with placeholders only."
echo "Do not commit this file or expose GOOGLE_API_KEY to the frontend."
