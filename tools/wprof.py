# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""What every thread was doing in the slow frames of a wprof.txt (the p_h_wprof wall-clock sampler).
usage: wprof.py <core .so with symbols> <wprof.txt> [--slow ms] [--depth N] [--top N] [--frames a-b]"""
import bisect, collections, os, re, sys

import subprocess

LLVM = os.environ.get('LLVM_BIN', '')


def llvm(tool):
    return os.path.join(LLVM, tool) if LLVM else tool


def elf_loads(path):
    out = subprocess.run([llvm('llvm-readelf'), '-lW', path], capture_output=True, text=True).stdout
    loads = []
    for line in out.splitlines():
        f = line.split()
        if f and f[0] == 'LOAD':
            loads.append((int(f[1], 16), int(f[2], 16), int(f[4], 16)))  # offset, vaddr, filesz
    return loads


def symbolize(path, offsets):
    loads = elf_loads(path)
    vaddrs = {}
    for off in offsets:
        for p_off, p_vaddr, p_filesz in loads:
            if p_off <= off < p_off + p_filesz:
                vaddrs[off] = off - p_off + p_vaddr
                break
    names = {}
    items = sorted(set(vaddrs.values()))
    for k in range(0, len(items), 5000):
        chunk = items[k:k + 5000]
        r = subprocess.run([llvm('llvm-symbolizer'), f'--obj={path}', '--functions=linkage', '--demangle',
                            '--inlines=false' if False else '--no-inlines', '--output-style=GNU'],
                           input='\n'.join(hex(v) for v in chunk), capture_output=True, text=True).stdout.splitlines()
        for v, j in zip(chunk, range(0, len(r), 2)):
            names[v] = r[j] if j < len(r) else '??'
    return {off: names.get(v, '??') for off, v in vaddrs.items()}


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def short(name):
    name = re.sub(r'\(.*', '', name)
    name = re.sub(r'<[^<>]*>', '', re.sub(r'<[^<>]*>', '', name))
    parts = name.split('::')
    return '::'.join(parts[-2:])


def main():
    core, path = sys.argv[1], sys.argv[2]
    slow = float(arg('--slow', 100))
    depth = int(arg('--depth', 8))
    top = int(arg('--top', 2))
    window = arg('--frames', None)
    frame_t, samples, names, maps = [], [], {}, []
    for line in open(path, errors='replace'):
        if line.startswith('W '):
            f = line.split()
            samples.append((int(f[1]), int(f[2]), [int(f[3], 16)] + [int(x, 16) for x in f[5:]]))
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
    samples.sort()
    times = [s[0] for s in samples]

    def where(addr, ret):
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

    slow_frames = []
    for i in range(len(frame_t) - 1):
        ms = (frame_t[i + 1] - frame_t[i]) / 1e6
        if window:
            a, b = map(int, window.split('-'))
            if a <= i + 1 <= b:
                slow_frames.append((i + 1, ms, frame_t[i], frame_t[i + 1]))
        elif ms > slow:
            slow_frames.append((i + 1, ms, frame_t[i], frame_t[i + 1]))
    picked = []
    core_offsets = set()
    for fr, ms, a, b in slow_frames:
        lo, hi = bisect.bisect_left(times, a), bisect.bisect_left(times, b)
        rows = []
        for t, tid, stack in samples[lo:hi]:
            key = tuple(where(x, j > 0) for j, x in enumerate(stack[:depth]))
            rows.append((tid, key))
            core_offsets.update(o for lib, o in key if lib == 'core')
        picked.append((fr, ms, rows))
    syms = symbolize(core, core_offsets) if core_offsets else {}

    def render(key):
        out = []
        for lib, o in key:
            if lib == 'core':
                out.append(short(syms.get(o, hex(o))))
            elif lib == 'jit':
                out.append('<guest code>')
            else:
                out.append(f'{lib}+{o:x}')
        dedup = [x for k, x in enumerate(out) if k == 0 or x != out[k - 1]]
        return ' < '.join(dedup)

    print(f'{len(frame_t)} frames, {len(samples)} samples, {len(slow_frames)} frames over {slow} ms')
    for fr, ms, rows in picked:
        print(f'\nframe {fr}: {ms:.0f} ms')
        per = collections.defaultdict(collections.Counter)
        for tid, key in rows:
            per[tid][key] += 1
        for tid, c in sorted(per.items(), key=lambda kv: -sum(kv[1].values())):
            n = sum(c.values())
            label = names.get(tid, str(tid))
            for key, k in c.most_common(top):
                print(f'  {label:16} {k:3}/{n:<3} {render(key)[:400]}')


main()
