# Deploy

Everything here runs on free plans. Set aside about 20 minutes.

## 1. Architecture

1. A visitor opens the **Streamlit** page on Streamlit Community Cloud.
2. The page calls the **FastAPI** service on Render over HTTPS. Browsers never call the API directly.
3. The API finds the two most similar past projects in **Pinecone**, using Gemini embeddings.
4. **Gemini** drafts the SOW, and a second Gemini call fact-checks it.
5. On startup the API creates and fills the Pinecone index if it is missing or empty.

## 2. Accounts to create

| Account | Sign up | Used for |
|---|---|---|
| Google AI Studio | https://aistudio.google.com | Gemini API key |
| Pinecone (Starter plan) | https://app.pinecone.io | Past-project index |
| Render (free) | https://render.com | API |
| Streamlit Community Cloud | https://share.streamlit.io | Web page |

Sign in to Render and Streamlit with the GitHub account that owns this repository.

## 3. Environment variables

**Render (API)**

| Name | Value | Where it comes from |
|---|---|---|
| `GEMINI_API_KEY` | secret | AI Studio → **Create API key** |
| `PINECONE_API_KEY` | secret | Pinecone console → **API keys** |
| `ALLOWED_ORIGINS` | `https://<your-app>.streamlit.app` | The Streamlit address you choose in step 4.3 |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Already in `render.yaml`. Read [the note on this model](#the-default-gemini-model) |
| `PYTHON_VERSION` | `3.11.11` | Already in `render.yaml` |

**Streamlit Community Cloud (page)**

| Name | Value | Where it comes from |
|---|---|---|
| `BACKEND_API_URL` | `https://<your-api>.onrender.com` | Top of the service's page in Render |

Everything else is optional and listed with its default in [.env.example](.env.example).

## 4. Deploy steps

1. **Merge the pull request** into `main`. Render and Streamlit deploy from there.
2. **Get the two keys.**
   - In AI Studio, open **Get API key**, then **Create API key**, and copy it.
   - In Pinecone, open **API keys**, create one, and copy it. Do not create an index.
3. **Choose your Streamlit address**, for example `my-sow-generator`. The page will be at `https://my-sow-generator.streamlit.app`.
4. **Deploy the API on Render.**
   1. Click **New → Blueprint** and connect this repository. Render reads `render.yaml`.
   2. Fill in `GEMINI_API_KEY`, `PINECONE_API_KEY` and `ALLOWED_ORIGINS` (the full address from step 3).
   3. Apply, and wait until the service is **Live**.
   4. Copy its `https://….onrender.com` URL.
   5. Open `<that URL>/api/status`. Within a minute or two, `seeding.state` should be `done`.
5. **Deploy the page on Streamlit.**
   1. At https://share.streamlit.io, click **Create app** and choose to deploy from GitHub.
   2. Set repository `vivabaranwal/AI_SOW-Generator`, branch `main`, main file path `frontend/frontend.py`.
   3. Set the app URL to the address from step 3.
   4. Open **Advanced settings**, choose Python **3.11** (or 3.12), and paste into **Secrets**:
      ```toml
      BACKEND_API_URL = "https://your-api.onrender.com"
      ```
   5. Click **Deploy**.
6. **If the Streamlit address ended up different**, correct `ALLOWED_ORIGINS` in Render → your service → **Environment**.
7. Replace `LIVE_URL` at the top of `README.md` with the Streamlit address.

Button names can change; the dashboards may word them slightly differently.

### Optional: Google Chat bot

Not needed for the web app, and off by default. It needs a **Google Workspace** account and a Google Cloud **service account**. Follow [docs/GOOGLE_CHAT_SETUP.md](docs/GOOGLE_CHAT_SETUP.md), then set `CHAT_BOT_ENABLED=true`, `GOOGLE_CHAT_AUDIENCE` and `GOOGLE_CHAT_SA_KEY` on Render. Keep `GOOGLE_CHAT_VERIFY=true`.

## 5. Check that it works

| Open | Expect |
|---|---|
| `https://<your-api>.onrender.com/health` | `"configured": true` |
| `https://<your-api>.onrender.com/api/status` | both keys `true`, `vector_count` above 0, seeding `done` |
| `https://<your-app>.streamlit.app` | The page, after a possible "Waking up the server" message |

Smoke test:

1. On the Streamlit page, click **Load sample: Shopify B2B**.
2. Click **Generate SOW**. In a minute or two you get a SOW with a verdict at the top.
3. Click **Download as DOCX** and open the file.

If something fails:

| You see | Do this |
|---|---|
| A message naming a missing or rejected key | Fix that variable in Render → **Environment** |
| "Gemini API quota reached" | Wait a minute. If it persists, wait for the daily reset (midnight Pacific) |
| "The Gemini model … is not available" | Set `GEMINI_MODEL` to a name from the warning in Render's log |
| Seeding `failed` | Read the Render log, fix the cause, then **Manual Deploy → Restart service** |

## 6. Decisions

### The default Gemini model

`gemini-2.5-flash` is the default, as requested. Search results from December 2026 say Google shut it down on 1 December 2026 and now sends those requests to `gemini-3.5-flash-lite`. Google's own page could not be opened from the build machine, so this is unconfirmed. To cover both cases:

- If Gemini answers "not found", the API switches to `GEMINI_FALLBACK_MODEL` (`gemini-3.5-flash-lite`) and retries.
- The startup check may log that `gemini-2.5-flash` is not offered. That alone does not stop the app.
- To choose the model yourself, set `GEMINI_MODEL`. The repository used `gemini-3.5-flash` before; it may write better SOWs but reportedly has a much smaller free daily quota.

### Others

- **The page builds the .docx itself**, with the same document code as `POST /api/sow-docx`. Downloads then work even when the API is asleep.
- **The backend URL box is read-only once `BACKEND_API_URL` is set.** Otherwise any visitor could make the Streamlit server call addresses of their choice.
- **Wrong index dimension means delete and recreate**, as requested. Point `PINECONE_INDEX_NAME` only at an index this app owns.
- **Seeding retries twice** (after 10 and 30 seconds), then reports `failed`.
- **There is an extra limit of 15 generations a minute across all visitors**, on top of 5 per IP.
- **Health lives at both `/` and `/health`.** They answer 200 even when a key is missing, so Render does not restart the service in a loop.
- **`requirements.txt` is a full pin**, generated from `requirements.in`. Streamlit moved to `frontend/requirements.txt`; `requirements-dev.txt` installs everything.
- **No Dockerfile.** Both hosts build from Python directly.
- **`.env.template` was renamed `.env.example`.** The old `PORT=8501` entry is gone, because `PORT` now belongs to Render. Existing local `.env` files keep working.

## 7. Free-tier limits

Figures without a source link come from third-party reports. Check your own dashboards.

- **Render:** the service sleeps after 15 minutes without traffic and takes about a minute to wake. 750 instance hours a month are included ([docs](https://render.com/docs/free)). Reported size: 512 MB RAM and 0.1 CPU. The API used about 150 MB in testing.
- **Gemini:** quotas are per project, and daily ones reset at midnight Pacific ([docs](https://ai.google.dev/gemini-api/docs/rate-limits)). Each SOW uses two generation calls and one embedding call. Recent reports put the free quota near 500 requests a day for Flash-Lite models and near 20 for full Flash models, so roughly 250 or 10 SOWs. See yours in AI Studio.
- **Pinecone Starter:** 5 indexes and 2 GB, in AWS `us-east-1` only ([docs](https://docs.pinecone.io/reference/api/database-limits/object-limits)). Some reports say idle indexes are paused. If that happens, SOWs are still generated, but from the transcript alone.
- **Streamlit Community Cloud:** apps sleep after a period without visitors; anyone can wake them with a click. Limits can change without notice.

## 8. Security

### Protected

| Risk | How |
|---|---|
| Leaked secrets | Keys are read only from environment variables. `/api/status` says whether a key is set, never its value. A gitleaks scan and a manual search of the full git history found no real keys, so there is nothing to rotate. |
| Bad input | Typed models with length limits on every field. Clear 4xx errors that do not repeat the input. |
| Abuse | Per-IP limits: 5 generations, 20 .docx files and 60 status calls a minute, and 30 Chat calls. Bodies over 256 KB are refused before the request is parsed, even without a declared size. |
| Prompt injection | Instructions sit in the system prompt. The transcript, past projects and draft are sent between markers with a random id, labelled as data. Model output never triggers tools, SQL or code. |
| Script injection | Everything from the model is escaped and drawn through Streamlit's sanitizer. |
| Error leaks | Errors are generic; details go to the server log. Streamlit tracebacks are hidden. |
| Browser rules | CORS allows only `ALLOWED_ORIGINS`, ignores wildcards, and sends no credentials. The API sends nosniff, frame-deny, Referrer-Policy, CSP and HSTS headers. |
| Exposed tooling | `/docs`, `/redoc` and `/openapi.json` are off unless `ENABLE_DOCS=true`. `/chat` is 404 unless enabled, and then checks Google's signature. |

### Knowingly not protected

- **No login.** Anyone with the link can use your Gemini quota. The rate limits slow that down but do not stop it.
- **All Streamlit visitors share one API rate limit.** The API sees Streamlit's server address, not theirs, so 5 generations a minute is the total for the page.
- **Rate limits live in memory** and reset when the service restarts.
- **The visitor's IP comes from the `CF-Connecting-IP` header on Render.** This assumes Render's Cloudflare edge always sets it, which could not be tested before deploying. If it can be faked, the 15 a minute overall limit still applies.
- **The body-size limit is in the ASGI layer**, ahead of the app's own code, because Render's free plan has no proxy setting for it.
- **The Streamlit page has no Content-Security-Policy of its own**, since Community Cloud does not let apps set headers. It also loads a font from Google.
- **Prompt injection can be reduced, not eliminated.** A crafted transcript might still sway the draft or the verdict. Review a SOW before sending it.
- **Transcripts go to Google.** On the free tier, Google may use them to improve its products. Do not paste confidential material.
- **One dependency advisory is open.** `pillow` (installed by Streamlit) has CVE-2026-137940 with no fixed release at the time of writing. It needs a crafted TIFF passed to a function this app never calls, and the app accepts no images. `requirements.txt` has no known vulnerabilities.
- **`data/seed_data/wet_sounds_sow.txt` looks like a real client SOW**, and this repository is public. No code uses it. If it is confidential, delete it and purge it from git history.
