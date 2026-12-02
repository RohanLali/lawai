# Vidhi: GST and Company Law Assistant

A chat website that answers GST and Companies Act questions from your books, using the Gemini API.
Users sign in, ask questions, and see answers with clickable source citations.

## How it works

```
Browser (frontend/)  -->  FastAPI (backend/)  -->  Gemini API + File Search store (your books)
   login.html                auth + chat             retrieves passages, writes the answer
   index.html                SQLite: users, sessions, feedback
```

## Folder structure

```
vidhi/
├── backend/
│   ├── main.py          API: /api/chat, /api/feedback, /api/health, serves the website
│   ├── auth.py          signup, login, logout, session cookie
│   ├── db.py            SQLite tables
│   ├── config.py        settings from .env
│   └── ingest_books.py  uploads your books to Gemini File Search
├── frontend/
│   ├── index.html       chat page
│   └── login.html       sign in / create account
├── books/               PUT YOUR BOOKS HERE
├── data/                database is created here (vidhi.db)
├── .env.example         copy to .env and fill in
├── requirements.txt
├── run.sh / run.bat     one-command start (Mac, Linux / Windows)
└── Dockerfile
```

## Setup (about 10 minutes)

Requires Python 3.10 or newer.

1. **Get a Gemini API key** from Google AI Studio (aistudio.google.com).
2. **Create your settings file.** Copy `.env.example` to `.env` (it starts with a dot, so it may be hidden; run.sh and run.bat create it for you) and paste your key after `GEMINI_API_KEY=`.
3. **Add your books** to the `books/` folder (PDF, TXT, DOCX or MD). Name files clearly, like `CGST Act 2017.pdf`, because the name appears in citations.
4. **Install and upload the books.** In a terminal in this folder:
   ```
   python -m venv .venv
   source .venv/bin/activate        (Windows: .venv\Scripts\activate)
   pip install -r requirements.txt
   python -m backend.ingest_books
   ```
   This creates a File Search store and saves its name into `.env` automatically. Re-run it whenever you add files.
5. **Start the site:** `./run.sh` (Mac/Linux) or `run.bat` (Windows). Or run `uvicorn backend.main:app --reload --port 8000`.
6. Open **http://localhost:8000**, create an account, and ask a question.

To check the setup, open http://localhost:8000/api/health. It should show `"gemini_configured": true`.

## Settings (.env)

| Setting | Meaning |
|---|---|
| GEMINI_API_KEY | Your Google AI key. Keep it private. Never put it in the frontend. |
| GEMINI_MODEL | Model name. Check ai.google.dev for current names if this one stops working. |
| FILE_SEARCH_STORE | Set automatically by the ingest script. |
| COOKIE_SECURE | Set `true` when the site runs on HTTPS. |
| REQUIRE_LOGIN | `false` lets you test without signing in. |
| ALLOWED_ORIGINS | Only needed if the website is on a different domain than the API. |

## Troubleshooting

- **"The AI is not configured yet"**: the key or store name is missing in `.env`. Run the ingest step.
- **Answers have no [1] markers or source panel**: Gemini returned no source data for that answer. The model may be answering from general knowledge; check that the books are uploaded.
- **Model not found error**: change GEMINI_MODEL to a current model name.
- **Page keeps going back to login**: your session expired, or the cookie is blocked. Use `http://localhost:8000`, not a file opened from disk.
- **Opening index.html directly from disk** only shows demo mode. Always use the server address.

## Before you launch publicly

- Run on HTTPS and set `COOKIE_SECURE=true`.
- Confirm your book licenses allow uploading to Google, and review Google's data terms for the paid tier.
- Test with 100 to 200 questions checked by a CA or lawyer, and fix the books or prompt (in `backend/main.py`) where answers are wrong.
- Keep adding new GST notifications and circulars to `books/` and re-run the ingest script.
- Add password reset by email, regular database backups, and a privacy policy (India's DPDP Act).
- Chat history is stored only in each user's browser. Feedback ratings are stored in the database.
- For many users, move from SQLite to PostgreSQL and the login throttle from memory to Redis.

## Docker (optional)

```
docker build -t vidhi .
docker run -p 8000:8000 --env-file .env -v $(pwd)/data:/app/data vidhi
```
The database lives in `data/`, so mount it as shown or users will be lost when the container is rebuilt.
"# lawai" 
