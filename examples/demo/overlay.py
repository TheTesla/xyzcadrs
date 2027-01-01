"""Text over the pictures, and the sound below them::

    python overlay.py folder sound.wav film.mp4 [--crf=18] [--from=beat] [--to=beat] [--calm=0]

`folder` holds the segments of `demo film`. What is written, and when, is in
script.py. Places that would flash too often are dimmed first, see calm.py;
`--calm=0` leaves that out.
"""

import functools
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import calm
import script

FONT = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-{}.ttf"
ADVANCE = 0.6               # width of a letter / size of the font
SHARP = 3                   # letters are drawn larger and scaled down
SELECT = (46, 96, 190)
LEFT, BASE, SIZE = 96, 984, 40          # the line of code
GREY, WHITE = script.COLORS[None], script.COLORS["t"]


@functools.lru_cache(None)
def font(weight, size):
    return ImageFont.truetype(FONT.format(weight), size)


def smooth(t, a, b):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def text(x, y, size, letters, weight="Medium", alpha=1.0, select=(0, 0), cursor=False):
    """A line of letters [(c, color)]; x is its left end, y its base line."""
    letters = tuple((c, k if isinstance(k, tuple) else script.COLORS[k]) for c, k in letters)
    return round(x * 8) / 8, round(y * 8) / 8, round(size * 8) / 8, letters, weight, round(alpha, 2), select, cursor


def shade(x0, y0, x1, y1, alpha):
    """A dark patch with soft edges, for text on bright pictures."""
    return "shade", x0, y0, round(x1), y1, round(alpha, 2)


def blink(t):
    """The cursor beats with the music."""
    return t % 1.0 < 0.55


# ------------------------------------------------------- what is written
# The line in the middle moves on as the letters are typed.
_typed = np.array([b for b, _, _ in script.OPENING])


def count(t):
    """Number of letters typed, as a soft curve."""
    return float(np.clip((t + 0.12 - _typed) / 0.5, 0, 1).sum())


def opening(t):
    if t >= 12.0:
        return []
    done = [(c, k) for b, c, k in script.OPENING if b <= t]
    go = smooth(t, 11.05, 12.0)
    size = 80 + (SIZE - 80) * go
    x = 960 - count(t) * ADVANCE * 80 / 2
    x, y = x + (LEFT - x) * go, 800 + (BASE - 800) * go
    return [text(x, y, size, done, cursor=blink(t) or t > 2 and t < 11.3)]


def code(t):
    old = None
    for n in script.LINES:
        start = n["times"][0]
        if t < start:
            break
        old = n
    i = script.LINES.index(old) if old else -1
    after = script.LINES[i + 1] if i + 1 < len(script.LINES) else None
    if old is None or t < 12:
        return []
    letters = old["text"]
    if t < old["change"]:
        k = old["keep"] + sum(b <= t for b in old["times"])
        gone = old["change"] >= 64 and (i == 0 or script.LINES[i - 1]["until"] < old["times"][0] - 1)
        return [text(LEFT, BASE, SIZE, letters[:k], cursor=True, alpha=smooth(t, old["times"][0], old["times"][0] + 0.2) if gone else 1)]
    if after and after["times"][0] - old["until"] < 1:
        # Select what is going to be typed over.
        same = after["keep"]
        mark = (same, len(letters)) if t > old["until"] - 0.35 and same < len(letters) else (0, 0)
        if t > old["until"] and same < len(letters):
            letters, mark = letters[:same], (0, 0)
        return [text(LEFT, BASE, SIZE, letters, select=mark, cursor=blink(t) or t > old["until"] - 0.35)]
    end = old["until"]
    if t > end + 0.3:
        return []
    return [text(LEFT, BASE, SIZE, letters, cursor=blink(t), alpha=1 - smooth(t, end, end + 0.3))]


def counter(t):
    if not script.COUNT[0][0] <= t < script.COUNT_END:
        return []
    beat, number = [c for c in script.COUNT if c[0] <= t][-1]
    kick = np.exp(-(t - beat) * 5.0)
    size = 72 * (1 + 0.35 * kick)
    letters = [("■", script.COLORS["o"]), (" ", GREY), ("×", GREY), (" ", GREY)] + [(c, WHITE) for c in number]
    size *= 1.35 if number == "∞" else 1.0
    return [text(1824 - len(letters) * ADVANCE * size, 880, size, letters, "Bold")]


