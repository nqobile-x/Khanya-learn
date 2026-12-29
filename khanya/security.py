"""Passwords, sessions, rate limits and the HTTP protections every response gets."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
import threading
from datetime import timedelta
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from khanya.config import settings
from khanya.models import LoginSession, User, now
from khanya.tutor.challenges import RateLimiter

log = logging.getLogger("khanya.security")

# ── passwords ────────────────────────────────────────────────────────────────

MIN_PASSWORD, MAX_PASSWORD = 12, 128
_hasher = PasswordHasher()  # Argon2id; the algorithm and its settings are stored inside every hash, so they can change later
_hash_slots = threading.BoundedSemaphore(4)  # each hash takes 64 MB, so a burst of sign-ins must queue, not exhaust memory
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))
_COMMON = {
    "123456789012",
    "1234567890123",
    "12345678901234",
    "123456789123",
    "111111111111",
    "000000000000",
    "qwertyuiop12",
    "qwertyuiop123",
    "password1234",
    "password12345",
    "passwordpassword",
    "iloveyou1234",
    "1q2w3e4r5t6y",
    "administrator",
    "letmein12345",
    "welcome12345",
    "johannesburg",
    "southafrica1",
    "southafrica123",
    "kaizerchiefs",
    "orlandopirates",
    "khanyalearn1",
    "khanyalearn123",
    "learnbright12",
    "abcdefghijkl",
    "abcdefghijklm",
    "qwerty123456",
    "abc123456789",
}


def password_problem(password: str, username: str) -> str | None:
    if len(password) < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters. A few unrelated words work well."
    if len(password) > MAX_PASSWORD:
        return f"Use at most {MAX_PASSWORD} characters."
    lowered = password.lower()
    if lowered in _COMMON or len(set(lowered)) < 5:
        return "That password is easy to guess. Try a few unrelated words."
    if username and username.lower() in lowered:
        return "Leave your username out of your password."
    return None


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(user: User | None, password: str) -> bool:
    """Does the same work for unknown usernames, so timing doesn't reveal who has an account."""
    stored = user.password_hash if user else _DUMMY_HASH
    if len(password) > MAX_PASSWORD:
        return False
    try:
        with _hash_slots:
            _hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False
    if user is None:
        return False
    if _hasher.check_needs_rehash(stored):
        user.password_hash = hash_password(password)
    return True


def digest(secret: str) -> str:
    """For long random secrets only (session tokens, recovery codes). Passwords use Argon2id."""
    return hashlib.sha256(secret.encode()).hexdigest()


_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I/L to misread


def random_code(length: int) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def new_recovery_code() -> str:
    """25 characters from 31 is about 123 bits, shown once in groups of five."""
    raw = random_code(25)
    return "-".join(raw[i : i + 5] for i in range(0, 25, 5))


def normal_code(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def check_recovery(user: User | None, code: str) -> bool:
    return hmac.compare_digest(user.recovery_hash if user else "0" * 64, digest(normal_code(code)))


# ── sessions ─────────────────────────────────────────────────────────────────

IDLE = timedelta(days=3)
ABSOLUTE = timedelta(days=14)
_TOUCH_EVERY = timedelta(minutes=5)


def start_session(db: Session, response: Response, user: User) -> None:
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id, LoginSession.created_at < now() - ABSOLUTE))
    db.add(LoginSession(token_hash=digest(token), user_id=user.id))
    response.set_cookie(
        settings().cookie_name,
        token,
        max_age=int(ABSOLUTE.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=not settings().development,
    )


def end_session(db: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(settings().cookie_name)
    if token:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(token)))
    clear_cookie(response)


def clear_cookie(response: Response) -> None:
    response.delete_cookie(settings().cookie_name, path="/", httponly=True, samesite="lax", secure=not settings().development)


def end_all_sessions(db: Session, user: User) -> None:
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))


