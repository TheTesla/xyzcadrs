"""Everything there is to hear in the puppet film: voices, noises, what a
place sounds like when nobody speaks, and the music behind it.

    sound.py MUSIC_FOLDER OUT.wav       voices come from $WORK/voices/ID.wav
"""

import json
import math
import os
import sys
from glob import glob

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d
from scipy.signal import oaconvolve, resample_poly, sosfilt

import film
import noises
from noises import SR, band, high, low
from stage import CLOCK, VOICES, E, S

N = round(CLOCK.length * SR)
SPEECH, FILM, CEILING = -18.0, -16.5, -1.5              # LUFS, LUFS, dB

# Name: how long it answers, above which pitch it is dull, how loud it is.
ROOMS = {"his": (0.34, 3600, 0.30), "hers": (0.42, 4800, 0.26), "stairs": (1.5, 4200, 0.60), "street": (0.8, 1500, 0.14), "then": (1.9, 2200, 0.42), "hall": (1.7, 6000, 1.0)}
PLACES = {"house": "street", "porch": "street", "front": "street", "back": "street", "lantern": "street", "stairs": "stairs",
          "slats": "his", "noir": "his", "dim": "his", "cut": "his", "desk": "his", "socket": "his", "1938": "then", "list": "then", "door38": "then"}

# Lines that are not spoken at the usual level, in dB.
LOUD = {"b2": -2, "b3": -2, "b4": -1, "b5": -2, "b6": -1, "b9": -3, "b10": -3, "b13": -3, "b14": -3, "b15": -3, "b18": -2, "b22": -2, "b23": -2, "b27": -3, "r14": -1, "r15": -1, "r16": -1,
        "r17": -1, "r18": -2, "m5": -2, "b37": -2, "n13": -1, "m3": 2, "a4": 2, "all1": 4, "te": 2, "b39": 1, "r23": 1, "m8": 1, "m6": 1, "c1": -3, "c2": -3, "c3": -3, "c4": -4}


def db(x):
    return 10 ** (x / 20)


# --------------------------------------------------------------- measuring
def weighted(x):
    """Filter of ITU-R BS.1770: how loud the ear finds it."""
    a = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, 0.73248077421585],
                  [1, -2, 1, 1, -1.99004745483398, 0.99007225036621]])
    return sosfilt(a, x)


def blocks(x, seconds=0.4):
    """Loudness of overlapping blocks, four of them in each."""
    p = np.atleast_2d(weighted(x) ** 2).sum(0)
    n = int(seconds * SR)
    hop = n // 4
    c = np.concatenate([[0.0], np.cumsum(p, dtype=np.float64)])
    at = np.arange(0, max(len(p) - n, 0) + 1, hop)
    return -0.691 + 10 * np.log10((c[np.minimum(at + n, len(p))] - c[at]) / n + 1e-12)


def loudness(x):
    """What of it is not silence, on average."""
    b = blocks(x)
    b = b[b > -70]
    if not len(b):
        return -70.0
    gate = 10 * math.log10(np.mean(10 ** (b / 10))) - 10
    return 10 * math.log10(np.mean(10 ** (b[b > gate] / 10)))