def facts(t):
    out = []
    if not script.FACTS[0][0] <= t < script.FACTS_END + 0.5:
        return out
    alpha = 1 - smooth(t, script.FACTS_END, script.FACTS_END + 0.5)
    for i, (b, name, value) in enumerate(script.FACTS):
        k = int((t - b) / 0.0625) + 1
        if k <= 0:
            continue
        shown = [(c, GREY) for c in name[:k]]
        y = BASE - 58 * (len(script.FACTS) - 1 - i)
        out.append(text(LEFT, y, SIZE, shown, alpha=alpha, cursor=t < b + 1))
        if t >= b + 1:
            kick = np.exp(-(t - b - 1) * 4.0)
            size = 48 * (1 + 0.5 * kick)
            color = script.COLORS["g"] if value != "0" else WHITE
            out.append(text(LEFT + 11.6 * ADVANCE * SIZE - 0.3 * (size - 48), y + 2, size, [(value, color)], "ExtraBold", alpha))
    return out


def pops(t):
    b0 = script.POPS[0][0]
    if not b0 - 0.9 <= t < script.POPS_END + 0.6:
        return []
    head = 'inflate("'
    k = int((t - (b0 - 0.9)) / 0.095) + 1
    letters = [(c, GREY) for c in head[:k]]
    colors = [k for _, _, k in script.NAME]
    letters += [(c, script.COLORS[colors[i]]) for i, (b, c) in enumerate(script.POPS) if b <= t]
    if t >= script.POPS_END - 0.5:
        letters += [(c, GREY) for c in '")']
    return [text(LEFT, BASE, SIZE, letters, cursor=True, alpha=1 - smooth(t, script.POPS_END + 0.3, script.POPS_END + 0.6))]


def note(t):
    a, words, b = script.NOTE
    if not a <= t < b:
        return []
    alpha = smooth(t, a, a + 0.5) * (1 - smooth(t, b - 0.5, b))
    return [text(LEFT, BASE, 32, script.letters(words), alpha=alpha)]


def ending(t):
    if t < script.BLACK:
        return []
    fade = 1 - smooth(t, 178.0, 179.6)
    name = [(c, script.COLORS[k]) for b, c, k in script.NAME if b <= t]
    size = 150
    out = [text(960 - 8 * ADVANCE * size / 2, 510, size, name, "Bold", fade, cursor=t < script.CREDITS[0][0] and (blink(t) or bool(name)))]
    for i, (b, words) in enumerate(script.CREDITS):
        full = script.letters(words)
        k = int((t - b) / 0.03) + 1
        if k > 0:
            wide = len(script.letters(script.CREDITS[0][1]))
            out.append(text(960 - wide * ADVANCE * 44 / 2, 640 + 66 * i, 44, [(c, script.COLORS[q]) for c, q in full[:k]], alpha=fade))
    b, words = script.LINK
    k = int((t - b) / 0.03) + 1
    if k > 0:
        out.append(text(960 - len(words) * ADVANCE * 32 / 2, 870, 32, [(c, script.COLORS["d"]) for c in words[:k]], alpha=fade,
                        cursor=blink(t) and fade == 1))
    return out


def written(t):
    """Everything that is to be read at beat t, with shades below it."""
    out = []
    for part in (opening, code, counter, facts, pops, note, ending):
        items = part(t)
        line = [i for i in items if i[1] == BASE and i[0] == LEFT]
        if part is facts and items:
            out.append(shade(-80, 740, 480, 1160, 0.66 * items[0][5] * smooth(t, script.FACTS[0][0], script.FACTS[0][0] + 1)))
        elif line and t < script.BLACK:
            # As wide as the text, in steps so that it can be reused.
            wide = LEFT + np.ceil(len(line[0][3]) / 8) * 8 * ADVANCE * line[0][2]
            out.append(shade(-80, 936, wide, 1160, 0.42 * line[0][5]))
        out += items
    return tuple(out)


