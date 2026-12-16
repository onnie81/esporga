#!/bin/bash
# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
# The tools against a real server: a local server, the server's fake agent (the server sends it the ROM), a gate of
# two cores in two modes on a synthetic golden, then pairsum and perfdoc on the results. usage: tests/smoke.sh
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SERVER=${ESPORGA_SERVER:-$ROOT/server/esporga.py}
AGENT=${ESPORGA_FAKE_AGENT:-$(dirname "$SERVER")/fake_agent.py}
T=$(mktemp -d)
cleanup() { kill $SRV $AG 2>/dev/null || true; wait 2>/dev/null || true; rm -rf "$T"; }
trap cleanup EXIT

python3 - "$T" <<'PY'
import json, os, sys
t = sys.argv[1]
def write(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'wb').write(b)
write(f'{t}/goldens/demo/manifest.json', json.dumps({'title': 'Demo', 'rom': 'demo/demo.3ds',
      'states': [{'frame': 600, 'state': 'states/600.state'}]}).encode())
write(f'{t}/goldens/demo/states/600.state', b'state')
for core in ('a', 'b'):
    write(f'{t}/cores/{core}/azahar_libretro.so', core.encode())
    write(f'{t}/cores/{core}/build.json', b'{}')
write(f'{t}/server-roms/demo/demo.3ds', os.urandom(4096))
PY

PORT=$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
export ESPORGA_HOME=$T/data ESPORGA_GOLDENS=$T/goldens ESPORGA_CORES=$T/cores ESPORGA_ROMS=$T/server-roms ESPORGA_SERVER=$SERVER
python3 "$SERVER" serve --port "$PORT" 2> "$T/server.log" &
SRV=$!
for _ in $(seq 50); do curl -sf "http://127.0.0.1:$PORT/v1/ping" > /dev/null && break; sleep 0.1; done

mkfifo "$T/agent.out"
python3 "$AGENT" "http://127.0.0.1:$PORT" "$T/agent" --roms "$T/roms" --jobs 12 > "$T/agent.out" &
AG=$!
exec 3< "$T/agent.out"
read -r line <&3
python3 "$SERVER" approve "${line##* }" --name dev1 --send-roms > /dev/null

echo "demo 600" > "$T/states.txt"
"$ROOT/tools/submit_list.sh" dev1 "$T/states.txt" s1 a,b 2 "$ROOT/settings/defaults.env" \
    off= a1="$ROOT/settings/gpu-1-ahead.env" > /dev/null
cat <&3 > /dev/null
wait $AG

python3 "$ROOT/tools/pairsum.py" s1-off- a b | tail -1
cat > "$T/spec.json" <<'EOF'
{"title": "Smoke", "batch": "s1",
 "columns": [{"label": "a", "core": "a", "mode": "off"}, {"label": "b", "core": "b", "mode": "off"},
             {"label": "b one ahead", "core": "b", "mode": "a1"}]}
EOF
python3 "$ROOT/tools/perfdoc.py" "$T/spec.json" "$T/smoke.md"
grep -q '^| b | 1 | 1.00x' "$T/smoke.md" && grep -q '^| demo | 600 | 5.00 | 5.00 | 5.00 |' "$T/smoke.md" ||
    { cat "$T/smoke.md"; exit 1; }
echo "smoke ok"
