"""Start the FastAPI backend (and the ngrok tunnel, unless disabled).

    python -m scripts.run_api
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import uvicorn

if __name__ == "__main__":
    # reload defaults to off: the ngrok tunnel is opened in the lifespan hook,
    # and a reload would tear it down and mint a new public URL.
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST_API", "127.0.0.1"),
        port=int(os.getenv("PORT_API", "8000")),
        reload=os.getenv("API_RELOAD", "false").lower() == "true",
    )
