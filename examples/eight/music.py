"""The score. One tune of eight notes, one for every window of the house.

As long as Mr Broemmel's window is dark, the eighth note is missing: the
detective's tune stops before it, the sneaking goes round with a hole in it,
and when the neighbours put on their lights, every window adds its own note
and seven of them play. The last one comes with his lamp.

    music.py OUT_FOLDER      one file per instrument, and cues.json
"""

import json
import math
import os
import random
import struct
import subprocess
import sys

import script
from stage import CLOCK, E, M, S

SOUNDFONT = os.environ.get("SOUNDFONT", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
D = 62                                                  # the key
MINOR = [D + k for k in (3, 2, 0, 7, 8, 5, 11, 12)]     # as he sees the world
MAJOR = [D + k for k in (4, 2, 0, 7, 9, 5, 11, 12)]     # as it is

# Name: (program, bank, place from left to right, gain in dB, share of the room)
BAND = {
    "bass": (32, 0, -0.10, 0, 0.10), "contrabass": (43, 0, 0.15, -1, 0.35), "brushes": (40, 128, 0.12, -3, 0.18), "drums": (0, 128, 0.05, -3, 0.20),
    "vibes": (11, 0, 0.35, -3, 0.35), "piano": (0, 0, -0.25, -1, 0.30), "epiano": (4, 0, 0.45, -3, 0.25), "celesta": (8, 0, 0.20, 0, 0.45),
    "glock": (9, 0, -0.35, -9, 0.45), "box": (10, 0, 0.0, -2, 0.40), "mute": (59, 0, 0.10, -4, 0.45), "trumpet": (56, 0, 0.40, -6, 0.35),
    "sax": (66, 0, -0.20, -3, 0.40), "clarinet": (71, 0, -0.15, -2, 0.40), "bassoon": (70, 0, 0.30, -2, 0.30), "tuba": (58, 0, 0.20, -2, 0.25),
    "trombone": (57, 0, 0.35, -4, 0.35), "horn": (60, 0, -0.30, -3, 0.45), "brass": (61, 0, 0.20, -5, 0.40), "accordion": (21, 0, -0.40, -7, 0.25),
    "violin": (40, 0, -0.45, -4, 0.40), "cello": (42, 0, 0.30, -1, 0.45), "pizz": (45, 0, -0.30, 0, 0.35), "strings": (48, 0, 0.0, -5, 0.50),
    "tremolo": (44, 0, 0.0, -4, 0.45), "harp": (46, 0, 0.35, -1, 0.45), "timpani": (47, 0, 0.0, -2, 0.40), "choir": (52, 0, 0.0, -6, 0.60),
    "guitar": (24, 0, -0.5, -2, 0.30),
}
KICK, SNARE, SLAP, SWIRL, HAT, PEDAL, OPEN, RIDE, CRASH, CLAP, TRIANGLE, WOOD, TAMB = 36, 38, 39, 40, 42, 44, 46, 51, 49, 39, 81, 76, 54
PARTS, BENDS, CUES = {}, {}, []


def play(who, t, dur, pitch, vel=80, human=0.006):
    """One note, or a chord; seconds."""
    for p in pitch if isinstance(pitch, (list, tuple)) else (pitch,):
        if p is not None:
            r = random.Random(f"{who}{t:.3f}{p}")
            PARTS.setdefault(who, []).append((max(t + r.uniform(-human, human), 0), dur, int(p), max(1, min(127, int(vel * r.uniform(0.94, 1.06))))))


def slide(who, t, dur, start, end=0.0):
    """The pitch of an instrument goes from `start` to `end` (halftones)."""
    for i in range(13):
        u = i / 12
        BENDS.setdefault(who, []).append((t + dur * u, start + (end - start) * u * u * (3 - 2 * u)))


def cue(name, t0, t1, level):
    """From `t0` to `t1` the music is about this loud (LUFS)."""
    CUES.append(dict(name=name, start=round(t0, 3), end=round(t1, 3), level=level))


class Bars:
    """Beats of a tempo, with swing if wanted."""

    def __init__(self, t0, bpm, swing=0.5, size=4):
        self.t0, self.beat, self.swing, self.size = t0, 60.0 / bpm, swing, size

    def at(self, beat):
        n, r = divmod(beat, 1.0)
        r = r / 0.5 * self.swing if r < 0.5 else self.swing + (r - 0.5) / 0.5 * (1 - self.swing)
        return self.t0 + (n + r) * self.beat

    def play(self, who, beat, dur, pitch, vel=80):
        play(who, self.at(beat), dur * self.beat * 0.97, pitch, vel)

    def count(self, t):
        """How many whole beats there are until `t`."""
        return max(0, int((t - self.t0) / self.beat + 1e-6))


# ------------------------------------------------------------------ pieces
CHORDS = {"Dm": (38, (53, 57, 59, 64)), "Gm": (43, (53, 58, 62, 65)), "A7": (45, (55, 61, 65, 70)), "Bb": (46, (56, 60, 62, 67)), "Em": (40, (55, 58, 62, 64)),
          "D": (38, (54, 57, 59, 64)), "Bm": (47, (54, 57, 62, 66)), "G": (43, (55, 59, 62, 66)), "A": (45, (55, 57, 61, 64)), "F#": (42, (52, 57, 61, 64))}


def noir(t0, t1, bpm=72, chords=("Dm", "Bb A7", "Dm", "Gm A7"), two=True, vel=62, vibes=True, stop=True):
    """Bass, brushes, vibraphone: a detective goes through the night."""
    b = Bars(t0, bpm, 0.64)
    n = b.count(t1)
    for i in range(n):
        c = chords[i // 4 % len(chords)].split()
        low, high = CHORDS[c[(i % 4) * len(c) // 4]]
        nxt = CHORDS[(chords[(i + 1) // 4 % len(chords)].split() * 4)[((i + 1) % 4) * len(chords[(i + 1) // 4 % len(chords)].split()) // 4]][0]
        low = low if low < 46 else low - 12
        nxt = nxt if nxt < 46 else nxt - 12
        if stop and i == n - 1:
            b.play("bass", i, 0.5, 38, vel + 14)
            b.play("brushes", i, 0.3, SNARE, vel - 6)
            break
        if two:
            if i % 2 == 0:
                b.play("bass", i, 1.7, low if i % 4 == 0 else (low + 7 if low + 7 < 48 else low - 5), vel + 10)
            elif i % 4 == 3:
                b.play("bass", i + 0.5, 0.45, nxt - 1, vel - 2)
        else:
            line = (low, low + 3 if "m" in c[0] else low + 4, low + 7, nxt + (1 if nxt < low + 7 else -1))
            b.play("bass", i, 0.9, line[i % 4], vel + 10 - 3 * (i % 2))
        b.play("brushes", i, 0.9, SWIRL, vel - 16)
        b.play("brushes", i, 0.3, RIDE, vel - 18)
        if i % 2:
            b.play("brushes", i, 0.2, PEDAL, vel - 10)
            b.play("brushes", i + 0.5, 0.2, RIDE, vel - 26)
        if vibes and i % 4 == (1 if (i // 4) % 2 else 0):
            b.play("vibes", i + (0.5 if (i // 4) % 2 else 0), 2.2, high, vel - 18)
    return b.at(n - 1)


def tune(who, t, beat, notes, count=7, lengths=(1, 0.5, 0.5, 1, 0.5, 0.5, 2, 3), vel=78, legato=1.02, swell=True):
    """The tune, slowly; with `count` = 7 it stops before its last note."""
    for i in range(count):
        play(who, t, lengths[i] * beat * legato, notes[i], vel + (6 if i in (0, 3) else 0) - (4 if i in (1, 4) else 0), 0.01)
        t += lengths[i] * beat
    return t


def sneak(t0, t1, bpm=112, notes=MINOR, bass=(38, 43, 45, 38), vel=66, who="pizz", second="bassoon", hole=True, ticks=True):
    """On tiptoe: the tune in even eighths, round and round, with a hole."""
    b = Bars(t0, bpm)
    n = b.count(t1)
    for i in range(2 * n):
        bar, k = divmod(i, 8)
        low = bass[bar % len(bass)]
        if k < 7 or not hole:
            b.play(who, i / 2, 0.30, notes[k] - (0 if bar % 2 == 0 or second is None else 12), vel - 8 * (k % 2))
            if second and bar % 2:
                b.play(second, i / 2, 0.28, notes[k] - 12, vel - 8 - 6 * (k % 2))
        if k in (0, 4):
            b.play("contrabass" if who == "pizz" else "bass", i / 2, 0.4, low if k == 0 else low - 5 if low > 40 else low + 7, vel + 2)
        if ticks and k in (2, 6):
            b.play("brushes", i / 2, 0.1, WOOD if k == 6 else PEDAL, vel - 26)
    return b.at(n)


def sting(t, size, root=38):
    """What he has just understood is worse than he thought."""
    chord = [root + 12, root + 19, root + 24, root + 27, root + 30]     # with a tritone on top
    hitsat = {1: (0,), 2: (0, 0.26), 3: (0, 0.24, 0.48), 4: (0, 0.22, 0.44)}[size]
    for i, d in enumerate(hitsat):
        last = i == len(hitsat) - 1
        dur = (0.5 + 0.35 * size) if last else 0.14
        up = 0 if last else -1
        v = 62 + 11 * size + (8 if last else -6)
        play("contrabass", t + d, dur, [root - 12 + 12, root + up], v)
        play("tremolo", t + d, dur * 1.3, [p + 12 + up for p in chord[:2 + size]], v - 8)
        play("trombone", t + d, dur * 0.8, [p + up for p in chord[:3]], v - 6)
        if size > 1:
            play("timpani", t + d, dur, root + up, v)
        if size > 2:
            play("brass", t + d, dur * 0.8, [p + 12 + up for p in chord[2:]], v - 4)
            play("drums", t + d, 1.0, CRASH if last else KICK, v - 14)
    return t + hitsat[-1]


def shrug(t, notes, dur=0.42, who="trombone", vel=66):
    """Oh. It was something quite harmless."""
    for i, p in enumerate(notes):
        d = dur * (1 if i < len(notes) - 1 else 2.2)
        play(who, t, d, p, vel - 4 * i)
        slide(who, t, d * 0.9, 0.0, -0.9)
        slide(who, t + d, 0.02, 0, 0)
        t += dur * 1.08


def chord(who, t, dur, notes, vel=60):
    play(who, t, dur, list(notes), vel, 0.012)


def pad(t, dur, notes, vel=48, who="strings"):
    chord(who, t, dur, notes, vel)


# ------------------------------------------------------------------- scenes
def street():
    b = 60 / 72
    t = S("snow", 0.9)
    end = S("title", -0.05)
    n = int((end - t) / b)
    t = end - n * b                                     # so that the title comes on a beat
    noir(t, end + 0.01, stop=False)
    for k, (beat, p, d) in enumerate(((0.5, 69, 1.4), (2.0, 72, 0.6), (2.64, 70, 0.34), (3.0, 69, 2.4))):
        play("sax", t + beat * b, d * b, p, 54 - 3 * k)
    cue("street", 0, end, -25)
    # The title: seven notes, and nothing.
    t = S("title", 0.1)
    b = 0.60
    tune("mute", t, b, [p + 0 for p in MINOR], 7, (1, 0.66, 0.34, 1, 0.66, 0.34, 3.2), 88)
    play("bass", t, 2 * b, 38, 84)
    play("bass", t + 2 * b, b, 34, 80)
    play("bass", t + 3 * b, b, 31, 78)
    play("bass", t + 4 * b, 3 * b, 33, 86)
    chord("vibes", t, 2 * b, (53, 57, 59, 64), 52)
    chord("vibes", t + 2 * b, b, (56, 60, 62, 67), 52)
    chord("vibes", t + 3 * b, b, (55, 58, 62, 64), 50)
    chord("vibes", t + 4 * b, 3.4 * b, (55, 58, 61, 65), 56)
    for i in range(4):
        play("brushes", t + i * b, 0.5, SWIRL, 46)
        play("brushes", t + i * b, 0.2, RIDE, 42)
    play("brushes", t + 4 * b, 1, CRASH, 34)
    cue("title", end, E("title"), -19)


def room():
    """He thinks aloud, and a bass walks up and down with him."""
    t = noir(S("n5", -0.1), S("n8", -0.25), 104, ("Dm", "Gm", "Bb A7", "Dm"), False, 58)
    shrug(t + 0.9, (57, 56), 0.22, "bassoon", 56)
    noir(S("n9", -0.1), S("n10", -0.15), 104, ("Gm", "Dm", "Bb A7", "Dm"), False, 58)
    a, e = S("n10"), E("n10", 0.6)
    play("contrabass", a, e - a, (26 + 12, 33 + 12), 62)
    play("tremolo", a, e - a, (62, 65, 68), 46)
    sting(M("n10", 0.93), 1)
    play("contrabass", S("b2"), 2.2, 38, 50)
    play("bassoon", E("b2", 0.15), 0.16, 50, 60)
    play("bassoon", E("b2", 0.42), 0.5, 49, 56)
    cue("room", S("n5", -0.3), E("b2", 0.9), -26)


def wall():
    """The neighbours mean what they say. He does not hear what they say."""
    b0 = CLOCK.scenes["wall"][0]
    marks = [("b3", 1), ("b4", 2), ("b5", 3), ("b6", 4)]
    t = b0 + 0.35
    for i, (line, size) in enumerate(marks):
        sneak(t, S(line, -0.05), 108 + 6 * i, vel=60 + 2 * i)
        hit = E(line, 0.06)
        sting(hit, size)
        cue(f"wall{i}", t, hit - 0.05, -27)
        cue(f"sting{size}", hit - 0.05, hit + 0.9 + 0.25 * size, -25 + 2 * size)
        t = hit + 0.95 + 0.22 * size
    sneak(max(t, E("b7", 0.1)), S("m2", -0.1), 126, vel=66)
    a, e = S("m2", -0.1), E("t3", 0.4)
    play("tremolo", a, e - a, (50, 57, 62, 65), 50)
    for i in range(int((e - a) / 0.31)):
        play("timpani", a + 0.31 * i, 0.25, 38, 34 + 1.6 * i)
        play("contrabass", a + 0.31 * i, 0.2, 38, 46 + 1.4 * i)
    cue("wall4", min(t, a - 0.1), e, -25)


def spyhole():
    a = S("m3")
    sting(a + 0.25, 4, 39)
    cue("roar", a, E("m3", 0.5), -16)
    play("tuba", E("b9", 0.05), 0.5, 34, 84)
    play("tuba", E("b9", 0.62), 0.9, 33, 80)
    play("tremolo", S("b9", -0.2), E("b10") - S("b9") + 0.6, (50, 53, 56), 44)
    cue("echsen", S("b9", -0.3), E("b10", 0.5), -26)


def address():
    a, e = CLOCK.scenes["address"][0] + 0.1, S("c3", -0.25)
    b = Bars(a, 144)
    n = b.count(e) * 2
    line = (50, 50, 51, 50, 53, 50, 52, 49)
    for i in range(n):
        k = i / n
        b.play("pizz", i / 2, 0.3, line[i % 8], 54 + 22 * k)
        b.play("contrabass", i / 2, 0.25, line[i % 8] - 12, 50 + 22 * k)
        if i % 4 == 0:
            b.play("timpani", i / 2, 0.5, 38, 44 + 26 * k)
        if i % 2:
            b.play("brushes", i / 2, 0.1, SNARE, 36 + 20 * k)
    pad(a + (e - a) * 0.4, (e - a) * 0.6, (62, 65, 68), 52, "tremolo")
    cue("address", a, e, -25)
    play("contrabass", E("c3", 0.35), 3.0, 38, 54)
    play("piano", E("c3", 0.35), 3.0, (26, 38), 46)
    cue("steine", E("c3"), E("b12", 0.3), -28)
    play("bassoon", E("n11", 0.05), 0.18, 53, 66)
    play("bassoon", E("n11", 0.27), 0.18, 52, 62)
    play("bassoon", E("n11", 0.50), 0.6, 50, 62)
    cue("leberwurst", S("n11"), E("n11", 1.1), -26)
    noir(S("n12", -0.05), CLOCK.scenes["address"][1], 112, ("Dm", "A7"), False, 62, vibes=False, stop=False)
    cue("beweise", S("n12", -0.1), CLOCK.scenes["address"][1], -25)


def tiptoe():
    """He goes to look for himself."""
    a = CLOCK.scenes["sneak"][0]
    sneak(a + 0.1, S("b13", -0.05), 104, vel=60)
    play("tremolo", S("b13"), E("b13") - S("b13") + 0.5, (50, 56, 62), 50)
    shrug(E("b14", 0.08), (58, 57, 53), 0.26, "trombone", 64)
    sneak(E("b14", 1.15), S("b15", -0.1), 104, vel=56)
    shrug(E("b15", 0.06), (57, 56, 52), 0.24, "bassoon", 66)
    play("pizz", E("b16", 0.12), 0.3, (74, 81), 74)
    cue("tiptoe", a, S("b17", -0.3), -27)
    # On the banner: the tune, for the first time in major.
    b = (E("b18", 0.1) - S("b17")) / 7.2
    tune("celesta", S("b17", 0.1), b, [p + 12 for p in MAJOR], 7, (1, 0.75, 0.75, 1, 0.75, 0.75, 2.2), 58)
    pad(S("b17"), b * 2.6, (50, 57, 62, 66), 40)
    pad(S("b17", b * 2.6), b * 2.4, (47, 54, 62, 66), 40)
    pad(S("b17", b * 5.0), b * 2.4, (45, 52, 61, 67), 40)
    cue("banner", S("b17", -0.3), S("r4", -0.15), -26)
    play("bass", S("r4", -0.12), 1.4, 38, 88)
    cue("caught", S("r4", -0.15), E("r4"), -25)


def ruth():
    """Mostly there is none. She does not need any."""
    a = S("r11")
    b = (E("b25") - a) / 12
    for i, (low, notes) in enumerate((((38, 45), (66, 69, 76, 74)), ((35, 42), (66, 69, 74, 73)), ((31, 43), (62, 66, 71, 69)), ((33, 45), (64, 69, 71, 69)))):
        t = a + i * 3 * b
        play("piano", t, 3 * b, low, 40)
        for k, p in enumerate(notes):
            play("piano", t + (0.5 + 0.62 * k) * b, 2.0 * b, p, 44 - 3 * k, 0.02)
    cue("question", a, E("b25"), -30)
    # The candlestick.
    a, e = S("r12", 0.2), S("r14", -0.1)
    b = (e - a) / 11.5
    tune("clarinet", a, b, [p - 12 for p in MAJOR], 7, (1.5, 1, 1, 1.5, 1, 1, 3.5), 56)
    pad(a, 3.5 * b, (38, 50, 57, 62), 38)
    pad(a + 3.5 * b, 2.5 * b, (35, 50, 54, 62), 38)
    pad(a + 6 * b, 4.5 * b, (33, 49, 52, 64), 38)
    cue("candles", a, e, -30)
    # 1938: one cello, and a note that stays.
    a, e = S("r14", 0.2), E("r17", 0.9)
    d = e - a
    play("contrabass", a, d, 38, 44)
    for u, v, p in ((0.02, 0.17, 57), (0.17, 0.30, 58), (0.30, 0.44, 53), (0.46, 0.60, 55), (0.60, 0.74, 52), (0.76, 0.98, 50)):
        play("cello", a + u * d, (v - u) * d * 1.02, p, 56, 0.01)
    play("violin", a + 0.30 * d, 0.3 * d, 81, 26)
    cue("1938", a, e, -30)
    play("contrabass", S("c4"), E("r18", 1.0) - S("c4"), (37, 38), 46)
    play("tremolo", E("c4"), E("r18", 1.0) - E("c4"), (62, 63), 36)
    cue("gleich da", S("c4"), E("r18", 1.0), -28)


def dark(switches):
    """The windows go out, one note after the other."""
    pad(S("b28", -0.2), E("b28") - S("b28") + 1.0, (38, 45, 53, 57), 40)
    pad(S("b29", -0.2), E("b29") - S("b29") + 1.2, (37, 45, 52, 57), 42)
    play("contrabass", S("t4"), E("t4") - S("t4") + 0.5, 38, 42)
    play("cello", M("t4", 0.45), E("t4") - M("t4", 0.45) + 0.6, 45, 46)
    cue("shame", S("b28", -0.3), E("e4"), -30)
    last = switches[-1] if switches else S("n13")
    for i, t in enumerate(switches):
        p = MINOR[min(i, 6)]
        play("vibes", t + 0.05, 3.0, p, 66)
        play("clarinet", t + 0.05, (switches[i + 1] - t if i + 1 < len(switches) else 3.2), p - 12, 52, 0.01)
    if switches:
        pad(switches[0] - 0.4, last - switches[0] + 3.8, (38, 45, 50), 40)
        cue("lights out", switches[0] - 0.4, last + 3.2, -25)
    # He touches the brass.
    a = S("b30", 0.1)
    pad(a, S("b32") - a, (38, 50, 54, 57), 40)
    play("clarinet", E("b31", 0.2), 0.9, 66, 54)
    play("clarinet", E("b31", 1.05), 0.7, 64, 52)
    t = S("b32", 0.1)
    play("clarinet", t, 1.0, 62, 56)
    play("clarinet", t + 1.0, CLOCK.scenes["dark"][1] - t - 1.0, 69, 58)
    pad(t, CLOCK.scenes["dark"][1] - t + 0.2, (43, 50, 59, 62), 46)
    cue("hand", a, CLOCK.scenes["dark"][1], -28)


def door():
    """Somebody begins, with a light bulb."""
    a = S("bulb")
    sneak(a + 0.02, a + 2.7, 132, MAJOR, (38, 43, 45, 38), 62, second="clarinet")
    play("celesta", a + 3.2, 1.2, (74, 78, 81, 86), 62)
    play("harp", a + 3.2, 1.5, (62, 66, 69, 74), 58)
    cue("bulb", a, a + 4.3, -25)
    c = S("car")
    for i, p in enumerate((38, 33, 38, 33, 37, 32, 37, 32, 36, 31, 36)):
        play("tuba", c + 0.1 + 0.25 * i, 0.16, p, 74 - 2 * i)
    play("timpani", c + 3.3, 0.5, 38, 60)
    play("timpani", c + 3.9, 0.5, 38, 66)
    play("timpani", c + 4.5, 0.9, 38, 72)
    play("tremolo", c + 2.8, S("b33") - c - 2.8, (50, 53, 57), 50)
    cue("car", c, S("b33", -0.5), -24)
    # Trouble, with small holes for the driver.
    for u, v, low in (("a1", "f1", 38), ("a2", "b34", 37), ("a3", "b35", 38)):
        t0, t1 = S(u, -0.1), S(v, -0.25)
        play("contrabass", t0, t1 - t0, low, 48)
        play("tremolo", t0, t1 - t0, (low + 12, low + 18), 36)
    play("pizz", E("f1", 0.10), 0.2, 69, 66)
    play("pizz", E("f1", 0.32), 0.2, 62, 62)
    sneak(S("b35", -0.1), E("b35", 0.1), 116, vel=54, ticks=False)
    play("pizz", E("f2", 0.10), 0.2, (74, 81), 72)
    play("contrabass", S("a4"), E("a4") - S("a4") + 0.2, 37, 60)
    play("timpani", S("a4"), 0.6, 38, 60)
    cue("trouble", S("b33", -0.5), E("a4", 0.4), -28)
    # What they had been planning.
    t0, t1 = S("b36", 0.2), S("b37", -0.1)
    pad(t0, (t1 - t0) * 0.55, (38, 45, 53, 57), 38)
    pad(t0 + (t1 - t0) * 0.55, (t1 - t0) * 0.5, (34, 46, 53, 58), 40)
    for i, p in enumerate(MAJOR[:3]):
        play("box", S("b37", 0.1 + 0.42 * i), 1.5, p + 12, 62)
    pad(S("b37"), 2.6, (43, 50, 59, 62), 36)
    cue("birthday", t0, S("a5", -0.5), -29)
    for i in range(4):
        play("timpani", S("a5", -0.5 + 0.43 * i), 0.3, 38, 50 + 5 * i)
    play("contrabass", S("a5", -0.5), S("b38") - S("a5") + 0.4, 37, 60)
    play("tremolo", S("a5", -0.5), S("b38") - S("a5") + 0.4, (49, 55, 61), 50)
    cue("opa", S("a5", -0.5), S("b38", -0.05), -24)
    # I live here.
    t0, t1 = S("b39"), E("b39", 0.5)
    d = (t1 - t0) / 4
    for i, (low, notes) in enumerate(((38, (50, 57, 62, 66)), (45, (49, 57, 61, 64)), (47, (50, 54, 62, 66)), (43, (50, 59, 62, 67)))):
        pad(t0 + i * d, d * 1.03, notes, 42 + 7 * i)
        play("contrabass", t0 + i * d, d, low - 12 if low > 40 else low, 48 + 6 * i)
        if i > 1:
            play("horn", t0 + i * d, d, notes[1:3], 44 + 6 * i)
    pad(S("b40", -0.1), E("b40") - S("b40") + 0.3, (45, 52, 57, 64), 58)
    play("timpani", E("b40", 0.15), 1.0, 45, 64)
    cue("hier wohne ich", t0, E("b40", 0.6), -25)


def lights(tones, leave):
    """Every window adds its note. The eighth is still missing."""
    w = S("windows")
    step = script.LOOP / 8
    first = tones[0]
    end = S("w1", -0.25)
    who = (("clarinet", 0), ("glock", 12), ("epiano", 0), ("accordion", 0), ("violin", 0), ("bassoon", -12), ("trumpet", 0))
    chords = ((38, (50, 57, 62, 66)), (35, (50, 54, 62, 66)), (43, (50, 55, 62, 67)), (45, (52, 57, 61, 67)))
    loops = math.ceil((end - first) / script.LOOP)
    for r in range(loops):
        t0 = first + r * script.LOOP
        on = [k for k in range(7) if tones[k] <= t0 + k * step + 0.05]
        k_ = len(on)
        low, high = chords[r % 4]
        full = k_ >= 7
        for k in on:
            t = t0 + k * step
            if t > end:
                continue
            name, up = who[k]
            new = tones[k] > t - script.LOOP * 0.5
            play(name, t, (step * 3.0 if new else step * (1.4 if full else 1.1)), MAJOR[k] + up, 92 if new else 78)
            if full:
                play("violin" if k != 4 else "clarinet", t, step * 1.1, MAJOR[k] + 12, 74)
                play("glock", t, step, MAJOR[k] + 24, 56)
                play("clarinet" if k not in (0, 4) else "trumpet", t, step * 1.1, MAJOR[k], 70)
        pad(t0, script.LOOP * 1.03, high, 34 + 5 * k_)
        if k_ >= 3:
            for j, p in ((0, low), (4, low - 5 if low > 40 else low + 7)):
                play("bass" if k_ < 6 else "tuba", t0 + j * step, step * 2.4, p, 70 + 3 * k_)
        if k_ >= 4:
            for j in (2, 6):
                play("accordion", t0 + j * step, step * 1.2, [p + 12 for p in high[1:]], 44 + 4 * k_)
                play("drums", t0 + j * step, 0.1, CLAP, 44 + 6 * k_)
        if k_ >= 5:
            for j in (0, 4):
                play("drums", t0 + j * step, 0.1, KICK, 66 + 4 * k_)
            for j in range(7):
                play("drums", t0 + j * step, 0.1, TAMB, 40 + 10 * (j % 2 == 0))
        if k_ >= 6:
            pad(t0, script.LOOP, [p + 12 for p in high], 40 + 4 * k_, "choir")
        if full and r == loops - 2:
            play("drums", t0, 1.0, CRASH, 84)
    cue("first light", w, tones[1] - 0.1, -24)
    for a, b, l in zip(tones[1:], tones[2:] + [tones[6] + 1.2], (-23, -22, -21, -20, -19, -18)):
        cue("light", a - 0.1, b - 0.1, l)
    cue("seven", tones[6] + 1.1, end, -16)
    # That is everybody.
    sneak(S("w1", -0.05), S("a6", -0.2), 120, MAJOR, vel=56, second=None, ticks=False)
    for i, p in enumerate((50, 49, 47, 45, 43, 42, 40, 38, 33)):
        t = leave + 0.15 + 0.30 * i
        play("tuba", t, 0.2, p - 12 if p > 40 else p, 76 - 3 * i)
        if i % 2:
            play("bassoon", t, 0.16, p + 12, 58 - 2 * i)
    cue("leave", end, E("leave", 0.1), -25)
    play("pizz", E("f3", 0.15), 0.2, 74, 62)
    sneak(S("r19", -0.1), E("r19", 0.1), 116, MAJOR, vel=54, second=None)
    pad(S("f4", -0.9), E("f4") - S("f4") + 1.9, (43, 50, 59, 62), 38)
    cue("reden", S("f3"), CLOCK.scenes["lights"][1], -28)


def klezmer(t0, beats, bpm=120, vel=84, soft=False, notes=MAJOR, last=True):
    """The party: tuba and accordion, and a clarinet that goes round the tune."""
    b = Bars(t0, bpm)
    plan = ((38, (62, 66, 69)), (38, (62, 66, 69)), (45, (61, 64, 69)), (45, (61, 64, 67)), (43, (62, 67, 71)), (38, (62, 66, 69)), (45, (61, 64, 67)), (38, (62, 66, 69)))
    # Eight notes, and then eight notes around them.
    tuneA = (notes[0], notes[1], notes[2], notes[3], notes[4], notes[5], notes[6], None)
    turn = (74, 73, 71, 69, 71, 73, 74, 69)
    for i in range(beats):
        low, high = plan[(i // 2) % 8]
        b.play("tuba", i, 0.45, low if i % 2 == 0 else (low - 5 if low > 40 else low + 7), vel - 4)
        for j in (0.5,):
            b.play("accordion", i + j, 0.30, high, vel - 26)
        b.play("drums", i, 0.1, KICK, vel - 12)
        b.play("drums", i + 0.5, 0.1, SNARE if not soft else HAT, vel - 30)
        b.play("drums", i + 0.25, 0.05, HAT, vel - 42)
        b.play("drums", i + 0.75, 0.05, HAT, vel - 42)
        for h in range(2):
            k = (2 * i + h) % 32
            p = tuneA[k % 8] if (k // 8) % 2 == 0 else turn[k % 8]
            if p is not None:
                grace = k % 8 in (0, 3) and (k // 8) % 2 == 0
                if grace:
                    play("clarinet", b.at(i + h / 2) - 0.055, 0.05, p + 11, vel - 18, 0.002)
                b.play("clarinet", i + h / 2, 0.42, p + 12, vel - 6 * (h == 1))
                if not soft:
                    b.play("violin", i + h / 2, 0.40, p + (12 if (k // 8) % 2 else 0), vel - 20)
    if last:
        b.play("tuba", beats, 0.5, 38, vel)
        b.play("accordion", beats, 0.5, (62, 66, 69, 74), vel - 14)
        b.play("drums", beats, 0.5, CRASH, vel - 16)
    return b.at(beats)


def surprise():
    pad(S("b41", -0.2), E("b41") - S("b41") + 0.9, (43, 50, 57, 62), 36)
    pad(S("r20", 0.3), E("b42") - S("r20") + 0.3, (38, 45, 54, 57), 34)
    cue("sorry", S("b41", -0.3), E("b42", 0.4), -31)
    a = S("again")
    sneak(a + 0.05, a + 1.9, 126, MAJOR, vel=56)
    play("tremolo", a + 2.0, S("all1") - a - 2.05, (57, 62, 64, 69), 44)
    for i in range(10):
        play("timpani", S("all1", -1.0 + 0.1 * i), 0.1, 45, 30 + 5 * i)
    cue("again", a, S("all1", -0.06), -27)
    u = S("all1", 0.02)
    chord("brass", u, 0.5, (62, 66, 69, 74), 104)
    play("drums", u, 1.5, [CRASH, KICK], 104)
    klezmer(u + 0.02, 4, 138, 92)
    cue("surprise", S("all1", -0.05), S("color", -0.05), -14)
    # Color rises from his slippers to his last three hairs.
    c = S("color")
    for i, p in enumerate((50, 54, 57, 62, 66, 69, 74, 78, 81, 86, 90)):
        play("harp", c + 0.15 + 0.14 * i, 1.6, p, 58 + 2 * i)
    pad(c, 2.2, (50, 57, 62, 66), 46)
    pad(c + 2.2, E("m6") - c - 1.8, (43, 55, 62, 71), 50)
    play("clarinet", c + 1.7, 0.45, 66 + 12, 60)
    play("clarinet", c + 2.15, 0.35, 64 + 12, 58)
    play("clarinet", c + 2.5, E("m6") - c - 2.1, 62 + 12, 60)
    cue("color", c - 0.05, E("m6", 0.4), -21)


def party():
    d = S("dance")
    klezmer(d, 14, 120, 90, last=False)
    cue("dance", d, E("dance", -0.02), -15)
    # Somebody turns it down, and it goes on behind what they say.
    t0, t1 = E("dance"), M("b46", 0.99)
    b = int((t1 - t0) / 0.5)
    klezmer(t0, b, 120, 66, True, last=False)
    cue("talk", t0, t1, -29)
    u = S("te")
    chord("brass", u, 0.25, (62, 66, 69, 74), 84)
    play("drums", u, 0.8, [CRASH, KICK], 84)
    klezmer(u + 0.02, max(1, int((S("m8", -0.4) - u) / 0.5)), 120, 78)
    cue("er", u - 0.05, S("m8", -0.1), -21)
    play("harp", E("blow", -0.35), 1.2, (62, 69, 74, 78), 56)
    cue("blow", S("blow"), E("blow", 0.3), -25)
    # He tells her. Seven notes.
    t = S("m9", 0.2)
    b = (E("b48", 0.2) - t) / 7.5
    tune("box", t, b, [p + 12 for p in MAJOR], 7, (1, 0.75, 0.75, 1, 0.75, 0.75, 2.5), 62)
    pad(t, b * 2.5, (50, 57, 62, 66), 32)
    pad(t + b * 2.5, b * 2.5, (47, 54, 62, 66), 32)
    pad(t + b * 5, b * 2.5, (45, 52, 61, 67), 32)
    cue("wish", t - 0.2, CLOCK.scenes["party"][1], -28)


def eighth(tone):
    a = S("b49")
    e = S("plug", -0.1)
    noir(a + 0.1, e, 92, ("D", "Bm", "G A", "D"), True, 54)
    cue("member", a, e + 0.3, -28)
    # In the dark, for the last time without its end.
    t, b = S("n14", -0.1), 60 / 76
    n = int((tone - 0.1 - t) / b)
    noir(tone - n * b, tone - 0.2, 76, ("D", "Bm", "G", "A"), True, 54, stop=False)
    beat = (tone - S("n14", 0.4)) / 8.0
    x = S("n14", 0.4)
    lengths = (1, 0.75, 0.75, 1.25, 0.75, 0.75, tone / beat - x / beat - 5.25)
    tune("clarinet", x, beat, MAJOR, 7, lengths, 50, 0.98)
    cue("seven notes", S("plug", 1.0), tone - 0.06, -28)
    # And here it is.
    play("clarinet", tone, 3.4, MAJOR[7], 74, 0.002)
    for who, notes, v in (("celesta", (74, 86), 84), ("glock", (86,), 72), ("harp", (38, 50, 57, 62, 66, 69, 74), 70), ("piano", (38, 50, 62, 66, 69, 74), 58), ("strings", (50, 57, 62, 66, 69), 60), ("bass", (38,), 84), ("violin", (86,), 50)):
        play(who, tone, 3.6, notes, v, 0.004)
    cue("eighth", tone - 0.06, S("n15", 0.0), -19)
    pad(S("n15"), E("n15") - S("n15") + 1.0, (43, 55, 62, 66, 71), 40)
    play("bass", S("n15"), 2.0, 43, 60)
    cue("ruhig sehen", S("n15"), S("house", -0.3), -26)
    # All of them, round and round, and nothing is missing any more.
    t0 = S("house", -0.3)
    step = script.LOOP / 8
    chords = ((38, (50, 57, 62, 66)), (47 - 12, (50, 54, 62, 66)), (43, (50, 55, 62, 67)), (45, (52, 57, 61, 67)))
    who = (("clarinet", 0), ("glock", 12), ("epiano", 0), ("accordion", 0), ("violin", 0), ("bassoon", -12), ("trumpet", 0), ("horn", 0))
    loops = 6
    for r in range(loops):
        q = t0 + r * script.LOOP
        low, high = chords[r % 4]
        for k in range(8):
            name, up = who[k]
            play(name, q + k * step, step * 1.5, MAJOR[k] + up, 80 + 2 * r)
            play("harp", q + k * step, step * 3, MAJOR[k] + 12, 56 + 2 * r)
            if r > 1:
                play("violin" if k != 4 else "clarinet", q + k * step, step * 1.2, MAJOR[k] + 12, 62 + 3 * r)
        pad(q, script.LOOP * 1.03, high, 52 + 4 * r)
        play("bass", q, step * 4, low, 78)
        play("bass", q + 4 * step, step * 3.6, low - 5 if low > 40 else low + 7, 74)
        if r > 0:
            pad(q, script.LOOP * 1.03, [p + 12 for p in high], 40 + 5 * r, "choir")
        if r > 1:
            play("drums", q + 2 * step, 0.1, TAMB, 50)
            play("drums", q + 6 * step, 0.1, TAMB, 54)
    cue("house", t0, CLOCK.scenes["eighth"][1], -16)
    return t0 + loops * script.LOOP


def cards(t):
    """The same tune as under the title, in major, and it has an end."""
    a = S("an")
    b = 0.60
    play("timpani", a - 0.4, 0.4, 45, 60)
    tune("mute", a + 0.1, b, MAJOR, 8, (1, 0.66, 0.34, 1, 0.66, 0.34, 1, 3.4), 92)
    tune("clarinet", a + 0.1, b, [p + 12 for p in MAJOR], 8, (1, 0.66, 0.34, 1, 0.66, 0.34, 1, 3.4), 66)
    for q, d, low, high in ((0, 2, 38, (54, 57, 59, 64)), (2, 1, 35, (54, 57, 62, 66)), (3, 1, 31, (55, 59, 62, 66)), (4, 1, 33, (55, 61, 64, 69)), (5, 3.4, 26 + 12, (54, 57, 62, 66))):
        play("bass", a + 0.1 + q * b, d * b, low, 84)
        chord("vibes", a + 0.1 + q * b, d * b, high, 54)
        pad(a + 0.1 + q * b, d * b * 1.02, high, 46)
    for i in range(6):
        play("brushes", a + 0.1 + i * b, 0.5, SWIRL, 46)
        play("brushes", a + 0.1 + i * b, 0.2, RIDE, 44)
    play("brushes", a + 0.1 + 5 * b, 2, CRASH, 50)
    cue("an", a - 0.45, E("an", -0.05), -17)
    # Billings, Montana.
    t0, t1 = S("billings"), S("begin", -0.1)
    d = (t1 - t0) / 8
    plan = ((38, (62, 65, 69), 77), (34, (62, 65, 70), 74), (43, (62, 67, 70), 74), (45, (61, 64, 69), 73), (38, (62, 66, 69), 78), (35, (62, 66, 71), 74), (43, (62, 67, 71), 79), (45, (61, 64, 69), 76))
    for i, (low, high, top) in enumerate(plan):
        q = t0 + i * d
        play("piano", q, d, (low - 12 if low > 40 else low, low + 12 if low < 40 else low), 46)
        for k, p in enumerate((*high, high[1])):
            play("piano", q + d * (0.25 * k), d * 0.5, p, 42 - 2 * k, 0.012)
        play("cello" if i < 4 else "clarinet", q + 0.02, d * 0.98, top - (24 if i < 4 else 0), 50 + i, 0.01)
        if i > 1:
            pad(q, d * 1.03, [p - 12 for p in high], 32 + 2 * i)
    cue("billings", t0, t1, -23)
    # Someone has to begin.
    t0 = S("begin")
    b = (E("begin") - t0) / 8.2
    tune("clarinet", t0 + 0.3, b, MAJOR, 8, (1, 0.75, 0.75, 1, 0.75, 0.75, 1, 1.6), 64)
    pad(t0 + 0.3, 2.5 * b, (50, 57, 62, 66), 40)
    pad(t0 + 0.3 + 2.5 * b, 2.5 * b, (47, 54, 62, 66), 40)
    pad(t0 + 0.3 + 5 * b, 1.0 * b, (45, 52, 61, 67), 42)
    pad(t0 + 0.3 + 6 * b, 2.2 * b, (38, 50, 57, 66), 44)
    cue("begin", t0, E("begin"), -22)
    # And out, dancing.
    t0 = S("credits", 0.02)
    beats = 16
    bpm = beats * 60 / (E("credits") - t0 - 1.0)
    klezmer(t0, beats, bpm, 88)
    e = t0 + beats * 60 / bpm
    play("clarinet", e, 0.4, 86, 90)
    cue("credits", t0, CLOCK.length, -16)


# -------------------------------------------------------------------- files
def midi(path, program, bank, notes, bends):
    """A file for one instrument; a tick is 1/1920 of a second."""
    ch = 9 if bank == 128 else 0
    ev = [(0, 0, bytes((0xC0 | ch, program)))]
    if bends:
        # Two halftones up and down is what everybody understands.
        ev += [(0, 1, bytes((0xB0 | ch, c, v))) for c, v in ((101, 0), (100, 0), (6, 2), (38, 0))]
    for t, d, p, v in notes:
        a = round(t * 1920)
        b = max(a + 20, round((t + d) * 1920))
        ev += [(a, 3, bytes((0x90 | ch, p, v))), (b, 2, bytes((0x80 | ch, p, 0)))]
    for t, x in bends:
        k = max(0, min(16383, round(8192 + x / 2 * 8191)))
        ev.append((round(max(t, 0) * 1920), 1, bytes((0xE0 | ch, k & 127, k >> 7))))
    ev.sort(key=lambda e: e[:2])
    out, last = bytearray(), 0
    for t, _, data in ev:
        d = t - last
        last = t
        q = [d & 127]
        while d > 127:
            d >>= 7
            q.append(d & 127 | 128)
        out += bytes(reversed(q)) + data
    out += bytes((0, 0xFF, 0x2F, 0))
    tempo = bytes((0, 0xFF, 0x51, 3)) + (500000).to_bytes(3, "big")
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 960) + b"MTrk" + struct.pack(">I", len(out) + len(tempo)) + tempo + out)


def compose():
    import act2
    import act3
    sounds = act2.dark_().sounds
    bells = sorted(q["t"] for q in sounds if q["name"] == "switch")
    tones = sorted((q["t"] for q in act3.lights_().sounds if q["name"] == "tone"))
    last = [q["t"] for q in act3.eighth_().sounds if q["name"] == "tone"][0]
    for f in (street, room, wall, spyhole, address, tiptoe, ruth):
        f()
    dark(bells)
    door()
    lights(tones, S("leave"))
    surprise()
    party()
    cards(eighth(last))


def main(folder):
    os.makedirs(folder, exist_ok=True)
    compose()
    jobs = []
    for who, notes in PARTS.items():
        program, bank, *_ = BAND[who]
        midi(f"{folder}/{who}.mid", program, bank, notes, BENDS.get(who, []))
        jobs.append((who, ["fluidsynth", "-ni", "-q", "-R", "0", "-C", "0", "-g", "0.5", "-r", "48000", "-O", "float", "-T", "wav", "-F", f"{folder}/{who}.wav", SOUNDFONT, f"{folder}/{who}.mid"]))
    for i in range(0, len(jobs), 2):
        for p in [subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _, c in jobs[i:i + 2]]:
            p.wait()
    CUES.sort(key=lambda c: c["start"])
    json.dump(dict(length=CLOCK.length, cues=CUES, band={k: BAND[k][2:] for k in PARTS}), open(f"{folder}/cues.json", "w"), indent=1)
    print(sum(map(len, PARTS.values())), "notes,", len(PARTS), "instruments,", len(CUES), "cues")


if __name__ == "__main__":
    main(*sys.argv[1:])
