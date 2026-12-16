# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Reads trace.txt files of the p_d_gtrace patch: per guest frame, the guest's VBlank and frame gate waits, what the
GPU thread was doing during each VBlank wait, and how long after the present ended the guest went on.
usage: gtrace.py <trace.txt>..."""
import bisect, statistics as S, sys


def intervals(ev, a, b):
    out, open_t = [], None
    for t, i, _ in ev:
        if i == a:
            open_t = t
        elif i == b and open_t is not None:
            out.append((open_t, t))
            open_t = None
    return out


def overlap(spans, t0, t1):
    return sum(max(0, min(b, t1) - max(a, t0)) for a, b in spans)


for path in sys.argv[1:]:
    ev = []
    for line in open(path):
        t, i, a = line.split()
        ev.append((int(t), int(i), int(a)))
    ev.sort()
    frames = [t for t, i, _ in ev if i == 12]
    span_ms = (frames[-1] - frames[0]) / 1e6
    n = len(frames) - 1
    vb = intervals(ev, 1, 2)
    gate = intervals(ev, 3, 4)
    pres = intervals(ev, 5, 6)
    idle = intervals(ev, 7, 8)
    rf = intervals(ev, 9, 10)
    outside = [(rf[k][1], rf[k + 1][0]) for k in range(len(rf) - 1)]
    spins = [a for t, i, a in ev if i == 11]
    pres_end = [b for _, b in pres]
    lat, during = [], {'host idle': 0, 'host present': 0, 'outside retro_run': 0}
    for t0, t1 in vb:
        k = bisect.bisect_right(pres_end, t1) - 1
        if k >= 0:
            lat.append((t1 - pres_end[k]) / 1e3)
        during['host idle'] += overlap(idle, t0, t1)
        during['host present'] += overlap(pres, t0, t1)
        during['outside retro_run'] += overlap(outside, t0, t1)
    vb_ms = sum(b - a for a, b in vb) / 1e6
    print(f'== {path}')
    print(f'{n} frames, {span_ms / n:.3f} ms a frame')
    print(f'VBlank waits {len(vb) / n:.2f} a frame, {vb_ms / n:.3f} ms a frame, median {S.median([(b - a) / 1e3 for a, b in vb]) if vb else 0:.0f} us; '
          f'spin saw the completion in {sum(spins)}/{len(spins)}')
    print('  during them: ' + ', '.join(f'{k} {v / 1e6 / n:.3f} ms' for k, v in during.items()) + ' a frame')
    if lat:
        print(f'  guest went on after the present ended: median {S.median(lat):.0f} us, p90 {sorted(lat)[int(len(lat) * 0.9)]:.0f} us')
    print(f'frame gate waits {sum(b - a for a, b in gate) / 1e6 / n:.3f} ms a frame ({len(gate) / n:.2f})')
    print(f'host: idle {sum(b - a for a, b in idle) / 1e6 / n:.3f} ms, present {sum(b - a for a, b in pres) / 1e6 / n:.3f} ms, '
          f'outside retro_run {sum(b - a for a, b in outside) / 1e6 / n:.3f} ms a frame; pushes {sum(1 for _, i, _ in ev if i == 13) / n:.1f} a frame')
