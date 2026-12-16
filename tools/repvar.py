# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Per batch prefix: for each state, core and shot, how many distinct pictures its reps give (pixels over 8 apart
count as different). usage: repvar.py <batch prefix> [shot...]"""
import os, json, sqlite3, sys
import numpy as np
from PIL import Image

HOME = os.environ.get('ESPORGA_HOME', 'data')

prefix = sys.argv[1]
shots = sys.argv[2:] or ['40', '420']
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=30)
by = {}
for i, b, l, s, sp in c.execute("select id,batch,label,state,spec from jobs where batch like ? and state='done' order by id", (prefix + '%',)):
    spec = json.loads(sp)
    by.setdefault((b, spec['game'][:24], l.split('/')[0]), []).append(i)
for (b, g, core), ids in sorted(by.items()):
    out = []
    for shot in shots:
        pics = []
        for i in ids:
            try:
                pics.append(np.asarray(Image.open(f'{HOME}/results/{i}/shot_{shot}.png').convert('RGB')).astype(np.int16))
            except OSError:
                pass
        groups = []
        for p in pics:
            for gr in groups:
                if gr[0].shape == p.shape and int((np.abs(gr[0] - p).max(axis=2) > 8).sum()) == 0:
                    gr.append(p)
                    break
            else:
                groups.append([p])
        out.append(f'{shot}:{len(groups)}/{len(pics)}')
    print(f'{b:16} {g:24} {core:10}', ' '.join(out))
