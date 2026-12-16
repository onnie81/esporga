# Copyright © 2026 Danele Murua
# SPDX-License-Identifier: MIT
"""Compares the screenshots of runs, and draws them side by side with where they differ from a reference.
As a script: shotdiff.py <out.webp> <reference run dir> <run dir> [<run dir> ...]"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TILE_WIDTH = 400
LABEL_HEIGHT = 22


def shots(run):
    """The screenshots of a run directory, by name."""
    return sorted(f for f in os.listdir(run) if f.startswith('shot_') and f.endswith('.png'))


def load(path):
    return np.asarray(Image.open(path).convert('RGB')).astype(np.int32)


def compare(run, reference):
    """Over the screenshots both runs have: the share of pixels that differ, the PSNR in dB (inf when equal), and
    per screenshot the largest channel difference of each pixel. None when they have none in common or sizes differ."""
    names = sorted(set(shots(run)) & set(shots(reference)))
    if not names:
        return None
    differing = total = 0
    squared = 0.0
    deltas = {}
    for name in names:
        a, b = load(f'{run}/{name}'), load(f'{reference}/{name}')
        if a.shape != b.shape:
            return None
        delta = np.abs(a - b)
        deltas[name] = delta.max(axis=2)
        differing += int((deltas[name] > 0).sum())
        total += deltas[name].size
        squared += float((delta.astype(np.float64) ** 2).sum())
    mse = squared / (total * 3)
    psnr = math.inf if mse == 0 else 10 * math.log10(255 ** 2 / mse)
    return differing / total, psnr, deltas


def closest(runs, references):
    """The pair of runs, one from each list, whose screenshots differ least: (run, reference, compare result)."""
    best = None
    for run in runs:
        for reference in references:
            result = compare(run, reference)
            if result and (best is None or result[0] < best[2][0]):
                best = (run, reference, result)
                if result[0] == 0:
                    return best
    return best


def describe(result):
    share, psnr, _ = result
    if share == 0:
        return 'same'
    digits = 2 if share >= 0.0001 else 4
    return f'{100 * share:.{digits}f}% of pixels, {psnr:.1f} dB'


def _scale(image):
    """Down to TILE_WIDTH when wider, by a whole factor."""
    factor = max(1, image.width // TILE_WIDTH)
    if factor == 1:
        return image, 1
    return image.resize((image.width // factor, image.height // factor), Image.BOX), factor


def _picture(path):
    return _scale(Image.open(path).convert('RGB'))[0]


def _difference(reference_path, delta):
    """The reference dimmed to grey, with every pixel that differs in red, brighter the more it differs."""
    reference, factor = _scale(Image.open(reference_path).convert('RGB'))
    grey = np.asarray(reference.convert('L')).astype(np.float32) * 0.3
    if factor > 1:
        h, w = delta.shape[0] // factor, delta.shape[1] // factor
        delta = delta[:h * factor, :w * factor].reshape(h, factor, w, factor).max(axis=(1, 3))
    # Grown by a pixel so that lone pixels show
    grown = delta.copy()
    grown[1:, :] = np.maximum(grown[1:, :], delta[:-1, :])
    grown[:-1, :] = np.maximum(grown[:-1, :], delta[1:, :])
    grown[:, 1:] = np.maximum(grown[:, 1:], delta[:, :-1])
    grown[:, :-1] = np.maximum(grown[:, :-1], delta[:, 1:])
    out = np.stack([grey, grey, grey], axis=2)
    mask = grown > 0
    count = int(mask.sum())
    out[mask] = np.stack([np.minimum(255, 140 + grown[mask] * 4), np.full(count, 30), np.full(count, 30)], axis=1)
    return Image.fromarray(out.astype(np.uint8))


def _font():
    try:
        return ImageFont.load_default(size=15)
    except TypeError:
        return ImageFont.load_default()


def draw(out, reference_label, reference, columns):
    """Writes a picture of the reference run's screenshots, then for each (label, run, deltas) its screenshots and
    where they differ from the reference's; one row per screenshot."""
    names = shots(reference)
    tiles = [[_picture(f'{reference}/{n}') for n in names]]
    labels = [reference_label]
    for label, run, deltas in columns:
        tiles.append([_picture(f'{run}/{n}') for n in names])
        tiles.append([_difference(f'{reference}/{n}', deltas[n]) for n in names])
        labels += [label, f'{label}: differences']
    width = max(t.width for column in tiles for t in column)
    heights = [max(column[r].height for column in tiles) for r in range(len(names))]
    canvas = Image.new('RGB', (width * len(tiles), LABEL_HEIGHT + sum(heights)), (24, 24, 24))
    pen = ImageDraw.Draw(canvas)
    font = _font()
    for c, (label, column) in enumerate(zip(labels, tiles)):
        pen.text((c * width + 6, 3), label, fill=(235, 235, 235), font=font)
        y = LABEL_HEIGHT
        for r, tile in enumerate(column):
            canvas.paste(tile, (c * width, y))
            y += heights[r]
    y = LABEL_HEIGHT
    for r, name in enumerate(names):
        pen.text((6, y + 4), 'frame ' + name[len('shot_'):-len('.png')], fill=(255, 255, 0), font=font)
        y += heights[r]
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    canvas.save(out, quality=80, method=6)


if __name__ == '__main__':
    out, reference, runs = sys.argv[1], sys.argv[2], sys.argv[3:]
    columns = []
    for run in runs:
        result = compare(run, reference)
        print(run, describe(result) if result else 'no common screenshots')
        if result:
            columns.append((os.path.basename(run.rstrip('/')), run, result[2]))
    draw(out, os.path.basename(reference.rstrip('/')), reference, columns)
