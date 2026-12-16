# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per state and mode of a batch set (<tag>-<mode>-<state>-<frame>): mean and p95 frame time (frames 61 on), and per
frame from the GPU stats lines after frame 120: guest waits, guest wait us, host busy and idle us, items, host us by
kind (list, fill, transfer, present, flush), tracker flushes and trapped reads.
usage: z0sum.py <tag> [core]"""
import os, json, re, sqlite3, statistics as S, sys
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')

tag = sys.argv[1]
core = sys.argv[2] if len(sys.argv) > 2 else None
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=60)
R = f'{HOME}/results'
ST = re.compile(r'guest waits (\d+) \((\d+) us\), host busy (\d+) us idle (\d+) us, (\d+) items, tracker flushes (\d+) .* reads (\d+) ')
KU = re.compile(r'GPU host us: list (\d+) .* fill (\d+) transfer (\d+) present (\d+) flush (\d+)')
data = {}
for jid, batch, spec in c.execute("select id, batch, spec from jobs where batch like ? and status='done'", (tag + '-%',)):
    s = json.loads(spec)
    if s.get('rep', 0) == -1 or (core and s['core']['name'] != core):
        continue
    mode = batch.split('-')[1]
    try:
        ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
    except OSError:
        continue
    if not len(ft):
        continue
    sts, kus = [], []
    for line in open(f'{R}/{jid}/runner.log', errors='replace'):
        m = ST.search(line)
        if m:
            sts.append([int(x) for x in m.groups()])
        m = KU.search(line)
        if m:
            kus.append([int(x) for x in m.groups()])
    st = np.array(sts[2:-1], dtype=float) if len(sts) > 3 else None
    cum = (np.array(sts[-2], dtype=float) - np.array(sts[2], dtype=float)) if len(sts) > 3 else None
    ku = np.array(kus[2:-1], dtype=float).mean(axis=0) / 60 if len(kus) > 3 else None
    row = [ft.mean(), np.percentile(ft, 95)]
    if st is not None:
        per = st.mean(axis=0) / 60
        n_int = len(sts) - 3
        row += [per[0], per[1], per[2], per[3], per[4], cum[5] / (60 * n_int), cum[6] / (60 * n_int)]
    data.setdefault(s['game'][:22], {}).setdefault(mode, []).append((row, ku))
modes = ['off', 'a0', 'a0s', 'a1']
print(f"{'state':22} {'mode':4} {'ms':>5} {'p95':>5} {'gw/f':>5} {'gwus':>5} {'busy':>5} {'idle':>5} {'it/f':>5} {'fl/f':>5} "
      f"{'rd/f':>6}  host us/f: list fill xfer pres flush")
for g in sorted(data):
    for m in modes + sorted(set(data[g]) - set(modes)):
        if m not in data[g]:
            continue
        rows = [r for r, _ in data[g][m]]
        n = min(len(r) for r in rows)
        avg = [S.mean(r[i] for r in rows) for i in range(n)]
        out = f'{g:22} {m:4} {avg[0]:5.2f} {avg[1]:5.2f}'
        if n > 2:
            out += f' {avg[2]:5.2f} {avg[3]:5.0f} {avg[4]:5.0f} {avg[5]:5.0f} {avg[6]:5.1f} {avg[7]:5.2f} {avg[8]:6.0f}'
        kus = [k for _, k in data[g][m] if k is not None]
        if kus:
            k = np.mean(kus, axis=0)
            out += '  ' + ' '.join(f'{x:4.0f}' for x in k)
        print(out)
