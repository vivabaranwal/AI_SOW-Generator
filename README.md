# AI SOW Generator — Brainvire

Converts raw client meeting transcripts into structured, **fact-checked** Statements of Work.

Built with **FastAPI**, **LangGraph**, **Google Gemini**, **Pinecone**, and **Streamlit**, with a **Google Chat bot** front-end so engineers can generate a SOW without leaving their chat thread.

---

## What it does

An engineer pastes a client call transcript into Google Chat (or the Streamlit UI). The system retrieves Brainvire's most similar past projects from a vector store, drafts a complete SOW grounded in them, then runs a **separate validator agent** that fact-checks the draft against the original transcript before anything is shown. A SOW containing invented integrations or technologies is flagged and cannot be mistaken for an approved one.

---

## Architecture

```
                    ┌──────────────┐        ┌──────────────────┐
   Google Chat ────►│              │        │                  │
                    │   FastAPI    │───────►│  LangGraph       │
   Streamlit UI ───►│  (ngrok)     │        │  Pipeline        │
                    └──────────────┘        └────────┬─────────┘
                                                     │
                        ┌────────────────────────────┼────────────────────────────┐
                        ▼                            ▼                            ▼
                ┌───────────────┐           ┌───────────────┐           ┌───────────────┐
                │ 1. RETRIEVE   │──────────►│ 2. EXTRACT    │──────────►│ 3. VALIDATE   │
                │               │           │               │           │               │
                │ Embed the     │           │ Gemini drafts │           │ Fact-check the│
                │ transcript,   │           │ the SOW as    │           │ SOW against   │
                │ pull top-2    │           │ structured    │           │ the transcript│
                │ past projects │           │ JSON          │           │ + RAG context │
                │ from Pinecone │           │               │           │               │
                └───────────────┘           └───────────────┘           └───────┬───────┘
                                                                                │
                                                              ┌─────────────────┴────────────────┐
                                                              ▼                                  ▼
                                                    ✅ passed → render            🛑 CRITICAL issue → flag,
                                                                                     do not send to client
```

### The three nodes

| Node | File | Responsibility |
|---|---|---|
| `retrieve_context` | [app/graph/nodes.py](app/graph/nodes.py) | Embeds the transcript and pulls the top-2 most similar past Brainvire projects from Pinecone. Degrades to transcript-only extraction if the vector store is unreachable. |
| `extract_sow` | [app/graph/nodes.py](app/graph/nodes.py) | Gemini drafts the SOW, constrained to the `SOWExtraction` Pydantic schema so the output is always valid structured JSON. |
| `validate_sow` | [app/graph/nodes.py](app/graph/nodes.py) | A second Gemini call audits the draft on four criteria (identity, scope, assumptions, hallucination) and returns typed issues. **The pass/fail verdict is computed in Python, not delegated to the model.** |

### How the validator decides

Each issue carries a severity. The verdict rule is deterministic and lives in code:

- **Any `CRITICAL` issue → `validation_passed = False`.** A critical issue means a claim has no basis in either the transcript or the retrieved past projects.
- **`MINOR` issues alone still pass.** Generic boilerplate is worth flagging but shouldn't block delivery.
- **If the validator itself errors → `validation_skipped = True` and the SOW is marked NOT fact-checked.** It never silently reports success.

That last point is the important one. Tech-stack entries drawn from the retrieved past projects are treated as legitimately grounded even when the transcript never named them, since the SOW is explicitly required to reuse Brainvire's proven stacks.

---

## Setup

### 1. Install

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

### 2. Configure

```bash
copy .env.template .env        # Windows
# cp .env.template .env        # macOS / Linux
```

Fill in the two required keys:

| Variable | Where to get it |
|---|---|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) |
| `PINECONE_API_KEY` | [Pinecone console](https://app.pinecone.io) |

### 3. Seed the vector store

```bash
python -m data.seed
```

Creates the `brainvire-past-projects` index and embeds the project profiles in `data/seed_data/`. Verify it worked:

```bash
python -m scripts.check_retrieval
```

### 4. Run

```bash
python -m scripts.run_api                      # backend  → http://127.0.0.1:8000
streamlit run frontend/frontend.py             # frontend → http://localhost:8501
```

API docs are at `http://127.0.0.1:8000/docs`.

---

## Google Chat bot

Full walkthrough: **[docs/GOOGLE_CHAT_SETUP.md](docs/GOOGLE_CHAT_SETUP.md)**

In short — start the API (ngrok opens automatically and prints your public webhook URL), paste that URL into Google Cloud Console → Google Chat API → Configuration, set `GOOGLE_CHAT_AUDIENCE` to your Project Number, and restart. Then in Chat:

```
/sow Client: We need a Shopify Plus store with a B2B dealer portal
     that syncs inventory with our NetSuite ERP...
```

The bot replies in-thread with a card containing the full SOW and the validator's verdict banner.

> **Security note:** every inbound webhook request is verified against Google's signing certificate. Setting `GOOGLE_CHAT_VERIFY=false` disables that check and lets anyone who discovers your ngrok URL drive the bot — use it only for local testing.

---

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Health check; reports the active model and ngrok URL |
| `POST` | `/api/generate-sow` | Generate a SOW from a transcript (used by the Streamlit UI) |
| `POST` | `/chat` | Google Chat webhook |

**Request**

```json
{ "transcript": "Client: We need a B2B portal integrated with NetSuite..." }
```

**Response**

```json
{
  "status": "success",
  "data": { "project_name": "...", "phases": [], "tech_stack": [] },
  "validation_passed": true,
  "validation_notes": "The SOW is fully grounded in the transcript.",
  "validation_issues": [],
  "validation_skipped": false
}
```

Transcripts must be between 50 and 10,000 characters.

---

## Tests

```bash
python -m pytest tests -q
```

31 tests covering the validator's verdict logic (including a regression test for the silent-failure bug), Chat card rendering, webhook authentication, and API routing. The LLM is mocked throughout, so the suite runs offline and costs nothing.

---

## Project structure

```
aiSOW/
├── app/
│   ├── main.py                     # FastAPI entry point + lifespan
│   ├── api/
│   │   ├── routes_sow.py           # REST endpoint
│   │   └── routes_chat.py          # Google Chat webhook
│   ├── core/
│   │   ├── config.py               # Central env/model configuration
│   │   ├── schema.py               # SOWExtraction + ValidationReport
│   │   └── state.py                # LangGraph state
│   ├── graph/
│   │   ├── nodes.py                # The three pipeline nodes
│   │   └── workflow.py             # Graph wiring
│   └── services/
│       ├── sow_service.py          # Shared pipeline entry point
│       ├── chat_service.py         # Chat cards + JWT verification
│       ├── ngrok_service.py        # Tunnel management
│       ├── retrieval_service.py    # Vector search
│       ├── embedding_service.py    # Cached embeddings client
│       ├── pinecone_service.py     # Cached index handle
│       └── document_service.py     # DOCX / plaintext export
├── frontend/frontend.py            # Streamlit UI
├── data/
│   ├── seed.py                     # Populate Pinecone
│   ├── augment.py                  # Generate synthetic profiles
│   ├── seed_data/                  # Past project corpus
│   └── transcripts/                # Sample transcripts
├── scripts/
│   ├── run_api.py                  # Backend launcher
│   └── check_retrieval.py          # Retrieval diagnostic
├── tests/                          # pytest suite
└── docs/
```

---

## License

See [LICENSE](LICENSE).
