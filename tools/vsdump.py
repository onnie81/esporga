# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Writes the vertex programs that p_d_vsdump logged in the runs of a batch prefix as <game>_<key>.vs files: lines
"main <n>", "bools <hex>", then "c <start> <hex words>" for code and "s <start> <hex words>" for swizzle data.
usage: vsdump.py <batch prefix> <out dir>"""
import json, os, re, sqlite3, sys
H = os.environ.get('ESPORGA_HOME', 'data')
c = sqlite3.connect(f'file:{H}/esporga.db?mode=ro', uri=True, timeout=30)
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
written = 0
for jid, spec in c.execute("select id, spec from jobs where batch like ? and status='done'", (sys.argv[1] + '%',)):
    game = json.loads(spec)['game'][:20]
    programs = {}
    try:
        lines = open(f'{H}/results/{jid}/runner.log', errors='replace')
    except OSError:
        continue
    for line in lines:
        m = re.search(r'\[vsdump\] ([0-9a-f]{16}) (.*)$', line.rstrip())
        if m:
            programs.setdefault(m.group(1), []).append(m.group(2))
    for key, rows in programs.items():
        p = f'{out}/{game}_{key}.vs'
        if os.path.exists(p):
            continue
        head = rows[0].split()
        with open(p, 'w') as f:
            f.write(f'main {head[1]}\nbools {head[3]}\n')
            for r in rows[1:]:
                f.write(r + '\n')
        written += 1
print('programs', written)
