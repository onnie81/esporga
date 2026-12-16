# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Two gates, state by state: median of per-rep median frame times (frames 61 on) of one core in each mode, old gate
against new, with the ratio old/new.  usage: xcmp.py <old tag> <old core> <new tag> <new core>"""
import os, json, sqlite3, statistics as S, sys
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')

ot, oc, nt, nc = sys.argv[1:5]
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=30)
R = f'{HOME}/results'


def load(tag, core):
    d = {}
    for jid, batch, spec in c.execute("select id, batch, spec from jobs where batch like ? and status='done'", (tag + '-%',)):
        s = json.loads(spec)
        if s.get('rep', 0) == -1 or s['core']['name'] != core:
            continue
        mode = batch.split('-')[1]
        try:
            ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
        except OSError:
            continue
        if len(ft):
            d.setdefault((s['game'][:26], s['state']['frame']), {}).setdefault(mode, []).append(
                (float(np.median(ft)), float(np.percentile(ft, 95))))
    return d


o, n = load(ot, oc), load(nt, nc)
modes = ['off', 'a0', 'a1']
rat = {m: [] for m in modes}
print(f"{'state':26}" + ''.join(f'{m:>22}' for m in modes))
for k in sorted(n):
    row = f'{k[0]:26}'
    for m in modes:
        if m in o.get(k, {}) and m in n[k]:
            om = S.median(x[0] for x in o[k][m]); nm = S.median(x[0] for x in n[k][m])
            op = S.median(x[1] for x in o[k][m]); np_ = S.median(x[1] for x in n[k][m])
            rat[m].append((om / nm, op / np_, k[0]))
            row += f'  {om:5.2f}>{nm:5.2f} {om / nm:4.2f}/{op / np_:4.2f}'
        else:
            row += f'{"":>22}'
    print(row)
for m in modes:
    if rat[m]:
        r = [x[0] for x in rat[m]]; p = [x[1] for x in rat[m]]
        w = min(rat[m])
        print(f'{m}: n={len(r)} median {S.median(r):.3f} worst {w[0]:.3f} ({w[2]}) p95 median {S.median(p):.3f} worst {min(p):.3f}')
