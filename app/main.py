"""FastAPI application entry point for the Brainvire AI SOW Generator.

Surfaces:
  GET  /, /health           health check
  GET  /api/status          model, keys, index and seeding state
  POST /api/generate-sow    REST endpoint used by the Streamlit frontend
  POST /api/sow-docx        render a SOW as a Word document
  POST /chat                Google Chat bot webhook (404 unless CHAT_BOT_ENABLED)
"""

from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded

from app.api.routes_chat import router as chat_router
from app.api.routes_sow import router as sow_router
from app.api.routes_status import router as status_router
from app.core import config
from app.core.security import (
    BodySizeLimitMiddleware,
    SecurityHeadersMiddleware,
    limiter,
    rate_limit_handler,
    validation_error_handler,
)
from app.services.model_service import active_model, check_model
from app.services.seed_service import auto_seed

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _startup_checks() -> None:
    check_model()
    auto_seed()


@asynccontextmanager
async def lifespan(app: FastAPI):
    missing = config.require_keys()
    if missing:
        # Warn rather than exit: a crash loop would hide the reason, while the
        # health check, /api/status and the UI all name the missing key.
        logger.warning("Missing required environment variables: %s", ", ".join(missing))

    logger.info("Using Gemini model: %s", config.GEMINI_MODEL)

    # In the background, so the port opens at once and the host's health check
    # passes while Pinecone creates the index.
    threading.Thread(target=_startup_checks, name="startup-checks", daemon=True).start()

    if config.ENABLE_NGROK:
        from app.services.ngrok_service import start_ngrok, stop_ngrok

        start_ngrok(port=config.PORT)
        yield
        stop_ngrok()
    else:
        yield


app = FastAPI(
    title="Brainvire AI SOW Generator",
    version="2.1.0",
    description=(
        "Generates fact-checked Statements of Work from client meeting "
        "transcripts using a RAG + LangGraph pipeline with a validator agent."
    ),
    lifespan=lifespan,
    docs_url="/docs" if config.ENABLE_DOCS else None,
    redoc_url="/redoc" if config.ENABLE_DOCS else None,
    openapi_url="/openapi.json" if config.ENABLE_DOCS else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

# Last added runs first: headers wrap everything, then CORS, then the size cap.
app.add_middleware(BodySizeLimitMiddleware, max_bytes=config.MAX_BODY_BYTES)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(sow_router)
app.include_router(status_router)
app.include_router(chat_router)


@app.get("/", tags=["health"])
@app.get("/health", tags=["health"])
async def health_check():
    missing = config.require_keys()
    return {
        "status": "healthy",
        "service": "SOW Generator API",
        "model": active_model(),
        "configured": not missing,
        "message": f"Missing environment variables: {', '.join(missing)}" if missing else "Ready",
    }
