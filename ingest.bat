@echo off
REM Uploads new or updated books in books/ to the Gemini File Search store
cd /d "%~dp0"
if not exist .venv (
  echo Virtual environment .venv not found. Running setup...
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -q -r requirements.txt
) else (
  call .venv\Scripts\activate
)

python -m backend.ingest_books
pause
