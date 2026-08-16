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

pip install -r requirements.txt
```

## 2. Add your credentials

```bash
copy .env.template .env             # Windows
# cp .env.template .env             # macOS / Linux
```

Open `.env` and fill in:

```ini
GEMINI_API_KEY=your_key_here
PINECONE_API_KEY=your_key_here
```

## 3. Seed the vector store

```bash
python -m data.seed
```

Confirm it worked:

```bash
python -m scripts.check_retrieval
```

You should see three matching past projects with similarity scores.

## 4. Start the backend

```bash
python -m scripts.run_api
```

→ API at `http://127.0.0.1:8000` · interactive docs at `/docs`

> Don't add `--reload`. The ngrok tunnel is opened during startup, and a reload tears it down and issues a different public URL. Set `ENABLE_NGROK=false` in `.env` if you only need local access.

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

A generated SOW should appear within a few seconds, led by a green **Validated** banner.

Run the test suite too — it's fully mocked, so it needs no API keys and makes no network calls:

```bash
python -m pytest tests -q
```

---

## Common issues

| Symptom | Fix |
|---|---|
| `Missing required environment variables` | `GEMINI_API_KEY` or `PINECONE_API_KEY` is empty in `.env` |
| Frontend shows a connection error | The backend isn't running, or `BACKEND_API_URL` points at the wrong port |
| SOW sections come back sparse | The Pinecone index is empty — run `python -m data.seed` |
| `No module named app` | Run commands from the project root with the venv activated |
