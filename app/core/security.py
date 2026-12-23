"""HTTP hardening: rate limiter, body-size cap, security headers, safe errors."""

import json
import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded

from app.core import config

logger = logging.getLogger(__name__)


# ── Rate limiting ─────────────────────────────────────────────────────────────

def client_ip(request: Request) -> str:
    """Address used as the rate-limit key.

    X-Forwarded-For is never used: proxies append to it, so its first entry is
    whatever the caller sent.
    """
    if config.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("cf-connecting-ip", "").strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "unknown"


# In-memory storage is enough: the free tier runs a single instance.
limiter = Limiter(key_func=client_ip)


def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Too many requests. Please wait a minute and try again.",
            "code": "rate_limited",
        },
        headers={"Retry-After": "60"},
    )


# ── Errors ────────────────────────────────────────────────────────────────────

def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """A one-line 422 that does not echo the submitted data back."""
    problems = []
    for err in exc.errors()[:5]:
        where = ".".join(str(p) for p in err.get("loc", ()) if p != "body")
        problems.append(f"{where}: {err.get('msg')}" if where else str(err.get("msg")))
    return JSONResponse(
        status_code=422,
        content={"detail": "Invalid request. " + "; ".join(problems), "code": "invalid_request"},
    )


# ── ASGI middleware ───────────────────────────────────────────────────────────

async def _send_json(send, status: int, detail: str, code: str) -> None:
    body = json.dumps({"detail": detail, "code": code}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class BodySizeLimitMiddleware:
    """Refuse oversized bodies before any routing or JSON parsing.

    Counts the bytes actually received, so a missing or false Content-Length
    does not get around it.
    """

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def reject():
            await _send_json(
                send, 413, f"Request body is over the {self.max_bytes // 1024} KB limit.",
                "body_too_large",
            )

        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await reject()

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] != "http.request":  # client went away
                return
            body += message.get("body", b"")
            if len(body) > self.max_bytes:
                return await reject()
            if not message.get("more_body"):
                break

        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)


class SecurityHeadersMiddleware:
    """Add security headers to every response and turn crashes into a bare 500."""

    HEADERS = [
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"no-referrer"),
        (b"strict-transport-security", b"max-age=31536000; includeSubDomains"),
        (b"cache-control", b"no-store"),
    ]
    # The API serves JSON and files only, so nothing needs to load. Swagger UI
    # (off by default) loads scripts from a CDN and would break under this.
    CSP = (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        started = False
        extra = list(self.HEADERS)
        if not scope["path"].startswith(("/docs", "/redoc")):
            extra.append(self.CSP)

        async def send_with_headers(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            logger.exception("Unhandled error on %s", scope["path"])
            if started:
                raise
            await _send_json(
                send_with_headers, 500, "Something went wrong on the server.", "internal_error"
            )
