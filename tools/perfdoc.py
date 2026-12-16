# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Writes a Markdown comparison of several builds from the Esporga results of one batch tag, as a spec file describes it.
usage: perfdoc.py <spec.json> <out.md>"""
import hashlib, json, os, sqlite3, statistics as S, sys, time
import numpy as np

HOME = os.environ.get('ESPORGA_HOME', 'data')
R = f'{HOME}/results'
spec = json.load(open(sys.argv[1]))
out = sys.argv[2]
cols = spec['columns']
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=60)


def column(batch, core):
    mode = batch.split('-')[1] if batch.count('-') >= 2 else 'off'
    return next((i for i, col in enumerate(cols) if col.get('mode', 'off') == mode and col['core'] == core), None)


def collect(pattern):
    data, shots, failed, pending, last = {}, {}, {}, set(), 0
    for jid, batch, js, state, status, fin in c.execute(
            'select id, batch, spec, state, status, finished from jobs where batch like ?', (pattern,)):
        s = json.loads(js)
        if s.get('rep', 0) == -1:
            continue
        i = column(batch, s['core']['name'])
        if i is None:
            continue
        k = (s['game'], s['state']['frame'])
        if state in ('queued', 'running'):
            pending.add(k)
            continue
        try:
            if status != 'done':
                raise ValueError
            ft = np.array([int(l.split()[1]) for l in open(f'{R}/{jid}/frames.log')][60:]) / 1000.0
            if not len(ft):
                raise ValueError
        except (OSError, ValueError, IndexError):
            failed.setdefault(k, set()).add(i)
            continue
        last = max(last, fin or 0)
        data.setdefault(k, {}).setdefault(i, []).append(float(ft.mean()))
        for f in os.listdir(f'{R}/{jid}'):
            if f.endswith('.png'):
                digest = hashlib.md5(open(f'{R}/{jid}/{f}', 'rb').read()).hexdigest()
                shots.setdefault(k, {}).setdefault(i, set()).add((f, digest))
    return data, shots, failed, pending, last


def name(g):
    for cut in ('_USA', '_EUR', '_JPN', '_En_'):
        g = g.split(cut)[0]
    return g.replace('_-_', ': ').replace('_s_', "'s ").replace('_', ' ')


data, shots, failed, pending, last = collect(spec['batch'] + '-%')
keys = sorted(set(data) | set(failed) | pending, key=lambda k: name(k[0]).lower())
done = [k for k in keys if k not in pending]


def cell(k, i):
    if i in data.get(k, {}):
        return f'{S.mean(data[k][i]):.2f}'
    return 'crash' if i in failed.get(k, set()) else ''


def same(k, i, j):
    a, b = shots.get(k, {}).get(i), shots.get(k, {}).get(j)
    return '' if not a or not b else 'same' if a & b else 'differ'


def summary(ref):
    rows = ['| Build | States | Median speed | Faster by 2% or more | Slower by 2% or more |', '|---|---|---|---|---|']
    for i, col in enumerate(cols):
        if i == ref:
            continue
        r = [S.mean(data[k][ref]) / S.mean(data[k][i]) for k in done if ref in data.get(k, {}) and i in data.get(k, {})]
        if r:
            rows.append(f'| {col["label"]} | {len(r)} | {S.median(r):.2f}x | {sum(x > 1.02 for x in r)} | '
                        f'{sum(x < 0.98 for x in r)} |')
    return rows


stamp = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(last)) if last else 'pending'
L = [f'# {spec["title"]}', '', f'Mean frame time in ms, lower is faster. {len(done)} of {len(keys)} states measured, '
     f'last result {stamp}.', '']
L += spec.get('intro', [])
for ref in spec.get('against', [0]):
    L += ['', f'## Against {cols[ref]["label"]}', ''] + summary(ref)
crashed = ', '.join(f'{col["label"]} {sum(i in failed.get(k, set()) and i not in data.get(k, {}) for k in done)}'
                    for i, col in enumerate(cols))
L += ['', f'Crashed states: {crashed}.', '', '## By state', '']
ref = spec.get('pictures_against', 0)
pic_cols = [i for i in range(len(cols)) if i != ref and cols[i].get('pictures', True)]
L.append('| Game | Frame | ' + ' | '.join(col.get('short', col['label']) for col in cols) + ' | ' +
         ' | '.join(f'{cols[i].get("short", cols[i]["label"])} pictures' for i in pic_cols) + ' |')
L.append('|---|---:|' + '---:|' * len(cols) + '---|' * len(pic_cols))
for k in keys:
    if k in pending and k not in data:
        L.append(f'| {name(k[0])} | {k[1]} |' + ' |' * len(cols) + ' pending |' + ' |' * (len(pic_cols) - 1))
        continue
    L.append(f'| {name(k[0])} | {k[1]} | ' + ' | '.join(cell(k, i) for i in range(len(cols))) + ' | ' +
             ' | '.join(same(k, i, ref) for i in pic_cols) + ' |')
L += ['', f'Pictures: whether the screenshots match {cols[ref]["label"]}\'s.', '']
open(out, 'w').write('\n'.join(L))
print(f'{out}: {len(done)}/{len(keys)} states')
