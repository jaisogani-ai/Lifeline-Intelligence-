---
title: LIFELINE — IDBI MSME Intelligence
emoji: 📈
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# LIFELINE

MSME financial-health platform built for **IDBI Innovate 2026 · PS3**.

LIFELINE ingests bank / GST / EPFO / invoice data, runs a chain of specialist
agents behind an append-only governance hash-chain, and surfaces the result in
two React views:

- an **MSME self-service card** with a profile-weighted health score, cash-runway
  countdown, six dimension cards, a server-recomputed 90-day Grow Path, and a
  Section 43B(h) compound-interest calculator (MSMED Act S.16)
- a **Banker Console** whose default tab is an **RM Action Queue** (who to call
  first, ranked by intervention priority), plus a book-level Portfolio Command
  Center, portfolio table, cinematic fraud-forensics graph, rescue-action approve
  cards + an 8-agent debate transcript, hash-chain audit trail, exportable Model
  Governance Pack, and a ULI/OCEN integration tab

### Bank-real behaviours

- **Integrity gating (fraud-credit interlock)** — when fraud risk is HIGH or
  evidence integrity < 40, the health score is **WITHHELD** (rendered as
  "Integrity failure", confidence capped at 40). A fraud-flagged MSME can never
  look healthier than an honest, stressed one.
- **Loan-type aware scoring** — each MSME has a borrower profile
  (manufacturer / trader / services / kirana) and the overall score is a
  profile-weighted blend (receivables dominate manufacturers; inflow stability
  dominates kirana).
- **43B(h) = MSMED Act S.16** — compound interest with monthly rests at 3× the
  RBI bank rate (18% p.a. at a 6% bank rate), accruing beyond the 45-day
  appointed day. Shown with Indian digit grouping (e.g. ₹30,225.00).

The system is fully offline — no external API calls are required. The Claude
vernacular explainer falls back to hand-written Hinglish/English templates when
`ANTHROPIC_API_KEY` is absent.

## Quick start

```bash
cd lifeline
make demo            # seed + start backend + start frontend + open browser
```

That single command sets up the venv (first run only), seeds the DB, trains the
LightGBM distress model, warms the explainer cache, captures mock JSON for the
frontend offline fallback, and starts both services.

Alternatively, run each step individually:

```bash
make install         # venv + npm install
make seed            # (re)build DB / model / cache
make backend         # start FastAPI on :8000
make frontend        # start Vite on :5173
```

Then open http://localhost:5173. Add `?demo=1` (or press **D**) to trigger the
Meera-then-Suresh demo choreography.

## Tests

```bash
make test            # backend pytest suite (22 tests, ~2s)
make smoke           # end-to-end HTTP smoke test across all personas
```

Two tests are guarded so they must never break:

- `test_meera_runway_stressed_then_rescued` — Meera's runway is <90d, Invoice
  Discounting simulation lifts it to ≥90d
- `test_suresh_fraud_high_with_cycle` — Suresh's fraud risk is HIGH and at
  least one length-3+ circular UPI ring is detected

## Architecture

```
lifeline/
├── backend/
│   ├── main.py                    FastAPI app
│   ├── models/                    SQLAlchemy models + Pydantic schemas
│   ├── agents/
│   │   ├── evidence.py            GST-vs-bank + entity-name + filing punctuality
│   │   ├── fraud_sentinel.py      NetworkX money-flow graph + IsolationForest
│   │   ├── survival.py            Runway + 6-dim health card + LightGBM + SHAP
│   │   ├── buyer_graph.py         Buyer-level delay + concentration analytics
│   │   ├── rescue.py              IDBI product recommendation rule engine
│   │   ├── explainer.py           Anthropic layer with template fallback + JSON cache
│   │   ├── governance.py          Append-only hash-chain ledger
│   │   └── orchestrator.py        Consent→…→Explainer pipeline runner
│   ├── api/
│   │   ├── routes.py              All REST endpoints
│   │   ├── portfolio.py           Book-level Command Center aggregator
│   │   └── model_card.py          Model Governance Pack (JSON + Markdown)
│   ├── data/
│   │   ├── generator.py           5 seeded MSME personas
│   │   ├── seed.py                CLI: python -m data.seed
│   │   └── model_trainer.py       LightGBM training with noise augmentation
│   └── tests/                     pytest suite
├── frontend/
│   ├── src/
│   │   ├── App.tsx                Top-level: view toggle + demo choreography
│   │   ├── views/
│   │   │   ├── MsmeView.tsx       MSME self-service card
│   │   │   └── BankerConsole.tsx  Banker Console with 5 tabs
│   │   ├── components/            Gauge, Countdown, DimensionCard, FraudGraph, …
│   │   ├── api/                   Fetch wrapper with mock-JSON fallback
│   │   └── hooks/                 useMsmeData, useDemoMode
│   └── public/mockData/           Offline fallback snapshots
├── scripts/demo.sh                One-command demo bootstrap
├── DEMO-CHECKLIST.md              T-1h presentation checklist
└── Makefile                       make demo · make test · make smoke · …
```

## Personas

| Persona | Signature |
|---|---|
| **Rajesh** | Strong manufacturer — steady inflows, on-time GST, diversified buyers |
| **Meera** | Healthy garment unit, liquidity-stressed — 2 large buyers at 100+ days late |
| **Suresh** | Fraud ring — circular UPI cycles A→B→C→D→A + inflow burst + GST deviation + name mismatch |
| **Anita** | Thin-file NTC kirana — no credit history, stable UPI + EPFO |
| **Vikram** | Deteriorating electronics — declining inflows, rising bounces, GST delays growing |

## Claude vernacular layer

`agents/explainer.py` calls the Anthropic Messages API (model
`claude-sonnet-4-6` by default) when `ANTHROPIC_API_KEY` is set. On any failure
(missing key, network, timeout, parse error) it falls back to a template. All
responses are cached to `data/explainer_cache.json`, so repeat demo runs are
deterministic and instant.

## Governance hash-chain

Every agent run appends a block to `data/audit_chain.jsonl`:

```json
{"index":N,"ts":"...","agent":"survival","msme_id":2,
 "input_hash":"…","output_hash":"…","prev_hash":"…","sha256":"…"}
```

The chain can be verified via `GET /audit/verify`. Tampering with any block
breaks the chain and is detected because the recomputed sha256 no longer
matches the following block's `prev_hash`.

## API surface

See `http://localhost:8000/docs` for the branded OpenAPI spec (Swagger UI).

- `POST /msme/{id}/analyze` — full pipeline, response includes
  `X-Analyze-Duration-Ms`
- `GET  /msme/list` — portfolio table
- `GET  /msme/{id}/{healthcard|fraud|buyers|runway|rescue|explanation|pipeline}`
- `POST /msme/{id}/rescue/simulate` — apply an intervention, get recomputed runway
- `POST /msme/{id}/whatif` — server-side Grow-Path recompute `{actions:[…], boost}`
- `GET  /msme/{id}/transcript` — 8-agent debate trail (verdict + severity + timing)
- `GET  /portfolio/summary` — book-level Command Center stats
- `GET  /portfolio/action-queue` — RM to-do list ranked by intervention priority
- `GET  /governance/model-card[.md]` — Model Governance Pack (JSON + markdown)
- `GET  /audit/{msme_id}` — chain blocks for an MSME
- `GET  /audit/verify` — full chain integrity check
