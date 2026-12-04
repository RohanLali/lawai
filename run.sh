#!/usr/bin/env bash
# Starts the Vidhi website and API on http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo "Created .env. Add your GEMINI_API_KEY to it, then run this again."; exit 0; }
uvicorn backend.main:app --reload --port 8000
