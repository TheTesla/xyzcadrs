"""What is written over the pictures: the name of the song, the words with an
electron that jumps from syllable to syllable, and the signs of the voltage.
Blue is minus, red is plus, and "um" is upside down as soon as it is sung."""

import functools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import script                                           # noqa: F401  (this film's, before the other film's)
import score
import song
from score import BEAT, LINE, word
from song import START

FONTS = os.environ.get("FONTS", "fonts")
WHITE, BLUE, RED, YELLOW, GREEN = (250, 248, 240), (96, 178, 255), (255, 92, 70), (255, 216, 92), (110, 232, 130)


@functools.lru_cache(64)
def font(name, size, weight=600):
    f = ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
    try:
        f.set_variation_by_axes([weight, 100][:len(f.get_variation_axes())])
    except OSError:
        pass
    return f


@functools.lru_cache(2048)
def letters(text, size, color, angle=0, name="Fredoka", part="both"):
    """Letters with a dark edge and a shadow, so that they can be read on
    everything. Where syllables stand close together all the edges have to be
    there before the first letter: that is what `part` is for, "edge" or "ink".
    (picture with premultiplied colors, how far the text is from its border)"""
    f = font(name, size)
    m = round(size * 0.55)
    up, down = f.getmetrics()
    w, h = math.ceil(f.getlength(text)) + 2 * m, up + down + 2 * m
    edge = Image.new("L", (w, h))
    ImageDraw.Draw(edge).text((m, m), text, 255, font=f, stroke_width=max(2, round(size * 0.075)), stroke_fill=255)
    ink = Image.new("L", (w, h))
    ImageDraw.Draw(ink).text((m, m), text, 255, font=f)
    if angle:
        edge, ink = (q.rotate(-angle, Image.BICUBIC, center=(w / 2, m + up * 0.64)) for q in (edge, ink))
    soft = np.asarray(edge.filter(ImageFilter.GaussianBlur(size * 0.13)), np.float32) / 255
    a, e = np.asarray(ink, np.float32) / 255, np.asarray(edge, np.float32) / 255
    a = a * (part != "edge")
    e, soft = e * (part != "ink"), soft * (part != "ink")
    out = np.zeros((h, w, 4), np.float32)
    dark = np.array([0.035, 0.03, 0.06], np.float32)
    out[..., 3] = 1 - (1 - e * 0.92) * (1 - soft * 0.55) * (1 - a)
    out[..., :3] = dark * (out[..., 3] * (1 - a))[..., None] + a[..., None] * np.array(color, np.float32) / 255
    return out, m


def lay(frame, layer, x, y, strength=1.0):
    if strength <= 0:
        return
    h, w = frame.shape[:2]
    x, y = round(x), round(y)
    a, b = max(0, -x), max(0, -y)
    q = layer[b:max(b, h - y), a:max(a, w - x)] * strength
    if q.size:
        part = frame[y + b:y + b + q.shape[0], x + a:x + a + q.shape[1]]
        part *= 1 - q[..., 3:]
        part += q[..., :3]


def scaled(layer, k):
    if abs(k - 1) < 0.01:
        return layer
    h, w = layer.shape[:2]
    size = max(1, round(w * k)), max(1, round(h * k))
    return np.stack([np.asarray(Image.fromarray(layer[..., c]).resize(size, Image.BILINEAR)) for c in range(4)], -1)


def smooth(t, a, b):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def pop(t, t0):
    """How big something is that has just jumped out."""
    u = (t - t0) / 0.22
    return 0.0 if u <= 0 else 1.0 if u >= 1 else 1 - (1 - u) ** 2 * math.cos(u * 4.2) * 0.85


