# Google Chat Bot — Setup Guide

How to connect the SOW Generator to Google Chat so engineers can generate a Statement of Work by pasting a transcript into a chat thread.

---

## How the pieces fit together

Google Chat only delivers bot events to a **public HTTPS URL**. The FastAPI server runs on `127.0.0.1:8000`, which Google cannot reach — so an **ngrok tunnel** publishes it at a public address, and that address is registered as the bot's webhook.

```
  Engineer types /sow in Google Chat
              │
              ▼
  Google Chat servers
              │  HTTPS POST + signed JWT
              ▼
  https://xxxx.ngrok-free.dev/chat      ← public tunnel endpoint
              │
              ▼
  ngrok agent on your machine
              │
              ▼
  FastAPI at 127.0.0.1:8000/chat
              │  verify JWT → run pipeline → build card
              ▼
  Card posted back into the same Chat thread
```

---

> **Optional feature, off by default.** Set `CHAT_BOT_ENABLED=true` or `/chat` returns 404. You need a Google Workspace account.
>
> **Already deployed on Render?** Skip Steps 1 and 2 and use `https://your-api.onrender.com/chat` as the webhook URL. Upload the service account key as a Render *Secret File* and set `GOOGLE_CHAT_SA_KEY` to its path, `/etc/secrets/<filename>`.

## Step 1 — Get an ngrok auth token

