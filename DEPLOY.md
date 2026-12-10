# Deploying DataMind AI (free)

**Live now:** <https://datamind-ai-kaustubh.onrender.com> (Render, free Docker web service).
The app is locked behind an admin PIN (`DATAMIND_PIN`); without it the public URL shows
only the unlock screen.

> Render free instances sleep after 15 minutes without traffic; the first request afterwards
> takes about 50 seconds. Because the service was created from the public repository URL,
> pushing to GitHub does **not** auto-deploy — open the Render dashboard and click
> **Manual Deploy → Deploy latest commit** after changes.
>
> **Memory:** the free instance has 512 MB RAM. The app measures the free memory at runtime
> and refuses uploads it cannot analyse in full, instead of crashing or returning partial
> numbers. Expect a fully-analysed CSV up to roughly 20–40 MB on the free tier; larger files
> need the Starter instance (more RAM) or a local run. The Settings page shows the exact
> safe size detected on the live host.

DataMind AI is a standard Streamlit app, so it runs on any host that can run Python.
The repo is deployment-ready: `requirements.txt`, `.streamlit/config.toml`, `packages.txt`,
`Dockerfile` and `render.yaml` are all included.

Recommended order (easiest first):

| Host | Free? | Card needed? | Sleeps? | Notes |
| --- | --- | --- | --- | --- |
| Streamlit Community Cloud | Yes | No | Sleeps when unused | Built for Streamlit, zero config |
| Hugging Face Spaces (Streamlit SDK) | Yes | No | Sleeps after 48h idle | Good public demo URL |
| Render (free web service) | Yes | No | Sleeps after 15 min | 512 MB RAM, ~50s cold start |
| Koyeb / Fly.io / Cloud Run | Yes/limited | Sometimes | Yes | Use the included `Dockerfile` |

---

## Option 1 — Streamlit Community Cloud (recommended)

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Repository: `kaustubhbandewarwork-web/datamind-ai`
4. Branch: `main` — Main file path: `app.py`
5. (Optional) Advanced settings → Python **3.12**, secrets: add any of
   `GROQ_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` to enable LLM explanations.
6. Click **Deploy**. First build takes 3–5 minutes.

Direct deploy link:
<https://share.streamlit.io/deploy?repository=https://github.com/kaustubhbandewarwork-web/datamind-ai&branch=main&mainModule=app.py>

The app works without any API key (deterministic local mode).

---

## Option 2 — Hugging Face Spaces

1. Create a free account at <https://huggingface.co/join>.
2. Create a **new Space** → SDK: **Streamlit** → name it `datamind-ai` (public, free CPU).
3. Create a **write** access token: Settings → Access Tokens → *New token*.
4. Push this repository to the Space (the token is your git password):

   ```bash
   git remote add hf https://huggingface.co/spaces/<your-username>/datamind-ai
   git push hf main
   ```

   Hugging Face requires a YAML header at the top of `README.md`:

   ```yaml
   ---
   title: DataMind AI
   emoji: 📊
   colorFrom: indigo
   colorTo: purple
   sdk: streamlit
   sdk_version: 1.58.0
   app_file: app.py
   pinned: false
   ---
   ```

   (Keep the existing README content below that block.)
5. The app is live at `https://huggingface.co/spaces/<your-username>/datamind-ai`.

---

## Option 3 — Render

1. Sign in at <https://render.com> with GitHub.
2. **New** → **Blueprint** → pick the `kaustubhbandewarwork-web/datamind-ai` repo.
3. Render reads `render.yaml` and creates a free web service; click **Apply**.
4. URL looks like `https://datamind-ai.onrender.com`.

CLI alternative:

```bash
render blueprint launch
```

---

## Option 4 — Docker anywhere

```bash
docker build -t datamind-ai .
docker run -p 8501:8501 datamind-ai
```

Works on Koyeb, Fly.io, Google Cloud Run, Railway and any VPS.

---

## Optional: AI mode

Set one secret/env var on the host:

```
GROQ_API_KEY=...      # free tier, fastest
OPENAI_API_KEY=...
GEMINI_API_KEY=...
```

Without a key the app stays fully functional — every number still comes from pandas,
only the free-form explanation layer is disabled.

## Optional: OCR for scanned PDFs

`packages.txt` installs `tesseract-ocr` + `poppler-utils` on hosts that support apt.
Then set `OCR_ENABLED=true` and, for the PyMuPDF path, add `pymupdf` to
`requirements.txt` (recommended) or `pytesseract` + `pdf2image` for the fallback.
