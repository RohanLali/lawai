"""Vidhi backend: login + Gemini File Search over your books.
Run from the project root:  uvicorn backend.main:app --reload --port 8000
"""
import logging
import time
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import auth, config, db

logger = logging.getLogger("vidhi")

SYSTEM = """You are Vidhi, an assistant for Indian GST law and corporate (company) law.
Rules:
1. Answer only from the retrieved material. If it does not cover the question, say so plainly and do not guess.
2. Name the section, rule, form or notification number whenever the material gives one.
3. Use plain language. Use short bullet points for steps or conditions.
4. If a provision may have been amended, tell the user to check the latest notification.
5. Politely decline questions outside GST, company law and closely related compliance.
6. You give guidance, not professional advice."""


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    yield


app = FastAPI(title="Vidhi API", lifespan=lifespan)
if config.ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS, allow_credentials=True,
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )
app.include_router(auth.router)

_client = None


def gemini():
    """Create the Gemini client on first use, so login works before Gemini is configured."""
    global _client
    if not config.GEMINI_API_KEY or not config.FILE_SEARCH_STORE:
        raise HTTPException(
            503, "The AI is not configured yet. Set GEMINI_API_KEY and FILE_SEARCH_STORE in .env (see README)."
        )
    if _client is None:
        from google import genai
        _client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options={"api_version": config.GEMINI_API_VERSION},
        )
    return _client


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]


class Feedback(BaseModel):
    chat: str
    index: int
    rating: str | None = None


def to_contents(messages: list[Message]):
    from google.genai import types
    sliced = [m for m in messages[-10:] if m.content and m.content.strip()]
    # Gemini requires the conversation to start with a user message
    while sliced and sliced[0].role != "user":
        sliced = sliced[1:]
    if not sliced and messages:
        sliced = [m for m in messages if m.role == "user"][-1:]
    return [
        types.Content(role="user" if m.role == "user" else "model", parts=[types.Part.from_text(text=m.content)])
        for m in sliced
    ]


def add_citations(resp) -> tuple[str, list[dict]]:
    """Turn Gemini grounding metadata into [1][2] markers plus the citations list the website shows."""
    text = ""
    try:
        text = resp.text or ""
    except Exception:
        text = ""

    cand = resp.candidates[0] if getattr(resp, "candidates", None) else None
    gm = getattr(cand, "grounding_metadata", None)
    chunks = (getattr(gm, "grounding_chunks", None) or []) if gm else []
    supports = (getattr(gm, "grounding_supports", None) or []) if gm else []

    cites = []
    for i, ch in enumerate(chunks):
        rc = getattr(ch, "retrieved_context", None)
        cites.append({
            "id": i + 1,
            "title": getattr(rc, "title", None) or getattr(rc, "document_name", None) or "Source document",
            "ref": str(getattr(rc, "page_number", "") or ""),
            "excerpt": (getattr(rc, "text", None) or "")[:700],
            "date": "",
        })

    raw = text.encode("utf-8")  # segment offsets are byte positions
    valid_supports = [
        s for s in supports
        if getattr(s, "segment", None) and getattr(s.segment, "end_index", None) is not None
    ]
    for s in sorted(valid_supports, key=lambda s: s.segment.end_index, reverse=True):
        ids = sorted({i + 1 for i in (getattr(s, "grounding_chunk_indices", None) or [])})
        if not ids:
            continue
        marker = "".join(f"[{i}]" for i in ids).encode("utf-8")
        pos = min(s.segment.end_index, len(raw))
        raw = raw[:pos] + marker + raw[pos:]
    return raw.decode("utf-8", errors="replace"), cites


@app.post("/api/chat")
def chat(req: ChatRequest, user=Depends(auth.optional_user)):
    if not req.messages:
        raise HTTPException(400, "No messages")
    client = gemini()
    from google.genai import types
    try:
        resp = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=to_contents(req.messages),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM,
                temperature=0.2,
                tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[config.FILE_SEARCH_STORE]))],
            ),
        )
    except Exception as e:
        logger.exception("The AI service failed: %s", e)
        raise HTTPException(502, f"The AI service failed: {e}")
    answer, citations = add_citations(resp)
    return {"answer": answer, "citations": citations, "asOf": date.today().isoformat()}


@app.post("/api/feedback")
def feedback(fb: Feedback, user=Depends(auth.optional_user)):
    with db.connect() as c:
        c.execute(
            "INSERT INTO feedback (user_id, chat_id, msg_index, rating, created_at) VALUES (?,?,?,?,?)",
            (user["id"] if user else None, fb.chat[:40], fb.index, fb.rating, int(time.time())),
        )
    return {"ok": True}


@app.get("/api/health")
def health():
    return {"ok": True, "gemini_configured": bool(config.GEMINI_API_KEY and config.FILE_SEARCH_STORE)}


# Serve the website (must stay last so it does not shadow the API routes)
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="site")
