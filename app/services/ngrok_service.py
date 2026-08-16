"""ngrok tunnel management.

Google Chat can only deliver webhooks to a public HTTPS URL, so the local
FastAPI server is exposed through an ngrok tunnel. The resulting URL is written
back to .env so the frontend and the Chat bot configuration can pick it up
without restarting anything.
"""

from __future__ import annotations

import logging
import os
import re

logger = logging.getLogger(__name__)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENV_PATH = os.path.join(ROOT_DIR, ".env")


def write_env_key(key: str, value: str, env_path: str = ENV_PATH) -> None:
    """Update or insert key=value in the project-root .env file."""
    try:
        content = ""
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as fh:
                content = fh.read()

        pattern = rf"^{re.escape(key)}\s*=.*$"
        new_line = f"{key}={value}"

        if re.search(pattern, content, flags=re.MULTILINE):
            content = re.sub(pattern, new_line, content, flags=re.MULTILINE)
        else:
            if content and not content.endswith("\n"):
                content += "\n"
            content += new_line + "\n"

        with open(env_path, "w", encoding="utf-8") as fh:
            fh.write(content)

    except OSError as exc:
        logger.warning("Could not update .env with %s: %s", key, exc)


def start_ngrok(port: int = 8000) -> str | None:
    """Open a public ngrok tunnel on *port* and return the HTTPS URL.

    Returns None (without raising) if pyngrok is missing or the tunnel cannot be
    established, so the server still starts for local-only use.
    """
    try:
        from pyngrok import conf, ngrok
    except ImportError:
        logger.warning("pyngrok not installed — skipping ngrok tunnel.")
        return None

    try:
        ngrok_token = os.getenv("NGROK_AUTH_TOKEN")
        if ngrok_token:
            conf.get_default().auth_token = ngrok_token
        else:
            logger.warning(
                "NGROK_AUTH_TOKEN not set — the tunnel may be rate limited or refused."
            )

        tunnel = ngrok.connect(port, "http")
        public_url = str(tunnel.public_url)

        if public_url.startswith("http://"):
            public_url = public_url.replace("http://", "https://", 1)

        write_env_key("NGROK_URL", public_url)

        banner = "\n" + "=" * 68
        logger.info(
            "%s\n  ngrok tunnel is live"
            "\n  Public URL     : %s"
            "\n  Local URL      : http://127.0.0.1:%s"
            "\n  Chat webhook   : %s/chat"
            "\n  Paste the Chat webhook URL into Google Cloud Console →"
            "\n  Google Chat API → Configuration → Connection settings → HTTP endpoint URL"
            "\n%s",
            banner,
            public_url,
            port,
            public_url,
            "=" * 68,
        )

        return public_url

    except Exception as exc:
        logger.warning("Could not start ngrok tunnel: %s", exc)
        return None


def stop_ngrok() -> None:
    """Close all tunnels on shutdown."""
    try:
        from pyngrok import ngrok

        ngrok.kill()
    except Exception:
        pass
