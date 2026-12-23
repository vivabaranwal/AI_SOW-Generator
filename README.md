# AI SOW Generator — Brainvire

**Live demo:** LIVE_URL (the first visit can take up to a minute while the free server wakes up)

Turns a client meeting transcript into a structured Statement of Work, then **fact-checks** it against the transcript before you see it.

Built with **FastAPI**, **LangGraph**, **Google Gemini**, **Pinecone** and **Streamlit**. To put it online for free, follow **[DEPLOY.md](DEPLOY.md)**.

---

## Features

- **Drafts a full SOW** from a transcript of 50 to 10,000 characters: background, phases, workstreams, assumptions, dependencies, risks, team and exclusions.
- **Reuses past projects.** The two most similar project profiles are pulled from Pinecone and given to the model. The bundled profiles are short sample entries, not real project documents.
- **Checks its own draft.** A second Gemini call looks for claims found in neither the transcript nor those projects. The page then shows *passed*, *flagged* with each issue, or *not fact-checked*. It is an AI check, so read the SOW before sending it.
- **Exports** to Word (.docx), plain text and JSON. Payment, warranty and acceptance clauses are fixed text, never written by the model.
- **Sets itself up.** The API creates and fills its Pinecone index on first start.
- **Optional Google Chat bot**, off by default. It needs a Google Workspace account.

It has no user accounts, saves no SOWs, and does not estimate prices.

---

## Architecture

```
                    ┌──────────────┐        ┌──────────────────┐
   Google Chat* ───►│              │        │                  │
                    │   FastAPI    │───────►│  LangGraph       │
   Streamlit UI ───►│              │        │  Pipeline        │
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

\* Optional, off by default.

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

pip install -r requirements-dev.txt
```

### 2. Configure

```bash
copy .env.example .env        # Windows
# cp .env.example .env        # macOS / Linux
```

Fill in the two required keys:

| Variable | Where to get it |
|---|---|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) |
| `PINECONE_API_KEY` | [Pinecone console](https://app.pinecone.io) |

### 3. Run

```bash
python -m scripts.run_api                      # backend  → http://127.0.0.1:8000
streamlit run frontend/frontend.py             # frontend → http://localhost:8501
```

On first start the API creates the `brainvire-past-projects` index and loads the profiles in `data/seed_data/`. Watch it at `http://127.0.0.1:8000/api/status`. After editing the profiles, push them with `python -m data.seed`, and test retrieval with `python -m scripts.check_retrieval`.

Set `ENABLE_DOCS=true` to get the API docs at `/docs`.

---

## Google Chat bot (optional)

Off by default: `/chat` returns 404 until you set `CHAT_BOT_ENABLED=true`. It needs a Google Workspace account and a service account. Full walkthrough: **[docs/GOOGLE_CHAT_SETUP.md](docs/GOOGLE_CHAT_SETUP.md)**. Then in Chat:

```
/sow Client: We need a Shopify Plus store with a B2B dealer portal
     that syncs inventory with our NetSuite ERP...
```

The bot replies in-thread with a card containing the full SOW and the validator's verdict banner.

> **Security note:** every inbound webhook request is verified against Google's signing certificate. Setting `GOOGLE_CHAT_VERIFY=false` disables that check and lets anyone who discovers your URL drive the bot — use it only for local testing.

---

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/`, `/health` | Health check; names any missing key |
| `GET` | `/api/status` | Model, which keys are set, index name and vector count, seeding state |
| `POST` | `/api/generate-sow` | Generate a SOW from a transcript (used by the Streamlit UI) |
| `POST` | `/api/sow-docx` | Send the `data` object from above, get a Word file |
| `POST` | `/chat` | Google Chat webhook (404 unless enabled) |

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

Transcripts must be between 50 and 10,000 characters. Errors are JSON with a readable `detail`: 400/422 bad input, 413 body too large, 429 rate limit or Gemini quota, 503 missing key.

---

## Tests

```bash
python -m pytest tests -q
```

The suite covers the pipeline, the validator's verdict, exports, seeding, the security rules and the Streamlit page. Gemini and Pinecone are mocked and network access is blocked, so it runs offline and costs nothing. GitHub Actions runs it on every push.

---

## Project structure

```
aiSOW/
├── app/
│   ├── main.py                     # FastAPI entry point + lifespan
│   ├── api/
│   │   ├── routes_sow.py           # Generate + .docx endpoints
│   │   ├── routes_status.py        # Deployment status
│   │   └── routes_chat.py          # Google Chat webhook
│   ├── core/
│   │   ├── config.py               # Central env/model configuration
│   │   ├── schema.py               # SOWExtraction + ValidationReport
│   │   ├── security.py             # Rate limits, size cap, headers
│   │   └── state.py                # LangGraph state
│   ├── graph/
│   │   ├── nodes.py                # The three pipeline nodes
│   │   └── workflow.py             # Graph wiring
│   └── services/
│       ├── sow_service.py          # Shared pipeline entry point
│       ├── chat_service.py         # Chat cards + JWT verification
│       ├── model_service.py        # Model check + fallback
│       ├── seed_service.py         # Create and fill the Pinecone index
│       ├── ngrok_service.py        # Local tunnel (off by default)
│       ├── retrieval_service.py    # Vector search
│       ├── embedding_service.py    # Cached embeddings client
│       ├── pinecone_service.py     # Cached index handle
│       └── document_service.py     # DOCX / plaintext export
├── frontend/
│   ├── frontend.py                 # Streamlit UI
│   └── requirements.txt            # Installed by Streamlit Cloud
├── render.yaml                     # Render Blueprint for the API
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
