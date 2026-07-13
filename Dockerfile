# LIFELINE — single-container deploy (Hugging Face Spaces / Render / any Docker host)
# Stage 1: build the React frontend
FROM node:20-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --silent
COPY frontend/ ./
RUN npm run build

# Stage 2: Python backend + static frontend
FROM python:3.11-slim
WORKDIR /app

# libgomp1 = OpenMP runtime for LightGBM on Linux
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY --from=frontend /build/dist frontend/dist

# NOTE: no .env is baked in (.dockerignore excludes it). The ANTHROPIC_API_KEY
# is injected at runtime via HF Space Secrets / host env vars. If absent, the
# Explainer falls back to templates — the app still fully works.
ENV PYTHONUNBUFFERED=1
EXPOSE 7860

# Seed at boot (synthetic data + LightGBM train + explainer cache warm), then serve.
CMD ["/bin/sh", "-c", "python -m backend.data.seed && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
