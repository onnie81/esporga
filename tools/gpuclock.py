# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per run of the batches matching a pattern: median frame time and the GPU clock and busy share the telemetry saw
over the last two thirds of the run, then the same per game, gate (`<tag>-<mode>`) and core. A core that gives the GPU less work can get a lower
clock from the governor, and a state that waits on the GPU then runs slower.
usage: gpuclock.py <batch pattern> [game pattern]   (SQL LIKE patterns)"""
import csv, json, os, sqlite3, statistics as S, sys
H = os.environ.get('ESPORGA_HOME', 'data')
c = sqlite3.connect(f'file:{H}/esporga.db?mode=ro', uri=True, timeout=30)
q = ("select id, batch, spec from jobs where status='done' and batch like ? and json_extract(spec,'$.game') like ? "
     "order by batch, id")
per_core = {}
for jid, batch, spec in c.execute(q, (sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '%')):
    sp = json.loads(spec)
    if sp.get('rep', 0) == -1:
        continue
    try:
        frames = [int(l.split()[1]) / 1000 for l in open(f'{H}/results/{jid}/frames.log')][60:]
        rows = list(csv.DictReader(open(f'{H}/results/{jid}/telemetry.csv')))
    except (FileNotFoundError, IndexError, ValueError):
        continue
    rows = rows[len(rows) // 3:]
    if not frames or not rows:
        continue
    ms = S.median(frames)
    mhz = S.mean(float(r['gpu_freq']) for r in rows) / 1e6
    busy = S.mean(float(r['gpu_busy']) for r in rows)
    core = sp['core']['name']
    print(f'{batch:24} {core:16} ms {ms:7.3f}  gpu {mhz:4.0f} MHz  busy {busy:4.1f}%')
    per_core.setdefault((sp.get('game'), '-'.join(batch.split('-')[:2]), core), []).append((ms, mhz))
print()
for (game, gate, core), v in sorted(per_core.items()):
    print(f'{game:32} {gate:12} {core:16} runs {len(v):3}  ms {S.mean(x[0] for x in v):7.3f}  '
          f'gpu {S.mean(x[1] for x in v):4.0f} MHz ({min(x[1] for x in v):.0f}-{max(x[1] for x in v):.0f})')
