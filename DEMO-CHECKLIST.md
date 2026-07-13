# LIFELINE — T-1h Demo Checklist

Run this list one hour before the demo. Every item must be **green** before you
walk to the stage.

## Environment

- [ ] Laptop plugged in, battery at 100%
- [ ] External monitor / projector cable tested (HDMI / USB-C)
- [ ] Display scaling correct (Retina scaled to 1440×900 or 1680×1050)
- [ ] Wi-Fi off (demo is fully offline)
- [ ] Notifications silenced (Slack, calendar, email)
- [ ] Chrome / Safari zoom at 100%; hide bookmarks bar

## Backend

- [ ] `make seed` runs to completion in <60s
- [ ] `data/lifeline.db` exists
- [ ] `data/model.pkl` exists (LightGBM trained)
- [ ] `data/explainer_cache.json` exists and non-empty
- [ ] `data/audit_chain.jsonl` exists with >40 blocks
- [ ] `make backend` starts uvicorn on :8000 without errors
- [ ] `curl http://localhost:8000/health` returns `{"status":"ok"}`

## Smoke test

- [ ] `make smoke` — every endpoint 200 for every persona
- [ ] `make test` — all 22 pytest tests pass, especially:
  - `test_meera_runway_stressed_then_rescued`
  - `test_suresh_fraud_high_with_cycle`
  - `test_portfolio_command_center_stats`
  - `test_model_card_complete`
  - `test_governance_chain_detects_tampering`

## Frontend

- [ ] `make frontend` starts Vite on :5173
- [ ] http://localhost:5173 loads without console errors
- [ ] MSME picker shows all 5 personas
- [ ] Rajesh card renders — score 90+, green gauge, runway 365d
- [ ] Meera card renders — runway animation lands **<60 days**
- [ ] Suresh card renders — fraud badge visible even in MSME view
- [ ] Anita card renders — confidence <85%, overall score >20
- [ ] Vikram card renders — declining trend visible

## Banker Console — the money moments

- [ ] Toggle to Banker Console — opens on the **Action Queue** tab
- [ ] Action Queue ranks Suresh #1 (Risk / Freeze), then Meera & Vikram as the
      top lending actions, each with a one-line WHY + revenue opportunity
- [ ] "Book opportunity" headline shows aggregate ₹ across the queue
- [ ] Portfolio tab: Suresh row shows a red **"Integrity failure"** chip (no
      numeric score) — a fraud MSME never outranks honest-stressed Meera
- [ ] Rescue tab → any MSME → **"How 8 agents reached this decision"** transcript
      renders (Evidence FLAG → Fraud ring confirmed → Survival withheld → Decline)
- [ ] MSME view → profile chip reads e.g. "Manufacturer — receivables-weighted model"
- [ ] MSME view → Grow Path: tick actions → projected runway/score/ticket
      recompute **server-side** (not a client estimate)
- [ ] Receivables → 43B(h) calculator: ₹10,00,000 @ 105 days → **₹30,225.00**
      (compound, MSMED Act S.16 label)
- [ ] Portfolio Command Center hero strip animates in with all 4 stats:
  - ₹XX L financeable receivables (non-zero)
  - ₹YY L fraud exposure blocked (non-zero due to Suresh)
  - Rescued count (≥1)
  - NTC onboarded (≥1)
- [ ] Portfolio table sortable; HIGH-fraud row (Suresh) pulses red
- [ ] Detail drawer opens with SHAP bar chart + confidence meter
- [ ] Rescue tab → select Meera → **Invoice Discounting / TReDS** card visible
  - [ ] Click "Approve & simulate" → runway animates 47 → 120+ days
  - [ ] Portfolio Command Center "rescued" count ticks up
- [ ] Fraud Forensics tab → select Suresh
  - [ ] Force graph loads within 3 seconds
  - [ ] Red cycle nodes (A / B / C / D style names) visible
  - [ ] Marching-ants animation on cycle edges
  - [ ] Evidence list mentions "circular transaction ring"
- [ ] Audit tab
  - [ ] Model Card renders inline with SHAP bar chart
  - [ ] "Download .md" works and file opens cleanly
  - [ ] Vertical timeline of hash-chain blocks visible
  - [ ] "Verify Chain" returns green
- [ ] Integration tab
  - [ ] Endpoint groups render
  - [ ] "Run /analyze" button — timer shows real ms, target <3000
  - [ ] Response JSON preview populated
  - [ ] "Open OpenAPI Spec" opens `/docs` in new tab (Swagger UI)

## Demo choreography

- [ ] Reload with `?demo=1` — Meera → Suresh sequence plays end-to-end
- [ ] Press **D** to toggle demo mode off and back on

## Fallback / disaster recovery

- [ ] Kill the backend (`kill $(lsof -ti:8000)`)
- [ ] Refresh browser — mock JSON fallback keeps every view populated
- [ ] Restart backend, refresh — live data returns
- [ ] Backup demo video recorded to `~/lifeline-demo-backup.mp4` (offline copy)
- [ ] Second laptop primed with same repo + `make demo` tested

## Tampering demo (optional but killer)

```bash
echo '{"tampered":true}' >> backend/data/audit_chain.jsonl
```

- [ ] Reload Audit tab
- [ ] Click "Verify Chain" → red "Chain compromised at block N" message

Remember to restore the chain after: `make seed` regenerates it clean.

## Presenter notes

- Open with the Banker Console — the Portfolio Command Center is your
  strongest visual anchor
- Meera rescue = business impact (₹47d → 120d)
- Suresh fraud = risk containment (red graph, cinematic)
- Anita CGTMSE = inclusion (thin-file, still scored)
- Integration tab = "yes, this deploys into your systems"
- Model Card = "yes, your Model Risk team can file this"
