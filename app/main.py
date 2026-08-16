"""FastAPI application entry point for the Brainvire AI SOW Generator.

Surfaces:
  GET  /                    health check
  POST /api/generate-sow    REST endpoint used by the Streamlit frontend
  POST /chat                Google Chat bot webhook (exposed via ngrok)
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes_chat import router as chat_router
from app.api.routes_sow import router as sow_router
from app.core.config import GEMINI_MODEL, require_keys
from app.services.ngrok_service import start_ngrok, stop_ngrok

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

ENABLE_NGROK = os.getenv("ENABLE_NGROK", "true").lower() != "false"
PORT = int(os.getenv("PORT_API", "8000"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    missing = require_keys()
    if missing:
        # Warn rather than exit: /docs and the health check remain useful, and
        # the failure message at request time names the missing key.
        logger.warning("Missing required environment variables: %s", ", ".join(missing))

    logger.info("Using Gemini model: %s", GEMINI_MODEL)

    if ENABLE_NGROK:
        start_ngrok(port=PORT)
    else:
        logger.info("ENABLE_NGROK=false — running local-only.")

    yield

    stop_ngrok()


app = FastAPI(
    title="Brainvire AI SOW Generator",
    version="2.0.0",
    description=(
        "Generates fact-checked Statements of Work from client meeting "
        "transcripts using a RAG + LangGraph pipeline with a validator agent."
    ),
    lifespan=lifespan,
)

app.include_router(sow_router)
app.include_router(chat_router)


@app.get("/", tags=["health"])
async def health_check():
    return {
        "status": "healthy",
        "service": "SOW Generator API",
        "model": GEMINI_MODEL,
        "ngrok_url": os.getenv("NGROK_URL") or None,
    }