@functools.lru_cache(8)
def electron(r):
    """The little one that shows where we are."""
    n = 4 * r
    im = Image.new("RGBA", (n * 2, n * 2), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:2 * n, 0:2 * n]
    d = np.hypot(xx - n, yy - n) / (2 * r)
    light = np.clip(1.15 - 0.75 * np.hypot(xx - n + 0.7 * r, yy - n + 0.8 * r) / (2 * r), 0.25, 1.1)
    a = np.clip((1 - d) * r + 0.5, 0, 1)
    px = np.zeros((2 * n, 2 * n, 4), np.float32)
    px[..., :3] = np.array([0.20, 0.56, 1.0]) * light[..., None]
    px[..., 3] = a
    im = Image.fromarray((px.clip(0, 1) * 255).astype(np.uint8), "RGBA")
    g = ImageDraw.Draw(im)
    for s in (-1, 1):
        x, y = n + s * 0.72 * r, n - 0.35 * r
        g.ellipse((x - 0.52 * r, y - 0.60 * r, x + 0.52 * r, y + 0.60 * r), (255, 255, 255, 255))
        g.ellipse((x - 0.22 * r + 0.12 * r, y - 0.05 * r, x + 0.22 * r + 0.12 * r, y + 0.42 * r), (20, 24, 40, 255))
    g.rounded_rectangle((n - 0.62 * r, n + 0.78 * r, n + 0.62 * r, n + 1.06 * r), 0.14 * r, (255, 255, 255, 255))
    im = im.resize((n, n), Image.LANCZOS)
    x = np.asarray(im, np.float32) / 255
    shadow = np.asarray(im.getchannel("A").filter(ImageFilter.GaussianBlur(r * 0.35)), np.float32) / 255 * 0.55
    out = np.zeros((n, n, 4), np.float32)
    out[..., 3] = 1 - (1 - x[..., 3]) * (1 - shadow)
    out[..., :3] = x[..., :3] * x[..., 3:]
    return out


# ------------------------------------------------------------- the words
def _rows(x):
    """Syllables of a line in one or two rows: [[(text, start, end), ...], ...]"""
    rows, now = [[]], x.times()
    for text, a, b, _ in now:
        if x.take in ("hook",) and text == "kehrt" or x.take == "plus" and text == "und":
            rows.append([])
        rows[-1].append((text[:-1] if text.endswith("-") and not text.endswith("--") else text + " ", a, b))
    return rows


def _written(x):
    """Hyphens that belong to the word are not in the notes: U-C-E, and the
    long names of the diodes."""
    rows = _rows(x)
    for r in rows:
        for i, (s, a, b) in enumerate(r[:-1]):
            if s in ("U", "C", "B") or x.take in ("ask1", "ask2", "hook", "tag") and s in ("sis", "ter", "tor"):
                r[i] = (s + "-", a, b)
    return rows


SUNG = [x for x in song.LINES if x.notes and x.who != "class"] + [LINE["crowd"]]
TIMES = {}
for _x in SUNG:
    _r = _written(_x)
    TIMES[_x.id] = (_r, _r[0][0][1], max(_r[-1][-1][2], _r[-1][-1][1] + 0.25))
ORDER = sorted(TIMES, key=lambda i: TIMES[i][1])


def shown(i):
    """From when to when the words of a line are on the screen: early enough
    to read them, but never two lines at the same time."""
    k = ORDER.index(i)

    def comes(k):
        a = TIMES[ORDER[k]][1]
        return min(max(a - 0.55, TIMES[ORDER[k - 1]][2] + 0.05), a - 0.15) if k else a - 0.55
    return comes(k), min(TIMES[i][2] + 0.30, comes(k + 1) - 0.01 if k + 1 < len(ORDER) else 1e9)


def spots(f, row):
    """Where every syllable begins, and how long the whole row is. The font
    moves letters closer together, but not across the gap between two words."""
    out, x, now = [], 0.0, ""
    for s, _, _ in row:
        out.append(x + f.getlength(now + s) - f.getlength(s))
        now += s
        if s.endswith(" "):
            x, now = x + f.getlength(now), ""
    return out, x + f.getlength(now) - (f.getlength(" ") if row[-1][0].endswith(" ") else 0)


def color_at(t):
    return RED if score.sign(t + 0.08) > 0 else BLUE


