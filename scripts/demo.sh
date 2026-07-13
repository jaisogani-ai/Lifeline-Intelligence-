#!/usr/bin/env bash
# LIFELINE — one-command demo: seed → backend → frontend → open browser
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
PY="$BACKEND/.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "→ Creating Python venv (first-time only)"
  python3.11 -m venv "$BACKEND/.venv"
  "$BACKEND/.venv/bin/pip" install --upgrade pip
  "$BACKEND/.venv/bin/pip" install -r "$BACKEND/requirements.txt"
fi

if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "→ Installing frontend dependencies"
  (cd "$FRONTEND" && npm install)
fi

echo "→ Seeding DB + training model + warming cache"
(cd "$ROOT" && "$PY" -m backend.data.seed)

echo "→ Capturing mock JSON for offline fallback"
(cd "$ROOT" && "$BACKEND/.venv/bin/uvicorn" backend.main:app --host 127.0.0.1 --port 8000 --log-level warning) &
BACKEND_PID=$!
sleep 3

python3 - <<'PY'
import json, urllib.request, urllib.error
def get(path):
    return urllib.request.urlopen('http://127.0.0.1:8000'+path).read().decode()
open('frontend/public/mockData/msme-list.json','w').write(get('/msme/list'))
open('frontend/public/mockData/portfolio-summary.json','w').write(get('/portfolio/summary'))
open('frontend/public/mockData/model-card.json','w').write(get('/governance/model-card'))
lst = json.loads(get('/msme/list'))
for m in lst:
    slug = m['slug']; mid = m['id']
    for endpoint in ['healthcard','fraud','buyers','runway','rescue','explanation']:
        open(f'frontend/public/mockData/{slug}-{endpoint}.json','w').write(get(f'/msme/{mid}/{endpoint}'))
print(f'→ Wrote mock JSON for {len(lst)} personas')
PY

echo "→ Starting Vite dev server"
(cd "$FRONTEND" && npm run dev) &
FRONTEND_PID=$!

sleep 4
URL="http://localhost:5173/?demo=1"
echo "→ Opening $URL"
if command -v open >/dev/null 2>&1; then
  open "$URL"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL"
fi

echo ""
echo "LIFELINE is up:"
echo "  Backend  http://localhost:8000  (docs at /docs)"
echo "  Frontend http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true" INT TERM EXIT
wait