def session_user(db: Session, request: Request) -> User | None:
    token = request.cookies.get(settings().cookie_name)
    if not token:
        return None
    row = db.get(LoginSession, digest(token))
    if row is None:
        return None
    current = now()
    if current - row.created_at > ABSOLUTE or current - row.last_seen_at > IDLE:
        db.delete(row)
        db.commit()
        return None
    user = db.get(User, row.user_id)
    if user and current - row.last_seen_at > _TOUCH_EVERY:
        row.last_seen_at = user.last_active_at = current
        db.commit()
    return user


# ── rate limits ──────────────────────────────────────────────────────────────
# Kept in memory, so they are per server process. See SECURITY.md.

LIMITS: dict[str, RateLimiter] = {
    "auth-ip": RateLimiter(limit=60, window=300),  # a whole lab can share one address
    "auth-user": RateLimiter(limit=10, window=900),
    "signup-ip": RateLimiter(limit=40, window=3600),
    "join": RateLimiter(limit=10, window=600),
    "tutor": RateLimiter(limit=20, window=60),
    "study": RateLimiter(limit=15, window=60),
    "practice": RateLimiter(limit=90, window=60),
    "write": RateLimiter(limit=60, window=60),
}


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def limit(name: str, key: str) -> None:
    if not LIMITS[name].allow(key):
        log.warning("rate limit hit: %s", name)
        raise HTTPException(429, "That's a lot of tries in a short time. Wait a few minutes, then try again.")


# ── HTTP protections ─────────────────────────────────────────────────────────

MAX_BODY = 64 * 1024
WORKER_PATH = "/static/js/python-worker.mjs"
PYODIDE_PREFIX = "/static/pyodide/"

_PAGE_CSP = "; ".join(
    (
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "worker-src 'self'",
        "manifest-src 'self'",
        "form-action 'self'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "require-trusted-types-for 'script'",
        "trusted-types khanya",
    )
)


def _worker_csp(host: str) -> str:
    """Learner code runs in this worker. It may load Python and nothing else, so code that someone was
    told to paste cannot call this site as them or send anything to another site."""
    return f"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src {host}{PYODIDE_PREFIX}"


class Protect:
    """Runs before everything: refuses cross-site writes and oversized bodies, then adds security headers."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        path, host = scope["path"], headers.get("host", "")

        async def send_protected(message):
            if message["type"] == "http.response.start":
                message["headers"] = _with_headers(message["headers"], path, host)
            await send(message)

        refusal = _refusal(scope["method"], headers)
        if refusal:
            status, text = refusal
            log.warning("refused %s %s: %s", scope["method"], path, text)
            return await _plain(send_protected, status, text)

        seen = 0

        async def limited_receive():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY:  # Content-Length can be missing or wrong
                raise HTTPException(413, "That's too much text to send at once.")
            return message

        await self.app(scope, limited_receive, send_protected)


def _refusal(method: str, headers: dict[str, str]) -> tuple[int, str] | None:
    if method in ("GET", "HEAD", "OPTIONS"):
        return None
    site, origin = headers.get("sec-fetch-site"), headers.get("origin")
    if site is not None:
        same_site = site == "same-origin"
    else:  # older browsers and tools: fall back to comparing Origin with Host
        same_site = origin is not None and urlsplit(origin).netloc.lower() == headers.get("host", "").lower()
    if not same_site:
        return 403, "This request didn't come from this site, so it was refused."
    length = headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY:
        return 413, "That's too much text to send at once."
    return None


def _with_headers(existing, path: str, host: str):
    kept = {k.lower() for k, _ in existing}
    added = {
        "content-security-policy": _worker_csp(host) if path == WORKER_PATH else _PAGE_CSP,
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "referrer-policy": "same-origin",
        "cross-origin-opener-policy": "same-origin",
        "cross-origin-resource-policy": "same-origin",
        "permissions-policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
        "cache-control": "no-store",
    }
    if not settings().development:
        added["strict-transport-security"] = "max-age=31536000; includeSubDomains"
    return [*existing, *((k.encode(), v.encode("latin-1", "replace")) for k, v in added.items() if k.encode() not in kept)]


async def _plain(send, status: int, text: str) -> None:
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"text/plain; charset=utf-8")]})
    await send({"type": "http.response.body", "body": text.encode()})
