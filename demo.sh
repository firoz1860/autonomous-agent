#!/usr/bin/env bash
# Runs both required test cases against a live server and saves the two .docx
# files locally. Start the server first: `./run.sh` (in another terminal).
set -euo pipefail

HOST="${HOST:-http://localhost:8000}"

run_case() {
  local label="$1" request="$2"
  echo "================ $label ================"
  local resp
  resp="$(curl -s -X POST "$HOST/agent" \
    -H 'Content-Type: application/json' \
    -d "{\"request\": $(python3 -c 'import json,sys;print(json.dumps(sys.argv[1]))' "$request")}")"
  echo "$resp" | python3 -m json.tool
  local url
  url="$(echo "$resp" | python3 -c 'import json,sys;print(json.load(sys.stdin)["document_url"])')"
  local out="${label// /_}.docx"
  curl -s "$HOST$url" -o "$out"
  echo ">> saved $out"
  echo ""
}

run_case "standard_proposal" \
  "Create a business proposal to sell our analytics platform to a mid-size retail chain"

run_case "complex_ambiguous" \
  "we need to get the team aligned on the thing for next quarter, budget is tight but leadership wants everything, just make it work"
