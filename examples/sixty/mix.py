"""The mixing desk of ../lecture with this song on it, and the noises that
only this lecture needs: a mosquito, what 60 dB make of it, and the mains.

    mix.py SONG_FOLDER           film.wav, and song.wav without the noises that
                                 only make sense with the pictures
                                 (SONG_ONLY=1: nothing else; PARTS=voices,band:
                                 these alone as well)
"""

import math
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.io import wavfile

import lecture

desk = lecture.module("mix")

import noises
import score
import song
import sound
from band import SR, N, amplifier, filt, peak
from noises import band, high, noise
from score import BEAT, LINE, word
from song import EIGHTH, END, START, at

CHORUS = desk.CHORUS = ("chorus1", "chorus2", "chorus3", "chorus4", "tag")
db, pan, room, during, set_to, compress, envelope, load, echo = sound.db, desk.pan, desk.room, desk.during, desk.set_to, desk.compress, desk.envelope, desk.load, desk.echo
BEGIN = LINE["calm"].start - 0.15                       # where the record begins


# ----------------------------------------------------------------- noises
def _wings(t, f=590.0):
    """Six hundred beats a second, and never quite the same."""
    wander = np.cumsum(noises.rng.standard_normal(len(t) // 480 + 2)) * 0.10
    wander = np.interp(t, np.arange(len(wander)) * 0.01, wander - np.linspace(0, wander[-1], len(wander)))
    p = 2 * np.pi * np.cumsum(f * 2 ** ((0.9 * np.sin(2.1 * t) + 0.5 * np.sin(5.3 * t + 1) + 0.5 * wander) / 12)) / SR
    return sum(a * np.sin(k * p + k) for k, a in ((1, 1.0), (2, 0.55), (3, 0.42), (4, 0.20), (5, 0.16), (7, 0.07)))


@noises.sound(-37)
def mosquito(seconds=3.0, lands=True):
    """It comes, it goes round, it sits down."""
    t = noises.clock(seconds)
    near = 0.35 + 0.65 * np.exp(-((t - 0.55 * seconds) / (0.22 * seconds)) ** 2)
    return _wings(t) * near * np.clip(t / 0.25, 0, 1) * np.clip((seconds - t) / (0.05 if lands else 0.4), 0, 1)


@noises.sound(-11)
def elephant():
    """The same, a thousand times as loud, and so far too loud for every
    amplifier."""
    t = noises.clock(1.55)
    f = noises.curve(t, (0, 260), (0.10, 430), (0.45, 560), (0.85, 540), (1.25, 430), (1.55, 300))
    rough = np.interp(t, np.arange(0, 1.6, 0.011), noises.rng.uniform(-1, 1, len(np.arange(0, 1.6, 0.011))))
    p = 2 * np.pi * np.cumsum(f * (1 + 0.035 * np.sin(2 * np.pi * 31 * t) + 0.05 * rough)) / SR
    x = sum(np.sin(k * p + 0.3 * k * k) / k ** 0.55 for k in range(1, 15))
    x = x * (1 + 0.5 * np.sin(2 * np.pi * 62 * t + 2 * rough)) + 2.2 * band(noise(1.55), 900, 4200, 1)
    x = peak(peak(x, 1150, 1.6, 9.0), 2700, 2.0, 6.0)
    x = amplifier(high(x, 240), 1.2, 1.6) * noises.curve(t, (0, 0), (0.05, 0.8), (0.3, 1), (1.0, 0.95), (1.5, 0))
    return filt(x, "low", 7500, 2)


@noises.sound(-15)
def hands(seconds=2.0):
    """Applause in time with nothing."""
    g, x = noises.rng, np.zeros(noises.samples(seconds + 0.2))
    for who in range(16):
        t, gap, f = g.uniform(0, 0.25), g.uniform(0.17, 0.24), g.uniform(850, 1700)
        while t < seconds - g.uniform(0, 0.35):
            n = noises.samples(0.06)
            y = band(g.standard_normal(n), f * 0.7, min(f * 2.5, 9000), 1) * np.exp(-np.arange(n) / SR / 0.010) * g.uniform(0.5, 1)
            a = int(t * SR)
            x[a:a + n] += y[:len(x) - a]
            t += gap * g.uniform(0.92, 1.08)
    return x


@noises.sound(-30)
def drop():
    """One electron."""
    t = noises.clock(0.5)
    return np.sin(2 * np.pi * (1480 * t + 5 * np.exp(-t / 0.02))) * np.exp(-t / 0.08) + 0.4 * np.sin(2 * np.pi * 2960 * t) * np.exp(-t / 0.03)


def effects(inner):
    """Everything that is neither music nor voice; `inner`: also what belongs
    to the pictures. Returns what is near, and the same for the room."""
    dry, wet = np.zeros((2, N)), np.zeros(N)
    r, count = random.Random(7), {}

    def add(name, t, gain=0.0, p=0.0, send=0.25, pitch=1.0, **o):
        """`p`: from left to right, or some places: it moves."""
        count[name] = count.get(name, 0) + 1
        x = noises.make(name, count[name], **o) * db(gain)
        if pitch != 1.0:
            x = np.interp(np.arange(0, len(x) - 1, pitch), np.arange(len(x)), x)
        a = round(t * SR)
        x = x[max(-a, 0):max(N - a, 0)]
        a = max(a, 0)
        dry[:, a:a + len(x)] += pan(x, np.interp(np.arange(len(x)) / max(len(x), 1), np.linspace(0, 1, np.size(p)), np.atleast_1d(p)))
        wet[a:a + len(x)] += send * x

    def many(name, t0, t1, rate, gain, **o):
        for _ in range(int((t1 - t0) * rate)):
            add(name, r.uniform(t0, t1), gain + r.uniform(-7, 0), r.uniform(-0.9, 0.9), pitch=r.uniform(0.85, 1.2), **o)

    # So quiet that one hears a mosquito; and what 60 dB make of it.
    a = score.BUZZ
    add("mosquito", a, 4, (-0.9, 0.7, 0.9, 0.1, -0.5), 0.3, seconds=score.LANDS - a)
    for e in (54.5, 55.25, 62.0):
        add("drop", at("steps", e), 0, 0.3, 0.5)
    add("mosquito", word("d2", "Mü")[0] - 0.1, 12, (-0.6, 0.0, -0.2), 0.2, seconds=1.15)
    add("elephant", word("d2", "fant")[0] - 0.02, 0, (-0.2, 0.25), 0.5)
    add("hands", word("p2", "plaus")[0] + 0.05, 0, 0.0, 0.4, seconds=1.1)
    add("gong", score.GONG, 0, 0.0, 0.7)
    many("desk", score.GONG + 0.20, song.LENGTH - 0.35, 44, 0, send=0.3)
    if inner:
        import film                                     # what happens in the pictures, and when
        for name, t, o in film.noises():
            add(name, t, **o)
    return dry, wet


def mains():
    """50 Hz and what rides on it: loud enough to be a nuisance, and from one
    moment to the next it is gone."""
    x = np.zeros(N)
    a, b = score.HUM
    y = noises.make("hum", 3, seconds=b - a + 0.05)
    i = round(a * SR)
    x[i:i + len(y)] = y
    return np.stack([x, x])


# ------------------------------------------------------------------ groups
def quieter(x):
    """Every step at the gate is a tenth of the current, and here it is."""
    a, b = START["steps"], START["verse2"]
    t = np.arange(round(a * SR), round(b * SR)) / SR
    keys = np.arange(a, b + 0.01, 0.005)
    x[:, round(a * SR):round(b * SR)] *= np.interp(t, keys, [score.share(k) for k in keys])
    return x


def choir(x):
    """They are the hook, so they stand beside him, not behind him."""
    x = compress(peak(peak(filt(x, "high", 150), 2800, 0.7, 3.0), 6500, 0.7, 3.0), -22, 3.0, 0.004, 0.10)
    return set_to(x, -15.3, "chorus2", "chorus3", "chorus4")


def shouts(x):
    return set_to(compress(peak(filt(x, "high", 190), 2500, 0.8, 2.5), -20, 3.0, 0.002, 0.08), -21.0, "riff")


def students(x):
    """Whoever asks something while the band plays has to be heard, too."""
    x = compress(peak(filt(x, "high", 160), 2800, 0.8, 3.0), -24, 3.0, 0.003, 0.09)
    return x * db(-18.5 - sound.loudness(x)) * (1 + (db(4.5) - 1) * during("asides", "howl"))


def crowd(x):
    """The whole class at once. In the howl it is quiet as soon as somebody says
    what everybody hears."""
    a = LINE["whistle"].start
    return desk.answers(x) * np.interp(np.arange(N) / SR, [0, START["howl"] - 0.1, START["howl"], a - 0.25, a, START["bridge"] - 0.1, START["bridge"]], [1, 1, db(-3.0), db(-3.0), db(-22.0), db(-22.0), 1])


def whispers(x):
    x = compress(filt(x, "high", 170), -24, 2.5, 0.003, 0.08)
    return x * db(-24.0 - sound.loudness(x[None]))


def lead_guitar(x, other):
    x = set_to(pan(x, -0.42) + pan(other, 0.48), -15.5, "solo")
    x = x * (1 + (db(-7.0) - 1) * during("chorus1", "chorus2", "chorus3", "chorus4")) * (1 + (db(-3.0) - 1) * during("bridge", "riff", "tag"))
    return x + 0.20 * echo(x, 1.5 * BEAT, 0.4, 3)


def last_words(lead):
    """The last word of a line flies on through the hall."""
    g = np.zeros(N)
    for h, w in (("d1", "zu!"), ("d2", "fant!"), ("d3", "weh!"), ("d4", "es!"), ("p1", "sion!"), ("p2", "raus!"), ("v2", "Skript!"), ("v4", "gibt!"), ("w2", "pe."), ("b1", "Stück,"), ("b2", "rück!"), ("b4", "rei!"), ("b6", "auf!"), ("thrice", "zig!")):
        a, e = LINE[h].times()[-1][1:3]
        g[int((a - 0.05) * SR):int((e + 0.1) * SR)] = 1
    return 0.20 * echo(np.convolve(g, np.ones(480) / 480, "same") * lead, 1.5 * BEAT, 0.5, 3) + 0.05 * echo(lead * (1 - during(*CHORUS)), BEAT / 2, 0.3, 2)


INSTRUMENTS = ("rhythm1", "rhythm2", "gated", "phased", "electrons", "clean", "twins", "lead", "mirror", "bass", "drums", "howl")


def main(folder):
    with ThreadPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        do = pool.submit
        b = dict(zip(INSTRUMENTS, pool.map(lambda k: load(f"{folder}/band/{k}.wav"), INSTRUMENTS)))
        v = dict(zip(names := ("lead", "double", "choir", "shout", "speech", "class_speech", "student", "hush"), pool.map(lambda k: load(f"{folder}/stems/{k}.wav"), names)))
        films = [False] + [True] * (not os.environ.get("SONG_ONLY"))
        q = dict(lead=do(desk.singer, v["lead"]), double=do(desk.doubles, v["double"]), choir=do(choir, v["choir"]), shout=do(shouts, v["shout"]), speech=do(desk.spoken, v["speech"]), others=do(crowd, v["class_speech"]), students=do(students, v["student"]),
                 hush=do(whispers, v["hush"]), guitars=do(desk.rhythm, b["rhythm1"], b["rhythm2"]), solo=do(lead_guitar, b["lead"], b["mirror"]), bass=do(desk.low_end, b["bass"], b["drums"]),
                 gated=do(lambda x: set_to(pan(x, -0.5) + pan(np.r_[np.zeros(900), x][:N], 0.5), -21.0, "verse1"), b["gated"]), phased=do(lambda x: pan(x, 0) * db(-17.5 - sound.loudness(x[None])), b["phased"]),
                 electrons=do(lambda x: set_to(pan(x, 0.25), -25.5, "verse1"), b["electrons"]), clean=do(lambda x: set_to(pan(x, 0.2), -24.0, "asides"), b["clean"]),
                 twins=do(lambda x: set_to(pan(x[0], -0.95) + pan(x[1], 0.95), -19.5, "verse2"), b["twins"]), howl=do(lambda x: pan(x, 0.05) * db(-25.5 - sound.loudness(x[None])), b["howl"]),
                 drums=do(lambda x: set_to(x, -16.3, "chorus1", "chorus2") * (1 + (db(-2.0) - 1) * during("verse1", "verse2", "asides")), b["drums"]), air=do(desk.air), mains=do(mains))
        fx = {k: do(effects, k) for k in films}
        q = {k: f.result() for k, f in q.items()}
        fx = {k: f.result() for k, f in fx.items()}
        lead = q["lead"]
        key = lead + 0.9 * q["choir"].sum(0) + 0.5 * q["shout"].sum(0) + q["speech"] + 0.6 * q["others"].sum(0) + q["students"].sum(0)
        # The guitars leave the vowels to them and the cymbals the consonants.
        for k, most, *where in (("guitars", 11.0, 700, 5000), ("drums", 6.5, 2000, 9500), ("twins", 4.0), ("gated", 5.0), ("phased", 6.0), ("solo", 8.0), ("clean", 6.0)):
            q[k] = do(desk.step_back, q[k], key, most, *where)
        for k in ("guitars", "drums", "twins", "gated", "phased", "solo", "clean"):
            q[k] = q[k].result()
        far = do(room, 0.20 * lead + 0.10 * q["double"].sum(0) + 0.22 * q["choir"].sum(0) + 0.24 * q["shout"].sum(0), 1.5, 4200, 0.022)
        hall = do(room, 0.30 * q["speech"] + 0.34 * (q["others"] + q["students"]).sum(0) + 0.25 * q["hush"], 0.7, 4200)
        wings = do(last_words, lead)
        near = do(room, 0.35 * q["drums"].mean(0) + 0.10 * q["guitars"].mean(0) + 0.5 * q["twins"].mean(0) + 0.9 * q["electrons"].mean(0) + 0.35 * q["solo"].mean(0) + 0.3 * q["gated"].mean(0) + 0.3 * q["phased"].mean(0) + 0.4 * q["clean"].mean(0), 1.1, 5200)
        hops = do(echo, q["electrons"], 1.5 * EIGHTH, 0.45, 4)
        wet = {k: do(room, fx[k][1], 1.0, 4200) for k in films}
        voices = np.stack([lead, lead]) + q["double"] + q["choir"] + q["shout"] + far.result() + wings.result()
        everybody = quieter(q["guitars"] + q["solo"] + q["clean"] + q["twins"] + q["gated"] + q["phased"] + q["electrons"] + 0.5 * hops.result() + q["bass"] + q["drums"] + near.result())
        # Electrons and howling do not care how loud the band is.
        everybody += 0.8 * q["howl"] * (1 + (db(-4.0) - 1) * during("bridge", soft=0.3)) + q["mains"]
        talk = np.stack([q["speech"] + q["hush"]] * 2) + q["others"] + q["students"] + hall.result() + q["air"]
        out = [do(desk.master, everybody + voices + talk + 0.9 * (fx[k][0] + wet[k].result()), folder, "film" if k else "song", BEGIN) for k in films]
        for f in out:
            print(f.result())
        parts = {k: np.stack([q[k]] * 2) if q[k].ndim == 1 else q[k] for k in ("lead", "double", "choir", "shout", "speech", "others", "students", "hush", "guitars", "gated", "phased", "electrons", "clean", "twins", "solo", "bass", "drums", "howl", "mains")}
        parts.update(far=far.result(), near=near.result(), voices=voices, band=everybody)
        for k in filter(None, os.environ.get("PARTS", "").split(",")):
            wavfile.write(f"{folder}/{k}.wav", SR, (0.7 * parts[k]).T.astype(np.float32))
        print("LUFS      " + "".join(f"{s[:8]:>9}" for s in START))
        during_ = lambda x, s: sound.loudness(x[:, int(START[s] * SR):int((START[s] + song.BARS[s] * song.BAR) * SR)])
        for k, r in zip(parts, pool.map(lambda x: [during_(x, s) for s in START], parts.values())):
            print(f"{k:10}" + "".join(f"{y:9.1f}" for y in r))
        # How clearly the voice stands in front, where consonants live.
        voice, rest = pool.map(lambda x: band(x.mean(0), 1000, 4000, 2), (voices, everybody))
        print("voice/band 1-4 kHz" + "".join(f"  {s} {during_(voice[None], s) - during_(rest[None], s):+.1f}" for s in START if s not in ("riff", "asides", "howl", "solo", "end")))


if __name__ == "__main__":
    main(*sys.argv[1:])
