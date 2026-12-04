"""Signup, login, logout and session cookies.
Passwords are hashed with scrypt (standard library). The browser only ever holds a random
session token in an httpOnly cookie; the server stores a SHA-256 hash of it.
"""
import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from . import config, db

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "vidhi_session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- password hashing ----------
def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


_DUMMY = hash_password("dummy-password-for-timing")

# ---------- simple login throttle (in memory; use Redis if you run several servers) ----------
_attempts: dict[str, list[float]] = {}


def _throttle(key: str, limit: int = 5, window: int = 600) -> None:
    now = time.time()
    recent = [t for t in _attempts.get(key, []) if now - t < window]
    if len(recent) >= limit:
        raise HTTPException(429, "Too many attempts. Wait a few minutes and try again.")
    _attempts[key] = recent


def _fail(key: str) -> None:
    _attempts.setdefault(key, []).append(time.time())


# ---------- sessions ----------
def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _start_session(response: Response, user_id: int, remember: bool) -> None:
    token = secrets.token_urlsafe(32)
    ttl = config.REMEMBER_DAYS * 86400 if remember else config.SESSION_HOURS * 3600
    with db.connect() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (int(time.time()),))
        c.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?,?,?)",
            (_hash_token(token), user_id, int(time.time()) + ttl),
        )
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="lax", secure=config.COOKIE_SECURE,
        max_age=ttl if remember else None, path="/",
    )


def current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Not signed in")
    with db.connect() as c:
        row = c.execute(
            "SELECT u.id, u.email, u.name, u.role FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_hash_token(token), int(time.time())),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Session expired")
    return dict(row)


def optional_user(request: Request):
    """Used by routes that should require login only when REQUIRE_LOGIN is true."""
    if not config.REQUIRE_LOGIN:
        return None
    return current_user(request)


# ---------- routes ----------
class SignupBody(BaseModel):
    email: str
    password: str
    name: str
    role: str = ""


class LoginBody(BaseModel):
    email: str
    password: str
    remember: bool = False


@router.post("/signup")
def signup(body: SignupBody, response: Response):
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(400, "Enter a valid email address.")
    if not body.name.strip():
        raise HTTPException(400, "Enter your full name.")
    pw = body.password
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise HTTPException(400, "Use a password of at least 8 characters with a letter and a number.")
    with db.connect() as c:
        if c.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists.")
        cur = c.execute(
            "INSERT INTO users (email, name, role, pw_hash, created_at) VALUES (?,?,?,?,?)",
            (email, body.name.strip(), body.role.strip()[:60], hash_password(pw), int(time.time())),
        )
        user_id = cur.lastrowid
    _start_session(response, user_id, remember=False)
    return {"user": {"id": user_id, "email": email, "name": body.name.strip(), "role": body.role.strip()}}


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response):
    email = body.email.strip().lower()
    key = f"{request.client.host if request.client else '?'}|{email}"
    _throttle(key)
    with db.connect() as c:
        row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    ok = verify_password(body.password, row["pw_hash"] if row else _DUMMY)
    if not row or not ok:
        _fail(key)
        raise HTTPException(401, "Email or password is incorrect.")
    _attempts.pop(key, None)
    _start_session(response, row["id"], remember=body.remember)
    return {"user": {"id": row["id"], "email": row["email"], "name": row["name"], "role": row["role"]}}


@router.post("/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with db.connect() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(request: Request):
    return {"user": current_user(request)}
