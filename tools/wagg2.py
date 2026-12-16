# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Where each thread spent the wall time of a frame window in one or more wprof.txt files of the same core: the share of
its samples per stack (the innermost <depth> frames, core functions symbolized), and the ms per frame that share is.
usage: wagg2.py <core .so with symbols> <a-b frames> <depth> <top> <wprof.txt>..."""
import collections, os, sys
sys.argv = sys.argv[:1] + ['x', 'x'] + sys.argv[1:]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wprof.py')).read().replace('\nmain()\n', '\n')
wp = {}
exec(compile(src, 'wprof.py', 'exec'), wp)
import bisect, re

core, window, depth, top = sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
USE_LR = '--lr' in sys.argv
sys.argv = [x for x in sys.argv if x != '--lr']
a, b = map(int, window.split('-'))
per = collections.defaultdict(collections.Counter)
frame_ms, nframes = 0.0, 0
offsets = set()
loaded = []
for path in sys.argv[7:]:
    frame_t, samples, names, maps = [], [], {}, []
    for line in open(path, errors='replace'):
        if line.startswith('W '):
            f = line.split()
            samples.append((int(f[1]), int(f[2]), [int(f[3], 16)] + ([int(f[4], 16)] if USE_LR and int(f[4], 16) else []) + [int(x, 16) for x in f[5:]]))
        elif line.startswith('F '):
            frame_t.append(int(line.split()[2]))
        elif line.startswith('T '):
            _, tid, *name = line.rstrip('\n').split(' ')
            names[int(tid)] = ' '.join(name)
        elif line.startswith('M '):
            m = re.match(r'M ([0-9a-f]+)-([0-9a-f]+) (\S+) ([0-9a-f]+) \S+ \S+\s*(.*)', line)
            if m and 'x' in m.group(3):
                maps.append((int(m.group(1), 16), int(m.group(2), 16), int(m.group(4), 16), m.group(5).strip()))
    maps.sort()
    starts = [m[0] for m in maps]

    def where(addr, ret, maps=maps, starts=starts):
        k = bisect.bisect_right(starts, addr) - 1
        if k < 0 or addr >= maps[k][1]:
            return ('?', 0)
        start, end, off, name = maps[k]
        o = addr - start + off - (4 if ret else 0)
        if name.endswith('azahar_libretro.so') or '/blobs/' in name:
            return ('core', o)
        if not name or name.startswith('[anon') or name.startswith('/memfd:') or 'jit' in name.lower():
            return ('jit', 0)
        return (name.rsplit('/', 1)[-1], o)

    t0 = frame_t[a - 1]; t1 = frame_t[b - 1] if b <= len(frame_t) else max(x[0] for x in samples) + 1
    frame_ms += (t1 - t0) / 1e6
    nframes += max(1, min(b, len(frame_t)) - a)
    for t, tid, stack in samples:
        if t0 <= t < t1:
            key = tuple(where(x, j > 0) for j, x in enumerate(stack[:depth]))
            offsets.update(o for lib, o in key if lib == 'core')
            per[names.get(tid, str(tid))][key] += 1
syms = wp['symbolize'](core, offsets) if offsets else {}


def render(key):
    out = []
    for lib, o in key:
        if lib == 'core':
            out.append(wp['short'](syms.get(o, hex(o))))
        elif lib == 'jit':
            out.append('<guest code>')
        else:
            out.append(f'{lib}+{o:x}')
    return ' < '.join(x for k, x in enumerate(out) if k == 0 or x != out[k - 1])


ms_per_frame = frame_ms / nframes
print(f'{nframes} frames, {ms_per_frame:.2f} ms a frame')
for name, c in sorted(per.items(), key=lambda kv: -sum(kv[1].values())):
    n = sum(c.values())
    merged = collections.Counter()
    for key, k in c.items():
        merged[render(key)] += k
    print(f'\n{name}: {n} samples')
    for key, k in merged.most_common(top):
        print(f'  {100 * k / n:5.1f}% {ms_per_frame * k / n:5.2f} ms  {key[:220]}')
