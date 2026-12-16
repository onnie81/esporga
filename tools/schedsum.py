# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per batch of p_d_gtrace runs: mean frame time (frames 61 on), and per frame of the traced window the run queue
wait and run time of the GPU thread (the busiest libesporga_runn) and the guest, and the guest's VBlank waits.
usage: schedsum.py <batch prefix>..."""
import os, json, sqlite3, statistics as S, sys
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')

c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=60)
R = f'{HOME}/results'
for pre in sys.argv[1:]:
    for batch in [b for (b,) in c.execute("select distinct batch from jobs where batch like ? order by batch", (pre + '%',))]:
        rows = []
        for jid, spec in c.execute("select id, spec from jobs where batch=? and status='done'", (batch,)):
            if json.loads(spec).get('rep', 0) < 0:
                continue
            ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
            th, ev = {}, []
            for line in open(f'{R}/{jid}/trace.txt'):
                p = line.split()
                if p[0] == '#':
                    k = p.index('run_us')
                    th.setdefault(' '.join(p[2:k]), []).append((int(p[k + 1]), int(p[k + 3]), p[-1]))
                else:
                    ev.append((int(p[0]), int(p[1])))
            ev.sort()
            fr = [t for t, i in ev if i == 12]
            n = max(1, len(fr) - 1)
            host = max(th.get('libesporga_runn', [(0, 0, '?')]))
            guest = th.get('GuestCPU', [(0, 0, '?')])[0]
            vb, open_t = 0, None
            for t, i in ev:
                if i == 1:
                    open_t = t
                elif i == 2 and open_t is not None:
                    vb += t - open_t
                    open_t = None
            rows.append((ft.mean(), host[1] / n / 1e3, host[0] / n / 1e3, guest[1] / n / 1e3, guest[0] / n / 1e3,
                         vb / n / 1e6, host[2], guest[2]))
        if rows:
            m = [S.mean(r[k] for r in rows) for k in range(6)]
            print(f'{batch:28s} frame {m[0]:.2f} ms | GPU thread queue wait {m[1]:.3f} run {m[2]:.2f} | '
                  f'guest queue wait {m[3]:.3f} run {m[4]:.2f} | VBlank wait {m[5]:.3f} | cpus host {",".join(r[6] for r in rows)} guest {",".join(r[7] for r in rows)}')
