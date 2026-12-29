"""Shared pieces for page routes: templates, the signed-in user, and small helpers."""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape
from sqlalchemy.orm import Session

from khanya import progress
from khanya.catalog import TRACKS
from khanya.config import settings
from khanya.db import get_db
from khanya.models import User
from khanya.security import session_user

HERE = Path(__file__).parent
STATIC = HERE / "static"
PYODIDE_VERSION = "314.0.8"

templates = Jinja2Templates(directory=HERE / "templates")


@lru_cache
def _fingerprint(path: str) -> str:
    return hashlib.sha256((STATIC / path).read_bytes()).hexdigest()[:12]


def static_url(path: str) -> str:
    """The address changes when the file does, so browsers can keep it for a year and never go stale."""
    if settings().development:
        return f"/static/{path}"
    return f"/static/{path}?v={_fingerprint(path)}"


def ticks(text: str) -> Markup:
    """`code` in plain text becomes <code>. Everything is escaped first."""
    return Markup(re.sub(r"`([^`]+)`", r"<code>\1</code>", str(escape(text))))  # noqa: S704 - escaped on this line


def prose(text: str) -> Markup:
    """The same, for longer text: an empty line starts a new paragraph."""
    parts = [str(ticks(p)).replace("\n", "<br>") for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    return Markup("".join(f"<p>{p}</p>" for p in parts))  # noqa: S704 - ticks() escaped it


templates.env.globals.update(static_url=static_url, TRACKS=TRACKS, pyodide_version=PYODIDE_VERSION)
templates.env.filters.update(ticks=ticks, prose=prose, short_date=progress.short_date)

Db = Annotated[Session, Depends(get_db)]


def optional_user(request: Request, db: Db) -> User | None:
    user = session_user(db, request)
    request.state.user = user
    return user


class NeedsSignIn(Exception):
    pass


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise NeedsSignIn
    return user


def facilitator(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "facilitator":
        raise HTTPException(404)
    return user


MaybeUser = Annotated[User | None, Depends(optional_user)]
SignedIn = Annotated[User, Depends(current_user)]
Facilitator = Annotated[User, Depends(facilitator)]


def page(request: Request, name: str, status: int = 200, **context) -> HTMLResponse:
    context.setdefault("user", getattr(request.state, "user", None))
    return templates.TemplateResponse(request, name, context, status_code=status)


def go(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


def sign_in_address(request: Request) -> str:
    path = request.url.path
    return "/signin" if request.method != "GET" or path == "/" else f"/signin?next={quote(path)}"


def safe_next(target: str) -> str:
    """Only a plain path on this site. Anything else could send someone to a look-alike after signing in."""
    return target if re.fullmatch(r"/(?:[a-z0-9][a-z0-9\-]*(?:/[a-z0-9][a-z0-9\-]*)*)?", target) else "/"
