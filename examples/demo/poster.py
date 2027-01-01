"""Pictures that invite people to watch the music video: thumbnails.

    poster.py OUT.jpg watch|gold|word [--size=3840x2160] [--spp=48] [--words]

Three scenes of the film, seen by a camera that leaves room for a few words.
`--words` only writes new words on the picture that is there already. The
corner at the bottom right stays empty, as the length of the film goes there.
"""

import io
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from script import COLORS, letters

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.environ.get("DEMO", HERE + "/target/release/demo")
FONT = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-{}.ttf"
# Beat, and where the camera stands. A still has no motion blur: so many
# pictures a second that nothing moves while the shutter is open.
STILL = "--fps=1000000"
SHOTS = {
    "watch": (117.8, "--eye=-4.3,-16.2,11.6", "--aim=0,1.75,1.25", "--fov=40"),
    "gold": (29.8, "--eye=1.2,-4.0,1.15", "--aim=-0.98,0.0,0.02", "--fov=34"),
    "word": (158.2, "--eye=-4.7,-4.7,0.62", "--aim=-1.66,0,1.10", "--fov=44"),
}


def option(name, otherwise):
    return next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{name}=")), otherwise)


def write(im, text, size, x, y, across=0.0):
    """Letters in their colors, with a shadow and a little light around them.
    `x`, `y`: shares of the picture, for the left (0) to right (1) end."""
    size = round(size * im.height)
    f = ImageFont.truetype(FONT.format("ExtraBold"), size)
    text = letters(text)
    step = f.getlength("0")
    x, y = x * im.width - across * step * len(text), y * im.height
    ink = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(ink)
    for i, (c, k) in enumerate(text):
        d.text((x + i * step, y), c, COLORS[k] + (255,), font=f, anchor="ls")
    a = ink.getchannel("A")
    dark = Image.new("RGBA", im.size, (0, 0, 0, 255))
    dark.putalpha(a.filter(ImageFilter.GaussianBlur(0.10 * size)).point(lambda v: min(255, round(1.5 * v))))
    im.alpha_composite(dark)
    for r, k in ((0.05, 0.35), (0.22, 0.30)):
        light = ink.filter(ImageFilter.GaussianBlur(r * size))
        light.putalpha(light.getchannel("A").point(lambda v: round(k * v)))
        im.alpha_composite(light)
    im.alpha_composite(ink)


def words(im, name):
    if name == "watch":
        write(im, "{t:f(}{r:x}{t:, }{g:y}{t:, }{b:z}{t:, t) =}", 0.178, 0.5, 0.185, 0.5)
    elif name == "gold":
        write(im, "{t:JUST}", 0.29, 0.045, 0.47)
        write(im, "{t:MATH}", 0.29, 0.045, 0.78)
    return im


def save(im, out, most=2_000_000):
    """As good as it gets in less than two megabytes."""
    im = im.convert("RGB")
    for q in range(95, 40, -1):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=q, subsampling=0 if q > 80 else 2, optimize=True, progressive=True)
        if b.tell() < most:
            break
    with open(out, "wb") as f:
        f.write(b.getvalue())
    print(f"{out}: {im.width}x{im.height}, {b.tell() / 1e6:.2f} MB, quality {q}")


def main(out, name):
    plain = out.rsplit(".", 1)[0] + "_plain.png"
    if "--words" not in sys.argv:
        beat, *camera = SHOTS[name]
        subprocess.run([DEMO, "sheet", plain, str(beat), *camera, STILL, "--size=" + option("size", "3840x2160"), "--spp=" + option("spp", "48")], check=True)
    save(words(Image.open(plain).convert("RGBA"), name), out)


if __name__ == "__main__":
    main(*[a for a in sys.argv[1:] if not a.startswith("--")])
