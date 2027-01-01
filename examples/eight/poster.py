"""Pictures that invite people to watch the film: thumbnails for YouTube.

    poster.py OUT.jpg wall|cake|house [--size=3840x2160] [--spp=32] [--plain]

The puppets pose for them; no picture of the film is as close. They have to
work on a phone, as large as a stamp: one thought, faces, and few words. The
corner at the bottom right stays empty, as the length of the film goes there.
"""

import io
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_dilation, binary_fill_holes

import act1
import act3
import film
import props
import sets
import titles
from play import *

T = 1.0                                                 # nobody speaks yet
HERE = os.path.dirname(os.path.abspath(__file__))
EIGHT = os.environ.get("EIGHT", HERE + "/target/quick/eight")
CLEAR = dict(grain=0.0, haze=0.0, vignette=0.12)


def option(name, otherwise):
    return next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{name}=")), otherwise)


def decorated(pic, z=0.1):
    """Flags and balloons, but no word about whom the party is for."""
    sets.pennants(pic, (0.15, 2.00, z), (3.65, 2.10, z))
    for x, y, z, c in ((0.42, 1.90, 0.30, "pink"), (1.22, 1.94, -0.2, "orange"), (2.55, 1.90, 0.1, "teal"), (2.80, 2.02, 0.2, "red")):
        sets.balloon(pic, (x, y, z), c)


def gasp(a, **o):
    """A mouth wide open, and nothing in it."""
    a.puppet.inner_mouth = lambda: None
    return a.score(-1e8, 0, **o)


def hush(a, side="right", x=0.0):
    """A finger on the mouth."""
    k = 1 if side == "left" else -1
    y = a.height + a.puppet.body.mouth
    a.score(-1e8, 0, **{side: (x + k * 0.035, y - 0.115, a.puppet.body.head[2] + 0.085), side + "_way": (0, 1, 0.05), side + "_palm": (k * 0.4, 0, 1),
                        side + "_fist": 0.95, side + "_point": 1, side + "_elbow": (k, -0.5, 0.1)})


# ------------------------------------------------------- who stands where
def wall():
    """He hears everything. They hear him."""
    s = Scene("wall")
    photos = photographs()

    def cut(pic):
        act1.halves(pic, photos, party=False, benches=False, table=False)
        decorated(pic)
        pic.lamp((-1.6, 2.0, 3.4), (7, 7, 7), 0.25)
        pic.lamp((1.4, 2.0, 3.4), (6.4, 5.2, 4.0), 0.25)
        pic.look.update(CLEAR)
    s.sets["cut"] = cut
    see = (0.0, 1.32, 4.4)
    b = s.actor("broemmel", Broemmel(), (-0.53, 0, 1.12), 30, lean=4, side=-5, see=(0.03, 1.42, 4.0), head=(-4, 2, -11), lids=0.0, brows=(1.0, -0.7), hat=2,
                left=("world", -0.170, 1.20, 1.50), left_way=(0.5, 0.5, 0.2), left_palm=(-0.2, 0.3, 1), left_fist=0.45, left_elbow=(0.5, -0.8, 0.3))
    b.hold(lambda pic, a, t: (props.stethoscope(pic, a.puppet, (-0.125, 1.235, 1.50)), props.disc(pic, a.puppet, (-0.110, 1.235, 1.50))))
    m = s.actor("mia", Mia(), (0.37, 0.36, 1.24), -4, see=see, smile=0.9, lids=0.0, brows=(0.7, 0.3), head=(0, 0, 7))
    r = s.actor("ruth", Ruth(), (0.80, 0.02, 1.06), -12, see=see, smile=0.5, lids=0.22, brows=(0.5, 0.2), head=(0, 0, -5))
    gasp(b, open=0.50, wide=0.1, smile=0.0)
    hush(m, "right", 0.032)
    hush(r, "left", -0.048)
    s.actor("emil", Emil(), (0.40, 0, 0.62), 2, see=see, smile=0.8, lids=0.10, brows=(0.9, -0.9))
    s.actor("tom", Tom(), (0.90, 0, 0.54), -8, see=see, smile=0.6, lids=0.16, brows=(0.8, -0.8))
    s.shot(0, Camera((0.0, 1.32, 4.30), (0.0, 1.185, 1.15), 58, focus=(0, 1.3, 1.35), lens=0.010), "cut")
    return s