def karaoke(frame, t):
    h, w = frame.shape[:2]
    for i in ORDER:
        a, b = shown(i)
        if not a <= t < b:
            continue
        rows = TIMES[i][0]
        seen = smooth(t, a, a + 0.12) * (1 - smooth(t, b - 0.10, b))
        size = round(h * 0.062)
        f = font("Fredoka", size)
        wide = max(spots(f, r)[1] for r in rows)
        if wide > 0.90 * w:
            size = int(size * 0.90 * w / wide)
            f = font("Fredoka", size)
        foot = h * (0.925 if len(rows) == 1 else 0.825)
        places, above = [], []
        for k, r in enumerate(rows):
            begins, long = spots(f, r)
            base = foot + k * size * 1.60
            for (s, q0, q1), left in zip(r, begins):
                left += (w - long) / 2
                mid = left + f.getlength(s.rstrip()) / 2
                places.append((q0, q1, mid, base - size * 1.08))
                u = smooth(t, q0 - 0.03, q0 + 0.05)
                turning = s.strip().lower().startswith("um") and i.startswith(("hook", "tag", "crowd"))
                if turning:
                    angle = round(180 * smooth(t, q0 - 0.04, q0 + 0.20) / 12) * 12
                    big = 1 + 0.45 * pop(t, q0 - 0.04)
                    layer, m = letters(s.strip(), size, RED if u > 0.5 else WHITE, angle)
                    layer = scaled(layer, big)
                    lay(frame, layer, mid + (0.28 * angle / 180 + 0.9 * (big - 1)) * size - layer.shape[1] / 2, base - size * 0.42 - layer.shape[0] * 0.44, seen)
                    continue
                high = base - size * 0.95 - 0.07 * size * math.sin(math.pi * min(max((t - q0) / 0.20, 0), 1))
                layer, m = letters(s.rstrip(), size, WHITE, part="edge")
                lay(frame, layer, left - m, high - m, seen)
                above.append((s.rstrip(), left, high, u, color_at(q0 if places[0][0] < q0 else q0 + 0.25)))
        for s, left, high, u, c in above:
            c = tuple(round(w_ + (c_ - w_) * u) for w_, c_ in zip(WHITE, c))
            layer, m = letters(s, size, c, part="ink")
            lay(frame, layer, left - m, high - m, seen)
        # The electron lands with the vowel.
        r = max(8, round(size * 0.27))
        ball = electron(r)
        q = [k for k, p in enumerate(places) if p[0] <= t]
        if not q:
            t1, _, x1, y1 = places[0]
            u = min(1.0, max(0.0, 1 - (t1 - t) / 0.42))
            x, y = x1 - 90 * h / 1080 * (1 - u), y1 - h * 0.20 * (1 - u * u)
        elif q[-1] + 1 < len(places):
            t0, _, x0, y0 = places[q[-1]]
            t1, _, x1, y1 = places[q[-1] + 1]
            d = min(t1 - t0, 0.46)
            u = max(0.0, 1 - (t1 - t) / d)
            lift = (0.35 + 0.30 * min(1, abs(x1 - x0) / (4 * size))) * size * (1.6 if y1 != y0 else 1)
            x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u - lift * 4 * u * (1 - u)
            if t1 - t0 > 0.6 and u == 0:
                y -= 0.22 * size * abs(math.sin(math.pi * (t - t0) / BEAT))
        else:
            t0, _, x0, y0 = places[-1]
            u = (t - t0) / 0.9
            x, y = x0 + size * 1.6 * u, y0 - h * 0.11 * 4 * u * (0.9 - u)
        lay(frame, ball, x - ball.shape[1] / 2, y - ball.shape[0] / 2 - r * 0.4, seen)


FIRST = [word(f"plus{n}", "mi")[0] for n in (1, 2, 3)]
CALLS = {"on1": (GREEN, 0.5, 0.16), "on2": (GREEN, 0.5, 0.16), "off": (RED, 0.5, 0.16), "both": (GREEN, 0.5, 0.16), "satt": (RED, 0.24, 0.24)}


def calls(frame, t):
    """What the class shouts."""
    h, w = frame.shape[:2]
    for i, (c, left, top) in CALLS.items():
        x = LINE[i]
        a, b = x.start - 0.03, x.times()[-1][1] + 0.50
        if i == "satt":                                 # the last word before the song goes on
            b = START["chorus2"] - 0.06
        if a < t < b:
            layer, _ = letters(x.text, round(h * 0.135), c)
            layer = scaled(layer, max(pop(t, a), 0.05))
            lay(frame, layer, w * left - layer.shape[1] / 2, h * top - layer.shape[0] / 2, 1 - smooth(t, b - 0.12, b))
    for x in song.LINES:
        if x.take == "um":
            for k, (_, a, _, _) in enumerate(x.times()):
                # Gone before the first sign needs the place.
                b = min([x.times()[-1][1] + 0.36] + [q - 0.05 for q in FIRST if q > a])
                if a - 0.03 < t < b:
                    layer, _ = letters("UM!", round(h * 0.155), RED if k else YELLOW, 180 * k)
                    layer = scaled(layer, max(pop(t, a - 0.03), 0.05))
                    lay(frame, layer, w * (0.29 + 0.42 * k) - layer.shape[1] / 2, h * 0.15 - layer.shape[0] / 2, 1 - smooth(t, b - 0.10, b))


