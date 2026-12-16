# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Mean frame time (frames 61 on) per state for each <batch prefix>:<core> column, then the median ratio of the first
column to each other.  usage: rfx.py <prefix:core> <prefix:core> ..."""
import os, json, sqlite3, statistics as S, sys
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')

cols = [a.split(':') for a in sys.argv[1:]]
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=30)
R = f'{HOME}/results'
data = {}
for i, (pre, core) in enumerate(cols):
    for jid, spec in c.execute("select id, spec from jobs where batch like ? and status='done'", (pre + '%',)):
        s = json.loads(spec)
        if s.get('rep', 0) == -1 or s['core']['name'] != core:
            continue
        try:
            ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
        except OSError:
            continue
        if len(ft):
            data.setdefault((s['game'][:24], s['state']['frame']), {}).setdefault(i, []).append(float(ft.mean()))
rows = [(k, [S.mean(d[i]) for i in range(len(cols))]) for k, d in sorted(data.items()) if len(d) == len(cols)]
print(f"{'state':30s}" + ''.join(f'{p[:6]+":"+cc[-6:]:>15s}' for p, cc in cols))
for (g, f), v in rows:
    print(f'{g:24s} {f:5d}' + ''.join(f'{x:15.2f}' for x in v) + '   ' + ' '.join(f'{v[0] / x:.2f}' for x in v[1:]))
for i in range(1, len(cols)):
    r = [v[0] / v[i] for _, v in rows]
    print(f'col0/col{i}: n={len(r)} median {S.median(r):.3f} min {min(r):.3f} max {max(r):.3f} faster-than-col0 {sum(x > 1 for x in r)}')