def cake():
    """What he finds out."""
    s = Scene("surprise")

    def room(pic):
        room_r(pic, walls=("back", "left", "right"), bulbs=1.0, candles=None, door_open=None, party=False, benches=False, table=False)
        decorated(pic, 0.5)
        cosy(pic)
        pic.lamp((0.7, 2.0, 3.4), (7.0, 6.6, 6.2), 0.25)
        pic.lamp((2.6, 2.0, 3.4), (5.4, 4.4, 3.4), 0.25)
        pic.look.update(CLEAR, ambient=(0.10, 0.075, 0.05))
    s.sets["room"] = room
    see = (1.7, 1.35, 4.2)
    b = s.actor("broemmel", grey(), (1.20, 0, 0.90), 10, see=(1.75, 1.25, 4.0), lids=0.0, brows=(1.0, -0.9), hat=2, head=(0, 0, 5),
            left=(0.215, 1.23, 0.16), right=(-0.215, 1.23, 0.16), left_way=(-0.25, 1, 0.05), right_way=(0.25, 1, 0.05), left_palm=(1, 0.2, 0.2), right_palm=(-1, 0.2, 0.2), left_fist=0.1, right_fist=0.1,
            left_elbow=(1, -0.7, 0.1), right_elbow=(-1, -0.7, 0.1))
    gasp(b, open=0.72, wide=0.05, smile=0.0)
    m = s.actor("mia", Mia(), (2.14, 0.40, 0.96), -16, see=see, smile=1.0, open=0.3, wide=0.7, lids=0.0, brows=(0.8, 0.3), head=(0, 0, -6),
                left=(0.07, 0.36, 0.33), right=(-0.19, 0.36, 0.33), left_way=(-0.3, 0, 1), right_way=(0.3, 0, 1), left_palm=(0.2, -1, 0), right_palm=(-0.2, -1, 0), left_fist=0.1, right_fist=0.1)
    m.puppet.tongue = (0.45, 0.058)                     # this close, it has to stay inside
    m.hold(lambda pic, a, t: sets.cake(pic, tuple(Place(a.first, turn(a.first_yaw)).at(-0.06, 0.415, 0.37)), 8))
    s.shot(0, Camera((1.69, 1.38, 4.10), (1.69, 1.275, 0.9), 60, focus=(1.4, 1.35, 1.1), lens=0.010), "room")
    return s


def house():
    """All of them, each with a light."""
    s = Scene("eighth")
    s.sets["house"] = lambda pic: None
    out = (-2.0, 3.0, 18.0)
    for v in act3.people(s).values():
        v.score(-1e8, 0, smile=0.7, lids=0.2, see=out)
    me = s.actor("me", Broemmel(), inside("broemmel", -0.12, -0.50, 1.62, 1.10), 0, lids=0.25, smile=0.7, brows=(0.3, 0), see=out,
                 right=(-0.30, 1.28, 0.20), right_way=(0.1, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.0)
    me.place = ("house",)
    cat = s.cat((WINDOWS["broemmel"][0] - 0.44, WINDOWS["broemmel"][1] - SILL + 0.01, -0.20), 20, lids=0.55)
    cat.place = ("house",)
    STUFF.names["lit_far"] = STUFF.names["night"]       # the title goes there

    def lit(pic, t, place):
        act3.all_lit(pic, t, 1.0)
        act3.snow_(pic, t, True)
        pic.look.update(grain=0.0, vignette=0.12)
    s.things.append(lit)
    s.shot(0, Camera((-4.6, 5.0, 25.0), (-5.0, 6.55, 0), 41, lens=0.0), "house")
    return s


POSTERS = dict(wall=wall, cake=cake, house=house)


# ------------------------------------------------------------- what it says
def shadow(im, far, soft, strength=0.6):
    """The same picture, lying a little above the one below."""
    m = round(far + 3 * soft)
    out = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m))
    dark = Image.new("L", out.size)
    dark.paste(im.getchannel("A").point(lambda v: round(v * strength)), (m + round(far * 0.5), m + round(far)))
    out.putalpha(dark.filter(ImageFilter.GaussianBlur(soft)))
    out.alpha_composite(im, (m, m))
    return out, m


