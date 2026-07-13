#!/usr/bin/env bash
# LIFELINE end-to-end smoke test — hits every endpoint for every persona.
set -euo pipefail

BASE="${BASE:-http://localhost:8000}"

if ! curl -sf "$BASE/health" >/dev/null; then
  echo "Backend not reachable at $BASE — start it with 'make backend' first." >&2
  exit 1
fi

pass() { printf "  \033[32m✓\033[0m %s\n" "$1"; }
fail() { printf "  \033[31m✗\033[0m %s\n" "$1"; FAILED=1; }
FAILED=0

echo "Portfolio + governance endpoints:"
for path in "/msme/list" "/portfolio/summary" "/portfolio/action-queue" "/governance/model-card" "/audit/verify"; do
  if curl -sf "$BASE$path" >/dev/null; then pass "$path"; else fail "$path"; fi
done

echo "Per-MSME endpoints:"
IDS=$(curl -s "$BASE/msme/list" | python3 -c "import json,sys; print(' '.join(str(m['id']) for m in json.load(sys.stdin)))")
for id in $IDS; do
  for endpoint in "healthcard" "fraud" "buyers" "runway" "rescue" "explanation" "pipeline" "transcript"; do
    if curl -sf "$BASE/msme/$id/$endpoint" >/dev/null; then
      pass "MSME $id /$endpoint"
    else
      fail "MSME $id /$endpoint"
    fi
  done
  # POST what-if
  if curl -sf -X POST "$BASE/msme/$id/whatif" -H 'Content-Type: application/json' -d '{"actions":["gst"],"boost":5}' >/dev/null; then
    pass "MSME $id /whatif"
  else
    fail "MSME $id /whatif"
  fi
done

if [ "$FAILED" -eq 0 ]; then
  echo ""
  echo "All endpoints healthy."
  exit 0
fi
echo ""
echo "Smoke test failed." >&2
exit 1
