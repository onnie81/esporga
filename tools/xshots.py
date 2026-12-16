# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Shots and mean frame time of one core in a batch prefix against another core in another prefix, per state.
usage: xshots.py <base prefix> <base core> <new prefix> <new core>"""
import hashlib, json, os, sqlite3, statistics as S, sys
H = os.environ.get('ESPORGA_HOME', 'data')
bp, bc, np_, nc = sys.argv[1:5]
c = sqlite3.connect(f'file:{H}/esporga.db?mode=ro', uri=True, timeout=30)
R = f'{H}/results'
def load(prefix, core):
    out = {}
    for jid, spec in c.execute("select id, spec from jobs where batch like ? and status='done'", (prefix + '%',)):
        s = json.loads(spec)
        if s.get('rep', 0) == -1 or s['core']['name'] != core:
            continue
        try:
            ft = [int(l.split()[1]) / 1000 for l in open(f'{R}/{jid}/frames.log')][60:]
        except OSError:
            continue
        k = (s['game'][:30], s['state']['frame'])
        e = out.setdefault(k, {'t': [], 'shots': set()})
        if ft:
            e['t'].append(S.mean(ft))
        for f in sorted(os.listdir(f'{R}/{jid}')):
            if f.endswith('.png'):
                e['shots'].add((f, hashlib.md5(open(f'{R}/{jid}/{f}', 'rb').read()).hexdigest()))
    return out
a, b = load(bp, bc), load(np_, nc)
same = diff = 0
rat = []
for k in sorted(set(a) & set(b)):
    sa, sb = a[k]['shots'], b[k]['shots']
    names = {f for f, _ in sa} & {f for f, _ in sb}
    ok = all({h for f, h in sa if f == n} & {h for f, h in sb if f == n} for n in names)
    same += ok; diff += not ok
    ta, tb = S.mean(a[k]['t']) if a[k]['t'] else 0, S.mean(b[k]['t']) if b[k]['t'] else 0
    r = ta / tb if tb else 0
    rat.append(r)
    print(f'{k[0]:30} {k[1]:5} {ta:6.2f} {tb:6.2f} x{r:.3f} {"same" if ok else "DIFF"}')
print(f'states {len(rat)} same {same} diff {diff} median x{S.median(rat):.3f}' if rat else 'none')
