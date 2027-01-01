"""What is written in the film, and when. Time is counted in beats; the music
takes the sound of the keys from here, the picture the letters.

Colors within a text: ``{r:x}`` is red, g green, b blue, t bright, d dim.
"""

import re

BPM, BEATS = 128, 180
F = "f({r:x}, {g:y}, {b:z}, {t:t}) = "
BALL = "{r:x}² + {g:y}² + {b:z}² < 1"
COLORS = {"r": (255, 92, 84), "g": (88, 232, 120), "b": (104, 160, 255), "t": (255, 255, 255),
          "d": (120, 130, 150), "o": (255, 150, 70), None: (205, 214, 230)}


def letters(text):
    """List of (letter, color)."""
    out = []
    for color, inner, plain in re.findall(r"\{(\w):([^}]*)\}|([^{])", text):
        out += [(c, color or None) for c in (inner or plain)]
    return out


def typed(start, text, pace, end):
    """(beat, letter, color) for each letter, and the beat it is wiped off."""
    return [(start + i * pace, c, k) for i, (c, k) in enumerate(letters(text))], end


# ---- the opening, large, in the middle: one coordinate per beat
OPENING = [(2.0, "f", None), (2.5, "(", None), (4.0, "x", "r"), (4.5, ",", None), (4.75, " ", None),
           (5.0, "y", "g"), (5.5, ",", None), (5.75, " ", None), (6.0, "z", "b"), (6.5, ",", None),
           (6.75, " ", None), (7.0, "t", "t"), (7.5, ")", None)]
OPENING += [(8.5 + 0.1875 * i, c, k) for i, (c, k) in enumerate(letters(" = " + BALL))]


def line(change, text, until, keep=F):
    """The line of code: the new end is typed just before the beat `change`."""
    n, m = len(letters(text)), len(letters(keep))
    full = letters(keep) + letters(text)
    start = change - 0.9
    return {"change": change, "until": until, "keep": m, "text": full,
            "times": [start + 0.85 * (i + 1) / n for i in range(n)]}


CUBE = "max(|{r:x}|, |{g:y}|, |{b:z}|) < 1"
LINES = [
    line(12.0, BALL, 15.0),
    line(16.0, " + sin(11·{b:z} + 3·φ − {t:t})/8", 19.0, F + BALL),
    line(20.0, " + sin({r:x})·sin({g:y})·sin({b:z})/6", 23.0, F + BALL),
    line(24.0, "|sin {r:x}·cos {g:y} + sin {g:y}·cos {b:z} + sin {b:z}·cos {r:x}| < 0.36", 31.0),
    line(32.0, "melt(ball({t:t}), ball(2·{t:t}), ball(3·{t:t}), …)", 39.0),
    line(40.0, CUBE, 43.0),
    line(44.0, " − hole({r:x})", 44.5, F + CUBE),
    line(45.0, " − hole({g:y})", 45.5, F + CUBE + " − hole({r:x})"),
    line(46.0, " − hole({b:z})", 47.0, F + CUBE + " − hole({r:x}) − hole({g:y})"),
    line(48.0, "sponge({r:x}, {g:y}, {b:z})", 59.0),
    line(60.0, "mod({r:x}, 3), {g:y}, {b:z})", 60.4, F + "sponge("),
    line(61.0, "mod({g:y}, 3), {b:z})", 61.4, F + "sponge(mod({r:x}, 3), "),
    line(62.0, "mod({b:z}, 3))", 63.1, F + "sponge(mod({r:x}, 3), mod({g:y}, 3), "),
    line(73.0, "mix(sponge(p), gyroid(p), {g:y})", 83.0),
    line(84.0, "mix(gyroid(p), gears(p, {t:t}), {g:y})", 93.0),
]
# Number of cubes that are left: beat and number.
COUNT = [(46.5, "20"), (48.0, "400"), (52.0, "8 000"), (56.0, "160 000"), (58.0, "3 200 000"), (60.0, "∞")]
COUNT_END = 63.1

# ---- the watch: what the pictures so far are made of
FACTS = [(97.0, "triangles", "0"), (101.0, "textures", "0"), (105.0, "keyframes", "0"), (113.0, "functions", "1")]
FACTS_END = 119.5

# ---- the balloons
POPS = [(128.0 + i, c) for i, c in enumerate("xyzcadrs")]
POPS_END = 136.0
NOTE = (137.0, "geometry {d:=} {r:x}{g:y}{b:z}{t:cad}{o:rs}    cloth {d:=} {o:blender}", 143.0)

# ---- the end, on black
BLACK = 167.75
NAME = [(168.5 + 0.25 * i, c, k) for i, (c, k) in enumerate(zip("xyzcadrs", ["r", "g", "b", "t", "t", "t", "o", "o"]))]
CREDITS = [(171.0, "picture = f({r:x}, {g:y}, {b:z}, {t:t})"), (172.0, "  sound = f({t:t})")]
LINK = (173.5, "github.com/TheTesla/xyzcadrs")


def keys():
    """Beats at which a key is pressed, with the strength of the sound."""
    out = [(b, 1.0) for b, c, _ in OPENING if c != " "]
    for n in LINES[1:]:
        # Fast typing: only every other key is heard.
        out += [(b, 0.35) for b in n["times"][::2]]
    for b, name, value in FACTS:
        out += [(b + 0.0625 * i, 0.5) for i in range(len(name))] + [(b + 1.0, 1.0)]
    out += [(b, 1.0) for b, _, _ in NAME]
    for b, text in [*CREDITS, LINK]:
        out += [(b + 0.03 * i, 0.3) for i in range(0, len(letters(text)), 2)]
    return sorted(out)


if __name__ == "__main__":
    print(len(keys()), "keys;", max(len(n["text"]) for n in LINES), "letters in the longest line")
    for n in LINES:
        print(f"{n['change']:6.1f}", "".join(c for c, _ in n["text"]))
