# LIFELINE Backend

Python 3.11 · FastAPI · SQLite · SQLAlchemy · LightGBM · SHAP · NetworkX.

## Local run

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt

# From the repo root (parent dir of backend/):
../.venv/bin/uvicorn backend.main:app --port 8000

# Or via make from the repo root:
make backend
```

## Seed

```bash
# From the repo root:
.venv/bin/python -m backend.data.seed
```

This:
1. Drops and re-creates `data/lifeline.db`
2. Generates 5 personas × 12 months of data
3. Trains the LightGBM distress classifier and pickles it to `data/model.pkl`
4. Warms the full agent pipeline for every MSME (so `/analyze` is fast)
5. Pre-warms `data/explainer_cache.json` so Hinglish/RM-brief responses are instant

## Tests

```bash
cd backend && ../backend/.venv/bin/python -m pytest tests/
```

`tests/conftest.py` creates a per-session tmp SQLite DB and rebinds every module
that touches disk (governance chain, explainer cache, LightGBM model path) so
tests never mutate production files.