1. Sign up free at [dashboard.ngrok.com](https://dashboard.ngrok.com/signup).
2. Copy your token from [Your Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken).
3. Add it to `.env`:

```ini
NGROK_AUTH_TOKEN=your_token_here
ENABLE_NGROK=true
CHAT_BOT_ENABLED=true
```

`pyngrok` comes with `pip install -r requirements-dev.txt`.

Without a token the tunnel is heavily rate-limited and may be refused outright.

## Step 2 — Start the server and copy the public URL

```bash
python -m scripts.run_api
```

The startup banner prints your webhook URL:

```
====================================================================
  ngrok tunnel is live
  Public URL     : https://disregard-excusable-carnage.ngrok-free.dev
  Local URL      : http://127.0.0.1:8000
  Chat webhook   : https://disregard-excusable-carnage.ngrok-free.dev/chat
====================================================================
```

Copy the **Chat webhook** line — you need it in Step 4.

> On the free ngrok tier this URL changes every restart. Each time it does, update the endpoint in Step 4. A paid static domain avoids this.

## Step 3 — Enable the Google Chat API

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and create (or select) a project.
2. Navigate to **APIs & Services → Library**.
3. Search for **Google Chat API** and click **Enable**.

Now note your **Project Number** (not the Project ID): **Cloud Console → Home → Dashboard → Project info**. It is a long integer such as `123456789012`. Add it to `.env`:

```ini
GOOGLE_CHAT_AUDIENCE=123456789012
GOOGLE_CHAT_VERIFY=true
```

This is what the server checks the incoming JWT's audience against. Without it, verification refuses every request by design.

## Step 4 — Configure the bot

Go to **Google Chat API → Configuration** and fill in:

| Field | Value |
|---|---|
| **App name** | `SOW Generator` |
| **Avatar URL** | any public image URL |
| **Description** | `Generates fact-checked Statements of Work from client transcripts` |
| **Functionality** | ✅ Receive 1:1 messages · ✅ Join spaces and group conversations |
| **Connection settings** | **HTTP endpoint URL** |
| **HTTP endpoint URL** | the `/chat` URL from Step 2 |
| **Visibility** | your own address for testing, or the whole workspace |

### Register the slash command

Still on the Configuration page, under **Slash commands → Add a slash command**:

| Field | Value |
|---|---|
| **Name** | `/sow` |
| **Command ID** | `1` |
| **Description** | `Generate a SOW from a meeting transcript` |

Click **Save**.

## Step 4b — Service account key (required)

Generating and validating a SOW takes 20–60 seconds, but **Google Chat drops any webhook that takes longer than ~30 seconds**, shows "SOW Generator not responding", and then *retries* — re-running the whole pipeline and burning Gemini quota several times over.

So the bot acknowledges instantly and posts the finished SOW into the thread when it's ready. Posting a delayed message requires calling the Chat REST API, which needs a service account.

1. **Create the account** — [IAM & Admin → Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts) → **Create service account**
   - Name: `sow-chat-bot` → **Create and continue** → **Done** (no roles needed)

2. **Create a key** — click the new account → **Keys** tab → **Add key → Create new key → JSON → Create**. A `.json` file downloads.

3. **Save it** into the project as:

   ```
   credentials/service-account.json
   ```

   That path is already gitignored — **never commit this file**, it grants the ability to post as your bot.

4. **Point `.env` at it:**

   ```ini
   GOOGLE_CHAT_SA_KEY=credentials/service-account.json
   GOOGLE_CHAT_ASYNC=true
   ```

Restart the server. Without this key the bot falls back to replying synchronously, which works for short transcripts but times out on longer ones.

## Step 5 — Restart and test

Restart the API so it picks up `GOOGLE_CHAT_AUDIENCE`:

```bash
python -m scripts.run_api
```

In Google Chat, start a DM with **SOW Generator** and send:

```
/sow Client: We're a mid-size audio equipment retailer. We need a Shopify Plus
storefront with a separate B2B dealer portal for our 200+ dealers. Dealers need
tiered pricing and bulk ordering. Everything has to sync inventory and orders
with our NetSuite ERP in near real time.
```

You should get a card back with the project name, phases, deliverables, tech stack, and a validation banner.

---

## What the response looks like

The card leads with the validator's verdict, so a SOW that failed fact-checking can never be mistaken for an approved one:

| Banner | Meaning |
|---|---|
| ✅ **Validated** | No critical grounding issues. Safe to review and refine. |
| 🛑 **VALIDATION FAILED** | The SOW contains claims with no basis in the transcript or past projects. **Do not send to the client.** |
| ⚠️ **NOT FACT-CHECKED** | The validator agent itself failed to run. The SOW is unverified — review manually. |

Below the SOW sections, a collapsible **Validator Report** lists every finding with its severity, criterion, and the specific field at fault.

---

## Commands

| Command | Behaviour |
|---|---|
| `/sow <transcript>` | Generate a SOW from the pasted transcript |
| `/sow help` or `help` | Show usage instructions |
| @mention + transcript | Same as `/sow` (works without the slash command) |

Transcripts must be 50–10,000 characters. Shorter inputs get a prompt to paste more; longer ones are rejected with the character count.

---

## Troubleshooting

**Bot never responds**
Confirm the API is running and the ngrok URL in Cloud Console exactly matches the current tunnel — the free tier issues a new URL on every restart. Watch the server log while sending a message; if nothing appears, Google is not reaching your endpoint.

**"SOW Generator not responding", and the log shows the pipeline running 2–4 times**
The webhook exceeded Chat's ~30 second timeout, so Chat gave up and retried. Complete Step 4b — with a service account key the bot acks immediately and delivers the SOW asynchronously, which removes the timeout entirely.

**Bot acks with "I'll post it here shortly" but the SOW never arrives**
The async post failed. Check the server log for `Failed to post async reply`. Usual causes: `GOOGLE_CHAT_SA_KEY` points at a missing file, or the JSON key belongs to a different Cloud project than the Chat app.

**The app is only usable on a Google Workspace account**
Google Chat apps do not work on personal `@gmail.com` accounts. The Cloud Console will let you configure everything, but the app never appears in Chat. Use a Workspace account.

**"Unauthorized" / HTTP 401 in the logs**
`GOOGLE_CHAT_AUDIENCE` is missing or wrong. It must be the numeric **Project Number**, not the Project ID string. To confirm the rest of the flow works before fixing this, temporarily set `GOOGLE_CHAT_VERIFY=false` — but never leave it off, since it lets anyone with your ngrok URL run the bot.

**"Missing required environment variables"**
`GEMINI_API_KEY` or `PINECONE_API_KEY` is absent from `.env`.

**SOW returns but every section is thin**
The Pinecone index is probably empty, so there's no past-project context. Run `python -m data.seed`, then `python -m scripts.check_retrieval` to confirm matches come back.

**ngrok fails to start**
Check `NGROK_AUTH_TOKEN`. A free account allows one tunnel at a time — kill any other running ngrok agent first.

---

## Local testing without Google Chat

You can exercise the webhook directly, which is how the automated tests do it:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"type":"MESSAGE","message":{"argumentText":"/sow Client needs a Shopify Plus B2B dealer portal synced with NetSuite ERP."}}'
```

Requires `GOOGLE_CHAT_VERIFY=false` in `.env`, since a hand-made request carries no Google-signed token.
