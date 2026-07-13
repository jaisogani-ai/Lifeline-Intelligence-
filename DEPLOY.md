# Deploying LIFELINE to Hugging Face Spaces

One Docker container serves the FastAPI backend **and** the built React frontend
on the same origin. The DB/model/caches are synthetic and reseeded at boot.

## Key safety rules (already enforced)

- `backend/.env` holds the key locally — **chmod 600, git-ignored, docker-ignored**.
  It is never committed and never baked into the image.
- On HF, the key lives in **Space Settings → Variables and secrets → Secret**
  named `ANTHROPIC_API_KEY`. Injected at runtime only.
- **Model cost rule:** code allows ONLY `claude-haiku-4-5-20251001` (default,
  cheapest) and `claude-sonnet-5`. Any other `ANTHROPIC_MODEL` value is clamped
  back to Haiku 4.5 (`backend/agents/explainer.py → ALLOWED_MODELS`).
- If the key/secret is absent, the Explainer falls back to templates — the demo
  never breaks.

## Steps

1. **Create the Space** — huggingface.co → New Space →
   SDK: **Docker** → Visibility: your call → CPU basic (free).

2. **Push this folder** (`lifeline/`) to the Space:
   ```bash
   cd lifeline
   git init && git add . && git commit -m "feat: LIFELINE"
   git remote add hf https://huggingface.co/spaces/<user>/<space>
   git push hf main
   ```
   `.gitignore` already excludes `backend/.env` — verify with
   `git status --ignored | grep .env` before pushing.

3. **Add the secret** — Space → Settings → Variables and secrets →
   **New secret** → Name `ANTHROPIC_API_KEY`, Value = your key.
   Optional variable: `ANTHROPIC_MODEL=claude-sonnet-5` (else Haiku 4.5).

4. **Wait for build** (~5-8 min first time). Boot runs the seed
   (data + LightGBM + explainer warm) then serves on port 7860.
   Your app: `https://<user>-<space>.hf.space`

## Local Docker test (optional)

```bash
docker build -t lifeline .
docker run -p 7860:7860 --env-file backend/.env lifeline
# open http://localhost:7860
```

## Why not Vercel?

Python serverless bundles cap at ~250 MB — `shap`+`lightgbm`+`sklearn` don't
fit; SQLite writes don't persist between invocations; cold starts break the
<3 s analyze SLO. Vercel is fine for the frontend alone, but splitting adds
CORS/config for zero gain. Render (free) also works but sleeps after 15 min
idle (~50 s wake). **For the judged stage demo, always run locally: `make demo`.**
