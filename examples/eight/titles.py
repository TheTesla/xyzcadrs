"""What is written over the pictures: the title, Mr Broemmel's notes as strips
from a label maker, the cards at the end, and the subtitles beside them.

    titles.py stills OUT.png FILM.mkv SECONDS...      a look at some of them
"""

import functools
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import play
import script
from stage import CLOCK, E, S

FONTS = os.environ.get("FONTS", "fonts")
SHARP = 3                                               # drawn larger, then made smaller
WARM = (255, 246, 226)
# Hot pink, red, orange, yellow, green, turquoise, indigo, violet: the flag
# that Gilbert Baker and his friends sewed in 1978.
EIGHT = [(255, 112, 176), (255, 76, 70), (255, 146, 50), (255, 222, 78), (70, 214, 104), (64, 214, 214), (110, 124, 255), (190, 110, 255)]


def smooth(t, a, b):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


@functools.lru_cache(None)
def font(name, size, weight=None):
    f = ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


NEEDS = ("wall", "spyhole")                             # scenes that know what he writes down


# ------------------------------------------------------------------ pieces
# A layer: (left, top, picture with premultiplied colors and how much it
# hides, strength). Light is added, ink is laid on top.
@functools.lru_cache(512)
def word(text, name, size, color, glow=0.0, weight=None, spacing=0.0):
    """Letters; returns the picture, its margin and its width."""
    f = font(name, round(size * SHARP), weight)
    wide = sum(f.getlength(c) + spacing * size * SHARP for c in text) if spacing else f.getlength(text)
    up, down = f.getmetrics()
    m = math.ceil(size * (0.9 if glow else 0.25))
    im = Image.new("L", (math.ceil(wide) + 2 * m * SHARP, up + down + 2 * m * SHARP))
    d = ImageDraw.Draw(im)
    if spacing:
        x = m * SHARP
        for c in text:
            d.text((x, m * SHARP), c, 255, font=f)
            x += f.getlength(c) + spacing * size * SHARP
    else:
        d.text((m * SHARP, m * SHARP), text, 255, font=f)
    im = im.resize((im.width // SHARP, im.height // SHARP), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    out = np.zeros((*a.shape, 4), np.float32)
    c = np.array(color, np.float32) / 255
    if glow:
        for r, k in ((0.10, 0.5), (0.32, 0.55)):
            g = np.asarray(im.filter(ImageFilter.GaussianBlur(r * size)), np.float32) / 255
            out[..., :3] += glow * k * g[..., None] * c
    out[..., :3] = out[..., :3] * (1 - a[..., None]) + a[..., None] * c
    out[..., 3] = a
    return out, m, wide / SHARP


def lay(frame, layer, x, y, strength=1.0):
    """Put a layer on the picture (floats, 0..1)."""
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


def shade(frame, x0, x1, strength):
    """The picture becomes darker where there will be words."""
    w = frame.shape[1]
    x = np.arange(w) / w
    k = np.clip((x1 - x) / max(x1 - x0, 1e-6), 0, 1) if x1 > x0 else np.clip((x - x1) / max(x0 - x1, 1e-6), 0, 1)
    frame *= (1 - strength * (k * k * (3 - 2 * k)))[None, :, None].astype(np.float32)


# ------------------------------------------------------------------- title
ROWS = ((0, 3), (3, 5), (5, 6))                         # which words stand in a row


def places(u):
    """Where the words of the title stand."""
    size = 66 * u
    f = font("SpecialElite", round(size * SHARP))
    out = []
    for row, (a, b) in enumerate(ROWS):
        x = 64 * u
        for text, beat in script.WORDS[a:b]:
            out.append((text, beat, x, (34 + 72 * row) * u))
            x += f.getlength(text + " ") / SHARP
    return size, out, x


def title(frame, t, u):
    t0 = S("title", 0.1)
    if not S("title") <= t < E("title"):
        return
    size, words, _ = places(u)
    b = (t - t0) / script.BEAT
    # The seventh note is the switch: off, once more on, off.
    k = b - script.SEVENTH
    on = 1.0 if k < 0 else 0.25 if k < 0.14 else 0.9 if k < 0.22 else 0.25 if k < 0.42 else 0.6 if k < 0.50 else 0.0
    for text, beat, x, y in words:
        if b >= beat:
            new = math.exp(-(b - beat) * 3.0)
            pic, m, _ = word(text, "SpecialElite", size, (255, 255, 255), 0.55)
            lay(frame, pic, x - m, y - m, on * (0.88 + 0.12 * new))
            if on < 1:
                pic, m, _ = word(text, "SpecialElite", size, (118, 118, 118))
                lay(frame, pic, x - m, y - m, 1 - on)


def pencil(frame, points, share, width, color, u):
    """A line drawn by hand, as far as it has come."""
    n = len(points) - 1
    done = [points[0]]
    for i in range(n):
        v = min(1.0, max(0.0, share * n - i))
        if v <= 0:
            break
        a, b = points[i], points[i + 1]
        done.append((a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v))
    if len(done) < 2:
        return
    xs, ys = [p[0] for p in done], [p[1] for p in done]
    m = width * 6
    x0, y0 = min(xs) - m, min(ys) - m
    im = Image.new("L", (math.ceil((max(xs) - x0 + m) * SHARP), math.ceil((max(ys) - y0 + m) * SHARP)))
    d = ImageDraw.Draw(im)
    d.line([((x - x0) * SHARP, (y - y0) * SHARP) for x, y in done], 255, round(width * SHARP), "curve")
    for x, y in (done[0], done[-1]):
        r = width / 2
        d.ellipse([(x - x0 - r) * SHARP, (y - y0 - r) * SHARP, (x - x0 + r) * SHARP, (y - y0 + r) * SHARP], 255)
    im = im.resize((im.width // SHARP, im.height // SHARP), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    g = np.asarray(im.filter(ImageFilter.GaussianBlur(2.2 * width)), np.float32) / 255
    c = np.array(color, np.float32) / 255
    out = np.concatenate([np.maximum(a, 0.7 * g)[..., None] * c, a[..., None]], -1)
    lay(frame, out, x0, y0)


def title_again(frame, t, u):
    a, e = S("an"), E("an")
    if not a <= t < e:
        return
    size, words, _ = places(u)
    b = (t - a - 0.1) / script.BEAT
    gone = 1 - smooth(t, e - 0.35, e)
    for i, (text, beat, x, y) in enumerate(words):
        pic, m, _ = word(text, "SpecialElite", size, (112, 116, 132))
        lit = float(b >= beat)
        last = text == "aus" and b >= script.SEVENTH
        lit *= 1 - 0.75 * smooth(b, script.SEVENTH, script.SEVENTH + 0.5) if last else 1.0
        lay(frame, pic, x - m, y - m, smooth(t, a, a + 0.25) * (1 - lit) * gone)
        pic, m, wide = word(text, "SpecialElite", size, EIGHT[i], 0.6)
        lay(frame, pic, x - m, y - m, lit * gone)
        if last:
            points = [(x - 9 * u, y + 0.56 * size), (x + wide * 0.45, y + 0.46 * size), (x + wide + 10 * u, y + 0.50 * size)]
            pencil(frame, points, (b - script.SEVENTH) / 0.45, 5.5 * u, EIGHT[6], u)
        if text == "aus" and b >= script.EIGHTH:
            new = math.exp(-(b - script.EIGHTH) * 2.5)
            pic, m, _ = word("an.", "SpecialElite", size * 1.32, (255, 244, 214), 1.0)
            tint, m2, _ = word("an.", "SpecialElite", size * 1.32, EIGHT[7], 1.3)
            at = (x + wide + 30 * u, y - 0.20 * size)
            lay(frame, np.concatenate([tint[..., :3], 0 * tint[..., 3:]], -1), at[0] - m2, at[1] - m2, (0.8 + 0.6 * new) * gone)
            lay(frame, pic, at[0] - m, at[1] - m, gone)


# ------------------------------------------------------------- label strips
@functools.lru_cache(None)
def strip(text, count, size):
    """Black tape with letters pressed into it, as far as they are typed."""
    f = font("Fredoka", round(size * 0.80 * SHARP), 560)
    step = size * 0.72 * SHARP
    h = round(size * 1.62 * SHARP)
    w = round(step * (count + 1.5))
    r = random.Random(text)
    yy, xx = np.mgrid[0:h, 0:w]
    tape = 0.055 + 0.05 * np.exp(-((yy / h - 0.24) / 0.11) ** 2) + 0.018 * np.sin(xx / w * 5 + 1)
    im = Image.fromarray((tape.clip(0, 1) * 255).astype(np.uint8)).convert("L")
    ink = Image.new("L", (w, h))
    d = ImageDraw.Draw(ink)
    for i, c in enumerate(text[:count]):
        q = f.getlength(c)
        d.text((step * (i + 1.25) - q / 2, h / 2 + r.uniform(-1, 1) * 0.02 * h), c, round(255 * r.uniform(0.86, 1.0)), font=f, anchor="lm")
    a = np.asarray(ink, np.float32) / 255
    soft = np.asarray(ink.filter(ImageFilter.GaussianBlur(1.3 * SHARP)), np.float32) / 255
    v = np.asarray(im, np.float32) / 255
    v = v + 0.16 * soft * (1 - a)
    v = v * (1 - a) + a * 0.93
    rgb = np.repeat(v[..., None], 3, 2)
    mask = np.ones((h, w), np.float32)
    # The ends are cut by hand.
    for y in range(h):
        mask[y, :round(0.5 * SHARP + 0.06 * size * SHARP * (y / h))] = 0
    out = np.concatenate([rgb * mask[..., None], mask[..., None]], -1)
    # A shadow below it, slightly turned.
    m = round(size * 0.5) * SHARP
    big = np.zeros((h + 2 * m, w + 2 * m, 4), np.float32)
    big[m:m + h, m:m + w] = out
    big = np.stack([np.asarray(Image.fromarray(big[..., k]).rotate(0.9, Image.BICUBIC)) for k in range(4)], -1)
    dark = np.asarray(Image.fromarray((np.roll(big[..., 3], (3 * SHARP, 2 * SHARP), (0, 1)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3 * SHARP)), np.float32) / 255
    big[..., 3] = big[..., 3] + (1 - big[..., 3]) * 0.55 * dark
    small = np.stack([np.asarray(Image.fromarray(big[..., k]).resize((big.shape[1] // SHARP, big.shape[0] // SHARP), Image.LANCZOS)) for k in range(4)], -1)
    return small.clip(0, 1), m // SHARP


def notes(frame, t, u):
    for a, typed, end, text in play.NOTES:
        if a <= t < end:
            n = min(len(text), int((t - a) / (typed - a) * len(text)) + 1)
            pic, m = strip(text, n, 33 * u)
            out = smooth(t, end - 0.16, end)
            lay(frame, pic, 40 * u - m - 900 * u * out * out, 34 * u - m)


# ------------------------------------------------------------------- cards
def cards(frame, t, u):
    h, w = frame.shape[:2]
    for name in ("billings", "neighbours"):
        a, e = S(name), E(name)
        if a <= t < e:
            rows = script.CARDS[name]
            y = h * 0.5 - 62 * u * len(rows) / 2 - 8 * u
            for d, text, _ in rows:
                k = smooth(t, a + d, a + d + 0.7) * (1 - smooth(t, e - 0.45, e - 0.05))
                pic, m, wide = word(text, "EBGaramond", 46 * u, WARM, 0.25, 500)
                lay(frame, pic, (w - wide) / 2 - m, y - m, k)
                y += 66 * u
    a, e = S("begin"), E("begin")
    if a <= t < e:
        d, text, _ = script.CARDS["begin"][0]
        for i, part in enumerate(("Einer muss", "anfangen.")):
            pic, m, wide = word(part, "SpecialElite", 62 * u, WARM, 0.5)
            shade_at = smooth(t, a + d + 0.5 * i, a + d + 0.5 * i + 0.5) * (1 - smooth(t, e - 0.3, e))
            lay(frame, pic, 820 * u - m, (132 + 74 * i) * u - m, shade_at)
    a = S("credits")
    if t >= a:
        end = 1 - smooth(t, CLOCK.length - 0.9, CLOCK.length - 0.1)
        shade(frame, 0.30, 0.62, 0.55 * smooth(t, a, a + 0.6))
        y = 52 * u
        for d, text, _ in script.CARDS["credits"]:
            pic, m, _ = word(text, "SpecialElite", 47 * u, WARM, 0.45)
            lay(frame, pic, 64 * u - m, y - m, smooth(t, a + d, a + d + 0.25) * end)
            y += 56 * u
        y += 34 * u
        for i, (one, two, value) in enumerate(script.HELP):
            k = smooth(t, a + 3.2 + 0.25 * i, a + 3.8 + 0.25 * i) * end
            for line in (one, two):
                if line:
                    pic, m, _ = word(line, "SourceSans3", 20 * u, (190, 196, 214), 0, 400)
                    lay(frame, pic, 66 * u - m, y - m, k)
                    y += 24 * u
            pic, m, _ = word(value, "SourceSans3", 30 * u, WARM, 0, 600)
            lay(frame, pic, 66 * u - m, y - m, k)
            y += 50 * u
        pic, m, _ = word(script.LAST, "EBGaramond", 21 * u, (176, 182, 200), 0, 500)
        lay(frame, pic, 66 * u - m, h - 44 * u - m, smooth(t, a + 5.0, a + 5.8) * end)


def over(frame, t):
    """Everything that is to be read at `t`, on a picture of bytes."""
    if not busy(t):
        return frame
    f = frame.astype(np.float32) / 255
    u = frame.shape[0] / 720
    for what in (title, title_again, notes, cards):
        what(f, t, u)
    return (f.clip(0, 1) * 255 + 0.5).astype(np.uint8)


def busy(t):
    return S("title") <= t < E("title") or t >= S("an") or any(a <= t < e for a, _, e, _ in play.NOTES)


# --------------------------------------------------------------- subtitles
def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def halves(text, most=42):
    """Two lines of about the same length."""
    if len(text) <= most:
        return [text]
    w = text.split()
    i = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(" ".join(w[i:]))) - (3 if w[i - 1][-1] in ".,!?" else 0))
    return [" ".join(w[:i]), " ".join(w[i:])]


def pages(text, most=80):
    """What can be read at once: whole sentences if possible."""
    out = [""]
    for w in text.split():
        if out[-1] and (len(out[-1]) + len(w) > most or out[-1][-1] in ".!?" and len(out[-1]) > 34 and not out[-1].endswith("...")):
            out.append("")
        out[-1] = (out[-1] + " " + w).strip()
    if len(out) > 1 and len(out[-1]) < 16 and len(out[-2]) + len(out[-1]) < most + 8:
        last = out.pop()
        out[-1] += " " + last
    return out


def subtitles(language):
    """(from, to, lines) for "de" or "en"."""
    rows = []
    for line in CLOCK.lines:
        a, e = S(line["id"]), E(line["id"])
        parts = pages(line["text" if language == "de" else "english"])
        total = sum(map(len, parts))
        for p in parts:
            b = a + (e - S(line["id"])) * len(p) / total
            rows.append([a, b, p])
            a = b
    if language == "en":
        rows.append([S("title", 0.5), E("title"), "At Eight the Lights Go Out"])
        rows.append([S("an", 2.6), E("an"), "At Eight the Lights Go On"])
        for a, typed, end, text in play.NOTES:
            pass
        for name, cards_ in script.CARDS.items():
            for i, (d, _, text) in enumerate(cards_):
                until = S(name) + cards_[i + 1][0] if i + 1 < len(cards_) else E(name) - (6.0 if name == "credits" else 0.4)
                rows.append([S(name) + d, until, text])
    rows.sort(key=lambda r: r[0])
    for r, q in zip(rows, rows[1:] + [[1e9]]):
        r[1] = min(max(r[1] + 0.25, r[0] + 0.9), q[0] - 0.02)
    return rows


def srt(path, language):
    with open(path, "w", encoding="utf8") as f:
        for i, (a, b, text) in enumerate(subtitles(language)):
            f.write(f"{i + 1}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(halves(text)) + "\n\n")
