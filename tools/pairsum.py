# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Two cores on the same states: mean frame time (frames 61 on) per state, speedup base/new, and whether the shots match.
usage: pairsum.py <batch prefix> <base core> <new core>"""
import hashlib, json, os, sqlite3, statistics as S, sys
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')

pre, base, new = sys.argv[1:4]
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=30)
R = f'{HOME}/results'
data, shots = {}, {}
for jid, spec in c.execute("select id, spec from jobs where batch like ? and status='done'", (pre + '%',)):
    s = json.loads(spec)
    if s.get('rep', 0) == -1:
        continue
    core = s['core']['name']
    if core not in (base, new):
        continue
    try:
        ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
    except OSError:
        continue
    if not len(ft):
        continue
    k = (s['game'][:28], s['state']['frame'])
    data.setdefault(k, {}).setdefault(core, []).append((float(ft.mean()), float(np.percentile(ft, 95))))
    for f in sorted(os.listdir(f'{R}/{jid}')):
        if f.endswith('.png'):
            shots.setdefault(k, {}).setdefault(core, set()).add((f, hashlib.md5(open(f'{R}/{jid}/{f}', 'rb').read()).hexdigest()))
rat, same = [], 0
for k in sorted(data):
    d = data[k]
    if base not in d or new not in d:
        continue
    b, n = S.mean(x[0] for x in d[base]), S.mean(x[0] for x in d[new])
    bp, np95 = S.mean(x[1] for x in d[base]), S.mean(x[1] for x in d[new])
    rat.append(b / n)
    sh = shots.get(k, {})
    eq = bool(sh.get(base, set()) & sh.get(new, set()))
    same += eq
    print(f'{k[0]:28} {k[1]:6} {b:7.2f} {n:7.2f} {b / n:6.3f}  p95 {bp:6.2f} {np95:6.2f} {bp / np95:6.3f} {"same" if eq else "diff"}')
if rat:
    print(f'n={len(rat)} median {S.median(rat):.3f} min {min(rat):.3f} max {max(rat):.3f} shots-shared {same}/{len(rat)}')
