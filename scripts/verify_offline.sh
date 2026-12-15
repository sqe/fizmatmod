#!/usr/bin/env bash
# Offline verification harness for FizMatMod.
# Runs: unit tests (under the offline guard), API smoke test on 127.0.0.1:8765
# (under the offline guard), and a static network audit of code files.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/4: unit tests (offline guard active) =="
python3 -m pytest tests/ -q

echo "== 2/4: API smoke test (offline guard active) =="
python3 scripts/run_api.py &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT
sleep 3
for path in /api/health /api/state /api/adapters; do
  echo "   GET $path"
  curl -fsS --max-time 10 "http://127.0.0.1:8765$path" > /dev/null && echo "   OK $path"
done
echo "   POST /api/simulate"
curl -fsS --max-time 30 -X POST "http://127.0.0.1:8765/api/simulate" \
  -H "Content-Type: application/json" \
  -d '{"q0":[50,100,2,80,5],"p0":[7,-5,-0.2,8,0],"t_span":[0,1],"dt":0.05,"integrator":"ruth_forest"}' \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print('   OK simulate: max_abs_drift=%.3g action=%.3g' % (d['max_abs_drift'], d['action_integral']))"
kill $API_PID 2>/dev/null || true
trap - EXIT

echo "== 3/4: static network audit =="
python3 scripts/check_no_network.py

echo "== 4/4: synthetic dataset determinism =="
python3 - << 'PY'
import hashlib, pathlib, subprocess, sys
files = sorted(pathlib.Path('data/synthetic').rglob('*.json'))
before = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
subprocess.run([sys.executable, 'scripts/generate_synthetic_data.py'], check=True, capture_output=True)
ok = all(hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest() == h for f, h in before.items())
print('   deterministic:', ok)
sys.exit(0 if ok else 1)
PY

echo "ALL CHECKS PASSED — FizMatMod is offline-ready."
