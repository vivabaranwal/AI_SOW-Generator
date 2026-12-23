"""Which Gemini model is in use, and whether the API key can see it."""

import logging

from app.core import config

logger = logging.getLogger(__name__)

_active_model = config.GEMINI_MODEL
# None until checked, or when the check could not run.
_model_listed: bool | None = None


def active_model() -> str:
    return _active_model


def model_listed() -> bool | None:
    return _model_listed


def is_model_not_found(exc: Exception) -> bool:
    text = str(exc)
    return "NOT_FOUND" in text and "model" in text.lower()


def switch_to_fallback() -> bool:
    """Move to the fallback model. False if it is already in use or unset."""
    global _active_model
    fallback = config.GEMINI_FALLBACK_MODEL
    if not fallback or _active_model == fallback:
        return False
    logger.warning(
        "Gemini model '%s' was not found; switching to fallback '%s'. "
        "Set GEMINI_MODEL to choose another.", _active_model, fallback,
    )
    _active_model = fallback
    return True


def _list_models() -> list[str]:
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    return sorted(
        m.name.removeprefix("models/")
        for m in client.models.list()
        if m.name and "generateContent" in (m.supported_actions or [])
    )


def check_model() -> None:
    """Warn, naming the alternatives, when GEMINI_MODEL is not offered."""
    global _model_listed
    if not config.GEMINI_API_KEY:
        return
    try:
        names = _list_models()
    except Exception as exc:
        logger.warning("Could not list Gemini models (%s); check GEMINI_API_KEY.", type(exc).__name__)
        return

    _model_listed = config.GEMINI_MODEL.removeprefix("models/") in names
    if _model_listed:
        logger.info("Gemini model '%s' is available.", config.GEMINI_MODEL)
    else:
        logger.warning(
            "Gemini model '%s' is not offered to this API key. Set GEMINI_MODEL to one of: %s",
            config.GEMINI_MODEL, ", ".join(names) or "(none)",
        )
