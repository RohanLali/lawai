"""Upload your books and notifications to a Gemini File Search store.

Put PDF/TXT/DOCX/MD files in the books/ folder, then run from the project root:
    python -m backend.ingest_books
Run it again whenever you add files; files already uploaded are skipped.
The first run creates the store and saves FILE_SEARCH_STORE into your .env file.
Use clear file names (e.g. "CGST Act 2017.pdf"): the name is shown in citations.
"""
import json
import re
import sys
import time
from pathlib import Path

from google import genai

from . import config

BOOKS = config.ROOT / "books"
LEDGER = config.ROOT / "data" / "ingested.json"
ENV = config.ROOT / ".env"
EXTS = {".pdf", ".txt", ".docx", ".md"}

if not config.GEMINI_API_KEY:
    sys.exit("GEMINI_API_KEY is missing. Copy .env.example to .env and fill it in.")
client = genai.Client(
    api_key=config.GEMINI_API_KEY,
    http_options={"api_version": config.GEMINI_API_VERSION},
)

store_name = config.FILE_SEARCH_STORE
if not store_name:
    store_name = client.file_search_stores.create(config={"display_name": "vidhi-gst-company-law"}).name
    print("Created store:", store_name)
    text = ENV.read_text() if ENV.exists() else ""
    if re.search(r"^FILE_SEARCH_STORE=.*$", text, re.M):
        text = re.sub(r"^FILE_SEARCH_STORE=.*$", f"FILE_SEARCH_STORE={store_name}", text, flags=re.M)
    else:
        text += f"\nFILE_SEARCH_STORE={store_name}\n"
    ENV.write_text(text)
    print("Saved FILE_SEARCH_STORE to .env")

done = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
files = [p for p in sorted(BOOKS.glob("*")) if p.suffix.lower() in EXTS]
if not files:
    sys.exit(f"No files found in {BOOKS}. Add your books there first.")

for p in files:
    sig = f"{p.stat().st_size}-{int(p.stat().st_mtime)}"
    if done.get(p.name) == sig:
        print("Skipping (already uploaded):", p.name)
        continue
    print("Uploading", p.name, "... (large books can take a few minutes)")
    op = client.file_search_stores.upload_to_file_search_store(
        file=str(p), file_search_store_name=store_name, config={"display_name": p.stem},
    )
    while not op.done:
        time.sleep(5)
        op = client.operations.get(op)
    done[p.name] = sig
    LEDGER.parent.mkdir(exist_ok=True)
    LEDGER.write_text(json.dumps(done, indent=2))
    print("  done")

print("\nAll files uploaded. Start the server with run.sh (Mac/Linux) or run.bat (Windows).")
