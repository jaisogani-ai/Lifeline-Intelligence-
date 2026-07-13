.PHONY: install seed backend frontend test smoke demo stop clean help

ROOT := $(shell pwd)
BACKEND := $(ROOT)/backend
FRONTEND := $(ROOT)/frontend
PY := $(BACKEND)/.venv/bin/python

help:
	@echo "LIFELINE — MSME Financial Health"
	@echo ""
	@echo "  make install    Create backend venv + install Python + Node deps"
	@echo "  make seed       (Re)build DB, LightGBM model, explainer cache"
	@echo "  make backend    Run FastAPI on :8000"
	@echo "  make frontend   Run Vite on :5173"
	@echo "  make test       Run backend pytest suite"
	@echo "  make smoke      Hit every endpoint for all personas"
	@echo "  make demo       One-command demo: seed + start both + open browser"
	@echo "  make stop       Stop backend/frontend background processes"
	@echo "  make clean      Remove DB, model, and caches"

install:
	@test -d $(BACKEND)/.venv || python3.11 -m venv $(BACKEND)/.venv
	$(BACKEND)/.venv/bin/pip install --quiet --upgrade pip
	$(BACKEND)/.venv/bin/pip install --quiet -r $(BACKEND)/requirements.txt
	cd $(FRONTEND) && npm install --silent

seed:
	cd $(ROOT) && $(PY) -m backend.data.seed

backend:
	cd $(ROOT) && $(BACKEND)/.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000

frontend:
	cd $(FRONTEND) && npm run dev

test:
	cd $(BACKEND) && $(PY) -m pytest tests/ -q

smoke:
	bash $(ROOT)/scripts/smoke_test.sh

demo:
	bash $(ROOT)/scripts/demo.sh

stop:
	-pkill -f "uvicorn backend.main:app" || true
	-pkill -f "vite" || true
	@echo "Stopped."

clean:
	rm -f $(BACKEND)/data/lifeline.db $(BACKEND)/data/audit_chain.jsonl $(BACKEND)/data/explainer_cache.json $(BACKEND)/data/model.pkl
