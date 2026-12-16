# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Compares the compiler statistics of two variants of each shader in a vsstat.sh output, paired by file name:
<name><a>.vert against <name><b>.vert.
usage: vsstat_cmp.py <stats.tsv> <suffix a> <suffix b>     e.g. vsstat_cmp.py hp.tsv _s _b"""
import sys
path, sa, sb = sys.argv[1:4]
rows = {}
for line in open(path):
    f = line.rstrip('\n').split('\t')
    name = f[0].removesuffix('.vert')
    stats = dict(x.split('=', 1) for x in f[2:])
    for side, suffix in (('a', sa), ('b', sb)):
        if name.endswith(suffix):
            rows.setdefault((name[:len(name) - len(suffix)], f[1]), {})[side] = stats
keys = [('instr', 'Instruction Count'), ('nop', 'NOPs Count'), ('mov', 'MOV Count'), ('regs', 'Registers used'),
        ('waves', 'Max Waves Per Core'), ('alu', 'cat2 instructions'), ('mad', 'cat3 instructions'),
        ('ss', 'Instructions with SS sync bit')]
print(f"{'shader':44} {'executable':11} " + ' '.join(f'{k:>11}' for k, _ in keys))
total = {k: [0, 0] for k, _ in keys}
for (name, exe), v in sorted(rows.items()):
    if 'a' not in v or 'b' not in v:
        continue
    cells = []
    for k, stat in keys:
        a, b = int(v['a'][stat]), int(v['b'][stat])
        total[k][0] += a
        total[k][1] += b
        cells.append(f'{a:>5}->{b:<5}')
    print(f'{name:44} {exe:11} ' + ' '.join(cells))
print('total ' + ' '.join(f'{k} {a}->{b}' for k, (a, b) in total.items()))
