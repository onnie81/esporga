# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per batch of a prefix, any number of cores: each core's rep means (frames 61 on, warmups left out), their mean, and
the speedup over the base core.
usage: coresum.py <batch prefix> [base core]"""
import json, os, sqlite3, statistics as S, sys
H = os.environ.get('ESPORGA_HOME', 'data')
c = sqlite3.connect(f'file:{H}/esporga.db?mode=ro', uri=True, timeout=30)
d = {}
for jid, b, spec in c.execute("select id, batch, spec from jobs where batch like ? and status='done' order by id", (sys.argv[1] + '%',)):
    s = json.loads(spec)
    if s.get('rep', 0) == -1:
        continue
    try:
        ft = [int(l.split()[1]) / 1000 for l in open(f'{H}/results/{jid}/frames.log')][60:]
    except OSError:
        continue
    d.setdefault(b, {}).setdefault(s['core']['name'], []).append(S.mean(ft))
for b in sorted(d):
    base = None
    for core in sorted(d[b], key=lambda k: (k != sys.argv[2], k) if len(sys.argv) > 2 else k):
        v = d[b][core]; m = S.mean(v)
        base = base or m
        print(f'{b:24} {core:8} n{len(v)} mean {m:.3f} x{base / m:.3f}  ' + ' '.join(f'{x:.3f}' for x in v))
