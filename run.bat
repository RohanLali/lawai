@echo off
REM Starts the Vidhi website and API on http://localhost:8000
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
if not exist .env (
  copy .env.example .env
  echo Created .env. Add your GEMINI_API_KEY to it, then run this again.
  exit /b
)
uvicorn backend.main:app --reload --port 8000
