# LIFELINE Frontend

React 18 · Vite · TypeScript · Tailwind v3.4 · recharts · react-force-graph-2d.

## Local run

```bash
npm install
npm run dev            # http://localhost:5173
```

The Vite dev server proxies `/msme`, `/portfolio`, `/governance`, `/audit`,
`/health` to `http://localhost:8000`. If the backend is down, every fetch falls
back to the JSON snapshots under `public/mockData/` so the demo still works.

## Views

- **MSME View** — health gauge + huge runway countdown + 6 dimension cards +
  90-day Grow Path + receivables + 43B(h) interest calculator.
- **Banker Console** — Portfolio Command Center hero strip + 5 tabs
  (`Portfolio · Fraud Forensics · Rescue · Audit · Integration`).

## Demo mode

Add `?demo=1` to the URL or press **D** to trigger the Meera → Suresh
choreography:
1. Meera loads → runway animates → banker rescue tab opens → approve
   Invoice Discounting → runway animates upward
2. Suresh loads → banker fraud tab opens → red cycle graph pulses
