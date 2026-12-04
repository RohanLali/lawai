"""All settings come from environment variables (or the .env file in the project root)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")  # check ai.google.dev for current names
GEMINI_API_VERSION = os.getenv("GEMINI_API_VERSION", "v1beta")
FILE_SEARCH_STORE = os.getenv("FILE_SEARCH_STORE", "")

# Comma-separated origins allowed to call the API from another domain. Leave empty when the
# backend serves the website itself (the default).
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]

# Set COOKIE_SECURE=true once the site runs on HTTPS.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
REQUIRE_LOGIN = os.getenv("REQUIRE_LOGIN", "true").lower() == "true"
SESSION_HOURS = int(os.getenv("SESSION_HOURS", "12"))
REMEMBER_DAYS = int(os.getenv("REMEMBER_DAYS", "30"))
DB_PATH = Path(os.getenv("DB_PATH", str(ROOT / "data" / "vidhi.db")))
FRONTEND_DIR = ROOT / "frontend"
