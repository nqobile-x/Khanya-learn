"""Puts the application together."""

from __future__ import annotations

import logging
import mimetypes

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm.exc import ObjectDeletedError, StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from khanya import accounts, classes, coursework, learning, tutoring
from khanya.config import settings
from khanya.security import PYODIDE_PREFIX, Protect
from khanya.web import STATIC, Db, NeedsSignIn, go, page, sign_in_address

log = logging.getLogger("khanya")

# Windows can have these mapped to text/plain, and browsers then refuse to run them.
for kind, ending in (
    ("text/javascript", ".js"),
    ("text/javascript", ".mjs"),
    ("application/wasm", ".wasm"),
    ("font/woff2", ".woff2"),
):
    mimetypes.add_type(kind, ending)


class Assets(StaticFiles):
    async def get_response(self, path, scope):
        if path.endswith(".gz"):
            raise HTTPException(404)
        squeezed = path.startswith("pyodide") and any(k == b"accept-encoding" and b"gzip" in v for k, v in scope["headers"])
        smaller = await super().get_response(f"{path}.gz", scope) if squeezed and (STATIC / f"{path}.gz").is_file() else None
        response = smaller or await super().get_response(path, scope)
        if smaller:  # Python's engine is 9.6 MB, or 3.5 MB like this
            response.headers["Content-Encoding"] = "gzip"
            response.headers["Content-Type"] = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.startswith("pyodide"):
            response.headers["Vary"] = "Accept-Encoding"
        if response.status_code == 200:
            forever = b"v=" in scope["query_string"] or scope["path"].startswith(PYODIDE_PREFIX)
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if forever else "no-cache"
        return response


def create_app() -> FastAPI:
    config = settings()
    app = FastAPI(title="Khanya Learn", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(config.hosts), www_redirect=False)
    app.add_middleware(Protect)
    app.mount("/static", Assets(directory=STATIC), name="static")
    for module in (accounts, learning, tutoring, classes, coursework):
        app.include_router(module.router)

    @app.get("/health")
    def health(db: Db) -> dict:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.exception_handler(NeedsSignIn)
    async def needs_sign_in(request: Request, _exc: NeedsSignIn):
        if _wants_json(request):
            return JSONResponse({"detail": "You've been signed out. Sign in again to carry on."}, 401)
        return go(sign_in_address(request))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: HTTPException):
        detail = exc.detail if exc.status_code in (409, 413, 422, 429) and isinstance(exc.detail, str) else ""
        return _error(request, exc.status_code, detail)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, _exc: RequestValidationError):
        return _error(request, 422, "Something in that form wasn't filled in the way we expected. Check it and try again.")

    @app.exception_handler(StaleDataError)
    @app.exception_handler(ObjectDeletedError)
    async def gone(request: Request, _exc: Exception):  # deleted in another tab between our look and our change
        return _error(request, 404, "")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, _exc: Exception):
        return _error(request, 500, "")  # Starlette logs the traceback; the visitor never sees it

    return app


def _wants_json(request: Request) -> bool:
    return request.headers.get("content-type", "").startswith("application/json")


def _error(request: Request, status: int, detail: str):
    message = detail or {
        404: "There's nothing at this address.",
        405: "There's nothing at this address.",
    }.get(status, "Something went wrong on our side. Try again in a moment.")
    if _wants_json(request):
        return JSONResponse({"detail": message}, status)
    return page(request, "error.html", status, message=message, status_code=status)