@functools.lru_cache(8)
def sign_of(text, size, color):
    """U with a small BC, and what it is."""
    f, g = font("Fredoka", size), font("Fredoka", round(size * 0.58))
    m = round(size * 0.5)
    w = math.ceil(f.getlength("U") + g.getlength("BC") + f.getlength(text)) + 2 * m
    edge, ink = Image.new("L", (w, round(size * 1.5) + 2 * m)), Image.new("L", (w, round(size * 1.5) + 2 * m))
    for im, s in ((edge, max(2, round(size * 0.075))), (ink, 0)):
        d = ImageDraw.Draw(im)
        d.text((m, m), "U", 255, font=f, stroke_width=s, stroke_fill=255)
        d.text((m + f.getlength("U"), m + size * 0.58), "BC", 255, font=g, stroke_width=s, stroke_fill=255)
        d.text((m + f.getlength("U") + g.getlength("BC"), m), text, 255, font=f, stroke_width=s, stroke_fill=255)
    soft = np.asarray(edge.filter(ImageFilter.GaussianBlur(size * 0.13)), np.float32) / 255
    a, e = np.asarray(ink, np.float32) / 255, np.asarray(edge, np.float32) / 255
    out = np.zeros((*a.shape, 4), np.float32)
    out[..., 3] = 1 - (1 - e * 0.92) * (1 - soft * 0.55) * (1 - a)
    out[..., :3] = np.array([0.035, 0.03, 0.06]) * (out[..., 3] * (1 - a))[..., None] + a[..., None] * np.array(color, np.float32) / 255
    return out


def signs(frame, t):
    """Minus, zero, plus: the whole lecture in three pictures."""
    h, w = frame.shape[:2]
    for n in (1, 2, 3):
        p = f"plus{n}"
        m, z, q, e = (word(p, s)[0] for s in ("mi", "null", "plus", "und"))
        for a, b, text, c in ((m, z, " < 0", BLUE), (z, q, " = 0", WHITE), (q, e + 0.02, " > 0", RED)):
            if a - 0.04 < t < b - 0.06:
                layer = scaled(sign_of(text, round(h * 0.13), c), max(pop(t, a - 0.04), 0.05))
                # In the picture of the layers there is a sign already.
                lay(frame, layer, w * (0.30 if n == 2 else 0.5) - layer.shape[1] / 2, h * 0.15 - layer.shape[0] / 2, 1 - smooth(t, b - 0.14, b - 0.06))


# --------------------------------------------------------------- speech
def _pages(text, most=60):
    """Pieces that can be read at once, one sentence at a time."""
    out, now = [], ""
    for w in text.split():
        if now and (len(now) + 1 + len(w) > most or now[-1] in ".!?" and now[-3:] != "..."):
            out.append(now)
            now = w
        else:
            now = f"{now} {w}".strip()
    return out + [now]


def speech(frame, t, lengths):
    h, w = frame.shape[:2]
    said = [x for x in song.LINES if not x.notes and x.text]
    for x in said:
        d = lengths.get(x.id, 1.0) - (x.start - script.opens(x.start))
        a = x.start - 0.05
        b = min([x.start + d + 0.35, score.GONG + 0.15 if x.start < score.GONG else 1e9] + [y.start - 0.06 for y in said if y.start > x.start])
        if not a <= t < b:
            continue
        pages = _pages(x.text)
        whole = sum(map(len, pages))
        t0 = x.start
        for k, p in enumerate(pages):
            t1 = t0 + d * len(p) / whole if k + 1 < len(pages) else b
            if (t0 if k else a) <= t < t1:
                size = round(h * (0.050 if x.section is None and x.id not in ("soft", "loud", "here") else 0.062))
                layer, m = letters(p, size, WHITE if x.who == "prof" else YELLOW)
                lay(frame, layer, (w - layer.shape[1]) / 2, h * 0.925 - size * 0.95 - m, smooth(t, a, a + 0.1) * (1 - smooth(t, b - 0.12, b)))
            t0 = t1