def tape(text, size, tilt=0.0):
    """Black tape from Mr Broemmel's label maker, in very large."""
    f = titles.font("BebasNeue", round(size))
    x0, y0, x1, y1 = f.getbbox(text)
    px, py = round(0.18 * size), round(0.10 * size)
    w, h = x1 - x0 + 2 * px, y1 - y0 + 2 * py
    yy = np.arange(h) / h
    v = (255 * (0.050 + 0.055 * np.exp(-((yy - 0.16) / 0.09) ** 2))).astype(np.uint8)
    im = Image.merge("RGB", [Image.fromarray(np.repeat(v[:, None], w, 1))] * 3).convert("RGBA")
    ink = Image.new("L", im.size)
    ImageDraw.Draw(ink).text((px - x0, py - y0), text, 255, font=f)
    im.paste((70, 70, 70), mask=ink.filter(ImageFilter.GaussianBlur(0.02 * size)).point(lambda q: q // 2))
    im.paste((246, 246, 242), mask=ink)
    return shadow(im.rotate(tilt, Image.BICUBIC, expand=True), 0.05 * size, 0.06 * size)


def painted(text, size, tilt=0.0):
    """Letters as on the bed sheet that Mia painted: every one in its color."""
    f = titles.font("Fredoka", round(size), 700)
    r = random.Random(text)
    line = round(0.075 * size)
    up, down = f.getmetrics()
    edge = 4 * line
    im = Image.new("RGBA", (math.ceil(f.getlength(text)) + 2 * edge, up + down + 2 * edge))
    spots, x = [], edge
    for c in text:
        spots.append((c, x, r.uniform(-0.03, 0.03) * size))
        x += f.getlength(c)
    # The white rim: first too wide, so that gaps between two letters close,
    # then back again, and round everywhere.
    rim = Image.new("L", im.size)
    d = ImageDraw.Draw(rim)
    for c, x, y in spots:
        d.text((x, edge + y), c, 255, font=f, stroke_width=2 * line, stroke_fill=255)
    rim = rim.filter(ImageFilter.GaussianBlur(0.5 * line)).point(lambda v: max(0, min(255, round((v - 243) * 25))))
    # No holes inside a letter, whose own rim has closed it.
    solid = np.asarray(rim) > 127
    holes = binary_dilation(binary_fill_holes(solid) & ~solid, iterations=max(2, line))
    rim.paste(255, mask=Image.fromarray(holes))
    im.paste((255, 252, 244), mask=rim)
    d = ImageDraw.Draw(im)
    for i, (c, x, y) in enumerate(spots):
        d.text((x, edge + y), c, COLORS[i % 8], font=f)
    im = im.rotate(tilt, Image.BICUBIC, expand=True)
    return shadow(im.crop(im.getbbox()), 0.05 * size, 0.07 * size, 0.7)


# The colors of the eight windows, strong enough for letters on white.
COLORS = [(232, 50, 130), (224, 38, 36), (238, 112, 20), (232, 176, 16), (32, 150, 60), (12, 148, 156), (58, 70, 210), (136, 52, 200)]


def put(im, what, x, y, across=0.0, down=0.0):
    """`x`, `y` in shares of the picture, for the point of the words that is
    `across` and `down` them."""
    a, m = what
    w, h = a.width - 2 * m, a.height - 2 * m
    im.alpha_composite(a, (max(0, round(x * im.width - across * w) - m), max(0, round(y * im.height - down * h) - m)))


def words(im, name):
    w, h = im.size
    if name == "wall":
        put(im, tape("ER HÖRT", 0.195 * h, 1.0), 0.022, 0.600)
        put(im, tape("ALLES", 0.195 * h, -0.6), 0.022, 0.806)
        put(im, painted("FALSCH.", 0.205 * h, 2.0), 0.285, 0.890, 0.0, 0.5)
    elif name == "cake":
        put(im, tape("VERDACHT:", 0.165 * h, 1.2), 0.022, 0.640)
        put(im, painted("KUCHEN!", 0.210 * h, 2.0), 0.016, 0.775)
    elif name == "house":
        f = np.asarray(im.convert("RGB"), np.float32) / 255
        u = h / 720
        titles.shade(f, 0.25, 0.60, 0.45)
        for i, (text, x, y) in enumerate((("Um", 0, 0), ("acht", 1, 0), ("gehen", 0, 1), ("die", 2, 1), ("Lichter", 0, 2), ("aus", 0, 3))):
            size = 128 * u
            q = titles.font("SpecialElite", round(size * titles.SHARP))
            x = 0.045 * w + (q.getlength(("", "Um ", "gehen ")[x]) / titles.SHARP)
            pic, m, _ = titles.word(text, "SpecialElite", size, titles.EIGHT[i], 0.55)
            titles.lay(f, pic, x - m, (86 + 132 * y) * u - m)
        im = Image.fromarray((f.clip(0, 1) * 255 + 0.5).astype(np.uint8)).convert("RGBA")
    return im


# ------------------------------------------------------------------- main
def render(s, out):
    for a in s.actors:                                  # they hold their breath
        if hasattr(a, "blinks"):
            a.blinks, a.still = [], [(-1e9, 1e9)]
    base = out.rsplit(".", 1)[0]
    film.write(s, base + ".bin", [(s.shots[0], 0, T, T, 1)])
    subprocess.run([EIGHT, "still", base + ".bin", base + ".png", "--size=" + option("size", "3840x2160"), "--spp=" + option("spp", "32")], check=True)
    for end in (".bin", ".maps"):
        os.remove(base + end)
    return base + ".png"


def save(im, out, most=2_000_000):
    """As good as it gets in less than two megabytes."""
    im = im.convert("RGB")
    if out.endswith(".png"):
        return im.save(out)
    for q in range(95, 40, -1):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=q, subsampling=0 if q > 80 else 2, optimize=True, progressive=True)
        if b.tell() < most:
            break
    with open(out, "wb") as f:
        f.write(b.getvalue())
    print(f"{out}: {im.width}x{im.height}, {b.tell() / 1e6:.2f} MB, quality {q}")


def main(out, name):
    plain = out.rsplit(".", 1)[0] + ".png"
    if "--words" not in sys.argv:                       # only new words otherwise
        render(POSTERS[name](), out)
        if "--plain" in sys.argv:
            return
        os.replace(plain, plain[:-4] + "_plain.png")
    im = Image.open(plain[:-4] + "_plain.png").convert("RGBA")
    save(words(im, name), out)


if __name__ == "__main__":
    main(*[a for a in sys.argv[1:] if not a.startswith("--")])
