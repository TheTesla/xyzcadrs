"""Everything that is written, printed or painted in the film."""

import functools
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = os.environ.get("FONTS", "fonts")


def font(name, size, weight=None):
    f = ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
    if weight:
        try:
            f.set_variation_by_axes([weight] if name != "Fredoka" else [100, weight])
        except OSError:
            pass
    return f


def paper(w, h, color=(240, 234, 220), seed=1, rough=6):
    r = random.Random(seed)
    small = Image.new("L", (w // 8 + 1, h // 8 + 1))
    small.putdata([128 + r.randint(-rough * 3, rough * 3) for _ in range(small.width * small.height)])
    small = small.resize((w, h), Image.BICUBIC)
    solid = [Image.eval(small, lambda v, c=c: max(0, min(255, c + (v - 128)))) for c in color]
    return Image.merge("RGB", solid).convert("RGBA")


def center(d, xy, text, f, fill, **o):
    d.text(xy, text, font=f, fill=fill, anchor="mm", **o)


def arrow(d, x, y, w, h, way, fill):
    """A plain arrow in a box; `way` is one of < > ^ v."""
    p = [(-.5, -.17), (.05, -.17), (.05, -.5), (.5, 0), (.05, .5), (.05, .17), (-.5, .17)]
    turn = {">": 0, "v": 90, "<": 180, "^": 270}[way]
    a = math.radians(turn)
    q = [(px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)) for px, py in p]
    d.polygon([(x + px * w, y + py * h) for px, py in q], fill=fill)


@functools.lru_cache(None)
def sign(text, way):
    """The red signs."""
    m = Image.new("RGBA", (640, 300), (196, 22, 28, 255))
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((12, 12, 627, 287), 26, outline=(255, 246, 236), width=9)
    left = way in "<"
    center(d, (400 if left else 240, 150), text, font("BebasNeue", 168), (255, 246, 236))
    arrow(d, 110 if left else 530, 150, 130, 150, way, (255, 246, 236))
    return m


CRAYONS = [(214, 40, 57), (240, 120, 30), (238, 186, 30), (46, 150, 70), (36, 120, 200), (130, 60, 170), (224, 70, 140)]


def wobble(m, x, y, text, f, colors, seed, turn=9, lift=10, gap=0):
    """Letters as a child paints them."""
    r = random.Random(seed)
    for i, c in enumerate(text):
        w = f.getlength(c)
        if c != " ":
            size = int(f.size * 1.7)
            t = Image.new("RGBA", (size, size))
            ImageDraw.Draw(t).text((size / 2, size / 2), c, font=f, fill=colors[(i + seed) % len(colors)], anchor="mm",
                                   stroke_width=max(1, f.size // 34), stroke_fill=colors[(i + seed) % len(colors)])
            t = t.rotate(r.uniform(-turn, turn), Image.BICUBIC)
            m.alpha_composite(t, (int(x + w / 2 - size / 2), int(y - size / 2 + r.uniform(-lift, lift))))
        x += w + gap
    return x


def dino(d, x, y, s, fill=(46, 150, 70)):
    d.ellipse((x - 60 * s, y - 40 * s, x + 50 * s, y + 40 * s), fill=fill)
    d.ellipse((x + 25 * s, y - 95 * s, x + 105 * s, y - 40 * s), fill=fill)
    d.polygon([(x + 20 * s, y - 20 * s), (x + 45 * s, y - 75 * s), (x + 80 * s, y - 55 * s), (x + 48 * s, y)], fill=fill)
    d.polygon([(x - 45 * s, y - 20 * s), (x - 140 * s, y + 35 * s), (x - 40 * s, y + 30 * s)], fill=fill)
    for i in (-35, 15):
        d.rectangle((x + i * s, y + 20 * s, x + (i + 20) * s, y + 72 * s), fill=fill)
    d.ellipse((x + 62 * s, y - 84 * s, x + 76 * s, y - 70 * s), fill=(20, 20, 20))
    for i in range(4):
        d.polygon([(x - (42 - 24 * i) * s, y - (26 + 9 * i) * s), (x - (30 - 24 * i) * s, y - (58 + 9 * i) * s),
                   (x - (18 - 24 * i) * s, y - (30 + 9 * i) * s)], fill=(240, 120, 30))


def rainbow(d, x, y, r, w, colors=None):
    for i, c in enumerate(colors or [(228, 3, 3), (255, 140, 0), (255, 237, 0), (0, 128, 38), (0, 77, 255), (117, 7, 135)]):
        q = r - i * w
        d.arc((x - q, y - q, x + q, y + q), 180, 360, fill=c, width=w + 1)


def cake(d, x, y, s):
    d.rounded_rectangle((x - 90 * s, y - 20 * s, x + 90 * s, y + 55 * s), 14, fill=(150, 90, 45))
    d.ellipse((x - 92 * s, y - 42 * s, x + 92 * s, y + 4 * s), fill=(250, 240, 225))
    for i in range(5):
        cx = x + (i - 2) * 32 * s
        d.rectangle((cx - 4 * s, y - 72 * s, cx + 4 * s, y - 20 * s), fill=CRAYONS[i])
        d.ellipse((cx - 7 * s, y - 96 * s, cx + 7 * s, y - 72 * s), fill=(250, 180, 30))


@functools.lru_cache(None)
def banner():
    m = paper(3000, 430, (250, 246, 236), 3, 3)
    d = ImageDraw.Draw(m)
    f = font("PatrickHand", 300)
    gap = 6
    while sum(f.getlength(c) + gap for c in "ALLES GUTE HERR BRUMMEL!") > 2820:
        f = font("PatrickHand", f.size - 4)
    x = (3000 - sum(f.getlength(c) + gap for c in "ALLES GUTE HERR BRUMMEL!")) / 2
    wobble(m, x, 205, "ALLES GUTE HERR BRUMMEL!", f, CRAYONS, 2, 7, 12, gap)
    for i in range(26):
        r = random.Random(i)
        q, w = r.randint(40, 2960), r.choice([26, 404])
        k = r.randint(9, 17)
        d.regular_polygon((q, w + r.randint(-8, 8), k), 5, r.randint(0, 70), fill=CRAYONS[i % 7])
    return m


@functools.lru_cache(None)
def drawing():
    """Mr Brummel and his cat, by Mia."""
    m = paper(900, 660, (252, 250, 244), 5, 2)
    d = ImageDraw.Draw(m)
    d.rectangle((0, 560, 900, 660), fill=(120, 180, 90))
    rainbow(d, 620, 330, 230, 22)
    d.ellipse((40, 30, 150, 140), fill=(250, 205, 40))
    d.polygon([(215, 180), (300, 60), (385, 180)], fill=(165, 170, 180))
    d.ellipse((215, 150, 385, 320), fill=(245, 190, 160))
    d.ellipse((235, 300, 365, 490), fill=(240, 120, 30))
    for x in (270, 310):
        d.line((x, 480, x - 6, 580), fill=(80, 60, 50), width=16)
    d.line((245, 360, 170, 420), fill=(240, 120, 30), width=18)
    d.line((355, 360, 430, 400), fill=(240, 120, 30), width=18)
    for x in (262, 325):
        d.ellipse((x - 18, 205, x + 18, 241), outline=(90, 50, 30), width=5)
        d.ellipse((x - 5, 218, x + 5, 228), fill=(20, 20, 20))
    d.ellipse((283, 235, 315, 265), fill=(225, 130, 110))
    d.arc((262, 250, 338, 300), 20, 160, fill=(190, 40, 40), width=6)
    d.ellipse((440, 470, 560, 580), fill=(232, 130, 45))
    d.ellipse((460, 405, 545, 480), fill=(232, 130, 45))
    for x in (468, 520):
        d.polygon([(x, 420), (x + 8, 385), (x + 22, 412)], fill=(232, 130, 45))
    d.line((556, 540, 620, 500), fill=(232, 130, 45), width=14)
    for x in (487, 517):
        d.ellipse((x - 4, 434, x + 4, 442), fill=(20, 20, 20))
    wobble(m, 440, 620, "HERR BRUMMEL", font("PatrickHand", 76), [(60, 60, 90)], 3, 6, 4)
    return m


@functools.lru_cache(None)
def clock(hour, minute, second=0):
    """A station clock."""
    m = Image.new("RGBA", (600, 600), (248, 248, 244, 255))
    d = ImageDraw.Draw(m)
    for i in range(60):
        a = math.radians(i * 6)
        l, w = (62, 20) if i % 5 == 0 else (24, 8)
        p, q = 276, 276 - l
        d.line((300 + p * math.sin(a), 300 - p * math.cos(a), 300 + q * math.sin(a), 300 - q * math.cos(a)), fill=(18, 18, 20), width=w)

    def hand(turn, length, width, fill, back=52):
        a = math.radians(turn)
        s, c = math.sin(a), math.cos(a)
        d.polygon([(300 + x * c + y * s, 300 + x * s - y * c) for x, y in
                   ((-width, -back), (width, -back), (width * .75, length), (-width * .75, length))], fill=fill)
    hand((hour % 12 + minute / 60) * 30, 176, 15, (18, 18, 20))
    hand(minute * 6, 262, 11, (18, 18, 20))
    if second is not None:
        hand(second * 6, 190, 4, (200, 20, 24))
        a = math.radians(second * 6)
        x, y = 300 + 190 * math.sin(a), 300 - 190 * math.cos(a)
        d.ellipse((x - 25, y - 25, x + 25, y + 25), fill=(200, 20, 24))
    d.ellipse((286, 286, 314, 314), fill=(18, 18, 20))
    return m


SCREEN = (720, 540)


@functools.lru_cache(None)
def screen(log, typed="", cursor=True, name="Brömmel"):
    """The forum. `log` holds (who, text); the last lines fit."""
    w, h = SCREEN
    m = Image.new("RGBA", SCREEN, (5, 22, 12, 255))
    d = ImageDraw.Draw(m)
    f, big = font("VT323", 38), font("VT323", 46)
    green, pale, dim = (120, 255, 150), (205, 255, 210), (40, 120, 66)
    d.rectangle((0, 0, w, 54), fill=(20, 84, 44))
    d.text((18, 4), "FORUM DER WACHSAMEN", font=big, fill=(215, 255, 220))
    d.text((w - 190, 9), "4 online", font=f, fill=(160, 230, 175))

    def wrap(text, width):
        out, line = [], ""
        for word in text.split(" "):
            t = (line + " " + word).strip()
            if f.getlength(t) > width and line:
                out.append(line)
                line = word
            else:
                line = t
        return out + [line]
    rows = []
    for who, text in log:
        rows.append((who + ":", dim if who == name else green))
        rows += [("  " + t, pale) for t in wrap(text, w - 90)]
    box = wrap(typed + ("█" if cursor else ""), w - 90)
    top = h - 26 - 40 * max(len(box), 1)
    for i, (t, c) in enumerate(reversed(rows)):
        y = top - 56 - 38 * i
        if y < 58:
            break
        d.text((22, y), t, font=f, fill=c)
    d.line((0, top - 12, w, top - 12), fill=dim, width=3)
    for i, t in enumerate(box):
        d.text((22, top - 2 + 40 * i), ("> " if i == 0 else "  ") + t, font=f, fill=pale)
    return m


@functools.lru_cache(None)
def note(text, color=(246, 226, 120), seed=1, size=(360, 300), ink=(40, 36, 46), big=66):
    m = paper(*size, color, seed, 4)
    d = ImageDraw.Draw(m)
    lines = text.split("\n")
    f = font("ReenieBeanie", big)
    while max(f.getlength(t) for t in lines) > size[0] - 36:
        f = font("ReenieBeanie", f.size - 3)
    h = f.size * 0.86
    for i, t in enumerate(lines):
        center(d, (size[0] / 2, size[1] / 2 + (i - (len(lines) - 1) / 2) * h), t, f, ink, stroke_width=1)
    return m


def photo(picture, seed=1, text=None):
    """A picture with a white border, as from an instant camera."""
    m = paper(400, 460, (238, 236, 230), seed, 2)
    p = picture.convert("L").resize((360, 360)).convert("RGBA")
    m.paste(p, (20, 20))
    if text:
        center(ImageDraw.Draw(m), (200, 420), text, font("ReenieBeanie", 56), (40, 36, 46), stroke_width=1)
    return m


LIST = ["Erdgeschoß:  Krüger", "1. Stock links:  Familie Lehmann", "1. Stock rechts:  Witwe Thiele", "2. Stock links:  Blum.  Leuchter im Fenster!"]


@functools.lru_cache(None)
def who_lives_where(n=999, line=0.0):
    """A page from 1938: `n` letters of the last line are written, and it is
    underlined as far as `line`."""
    m = paper(1100, 760, (214, 200, 168), 21, 7)
    d = ImageDraw.Draw(m)
    for i in range(9):
        d.line((60, 150 + 76 * i, 1040, 150 + 76 * i), fill=(150, 150, 160), width=2)
    d.line((120, 0, 120, 760), fill=(170, 90, 90), width=2)
    f = font("ReenieBeanie", 84)
    ink = (28, 30, 52)
    d.text((140, 60), "Gartenstraße 14", font=f, fill=ink, stroke_width=1)
    ends = []
    for i, t in enumerate(LIST):
        t = t[:n] if i == 3 else t
        d.text((140, 186 + 114 * i - 32), t, font=font("ReenieBeanie", 76), fill=ink, stroke_width=1)
        ends.append((140 + font("ReenieBeanie", 76).getlength(t), 186 + 114 * i))
    if line > 0:
        x1 = 140 + font("ReenieBeanie", 76).getlength(LIST[3])
        d.line((140, 596, mix(140, x1, line), 592), fill=ink, width=7)
    return m


def mix(a, b, t):
    return a + (b - a) * t


def pen_at(n=999, line=0.0):
    """Where on that page the pen is, 0..1 from its left and top."""
    f = font("ReenieBeanie", 76)
    if line > 0:
        return mix(140, 140 + f.getlength(LIST[3]), line) / 1100, 594 / 760
    return (140 + f.getlength(LIST[3][:n])) / 1100, (550 - 8 * (n % 2)) / 760


@functools.lru_cache(None)
def certificate():
    m = paper(700, 500, (236, 226, 200), 8, 3)
    d = ImageDraw.Draw(m)
    d.rectangle((20, 20, 679, 479), outline=(120, 92, 50), width=7)
    center(d, (350, 110), "URKUNDE", font("EBGaramond", 92, 700), (60, 44, 26))
    center(d, (350, 210), "35 Jahre", font("EBGaramond", 74, 500), (60, 44, 26))
    center(d, (350, 285), "pünktlich bei der Bahn", font("EBGaramond", 52, 500), (60, 44, 26))
    center(d, (350, 395), "Herbert Brömmel", font("EBGaramond", 60, 700), (60, 44, 26))
    return m


@functools.lru_cache(None)
def calendar():
    m = paper(420, 560, (246, 244, 238), 9, 2)
    d = ImageDraw.Draw(m)
    d.rectangle((0, 0, 420, 92), fill=(150, 30, 34))
    center(d, (210, 48), "DEZEMBER", font("BebasNeue", 76), (250, 246, 240))
    f = font("BebasNeue", 46)
    for i in range(31):
        x, y = 46 + i % 7 * 55, 150 + i // 7 * 78
        center(d, (x, y), str(i + 1), f, (60, 60, 66))
        if i < 20:
            d.line((x - 18, y + 18, x + 18, y - 18), fill=(90, 90, 100), width=4)
    d.ellipse((46 + 6 * 55 - 33, 150 + 2 * 78 - 33, 46 + 6 * 55 + 33, 150 + 2 * 78 + 33), outline=(40, 60, 130), width=5)
    center(d, (300, 505), "60. (egal)", font("ReenieBeanie", 62), (40, 60, 130), stroke_width=1)
    return m


@functools.lru_cache(None)
def number():
    m = Image.new("RGBA", (400, 400), (16, 50, 120, 255))
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((16, 16, 383, 383), 40, outline=(245, 245, 240), width=12)
    center(d, (200, 212), "8", font("BebasNeue", 360), (245, 245, 240))
    return m


@functools.lru_cache(None)
def bells():
    m = Image.new("RGBA", (300, 560), (150, 146, 138, 255))
    d = ImageDraw.Draw(m)
    names = ["Lindner · Mia", "Nowak", "Brömmel", "Blum", "Yıldız", "Tran", "Schulze", "Osei"]
    for i, n in enumerate(names):
        y = 24 + i * 66
        d.rounded_rectangle((16, y, 224, y + 50), 6, fill=(246, 242, 228))
        center(d, (120, y + 26), n, font("SourceSans3", 30, 600), (30, 30, 34))
        d.ellipse((238, y + 4, 282, y + 48), fill=(60, 58, 54))
    return m


@functools.lru_cache(None)
def chips():
    m = Image.new("RGBA", (420, 560), (206, 40, 30, 255))
    d = ImageDraw.Draw(m)
    d.rectangle((0, 0, 420, 50), fill=(235, 190, 60))
    d.rectangle((0, 510, 420, 560), fill=(235, 190, 60))
    d.ellipse((60, 250, 360, 470), fill=(250, 214, 120))
    center(d, (210, 130), "CHIPS", font("BebasNeue", 150), (255, 246, 220))
    center(d, (210, 360), "PAPRIKA", font("BebasNeue", 92), (190, 30, 24))
    return m


@functools.lru_cache(None)
def flowers(paper_color=(232, 196, 120), seed=4):
    """Not used for walls but for cloth: a cheerful print."""
    m = Image.new("RGBA", (512, 512), paper_color + (255,))
    d = ImageDraw.Draw(m)
    r = random.Random(seed)
    for _ in range(40):
        x, y, c, s = r.randint(0, 511), r.randint(0, 511), r.choice(CRAYONS), r.randint(14, 26)
        for k in range(5):
            a = k * 2 * math.pi / 5 + x
            for dx in (-512, 0, 512):
                for dy in (-512, 0, 512):
                    q, w = x + dx + s * math.cos(a), y + dy + s * math.sin(a)
                    d.ellipse((q - s * .6, w - s * .6, q + s * .6, w + s * .6), fill=c)
        d.ellipse((x - s * .5, y - s * .5, x + s * .5, y + s * .5), fill=(250, 220, 90))
    return m.filter(ImageFilter.GaussianBlur(0.8))


@functools.lru_cache(None)
def poster(title, sub, color, ink=(250, 246, 236)):
    m = paper(500, 700, color, 11, 4)
    d = ImageDraw.Draw(m)
    center(d, (250, 130), title, font("BebasNeue", 120), ink)
    center(d, (250, 620), sub, font("BebasNeue", 54), ink)
    # A motorcycle, seen from the side.
    for x in (135, 365):
        d.ellipse((x - 78, 360, x + 78, 516), outline=ink, width=16)
    d.line([(135, 438), (215, 350), (330, 350), (365, 438)], fill=ink, width=16)
    d.line([(215, 350), (265, 440), (135, 438)], fill=ink, width=14)
    d.ellipse((215, 300, 325, 366), fill=ink)
    d.line([(330, 350), (318, 268), (290, 262)], fill=ink, width=12)
    return m


if __name__ == "__main__":
    import sys
    show = [banner().resize((1300, 230)), sign("PARTY", ">"), sign("KLO", "<"), drawing(), clock(7, 42, 20),
            screen([("Adlerblick", "Bleib wachsam, Brömmel."), ("Brömmel", "Immer.")], "Die Lage ist ernst!"),
            note("WARUM SO\nFRÖHLICH?"), note("19:04 GELÄCHTER\n19:07 SCHON WIEDER\nGELÄCHTER", (230, 230, 226), 2, big=58),
            certificate(), calendar(), number(), bells(), chips(), poster("RUTH", "SCHRAUBT", (30, 70, 90)), flowers()]
    out = Image.new("RGBA", (2700, 1900), (90, 90, 96, 255))
    x = y = tall = 0
    for m in show:
        if x + m.width > out.width:
            x, y, tall = 0, y + tall + 12, 0
        out.paste(m, (x, y))
        x, tall = x + m.width + 12, max(tall, m.height)
    out.resize((1350, 950)).save(sys.argv[1])
