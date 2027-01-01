"""Light that flashes more than three times a second can cause seizures::

    python calm.py folder       look at the segments of `demo film`, and calm them
    python calm.py film.mp4     only count

After WCAG 2.3.1: a flash is a place that gets brighter by a tenth of full
white and darker again, or that turns to a strong red and back. A place is as
large as a quarter of what the eye sees sharply in front of a screen, 1/36 of
the picture. More than three flashes in a second are too many.

Nobody flashes here on purpose: bright things fly past, in time with the
music. Where that is too much, the weakest of these flashes are dimmed for a
moment, softly, so that the three strongest remain. `overlay.py` does it with
the map from `calm()`.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, minimum_filter1d

W, H, CELL = 160, 90, 10            # small pictures, and the cells of the map
LIGHT, RED = 0.1, 20 / 320          # what makes a flash
PURE = 0.8                          # the share of red in a strong red


def small(path, fps=None):
    """The pictures of a film or of a folder of segments, in linear light."""
    out = []
    for p in sorted(Path(path).glob("*.mkv")) if Path(path).is_dir() else [path]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"scale={W}:{H}:flags=area:in_color_matrix=bt709",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, check=True).stdout
        x = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
        table = np.arange(256, dtype=np.float32) / 255
        table = np.where(table < 0.04045, table / 12.92, ((table + 0.055) / 1.055) ** 2.4)
        # Cells of ten by ten are all that is needed.
        for a in range(0, len(x), 256):
            out.append(table[x[a:a + 256]].reshape(-1, H // CELL, CELL, W // CELL, CELL, 3).mean((2, 4)))
    return np.concatenate(out)


def places(cells, pure=PURE):
    """Brightness and redness of every place of two by two cells."""
    p = (cells[:, 1:, 1:] + cells[:, :-1, 1:] + cells[:, 1:, :-1] + cells[:, :-1, :-1]) / 4
    r, g, b = p[..., 0], p[..., 1], p[..., 2]
    red = np.where(r >= pure * (r + g + b), np.maximum(0, r - g - b), 0)
    return p @ np.array([0.2126, 0.7152, 0.0722], np.float32), red


@njit(cache=True)
def extremes(y, step):
    """Where it turns by more than `step`: [(picture, is it a peak)]."""
    at, top = [0], [False]
    low = high = y[0]
    i_low = i_high = way = 0
    for k in range(1, len(y)):
        if y[k] < low:
            low, i_low = y[k], k
        if y[k] > high:
            high, i_high = y[k], k
        if way <= 0 and y[k] - low >= step and low < 0.8:
            at.append(i_low)
            top.append(False)
            way, high, i_high = 1, y[k], k
        elif way >= 0 and high - y[k] >= step and y[k] < 0.8:
            at.append(i_high)
            top.append(True)
            way, low, i_low = -1, y[k], k
    return at, top


def too_many(y, step, second):
    """The flashes that are too many: [(from, peak, to, height they may have)]."""
    at, top = extremes(y, step)
    at.append(at[-1] + int(np.argmin(y[at[-1]:])))
    peaks = [at[i - 1:i + 2] for i in range(1, len(top)) if top[i]]
    out = []
    while True:
        for i in range(len(peaks)):
            near = [q for q in peaks[i:] if q[1] < peaks[i][1] + second]
            if len(near) > 3:
                break
        else:
            return out
        floor = [max(y[a], y[b]) for a, _, b in near]
        j = int(np.argmin([y[p] - f for (_, p, _), f in zip(near, floor)]))
        out.append((*near[j], floor[j] + 0.7 * step))
        peaks.remove(near[j])


def excess(cells, second):
    """Most flashes in a second, and the share of each picture that has too many."""
    worst = 0
    bad = np.zeros((len(cells), *cells.shape[1:3]), bool)
    for y, step in zip(places(cells), (LIGHT, RED)):
        for j, i in np.ndindex(y.shape[1:]):
            at, top = extremes(y[:, j, i], step)
            peaks = [a for a, t in zip(at, top) if t]
            for k, a in enumerate(peaks):
                n = sum(b < a + second for b in peaks[k:])
                worst = max(worst, n)
                if n > 3:
                    bad[a:a + second, j:j + 2, i:i + 2] = True
    return worst, bad.mean((1, 2))


def calm(cells, second, rounds=24):
    """How much light each cell may keep, for every picture: 0 .. 1.
    A little stricter than the rule, as text and compression come on top:
    they can turn a red that is not quite pure into one that is. So it has to
    hold for every border between strong and weak red near the real one."""
    keep = np.ones(cells.shape[:3], np.float32)
    for n in range(rounds):
        now = cells * keep[..., None]
        less = np.ones_like(keep)
        found = 0
        plan = [(places(now)[0], 0.85 * LIGHT)]
        plan += [(places(now, PURE + 0.01 * k)[1], 0.85 * RED) for k in range(-3, 4)]
        for y, step in plan:
            for j, i in np.ndindex(y.shape[1:]):
                for a, _, b, most in too_many(y[:, j, i], step, second):
                    part = np.minimum(1, most / np.maximum(y[a:b + 1, j, i], 1e-6))[:, None, None]
                    spot = less[a:b + 1, j:j + 2, i:i + 2]
                    np.minimum(spot, part, out=spot)
                    found += 1
        if not found:
            break
        # Soft in time and space: nobody should see a patch.
        less = gaussian_filter1d(minimum_filter1d(np.log(less), 5, axis=0), 2.0, axis=0)
        keep *= np.exp(gaussian_filter(less, (0, 0.6, 0.6)) * (1 + 0.15 * n))
    return keep


def dim(picture, keep):
    """Take light away from a picture, an array of bytes."""
    if keep.min() > 0.995:
        return
    h, w, _ = picture.shape
    k = np.asarray(Image.fromarray(keep ** (1 / 2.2)).resize((w, h), Image.BICUBIC))
    picture[:] = (picture * np.clip(k, 0, 1)[..., None] + 0.5).astype(np.uint8)


def main(path, fps=60):
    cells = small(path)
    for what, x in (("as it is", cells),) + ((("calmed", None),) if Path(path).is_dir() else ()):
        if x is None:
            keep = calm(cells, fps)
            x = cells * keep[..., None]
            print(f"dimmed: {(keep.min((1, 2)) < 0.995).mean():.0%} of the pictures, there {(keep < 0.9).mean((1, 2))[keep.min((1, 2)) < 0.9].mean():.0%} of the area,"
                  f" to {keep.min():.2f} at most")
        worst, bad = excess(x, fps)
        print(f"{what}: up to {worst} flashes a second; more than three on up to {bad.max():.0%} of the picture, in {(bad > 0).mean():.0%} of the film")


if __name__ == "__main__":
    main(sys.argv[1], *map(int, sys.argv[2:]))
