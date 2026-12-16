# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per run of a batch prefix: mean frame time (frames 61 on) and the spin windows after frame 40: how many, how many
with the spin off, and the run queue wait/wakes of each window that turned it off.
usage: spinwin.py <batch prefix>"""
import json, os, re, sqlite3, statistics as S, sys
H = os.environ.get('ESPORGA_HOME', 'data')
c = sqlite3.connect(f'file:{H}/esporga.db?mode=ro', uri=True)
for jid, b, spec in c.execute("select id, batch, spec from jobs where batch like ? and status='done' order by id", (sys.argv[1] + '%',)):
    s = json.loads(spec)
    d = f'{H}/results/{jid}'
    try:
        ft = [int(l.split()[1]) / 1000 for l in open(f'{d}/frames.log')][60:]
    except OSError:
        continue
    after, w = False, []
    for l in open(f'{d}/runner.log', errors='replace'):
        if '[runner] frame 40 ' in l:
            after = True
        m = re.search(r'\[spinwin\] spin (\d) window_us (\d+) wait_us (\d+) wakes (\d+)', l)
        if m and after:
            w.append(tuple(map(int, m.groups())))
    off = sum(1 for x in w if x[0] == 0)
    trig = [f'{x[2]}/{x[3]}' for i, x in enumerate(w) if x[0] == 1 and i + 1 < len(w) and w[i + 1][0] == 0]
    print(jid, b, s['core']['name'], 'rep', s.get('rep'), 'mean %.3f' % S.mean(ft), 'win', len(w), 'off', off, 'trig', ' '.join(trig))
