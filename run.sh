#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3.12 -m venv .venv
  ./.venv/bin/pip install --quiet --upgrade pip -r requirements.txt
fi

[ -f .env ] && set -a && . ./.env && set +a

exec ./.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
