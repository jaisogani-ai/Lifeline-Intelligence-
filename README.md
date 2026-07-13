<div align="center">

<img src="frontend/public/favicon.svg" width="72" alt="LIFELINE" />

# LIFELINE

### MSME Survival Intelligence · Built for IDBI Innovate 2026 (PS3)

**An 8-agent AI system that tells a bank *which MSME to save today* — before it dies, not after.**

[![Python](https://img.shields.io/badge/Python-3.11-1E3A8A?logo=python&logoColor=white)](backend/requirements.txt)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-059669?logo=fastapi&logoColor=white)](backend/main.py)
[![React](https://img.shields.io/badge/React-18-3B5BDB?logo=react&logoColor=white)](frontend/package.json)
[![LightGBM](https://img.shields.io/badge/LightGBM-SHAP-D97706)](backend/data/model_trainer.py)
[![Claude](https://img.shields.io/badge/Claude-Haiku_4.5-B91C1C?logo=anthropic&logoColor=white)](backend/agents/explainer.py)
[![Tests](https://img.shields.io/badge/tests-38_passed-059669)](backend/tests)
[![Offline-first](https://img.shields.io/badge/demo-fully_offline-0A0F1E)](Makefile)

[The Problem](#-the-problem) · [Demo Moments](#-the-two-money-moments) · [Architecture](#-architecture) · [Screenshots](#-screenshots) · [Quickstart](#-quickstart) · [API](#-api-surface) · [Security](#-security--key-handling)

</div>

---

## 🩺 The Problem

India has **6.3 crore MSMEs**. Most don't die of bad businesses — they die of **cash-flow asphyxiation**: receivables stuck 90+ days, GST credits locked, one anchor buyer paying late. By the time a bank's NPA report notices, the business is already dead.

Meanwhile fraudsters inflate turnover with **circular UPI self-transfers** and walk away with working-capital loans that honest MSMEs were denied.

**LIFELINE answers the two questions every bank RM actually has:**

> 1. *"Which of my customers do I call **first today** — and with what offer?"*
> 2. *"Which 'healthy-looking' customer is actually a fraud ring?"*

## ⚡ The Two Money Moments

| 🏥 **The Rescue** | 🔴 **The Catch** |
|---|---|
| Meera's garment unit shows **43 days of cash runway** — her receivables are stuck with 2 anchor buyers paying 100+ days late. LIFELINE recommends **Invoice Discounting/TReDS**, sized at 80% of financeable receivables. One click → runway animates **43 → 220 days. Zero new debt.** | Suresh's trading firm looks profitable — until **FraudSentinel** builds the money-flow graph and finds **4 circular UPI rings** (A→B→C→D→A, matched amounts, 2-day windows). His health score is **WITHHELD**, lending declined, exposure frozen. |

## 🖼 Screenshots

### RM Action Queue — *"who do I call first today?"*
Ranked by intervention priority: fraud risk isolated at top, then rescue opportunities with revenue attached.

![Banker Console — RM Action Queue](docs/screenshots/01-banker-action-queue.png)

### Fraud Forensics — the circular-UPI ring, caught live
Ring-locked layout: detected mule accounts in crimson, genuine counterparties orbiting, per-edge amounts + dates on hover.

![Fraud Forensics — circular ring detection](docs/screenshots/02-fraud-forensics.png)

### MSME Health Card — six dimensions, SHAP-explained
Profile-weighted scoring (manufacturers ≠ kiranas), cash-runway countdown, server-recomputed what-if Grow Path, and a legally-correct **MSMED Act S.16** interest calculator.

![MSME View — health card](docs/screenshots/03-msme-healthcard.png)

### Audit & Model Governance — built for the CRO
SHA-256 hash-chained decision ledger with one-click verification + exportable Model Card (training data, SHAP importance, limitations, fairness note).

![Audit trail and Model Card](docs/screenshots/04-audit-model-card.png)

## 🏗 Architecture

```mermaid
flowchart LR
    subgraph DATA["📥 Data Rails (synthetic sandbox)"]
        AA[Bank Transactions<br/>UPI · NEFT · RTGS]
        GST[GST Filings]
        EPFO[EPFO Payroll]
        INV[Invoices]
    end

    subgraph PIPELINE["🤖 8-Agent Pipeline (FastAPI · every step hash-chained)"]
        direction LR
        C[Consent] --> I[Ingestion] --> E[Evidence]
        E --> F[FraudSentinel]
        F --> S[Survival]
        S --> B[BuyerGraph]
        B --> R[Rescue]
        R --> X[Explainer]
    end

    subgraph ML["🧠 Models"]
        LGB[LightGBM distress classifier<br/>+ SHAP attribution]
        ISO[IsolationForest<br/>inflow-burst anomaly]
        NX[NetworkX money-flow graph<br/>cycle detection ≤4 hops]
        CL[Claude Haiku 4.5<br/>Hinglish + RM brief<br/>cached · template fallback]
    end

    subgraph GOV["🔗 Governance"]
        HC[SHA-256 hash chain<br/>append-only ledger]
        MC[Model Card<br/>JSON + Markdown export]
    end

    subgraph UI["🖥 React Console"]
        Q[RM Action Queue]
        P[Portfolio + Command Center]
        FF[Fraud Forensics graph]
        HCARD[MSME Health Card]
        AUD[Audit Timeline]
    end

    DATA --> PIPELINE
    F -.-> NX & ISO
    S -.-> LGB
    X -.-> CL
    PIPELINE --> GOV
    PIPELINE --> UI
```

### The 8 agents

| # | Agent | What it does | Tech |
|---|---|---|---|
| 1 | **Consent** | AA consent stub — every run starts with a consent record | hash-chained |
| 2 | **Ingestion** | Bank/GST/EPFO/invoice feed registration | SQLAlchemy |
| 3 | **Evidence** | GST↔bank credit deviation (>20% flag), PAN/GST/Udyam name fuzzy-match, filing punctuality → integrity score 0-100 | rapidfuzz |
| 4 | **FraudSentinel** | Money-flow graph (credit→debit matching, ≤2-day windows), `simple_cycles` ring detection, IsolationForest burst months, round-number clustering → LOW/MED/HIGH | NetworkX, scikit-learn |
| 5 | **Survival** | Cash-runway projection (trailing burn + delay-weighted receivables), 6-dimension health card, LightGBM distress probability + SHAP drivers, **profile-weighted scoring**, **integrity gate** | LightGBM, SHAP |
| 6 | **BuyerGraph** | Per-buyer delay/trend/concentration, coherent receivables book, >40% concentration warning | pandas |
| 7 | **Rescue** | Rule engine → IDBI products: TReDS/invoice discounting, WC line, CGTMSE/MUDRA starter, Growth line — every non-fraud MSME gets a non-zero eligible ticket with reason chain | deterministic rules |
| 8 | **Explainer** | Warm Hinglish for the MSME owner + structured English RM brief (5-line summary, risk flags, sanction-note draft) | Claude Haiku 4.5, disk-cached |

### Bank-real design decisions

- **🔒 Integrity gate (fraud-credit interlock):** fraud HIGH or evidence <40 → health score **WITHHELD**, confidence capped at 40. *A fraud ring can never look healthier than an honest, stressed business.*
- **⚖️ Profile-weighted scoring:** receivables dominate manufacturers; inflow stability dominates kiranas — PS3's "different methods for different borrower profiles," implemented.
- **🧾 MSMED Act S.16, done right:** 43B(h) interest = **compound, monthly rests, 3× RBI bank rate** (18% p.a.), past the 45-day appointed day. ₹10,00,000 @ 105 days → **₹30,225.00** (known-value tested).
- **📜 Every decision hash-chained:** tamper any block → `/audit/verify` turns red. Model Card exports for the Model Risk file.
- **✈️ Offline-first demo:** LightGBM trained at seed; Claude responses cached to disk; frontend falls back to bundled mock JSON if the backend dies mid-presentation. **The demo cannot be killed by conference Wi-Fi.**
- **💸 Model cost rule (enforced in code):** only `claude-haiku-4-5-20251001` (default) and `claude-sonnet-5` are allowed — anything else configured is clamped back to Haiku.

## 🎭 The Five Personas (seeded, deterministic)

| Persona | Profile | Signature | LIFELINE's verdict |
|---|---|---|---|
| **Rajesh** Metal Works | Manufacturer | Steady ₹20L/mo, on-time GST, 6 diversified buyers | Health 96 → **Pre-approved Growth Line ₹29L** |
| **Meera** Garments | Manufacturer | Healthy revenue, 2 anchors paying 100+d late | Runway 43d → **TReDS ₹72L → 220d** |
| **Suresh** Global Traders | Trader | 4-account circular UPI ring + inflow burst + GST gap + name mismatch | **Score WITHHELD · Decline + EDD** |
| **Anita** General Store | Kirana (NTC) | No credit history, steady UPI, consistent EPFO | Confidence-capped, score intact → **CGTMSE ₹5L** |
| **Vikram** Electronics | Services | −8%/mo inflows, rising bounces, growing GST delays | Runway 24d → **WC line before distress** |

> Thin-file ≠ low score: Anita's missing GST lowers **confidence**, never her score. Financial inclusion, engineered.

## 🚀 Quickstart

```bash
git clone https://github.com/jaisogani-ai/Lifeline-Intelligence-.git
cd Lifeline-Intelligence-
make demo        # seeds DB → trains LightGBM → warms caches → backend :8000 + frontend :5173 → opens browser
```

<details>
<summary>Manual steps / all make targets</summary>

```bash
make install     # python venv + pip + npm install
make seed        # regenerate DB, model, explainer cache (idempotent)
make backend     # uvicorn on :8000  (OpenAPI docs at /docs)
make frontend    # vite on :5173
make test        # 38-test pytest suite (~2s, fully offline)
make smoke       # hits every endpoint × 5 personas
make stop        # kill background servers
```

**Optional — live Claude explanations:** copy `backend/.env.example` → `backend/.env`, add your `ANTHROPIC_API_KEY`. Without it, pre-written templates load — the demo never depends on the network.

**Demo mode:** press **D** (or add `?demo=1`) → auto-plays Meera's rescue then Suresh's fraud catch.

**Deep links:** `/?view=banker&tab=fraud&msme=suresh` jumps straight to any screen.

</details>

## 🔌 API Surface

FastAPI · OpenAPI docs at `/docs` (branded as the ULI/OCEN integration spec) · every `analyze` <3s, returns `X-Analyze-Duration-Ms`.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/msme/{id}/analyze` | Run the full 8-agent pipeline |
| `GET` | `/msme/{id}/healthcard` | 6-dimension score + runway + SHAP drivers + profile |
| `GET` | `/msme/{id}/fraud` | Risk level + cycles + render-ready graph (ring layout hints) |
| `GET` | `/msme/{id}/buyers` | Buyer delays, concentration, coherent receivables book |
| `GET` | `/msme/{id}/rescue` | Product recommendations + reason chains + documents |
| `POST` | `/msme/{id}/rescue/simulate` | Apply intervention → recomputed runway (the 43→220 moment) |
| `POST` | `/msme/{id}/whatif` | Server-side Grow-Path re-scoring `{actions:[…], boost}` |
| `GET` | `/msme/{id}/transcript` | The 8-agent debate trail (verdict/severity/ms per agent) |
| `GET` | `/msme/{id}/explanation` | Hinglish owner message + structured RM brief |
| `GET` | `/portfolio/summary` | Command Center stats (financeable ₹, fraud blocked ₹, …) |
| `GET` | `/portfolio/action-queue` | **The RM to-do list** — ranked, with revenue opportunity |
| `GET` | `/governance/model-card[.md]` | Model Governance Pack (JSON / Markdown download) |
| `GET` | `/audit/{msme_id}` · `/audit/verify` | Hash-chain blocks · full-chain integrity check |

## 🔐 Security & Key Handling

- **The Anthropic API key never touches this repo.** It lives in `backend/.env` — `chmod 600`, listed in `.gitignore` **and** `.dockerignore`. CI-graded audit in the commit history: zero secrets in any tracked file, ever.
- Deployed platforms get the key via **encrypted environment secrets** (HF Space Secrets / Render env vars) — prompted at deploy time by `render.yaml`, never stored in code.
- Model spend is capped **in code**: `ALLOWED_MODELS = {haiku-4.5, sonnet-5}` — a leaked key still can't run expensive models through this app.
- Identity fields are used only for entity-consistency checks; **no demographic features** enter the model (see the Model Card's fairness note).
- Tests are hermetic: the suite strips the API key so CI can never make network calls.

## 📁 Repository Layout

```
lifeline/
├── backend/
│   ├── agents/            # the 8 agents + orchestrator + hash-chain governance
│   ├── api/               # routes, action-queue ranking, model card, MSMED S.16 finance
│   ├── data/              # persona generator, seeder, LightGBM trainer
│   ├── models/            # SQLAlchemy ORM + Pydantic schemas
│   ├── tests/             # 38 tests — incl. guarded "money moment" tests
│   └── config.py          # .env loading (secrets never logged)
├── frontend/
│   └── src/               # React 18 + Tailwind — Action Queue, Forensics, Health Card…
├── docs/screenshots/      # what you see above
├── Dockerfile             # single-container deploy (HF Spaces / Render)
├── render.yaml            # one-click Render blueprint
├── Makefile               # make demo · test · smoke · seed
└── DEMO-CHECKLIST.md      # T-1h go/no-go list for presentation day
```

## 🧪 Verification

```
38 passed in 2.2s
```

Guarded forever-green tests include: Meera's rescue lifts runway ≥90d · Suresh's ring is detected AND his score is withheld · 43B(h) compound known-value ₹30,225.00 · action queue ranks the right MSME first · audit chain detects tampering · thin-file Anita keeps her score.

---

<div align="center">

**Built with** FastAPI · SQLAlchemy · LightGBM · SHAP · NetworkX · scikit-learn · rapidfuzz · Claude Haiku 4.5 · React 18 · Vite · Tailwind · Recharts · react-force-graph

*Synthetic sandbox data only. Not production credit advice. Calibration on the real book is step one of the pilot.*

**LIFELINE — because the best NPA is the one that never happened.** 🫀

</div>