# --------------------------------------------------------------- the name
def title(frame, t):
    """KEHRT SICH UM, and the last word does what it says."""
    h, w = frame.shape[:2]
    a = START["riff"] + 9 * BEAT                        # it turns around when the last bar begins
    end = START["verse1"] - 0.56
    if not a - 0.05 <= t < end:
        return
    gone = 1 - smooth(t, end - 0.15, end)
    size = round(h * 0.20)
    f = font("Fredoka", size)
    gap = size * 0.24
    wide = [f.getlength(s) for s in ("KEHRT", "SICH", "UM")]
    x = (w - sum(wide) - 2 * gap) / 2
    for k, (s, c) in enumerate((("KEHRT", WHITE), ("SICH", WHITE), ("UM", BLUE))):
        t0 = a + k * BEAT
        if t > t0 - 0.03:
            angle = round(180 * smooth(t, a + 3 * BEAT - 0.06, a + 3 * BEAT + 0.20) / 12) * 12 if k == 2 else 0
            layer, m = letters(s, size, RED if angle > 90 else c, angle)
            big = 1 + 1.1 * max(0.0, 1 - (t - t0 + 0.03) / 0.11)
            if k == 2 and angle:
                big *= 1 + 0.25 * math.sin(math.pi * min(1, max(0, (t - a - 3 * BEAT + 0.06) / 0.30)))
            layer = scaled(layer, big)
            lay(frame, layer, x + wide[k] / 2 - layer.shape[1] / 2, h * 0.235 - layer.shape[0] / 2, gone * min(1, (t - t0 + 0.06) / 0.08))
        x += wide[k] + gap
    layer, m = letters("Die Transistor-Vorlesung", round(h * 0.066), YELLOW)
    lay(frame, layer, (w - layer.shape[1]) / 2, h * 0.365 - m, gone * smooth(t, a + 3.0 * BEAT, a + 3.0 * BEAT + 0.2))


def last(frame, t):
    h, w = frame.shape[:2]
    a = score.GONG + 0.45
    if t > a:
        k = smooth(t, a, a + 0.25)
        layer, m = letters("Alles aus Formeln: die Figuren, der Hörsaal und die Gitarre.", round(h * 0.040), WHITE)
        lay(frame, layer, (w - layer.shape[1]) / 2, h * 0.925 - m, k)
        frame *= 1 - 0.999 * smooth(t, song.LENGTH - 0.45, song.LENGTH - 0.05)


@functools.lru_cache(1)
def _lengths():
    import json
    path = os.environ.get("WORK", "work") + "/voices/lengths.json"
    return json.load(open(path)) if os.path.exists(path) else {}


def over(frame, t):
    """The finished picture."""
    x = frame.astype(np.float32) / 255
    title(x, t)
    signs(x, t)
    calls(x, t)
    karaoke(x, t)
    speech(x, t, _lengths())
    last(x, t)
    return (x.clip(0, 1) * 255 + 0.5).astype(np.uint8)


# ------------------------------------------------------------- subtitles
def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _halves(text):
    """Two rows, about as long as each other, and not in the middle of a thought."""
    for turn in (" kehrt sich die ", " the base-collector "):
        if turn in text:                                # the two lines of the song
            return text.replace(turn, "\n" + turn.lstrip(), 1)
    w = text.split()

    def bad(i):
        p, q = " ".join(w[:i]), " ".join(w[i:])
        return abs(len(p) - len(q)) - 14 * (p[-1] in ",.!?:") + 60 * (q[0] in "…–") * (not q.startswith("– "))
    i = min(range(1, len(w)), key=bad)
    return " ".join(w[:i]) + "\n" + " ".join(w[i:])


def srt(path, language):
    """For whoever wants them: German and English, line by line."""
    rows = []
    for x in sorted(song.LINES, key=lambda x: x.start):
        text = x.text if language == "de" else x.english
        if text:
            a = x.start - 0.15
            b = x.times()[-1][2] + 0.25 if x.notes else x.start + _lengths().get(x.id, 1.5) + 0.2
            last = rows[-1] if rows else [0, -9, ""]
            if x.take == "um" and a < last[1] + 1.1 and (last[2] == "– " + text or not last[2].endswith(text)):
                # The echo belongs to the line before, there is no time for more.
                last[1:] = b, f"{last[2]} – {text}"
            else:
                rows.append([a, b, text if x.who in ("prof", "all") else "– " + text])
    for p, q in zip(rows, rows[1:]):
        p[1] = min(p[1], q[0] - 0.02)
    with open(path, "w", encoding="utf8") as f:
        for k, (a, b, text) in enumerate(rows, 1):
            f.write(f"{k}\n{stamp(max(a, 0))} --> {stamp(b)}\n{_halves(text) if len(text) > 44 else text}\n\n")
