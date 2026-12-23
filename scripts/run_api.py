"""Start the FastAPI backend locally.

    python -m scripts.run_api
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import uvicorn

from app.core.config import HOST, PORT, env_flag

if __name__ == "__main__":
    # reload defaults to off: with ENABLE_NGROK=true a reload would tear down the
    # tunnel and mint a new public URL.
    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=env_flag("API_RELOAD", False))