# ------------------------------------------------------------- drawing
@functools.lru_cache(64)
def drawn(item, scale):
    """(x, y, light, cover) of one text: what it adds and what it hides."""
    if item[0] == "shade":
        _, x0, y0, x1, y1, alpha = item
        r = 55 * scale
        left, top = int(x0 * scale - 3 * r), int(y0 * scale - 3 * r)
        W, H = int((x1 - x0) * scale + 6 * r), int((y1 - y0) * scale + 6 * r)
        mask = Image.new("L", (W, H))
        ImageDraw.Draw(mask).rectangle((3 * r, 3 * r, W - 3 * r, H - 3 * r), fill=255)
        cover = np.asarray(mask.filter(ImageFilter.GaussianBlur(r)), np.float32)[..., None] / 255 * alpha
        return left, top, np.zeros((H, W, 3), np.float32), cover
    x, y, size, letters, weight, alpha, select, cursor = item
    wide = ADVANCE * size
    room = 46 * scale
    w, h = (len(letters) + 1.2) * wide * scale, 1.5 * size * scale
    x0, y0 = x * scale - room, (y - 1.12 * size) * scale - room
    left, top = int(np.floor(x0)), int(np.floor(y0))
    W, H = int(np.ceil(w + 2 * room)) + 1, int(np.ceil(h + 2 * room)) + 1
    k = SHARP
    color = Image.new("RGB", (W * k, H * k))
    mask = Image.new("L", (W * k, H * k))
    dc, dm = ImageDraw.Draw(color), ImageDraw.Draw(mask)
    f = font(weight, size * scale * k)
    px = lambda i: (x * scale - left + i * wide * scale) * k
    py = (y * scale - top) * k
    box = lambda a, b, over: (px(a), py - 0.98 * size * scale * k, px(b) + over, py + 0.27 * size * scale * k)
    chosen = Image.new("L", (W * k, H * k))
    if select[1] > select[0]:
        ImageDraw.Draw(chosen).rectangle(box(select[0], select[1], 0), fill=150)
    for i, (c, rgb) in enumerate(letters):
        if c == " ":
            continue
        # Color reaches further than the letter, or its edge would be dark.
        dc.rectangle((px(i), 0, px(i + 1), H * k), fill=tuple(rgb))
        dm.text((px(i), py), c, font=f, fill=255, anchor="ls")
    if cursor:
        i = len(letters)
        dc.rectangle((px(i), 0, W * k, H * k), fill=WHITE)
        dm.rectangle((px(i) + 0.10 * wide * scale * k, py - 0.80 * size * scale * k, px(i) + 0.85 * wide * scale * k, py + 0.12 * size * scale * k), fill=235)
    small = lambda im: im.resize((W, H), Image.BOX)
    color, mask, chosen = small(color), small(mask), small(chosen)
    m = np.asarray(mask, np.float32)[..., None] / 255
    rgb = np.asarray(color, np.float32) * m
    blur = lambda im, r: np.asarray(im.filter(ImageFilter.GaussianBlur(r * scale)), np.float32)
    light = Image.fromarray(rgb.clip(0, 255).astype(np.uint8))
    glow = 0.55 * blur(light, 5) + 0.60 * blur(light, 16)
    dark = blur(mask, 12)[..., None] / 255
    s = np.asarray(chosen, np.float32)[..., None] / 255
    cover = 1 - (1 - np.minimum(0.72, 1.5 * dark)) * (1 - m) * (1 - s)
    light = rgb + (1 - m) * (glow + s * np.array(SELECT, np.float32))
    return left, top, light * alpha, cover * alpha


def put(picture, items, scale):
    """Draw the texts on a picture, an array of bytes."""
    H, W, _ = picture.shape
    for item in items:
        x, y, light, cover = drawn(item, scale)
        a, b = max(0, -x), max(0, -y)
        c, d = min(light.shape[1], W - x), min(light.shape[0], H - y)
        if c <= a or d <= b:
            continue
        part = picture[y + b:y + d, x + a:x + c]
        part[:] = np.minimum(255, part * (1 - cover[b:d, a:c]) + light[b:d, a:c] + 0.5).astype(np.uint8)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", str(path)], capture_output=True, check=True)
    s = json.loads(out.stdout)["streams"][0]
    a, b = map(int, s["r_frame_rate"].split("/"))
    return s["width"], s["height"], a / b


def compose(folder, sound, out, crf=18, preset="slow", first=0.0, last=script.BEATS, soft=True):
    parts = sorted(Path(folder).glob("*.mkv"))
    w, h, fps = probe(parts[0])
    keep = calm.calm(calm.small(folder), round(fps)) if soft else None
    table = Path(folder) / "parts.txt"
    table.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    start, end = first * 60 / script.BPM, last * 60 / script.BPM
    rgb = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps)]
    source = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", table, "-vf", "scale=in_color_matrix=bt709", *rgb, "-"],
        stdout=subprocess.PIPE)
    target = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", *rgb, "-i", "-", "-ss", str(start), "-t", str(end - start), "-i", sound,
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high",
         "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-x264-params", "aq-mode=3:aq-strength=0.9:deblock=-1,-1",
         "-c:a", "aac", "-b:a", "320k", "-af", "volume=-2.5dB", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
    n, size = 0, w * h * 3
    while data := source.stdout.read(size):
        t = n / fps * script.BPM / 60
        n += 1
        if t < first or t >= last:
            continue
        picture = np.frombuffer(bytearray(data), np.uint8).reshape(h, w, 3)
        if soft:
            calm.dim(picture, keep[n - 1])
        put(picture, written(t), h / 1080)
        target.stdin.write(picture.tobytes())
    target.stdin.close()
    if target.wait() or source.wait():
        raise SystemExit("ffmpeg failed")
    print(f"{out}: {n} pictures, {Path(out).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    plain = [a for a in sys.argv[1:] if not a.startswith("--")]
    flag = dict(a[2:].split("=") for a in sys.argv[1:] if a.startswith("--"))
    compose(*plain, crf=int(flag.get("crf", 18)), preset=flag.get("preset", "slow"),
            first=float(flag.get("from", 0)), last=float(flag.get("to", script.BEATS)), soft=flag.get("calm") != "0")
