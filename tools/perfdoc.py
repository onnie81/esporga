# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Writes a Markdown comparison of several builds from the Esporga results of one batch tag, as a spec file describes
it, with the screenshots that differ from the reference build's drawn beside it (see shotdiff.py).
usage: perfdoc.py <spec.json> <out.md>"""
import json, os, re, shutil, sqlite3, statistics as S, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shotdiff

HOME = os.environ.get('ESPORGA_HOME', 'data')
R = f'{HOME}/results'
spec = json.load(open(sys.argv[1]))
out = sys.argv[2]
here = os.path.dirname(out) or '.'
images = spec.get('images', os.path.splitext(os.path.basename(out))[0])
c = sqlite3.connect(f'file:{HOME}/esporga.db?mode=ro', uri=True, timeout=60)


def collect(pattern, cols):
    """Per state: mean frame times and run directories by column, failed columns, pending states, last finish."""
    data, runs, failed, pending, last = {}, {}, {}, set(), 0
    for jid, batch, js, state, status, fin in c.execute(
            'select id, batch, spec, state, status, finished from jobs where batch like ?', (pattern,)):
        s = json.loads(js)
        if s.get('rep', 0) == -1:
            continue
        mode = batch.split('-')[1] if batch.count('-') >= 2 else 'off'
        i = next((n for n, col in enumerate(cols)
                  if col.get('mode', 'off') in (mode, '*') and col['core'] == s['core']['name']), None)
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
        runs.setdefault(k, {}).setdefault(i, []).append(f'{R}/{jid}')
    return data, runs, failed, pending, last


def name(g):
    for cut in ('_USA', '_EUR', '_JPN', '_En_'):
        g = g.split(cut)[0]
    return g.replace('_-_', ': ').replace('_s_', "'s ").replace('_', ' ')


def slug(k):
    return re.sub(r'[^a-z0-9]+', '-', name(k[0]).lower()).strip('-') + f'-{k[1]}'


def short(col):
    return col.get('short', col['label'])


def cell(data, failed, k, i):
    if i in data.get(k, {}):
        return f'{S.mean(data[k][i]):.2f}'
    return 'crash' if i in failed.get(k, set()) else ''


def pictures(runs, k, ref, cols, folder, labels):
    """Per column, how its screenshots differ from the reference column's, from the pair of runs that differ least,
    linking a picture of the ones that differ."""
    cells, differing = {}, []
    base = runs.get(k, {}).get(ref)
    for i in cols:
        other = runs.get(k, {}).get(i)
        found = shotdiff.closest(other[:3], base[:3]) if base and other else None
        if not found:
            cells[i] = ''
            continue
        run, reference, result = found
        cells[i] = shotdiff.describe(result)
        if result[0] > 0:
            differing.append((i, run, reference, result[2]))
    if differing:
        # The reference run closest to the most columns, the others compared again against it
        reference = max({d[2] for d in differing}, key=lambda r: sum(d[2] == r for d in differing))
        drawn = [(short(labels[i]), run, deltas if ref_run == reference else shotdiff.compare(run, reference)[2])
                 for i, run, ref_run, deltas in differing]
        path = f'{folder}/{slug(k)}.webp'
        shotdiff.draw(f'{here}/{path}', short(labels[ref]), reference, drawn)
        for i, *_ in differing:
            cells[i] = f'[{cells[i]}]({path})'
    return cells


def summary(data, done, cols, ref, without=()):
    rows = ['| Build | States | Median speed | Faster by 2% or more | Slower by 2% or more |', '|---|---|---|---|---|']
    for i, col in enumerate(cols):
        if i == ref or i in without:
            continue
        r = [S.mean(data[k][ref]) / S.mean(data[k][i]) for k in done if ref in data.get(k, {}) and i in data.get(k, {})]
        if r:
            rows.append(f'| {col["label"]} | {len(r)} | {S.median(r):.2f}x | {sum(x > 1.02 for x in r)} | '
                        f'{sum(x < 0.98 for x in r)} |')
    return rows


PICTURES_NOTE = ('the share of pixels that differ and the PSNR over all of them, higher is closer, from the pair of '
                 'runs that differ least. Each link opens {ref}\'s screenshots, then for every build that differs its '
                 'own and where they differ: {ref}\'s in grey, the pixels that differ in red, brighter the more they '
                 'differ.')

shutil.rmtree(f'{here}/{images}', ignore_errors=True)
spec_cols = spec['columns']
data, runs, failed, pending, last = collect(spec['batch'] + '-%', spec_cols)
keys = sorted(set(data) | set(failed) | pending, key=lambda k: name(k[0]).lower())
done = [k for k in keys if k not in pending]

stamp = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(last)) if last else 'pending'
L = [f'# {spec["title"]}', '', f'Mean frame time in ms, lower is faster. {len(done)} of {len(keys)} states measured, '
     f'last result {stamp}.', '']
L += spec.get('intro', [])
# Each an index, or {"ref": index, "without": [indexes left out]}
for against in spec.get('against', [0]):
    ref, without = (against, ()) if isinstance(against, int) else (against['ref'], against.get('without', ()))
    L += ['', f'## Against {spec_cols[ref]["label"]}', ''] + summary(data, done, spec_cols, ref, without)
crashed = ', '.join(f'{col.get("crash_label", col["label"])} '
                    f'{sum(i in failed.get(k, set()) and i not in data.get(k, {}) for k in done)}'
                    for i, col in enumerate(spec_cols))
L += ['', f'Crashed states: {crashed}.', '', '## By state', '']
ref = spec.get('pictures_against', 0)
pic_cols = [i for i in range(len(spec_cols)) if i != ref and spec_cols[i].get('pictures', True)]
L.append('| Game | Frame | ' + ' | '.join(short(col) for col in spec_cols) + ' | ' +
         ' | '.join(f'{short(spec_cols[i])} pictures' for i in pic_cols) + ' |')
L.append('|---|---:|' + '---:|' * len(spec_cols) + '---|' * len(pic_cols))
for k in keys:
    if k in pending and k not in data:
        L.append(f'| {name(k[0])} | {k[1]} |' + ' |' * len(spec_cols) + ' pending |' + ' |' * (len(pic_cols) - 1))
        continue
    p = pictures(runs, k, ref, pic_cols, images, spec_cols)
    L.append(f'| {name(k[0])} | {k[1]} | ' + ' | '.join(cell(data, failed, k, i) for i in range(len(spec_cols))) +
             ' | ' + ' | '.join(p[i] for i in pic_cols) + ' |')
shots = spec.get('shots', 'the screenshots')
L += ['', f'Pictures: {shots} against {spec_cols[ref]["label"]}\'s, ' +
      PICTURES_NOTE.format(ref=spec_cols[ref]['label']), '']

# Earlier gates, each as a smaller table of its own
for n, earlier in enumerate(spec.get('earlier', [])):
    ecols = earlier['columns']
    od, orn, of, _, olast = collect(earlier['batch'] + '-%', ecols)
    ok = sorted(od, key=lambda k: name(k[0]).lower())
    r = [S.mean(od[k][0]) / S.mean(od[k][1]) for k in ok if 0 in od[k] and 1 in od[k]]
    if not r:
        continue
    L += [f'## {earlier["title"]}', '',
          earlier['text'].format(date=time.strftime('%Y-%m-%d', time.gmtime(olast)), median=S.median(r), states=len(r)),
          '', '| Game | Frame | ' + ' | '.join(short(col) for col in ecols) + ' | ' +
          ' | '.join(f'{short(col)} pictures' for col in ecols[1:]) + ' |',
          '|---|---:|' + '---:|' * len(ecols) + '---|' * (len(ecols) - 1)]
    for k in ok:
        p = pictures(orn, k, 0, range(1, len(ecols)), f'{images}/{earlier.get("images", n + 1)}', ecols)
        L.append(f'| {name(k[0])} | {k[1]} | ' + ' | '.join(cell(od, of, k, i) for i in range(len(ecols))) +
                 ' | ' + ' | '.join(p[i] for i in range(1, len(ecols))) + ' |')
    L += ['', earlier.get('pictures_text', 'Pictures as above.'), '']
open(out, 'w').write('\n'.join(L))
print(f'{out}: {len(done)}/{len(keys)} states')
