# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Done runs of one device by core and settings signature: runs, states, batches, last day.
usage: inv.py <device> [core pattern]"""
import fnmatch, json, os, sqlite3, sys, time
from collections import defaultdict

HOME = os.environ.get('ESPORGA_HOME', 'data')

device = sys.argv[1]
pat = sys.argv[2] if len(sys.argv) > 2 else '%'
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=30)
agg = defaultdict(lambda: [0, set(), set(), 0])
for batch, spec, fin in c.execute("select batch, spec, finished from jobs where device=? and status='done'", (device,)):
    s = json.loads(spec)
    core = s['core']['name']
    if s.get('rep', 0) == -1 or not fnmatch.fnmatch(core, pat.replace('%', '*')):
        continue
    e, o = s.get('env', {}), s.get('options', {})
    mode = 'a1' if e.get('AZAHAR_GPU_FRAMES_AHEAD') == '1' else 'a0' if e.get('AZAHAR_GPU_MODE') == 'threaded' else 'off'
    sig = f"{'gate' if 'AZAHAR_RENDER_DELAY_US' in e else 'opts'} as{e.get('AZAHAR_ASYNC_SHADERS')} res{o.get('citra_resolution_factor', '-')} {mode}"
    a = agg[(core, sig)]
    a[0] += 1; a[1].add((s['game'], s['state']['frame'])); a[2].add(batch.split('-')[0]); a[3] = max(a[3], fin or 0)
for (core, sig), (n, st, b, f) in sorted(agg.items(), key=lambda x: -x[1][3]):
    print(f"{core:18s} {sig:22s} runs {n:5d} states {len(st):3d} {time.strftime('%m-%d', time.gmtime(f))} {','.join(sorted(b))[:70]}")
