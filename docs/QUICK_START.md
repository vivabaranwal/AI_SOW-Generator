# Quick Start

Get the AI SOW Generator running in five commands. For the full explanation of the architecture, see the [main README](../README.md); for the chat bot, see [GOOGLE_CHAT_SETUP.md](GOOGLE_CHAT_SETUP.md).

---

## Prerequisites

- Python 3.10 or newer
- A [Google AI Studio](https://aistudio.google.com/app/apikey) API key
- A [Pinecone](https://app.pinecone.io) API key

---

## 1. Install dependencies

```bash
python -m venv venv
venv\Scripts\activate               # Windows
# source venv/bin/activate          # macOS / Linux

pip install -r requirements-dev.txt
```

## 2. Add your credentials

```bash
copy .env.example .env             # Windows
# cp .env.example .env             # macOS / Linux
```

Open `.env` and fill in:

```ini
GEMINI_API_KEY=your_key_here
PINECONE_API_KEY=your_key_here
```

## 3. Vector store

Nothing to do: the API creates and fills the index on first start. To seed by hand, run `python -m data.seed`; to test retrieval, run `python -m scripts.check_retrieval`.

## 4. Start the backend

```bash
python -m scripts.run_api
```

→ API at `http://127.0.0.1:8000` · status at `/api/status` · interactive docs at `/docs` when `ENABLE_DOCS=true`

## 5. Start the frontend

In a **second terminal**, with the virtual environment activated:

```bash
streamlit run frontend/frontend.py
```

→ UI at `http://localhost:8501`

---

## Verify everything works

Paste one of the bundled sample transcripts into the UI:

```
data/transcripts/transcript_1.txt
```

Or click a **Load sample** button. A SOW should appear in a minute or two, with the validator's verdict at the top.

Run the test suite too — it's fully mocked, so it needs no API keys and makes no network calls:

```bash
python -m pytest tests -q
```

---

## Common issues

| Symptom | Fix |
|---|---|
| `Missing required environment variables` | `GEMINI_API_KEY` or `PINECONE_API_KEY` is empty in `.env` |
| Frontend shows a connection error | The backend isn't running, or the backend URL (sidebar → Advanced) points at the wrong port |
| SOW sections come back sparse | The Pinecone index may be empty — check `/api/status`, or run `python -m data.seed` |
| `No module named app` | Run commands from the project root with the venv activated |