def limit(x, ceiling):
    """Keep the peaks below the ceiling, seen ahead of time."""
    hop = 48
    up = np.zeros(x.shape[1] // hop + 1)
    for a in range(0, x.shape[1], SR * 20):
        part = np.abs(resample_poly(x[:, a:a + SR * 20], 4, 1, axis=1)).max(0)
        part = np.pad(part, (0, -len(part) % (4 * hop))).reshape(-1, 4 * hop).max(1)
        up[a // hop:a // hop + len(part)] = np.maximum(up[a // hop:a // hop + len(part)], part[:len(up) - a // hop])
    need = np.minimum(1.0, db(ceiling) / np.maximum(up, 1e-9))
    g = minimum_filter1d(need, 11)
    for i in range(1, len(g)):                      # 120 ms to come back
        g[i] = min(g[i], g[i - 1] + (1 - g[i - 1]) * 0.012 + 1e-4)
    g = np.minimum(np.convolve(np.pad(g, 3, mode="edge"), np.hanning(9)[1:-1] / np.hanning(9).sum(), "valid"), minimum_filter1d(need, 3))
    return x * np.interp(np.arange(x.shape[1]) / hop, np.arange(len(g)) + 0.5, g), 20 * math.log10(g.min())


# ------------------------------------------------------------------ rooms
def answer(seconds, dull):
    """What a room makes of a clap: noise that fades, soon without treble."""
    n = int(seconds * 1.3 * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(5)
    out = []
    for c in (0, 1):
        x = r.standard_normal(n)
        y = 0.5 * low(x, 400, 1) * np.exp(-5.5 * t / seconds) + band(x, 400, dull, 1) * np.exp(-6.9 * t / seconds) + 0.6 * high(x, dull, 1) * np.exp(-14 * t / seconds)
        y[:int(0.006 * SR)] *= np.linspace(0, 1, int(0.006 * SR)) ** 2
        y /= math.sqrt((y ** 2).sum())
        for d, g in ((0.0043, 0.30), (0.0071, 0.25), (0.0113, 0.22), (0.0167, 0.16)):
            y[int((d * (1 + 0.13 * c)) * SR)] += g * min(1.0, 0.5 / seconds)
        out.append(y / math.sqrt((y ** 2).sum()))
    return np.stack(out).astype(np.float32)


class Desk:
    """Two channels, and what every room is to hear."""

    def __init__(self):
        self.dry = np.zeros((2, N), np.float32)
        self.sends = {}

    def add(self, x, t, gain=1.0, pan=0.0, room=None, share=None, direct=1.0):
        """`x`: mono. `pan`: -1 left, 1 right."""
        i = round(t * SR)
        x = x[max(0, -i):]
        i = max(i, 0)
        x = x[:max(0, N - i)].astype(np.float32) * gain
        a = (pan + 1) * math.pi / 4
        self.dry[0, i:i + len(x)] += x * direct * math.cos(a)
        self.dry[1, i:i + len(x)] += x * direct * math.sin(a)
        if room:
            if room not in self.sends:
                self.sends[room] = np.zeros(N, np.float32)
            self.sends[room][i:i + len(x)] += x * (ROOMS[room][2] if share is None else share)

    def mixed(self):
        out = self.dry
        for room, x in self.sends.items():
            ir = answer(*ROOMS[room][:2])
            for c in (0, 1):
                out[c] += oaconvolve(x, ir[c])[:N].astype(np.float32) * 0.7071
        return out


# ------------------------------------------------------------- the picture
class Cut:
    """Which shot is on the screen, and what it sees."""

    def __init__(self):
        self.scenes = {name: f() for name, f in film.SCENES.items()}
        self.rows = []
        for name, s in self.scenes.items():
            shots = sorted(s.shots, key=lambda q: q["t"])
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                room = "hers" if name == "party" else PLACES.get(q["place"], "hers")
                self.rows.append((q["t"], r["t"], room, name, q))

    def at(self, t):
        return [r for r in self.rows if r[0] <= t + 1e-6][-1]

    def pan(self, t, point):
        """Where on the screen a point is, and how far away."""
        cam = self.at(t)[4]["camera"]
        eye, aim = np.asarray(cam.eye.at(t)), np.asarray(cam.aim.at(t))
        f = (aim - eye) / np.linalg.norm(aim - eye)
        right = np.cross(f, (0, 1, 0))
        d = np.asarray(point, float) - eye
        far = np.linalg.norm(d)
        return float(np.clip((d / far) @ right / max(np.linalg.norm(right), 1e-6) * cam.zoom.at(t) / 18.0, -1, 1)), far


# ------------------------------------------------------------------ voices
def load(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
    x = x if x.ndim == 1 else x.mean(1)
    k = math.gcd(sr, SR)
    return x if sr == SR else resample_poly(x, SR // k, sr // k).astype(np.float32)


def squeeze(x, over=-20.0, ratio=2.2):
    """Loud syllables a little softer, soft ones a little louder."""
    n = int(0.03 * SR)
    e = np.sqrt(oaconvolve(x * x, np.hanning(n) / np.hanning(n).sum(), "same").clip(1e-10))
    level = 20 * np.log10(e)
    return x * 10 ** (np.maximum(level - over, 0) * (1 / ratio - 1) / 20)


def voices(cut):
    desk, speaking = Desk(), np.zeros(N // 480 + 2)
    missing = []
    for line in CLOCK.lines:
        i, who = line["id"], line["who"]
        path = f"{VOICES}/{i}.wav"
        if not os.path.exists(path):
            missing.append(i)
            continue
        t = S(i)
        x = high(load(path), 75)
        x = x * db(-20 - loudness(x))
        x = squeeze(x)
        x = x * db(SPEECH + LOUD.get(i, 0) - loudness(x))
        room, name = cut.at(t + 0.05)[2:4]
        pan = 0.0
        if who == "off":
            # Close to the ear, and in no room.
            x = x + 0.25 * low(x, 190, 1)
            desk.add(x * db(SPEECH + LOUD.get(i, 0) - loudness(x)), t, 1.0, 0.0, "his", 0.05)
        elif who == "computer":
            x = np.tanh(3.0 * band(x, 380, 3400, 2)) / 2.2
            desk.add(x * db(SPEECH + LOUD.get(i, 0) - loudness(x)), t, 1.0, -0.15, "his" if room == "then" else room, 0.35)
        else:
            actor = [a for a in cut.scenes[name].actors if a.name == ("mia" if who == "all" else who)]
            if actor:
                pan = 0.30 * cut.pan(t, actor[0].eyes(t))[0]
            if name == "wall":
                pan, room = (-0.30, "his") if who == "broemmel" else (0.30, "hers")
            far = 0.35 if i == "r19" else None      # from a window, down to the street
            desk.add(x, t, 1.0, pan, room, far)
        speaking[int(t * 100):int((t + len(x) / SR) * 100) + 1] = 1.0
    if missing:
        print("no recording:", " ".join(missing))
    return desk.mixed(), speaking


# ------------------------------------------------------------------ noises
SOLES = {"broemmel": ("slipper", 1.0), "mia": ("slipper", 0.7), "ruth": ("shoe", 0.7)}


def effects(cut):
    desk, count = Desk(), {}

    def put(name, t, gain, pan, room, **o):
        k = count[name] = count.get(name, -1) + 1
        desk.add(noises.make(name, k, **o), t, gain, pan, room)
    for name, s in cut.scenes.items():
        for q in s.sounds:
            kind, t = q["name"], q["t"]
            room = cut.at(t)[2]
            more = {k: v for k, v in q.items() if k not in ("t", "name", "gain", "pan")}
            if kind == "tone":                      # this is in the score
                continue
            if kind not in noises.KINDS:            # people who are merry
                takes = sorted(glob(f"{VOICES}/{kind}*.wav"))
                for k, path in enumerate(takes):
                    x = high(load(path), 90)
                    desk.add(x * db(-23 - loudness(x)), t + 0.07 * k, q["gain"], 0.7 * math.sin(2.4 * k + 1), room, 0.3)
                if not takes:
                    print("no recording:", kind)
                continue
            if kind == "bell":
                desk.add(noises.make("bell"), t, 0.5 * q["gain"], 0.25, "then", 0.8, direct=0.5)
                continue
            put(kind, t, q["gain"], q["pan"], room, **more)
        for a in s.actors:
            for t, weight in getattr(a, "steps", ()):
                if not s.start <= t < s.end or not a.visible(t):
                    continue
                _, _, room, _, shot = cut.at(t)
                if shot["only"] is not None and a.name not in shot["only"] or a.name in shot["without"]:
                    continue
                kind, gain = ("snow", 1.0) if room == "street" else SOLES.get(a.name, ("shoe", 0.7))
                pan, far = cut.pan(t, a.stand(t)[0])
                crowd = 0.45 if name == "party" else 1.0
                put(kind, t - 0.02, gain * crowd * weight * min(1.3, 2.2 / max(far, 1.0)), 0.6 * pan, room)
    # A clock in his room, second after second.
    for t in range(int(CLOCK.length)):
        if cut.at(t)[2] == "his" and cut.at(t)[3] != "wall" or cut.at(t)[4]["place"] == "cut":
            put("tick", t, 1.0 if t % 2 else 0.8, -0.35, "his")
    return desk.mixed()


# ---------------------------------------------------------------- silence
def air(room, seconds=36.0):
    """What a place sounds like when nothing happens; it fits its own end."""
    r = np.random.default_rng(sum(map(ord, room)))
    n = int(seconds * SR)
    t = np.arange(n) / SR
    w = 2 * math.pi / seconds

    def breath(a, b, *waves):
        """Noise that swells and sinks."""
        x = band(r.standard_normal((2, n + SR)), a, b, 1)
        x[:, :SR] = x[:, :SR] * np.sqrt(np.linspace(0, 1, SR)) + x[:, n:] * np.sqrt(np.linspace(1, 0, SR))
        g = 1.0 + sum(k * np.sin(w * f * t + p) for f, k, p in waves)
        return x[:, :n] * np.clip(g, 0.05, None)
    if room == "street":
        y = breath(90, 420, (3, 0.35, 0), (7, 0.2, 1)) + 0.5 * breath(430, 900, (4, 0.6, 2), (9, 0.3, 0.5)) + 0.12 * breath(1500, 5000, (5, 0.5, 1))
        level = -49
    elif room == "stairs":
        y = breath(60, 300) + 2.0 * np.sin(2 * math.pi * 100 * t) + 0.5 * np.sin(2 * math.pi * 300 * t)
        level = -52
    elif room == "then":
        y = breath(70, 260, (3, 0.5, 0), (8, 0.3, 1)) + 0.3 * breath(300, 700, (5, 0.6, 2))
        level = -48
    elif room == "his":
        # An old computer, a cold room.
        y = breath(80, 500) + 0.35 * breath(900, 2400) + 1.2 * np.sin(2 * math.pi * 120 * t) + 0.4 * np.sin(2 * math.pi * 240 * t)
        level = -55
    else:
        # A radiator, an oven.
        y = breath(70, 380, (5, 0.2, 0)) + 0.18 * breath(700, 2000, (7, 0.3, 1))
        level = -56
    return (y * db(level - loudness(y))).astype(np.float32)


def silence(cut):
    """Every shot has the air of its place."""
    out = np.zeros((2, N), np.float32)
    airs = {}
    k = int(0.06 * SR)
    for t0, t1, room, _, _ in cut.rows:
        x = airs.setdefault(room, air(room))
        a, b = max(round(t0 * SR) - k, 0), min(round(t1 * SR) + k, N)
        g = np.ones(b - a, np.float32)
        g[:2 * k] = np.sin(np.linspace(0, math.pi / 2, 2 * k))
        g[-2 * k:] = np.cos(np.linspace(0, math.pi / 2, 2 * k))
        out[:, a:b] += x[:, np.arange(a, b) % x.shape[1]] * g
    return out


def murmur(cut):
    """A room full of people, made of everything they ever said."""
    files = [p for p in sorted(glob(f"{VOICES}/[retmb][0-9]*.wav"))]
    t0, t1 = CLOCK.scenes["party"]
    out = np.zeros((2, N), np.float32)
    if not files:
        return out
    r = np.random.default_rng(3)
    n = round((t1 - t0) * SR)
    x = np.zeros((2, n + 6 * SR), np.float32)
    for k in range(9):
        i = int(r.uniform(0, 2) * SR)
        pan = (r.uniform(-1, 1) + 1) * math.pi / 4
        while i < n:
            v = load(files[r.integers(len(files))])
            v = v[::-1] * db(-30 - loudness(v))         # nobody is to understand it
            x[0, i:i + len(v)] += v[:x.shape[1] - i] * math.cos(pan)
            x[1, i:i + len(v)] += v[:x.shape[1] - i] * math.sin(pan)
            i += len(v) + int(r.uniform(0.2, 1.6) * SR)
    x = band(x[:, :n], 180, 1900, 1)
    x = x * db(-38 - loudness(x))
    fade = np.interp(np.arange(n) / SR, (0, 0.1, S("blow") - t0, E("blow") - t0, S("m9") - t0, t1 - t0), (0, 1, 1, 0.5, 0.25, 0.0))
    a = round(t0 * SR)
    out[:, a:a + n] = (x * fade)[:, :N - a]
    return out


# ------------------------------------------------------------------- music
def music(folder, speaking):
    """The instruments together, every passage as loud as its cue says."""
    plan = json.load(open(f"{folder}/cues.json"))
    desk = Desk()
    solo = {}
    for who, (pan, gain, share) in plan["band"].items():
        sr, x = wavfile.read(f"{folder}/{who}.wav")
        x = x[:N].astype(np.float32).T
        x = np.pad(x, ((0, 0), (0, N - x.shape[1])))
        if who in ("strings", "tremolo", "choir", "piano", "drums", "brushes"):
            # They are wide already.
            desk.dry += x * db(gain) * 0.8
            desk.sends.setdefault("hall", np.zeros(N, np.float32))
            desk.sends["hall"] += x.mean(0) * db(gain) * share
        else:
            desk.add(x.mean(0), 0.0, db(gain), pan * 0.8, "hall", share)
        solo[who] = (x.mean(0) * db(gain))
    x = desk.mixed()
    t, g = [0.0], []
    print(f"{'cue':16}{'from':>7}{'to':>7}{'asked':>7}{'gain':>7}   loudest instruments")
    for c in plan["cues"]:
        a, b = round(c["start"] * SR), min(round(c["end"] * SR), N)
        if b - a < SR // 5:
            continue
        gain = c["level"] - loudness(x[:, a:b])
        gain = min(gain, 24.0)
        top = sorted(((loudness(v[a:b]), k) for k, v in solo.items()), reverse=True)[:5]
        print(f"{c['name']:16}{c['start']:7.1f}{c['end']:7.1f}{c['level']:7.1f}{gain:7.1f}   " + ", ".join(f"{k} {l - top[0][0]:.0f}" for l, k in top if l > top[0][0] - 20))
        # Hold what was, then go over within a quarter of a second.
        if not g:
            t, g = [0.0], [gain]
        t += [max(c["start"] - 0.12, t[-1] + 1e-3), max(c["start"] + 0.12, t[-1] + 2e-3)]
        g += [g[-1], gain]
    at = np.arange(len(speaking)) / 100
    k = np.interp(at, t, g)
    # Who speaks goes first.
    w = np.hanning(61)
    k -= 3.5 * np.convolve(speaking, w / w.sum(), "same")
    return x * np.interp(np.arange(N) / SR, at, 10 ** (k / 20)).astype(np.float32)


# Shouts need less room, and a soft question at a noisy table needs more.
ROOM = {"all1": 6.0, "m3": 4.0, "m9": 16.0}


def give_way(parts, room=11.0):
    """Where a voice is less than `room` decibels above everything else, music
    and noises step back."""
    level = lambda x: 10 * math.log10(float((x ** 2).mean()) + 1e-12)
    voice = band(parts["voices"], 200, 5000, 2)
    rest = band(sum(x for k, x in parts.items() if k != "voices"), 200, 5000, 2)
    less = np.zeros(N * 100 // SR + 1)
    for line in CLOCK.lines:
        t0, t1 = S(line["id"]), E(line["id"])
        a, b = round(t0 * SR), round(t1 * SR)
        need = ROOM.get(line["id"], room) - (level(voice[:, a:b]) - level(rest[:, a:b]))
        if need > 0:
            a, b = max(0, round(t0 * 100) - 15), round(t1 * 100) + 15
            less[a:b] = np.maximum(less[a:b], need)
    w = np.hanning(31)
    less = np.convolve(less, w / w.sum(), "same")
    gain = np.interp(np.arange(N) / SR, np.arange(len(less)) / 100, 10 ** (-less / 20)).astype(np.float32)
    parts["music"] = parts["music"] * gain
    parts["noises"] = parts["noises"] * gain


# --------------------------------------------------------------------------
def main(folder, out):
    cut = Cut()
    said, speaking = voices(cut)
    parts = dict(voices=said, noises=effects(cut), air=silence(cut) + murmur(cut), music=music(folder, speaking))
    give_way(parts)
    x = sum(parts.values())
    x = high(x, 28, 1)
    gain = FILM - loudness(x)
    x, most = limit(x * db(gain), CEILING)
    print(f"{N / SR:.1f} s, {gain:+.1f} dB, limiter at most {most:.1f} dB, " + ", ".join(f"{k} {loudness(v) + gain:.1f}" for k, v in parts.items()) + f", film {loudness(x):.1f} LUFS")
    for k, v in parts.items():
        if "--parts" in sys.argv:
            wavfile.write(out.replace(".wav", f"_{k}.wav"), SR, (v * db(gain)).T.astype(np.float32))
    wavfile.write(out, SR, (x.T * 32767).clip(-32767, 32767).round().astype(np.int16))


if __name__ == "__main__":
    main(*[a for a in sys.argv[1:] if not a.startswith("--")])
