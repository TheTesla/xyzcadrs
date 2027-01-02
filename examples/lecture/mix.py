"""The mixing desk: band, voices, noises, and how loud all of it is.

    mix.py SONG_FOLDER           film.wav, and song.wav without the noises that
                                 only make sense with the pictures
"""

import math
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numba
import numpy as np
from scipy.io import wavfile
from scipy.signal import oaconvolve, resample_poly

import noises
import score
import song
import sound
from band import SR, N, filt, peak, shelf, transistors
from noises import band, high, low, noise
from score import BEAT, LINE, word
from song import EIGHTH, END, START, at

db = sound.db
CHORUS = ("chorus1", "chorus2", "chorus3", "tag")


def during(*names, soft=0.05):
    """1 while one of these sections lasts."""
    g = np.zeros(N)
    for s in names:
        a, b = START[s], START[s] + song.BARS[s] * song.BAR
        g[int(a * SR):int(b * SR)] = 1
    k = int(soft * SR)
    return np.convolve(g, np.ones(k) / k, "same") if k > 1 else g


# ---------------------------------------------------------------- dynamics
@numba.njit(cache=True, nogil=True)
def follow(x, up, down):
    """How loud it is: quickly up, slowly down."""
    y, v = np.empty(len(x)), 0.0
    for i in range(len(x)):
        a = x[i]
        v += (a - v) * (up if a > v else down)
        y[i] = v
    return y


def envelope(x, attack, release):
    """In dB, from everything that is in `x`."""
    p = np.atleast_2d(x)
    p = (p * p).mean(0)
    return 10 * np.log10(follow(p, 1 - math.exp(-1 / (attack * SR)), 1 - math.exp(-1 / (release * SR))) + 1e-10)


def compress(x, over, ratio, attack=0.006, release=0.12, knee=6.0):
    e = envelope(x, attack, release) - over
    cut = np.where(e <= -knee / 2, 0, np.where(e >= knee / 2, e, (e + knee / 2) ** 2 / (2 * knee))) * (1 / ratio - 1)
    return x * 10 ** (cut / 20)


def soften(x, over=-31.0, most=9.0):
    """Less hiss in S and Z."""
    s = band(x, 5200, 10500, 2)
    cut = np.clip((envelope(s, 0.001, 0.035) - over) * 0.7, 0, most)
    return x - s * (1 - 10 ** (-cut / 20))


def step_back(x, key, most, a=700, b=4200):
    """What the voice needs, the guitars leave to it."""
    k = np.clip((envelope(key, 0.010, 0.18) + 34) / 12, 0, 1)
    m = np.stack([band(c, a, b, 1) for c in x])
    return x - m * (1 - 10 ** (-most * k / 20)) - (x - m) * (1 - 10 ** (-0.35 * most * k / 20))


def room(x, seconds, dull, before=0.0):
    """The answer of a room, without the sound itself."""
    x = np.atleast_2d(x)
    x = high(x.mean(0), 180, 1)
    x = np.r_[np.zeros(int(before * SR)), x][:N]
    return np.stack([oaconvolve(x, h)[:N] for h in sound.answer(seconds, dull)]) * 0.7071


def echo(x, seconds, again=0.35, n=4):
    """From one side to the other, and duller each time."""
    out, x = np.zeros((2, N)), np.atleast_2d(x).mean(0)
    for k in range(n):
        x = filt(filt(x, "high", 260, 1), "low", 3600, 1)
        d = int(seconds * (k + 1) * SR)
        out[k % 2, d:] += x[:N - d] * again ** k
    return out


def pan(x, p):
    a = (p + 1) * math.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)]) * math.sqrt(2)


# ----------------------------------------------------------------- noises
def _tone(f):
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


@noises.sound(-11)
def slam():
    t = noises.clock(0.9)
    x = _tone(34 + 70 * np.exp(-t / 0.035)) * np.exp(-t / 0.22) + 0.5 * band(noise(0.9), 90, 700, 1) * np.exp(-t / 0.05) + 0.16 * high(noise(0.9), 2200) * np.exp(-t / 0.012)
    return np.tanh(2.2 * x)


@noises.sound(-20)
def plop():
    t = noises.clock(0.22)
    return _tone(330 + 900 * (t / 0.10).clip(0, 1) ** 1.6) * np.exp(-t / 0.045)


@noises.sound(-25)
def whoosh():
    t = noises.clock(0.55)
    return noises.moving(noise(0.55), 350 + 2600 * np.exp(-((t - 0.30) / 0.12) ** 2), 0.9) * np.exp(-((t - 0.29) / 0.11) ** 2)


@noises.sound(-27)
def patter(seconds=2.6):
    """Little feet, and everybody squeaks."""
    g = noises.rng
    x = np.zeros(noises.samples(seconds + 0.3))
    t = noises.clock(0.10)
    for _ in range(int(seconds * 46)):
        f = g.uniform(480, 1500)
        y = _tone(f * (1 + 0.5 * np.exp(-t / 0.012))) * np.exp(-t / g.uniform(0.010, 0.022)) * g.uniform(0.3, 1)
        a = int(g.uniform(0, seconds) * SR)
        x[a:a + len(y)] += y
    u = np.arange(len(x)) / SR
    return x * np.clip(u / 0.3, 0, 1) * np.clip((seconds + 0.2 - u) / 0.5, 0, 1)


@noises.sound(-30)
def howl(seconds=0.9):
    """A microphone hears itself."""
    t = noises.clock(seconds)
    return (_tone(np.full(len(t), 1174.0)) + 0.3 * _tone(np.full(len(t), 2351.0))) * np.exp((t - seconds) / 0.16).clip(0, 1) * np.clip((seconds - t) / 0.02, 0, 1)


@noises.sound(-36)
def hum(seconds=3.0):
    """An amplifier with nothing to do."""
    t = noises.clock(seconds)
    x = sum(a * np.sin(2 * np.pi * 50 * k * t + k) for k, a in ((1, 0.8), (2, 1.0), (3, 0.5), (4, 0.5), (6, 0.35), (8, 0.25), (12, 0.12)))
    return (x + 0.25 * high(noise(seconds), 1800)) * np.clip(t / 0.06, 0, 1) * np.clip((seconds - t) / 0.03, 0, 1)


@noises.sound(-31)
def snore():
    t = noises.clock(1.9)
    drag = np.clip(np.sin(2 * np.pi * 27 * t + 1.5 * np.sin(9 * t)), 0, 1) ** 2
    a = np.exp(-((t - 0.45) / 0.23) ** 2)
    b = np.exp(-((t - 1.40) / 0.22) ** 2)
    return band(noise(1.9), 140, 720, 1) * (0.25 + drag) * a + 0.35 * noises.moving(noise(1.9), 620 - 160 * t, 0.15) * b


@noises.sound(-20)
def clack():
    return np.tanh(3 * noises.ring(noises.hits(0.16, (0.002, 1.0), (0.030, 0.7)), (820, 0.010, 1), (1930, 0.007, 0.7), (3100, 0.004, 0.5), tail=0.1))


@noises.sound(-15)
def gong():
    """Ding, dong, dang: the lesson is over."""
    x = np.zeros(noises.samples(2.6))
    t = noises.clock(2.0)
    for k, f in enumerate((659.3, 523.3, 392.0)):
        y = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t / d) for m, a, d in ((1, 1, 0.75), (2.0, 0.35, 0.4), (3.01, 0.22, 0.22), (5.4, 0.08, 0.08)))
        a = int(0.36 * k * SR)
        x[a:a + len(y)] += y[:len(x) - a]
    return x


@noises.sound(-23)
def desk():
    """Knuckles on a desk: how students in Germany applaud."""
    g = noises.rng
    f = g.uniform(0.85, 1.2)
    return noises.ring(noises.hits(0.20, (0.002, 1.0)), (185 * f, 0.022, 1.0), (410 * f, 0.014, 0.7), (905 * f, 0.008, 0.35), tail=0.12)


@noises.sound(-22)
def popper():
    t = noises.clock(1.6)
    return noise(1.6) * np.exp(-t / 0.018) + 0.10 * high(noise(1.6), 3500) * noises.grains(1.6, 160, 0.001) * np.exp(-t / 0.5) * 8


def effects(inner):
    """Everything that is neither music nor voice. `inner`: also what belongs
    to the pictures while the music plays. Returns what is near, and the same
    for the room."""
    dry, wet = np.zeros((2, N)), np.zeros(N)
    r = random.Random(7)
    count = {}

    def add(name, t, gain=0.0, p=0.0, send=0.25, pitch=1.0, **o):
        count[name] = count.get(name, 0) + 1
        x = noises.make(name, count[name], **o) * db(gain)
        if pitch != 1.0:
            x = np.interp(np.arange(0, len(x) - 1, pitch), np.arange(len(x)), x)
        a = round(t * SR)
        if a < 0:
            x, a = x[-a:], 0
        x = x[:max(N - a, 0)]
        dry[:, a:a + len(x)] += pan(x, p)
        wet[a:a + len(x)] += send * x

    def many(name, t0, t1, rate, gain, **o):
        for _ in range(int((t1 - t0) * rate)):
            add(name, r.uniform(t0, t1), gain + r.uniform(-7, 0), r.uniform(-0.9, 0.9), pitch=r.uniform(0.85, 1.2), **o)
    # A morning in a lecture hall, until it is over.
    b, riff = LINE["seven"].start, START["riff"]
    for k in range(12):
        add("tick", 0.5 + k, -4, 0.5, 0.5)
    add("howl", 0.02, 0, send=0.6, seconds=0.75)
    for t in (3.45, 5.55):
        add("snore", t, 3 if t < 5 else 0, 0.35, 0.3)
    add("scratch", 4.7, -4, -0.6, 0.3), add("scratch", 5.0, -6, -0.6, 0.3)
    add("squeak", 2.1, -6, -0.5, 0.4)
    add("click", b + 3.2, 0, 0.0)
    duck, rise = b + 5.75, b + 6.70
    add("cloth", duck, 4, -0.2, 0.3)
    for k, t in enumerate((0.22, 0.38, 0.52, 0.80)):
        add("knock" if k % 2 else "clack", duck + t, -6, -0.2, 0.3)
    add("plug", duck + 0.66, 4, -0.1, 0.3)
    add("hum", duck + 0.70, 2, 0.1, 0.1, seconds=riff - duck - 0.70)
    add("howl", rise + 0.15, 2, 0.1, 0.4, pitch=0.75, seconds=0.7)
    for t in (rise + 0.60, rise + 0.90, rise + 1.20):
        add("shoe", t, 0, -0.1, 0.3)
    # After the last chord.
    for _ in range(9):
        add("creak" if r.random() < 0.3 else "cloth", END - 0.1 + r.uniform(0, 1.2), -7, r.uniform(-0.8, 0.8), 0.4)
    add("click", LINE["exam"].start + 1.55, 0, 0.0)
    add("gong", score.GONG, 0, 0.0, 0.7)
    many("desk", score.GONG + 0.20, song.LENGTH - 0.35, 44, 0, send=0.3)
    if inner:
        for k in (7, 8, 9):
            add("slam", word("v1", k)[0] - 0.01, 0, 0.35 * (k - 8), 0.25)
        add("whoosh", riff, 7, 0, 0.3, pitch=0.6)
        add("cloth", word("v2", "Halb")[0] + 0.2, 0, 0.1)
        drop = word("v3", "Strom")[0]
        add("plop", drop, 0, 0, 0.4), add("plop", drop + 1.0, -2, 0, 0.4), add("plop", drop + 2.05, 0, 0, 0.4)
        add("patter", word("v4", "hun")[0] - 0.1, 4, 0.2, 0.3, seconds=2.9)
        for h in ("hook1a", "hook1b", "hook2a", "hook2b", "hook3a", "hook3b", "tag1", "tag2"):
            add("whoosh", word(h, "um!")[0] - 0.29, 4, 0.0, 0.3)
        add("clack", word("w2", "Zäh")[0], 2, -0.2, 0.3)
        for w in ("fünf", "drei", "null"):
            add("switch", word("w3", w)[0] - 0.02, 2, 0.0, 0.3)
        add("plop", word("w4", "nichts")[0], 2, 0.0, 0.4, pitch=0.7)
        add("patter", LINE["belly"].start - 0.1, 0, 0.0, 0.3, seconds=2.4)
        for k in range(9):
            add("click", LINE["loud"].start + 1.1 + 0.15 * k, 2, 0.1, 0.1)
        add("howl", at("lab", 48) - 0.75, -2, 0.1, 0.4, seconds=0.75)
        add("popper", START["chorus3"], 0, 0.0, 0.5)
    return dry, wet


# -------------------------------------------------------------------- mix
def load(path, two=False):
    x = wavfile.read(path)[1].astype(np.float64).T
    x = np.pad(x, [(0, 0)] * (x.ndim - 1) + [(0, max(0, N - x.shape[-1]))])[..., :N]
    return np.stack([x, x]) if two and x.ndim == 1 else x


def set_to(x, lufs, *sections):
    """As loud as `lufs` while these sections last."""
    a = [x[..., int(START[s] * SR):int((START[s] + song.BARS[s] * song.BAR) * SR)] for s in sections]
    have = sound.loudness(np.atleast_2d(np.concatenate(a, -1)))
    return x * db(lufs - have)


def singer(x):
    """The professor in front of everybody."""
    x = peak(peak(filt(x, "high", 95), 300, 0.9, -2.5), 2900, 0.8, 3.5)
    x = compress(compress(x, -22, 2.5, 0.004, 0.09), -17, 4.0, 0.001, 0.05)
    x = soften(x)
    x = x + 0.5 * high(x, 7500, 1)
    # Loud, even the voice goes through two transistors.
    dirt = filt(filt(transistors(x / np.abs(x).max(), 0.55, 1.6), "high", 250), "low", 5200)
    x = x + during(*CHORUS) * 0.08 * dirt * np.abs(x).max() / np.abs(dirt).max()
    # Where he tells something, every word counts.
    return set_to(x, -15.6, "chorus1", "chorus2") * (1 + (db(1.1) - 1) * during("verse1", "verse2", "pre1", "pre2"))


def doubles(x):
    x = filt(x, "high", 160)
    return set_to(np.stack([soften(compress(c, -24, 3.0)) for c in x]), -26.0, "chorus1", "chorus2")


def choir(x):
    # They carry the sound; the consonants come from the one in front.
    x = compress(filt(x, "high", 150), -22, 2.5)
    x = set_to(x + during(*CHORUS) * (peak(x, 2700, 0.7, -4.0) - x), -20.0, "chorus3", "tag")
    return x * (1 + (db(4.0) - 1) * during("class"))    # without the band they are what one hears


def shouts(x):
    return set_to(compress(peak(filt(x, "high", 190), 2500, 0.8, 2.5), -20, 3.0, 0.002, 0.08), -19.5, "chorus1", "chorus2", "pre1", "pre2")


def spoken(x):
    x = compress(peak(filt(x, "high", 110), 2800, 0.8, 2.5), -22, 2.5, 0.004, 0.10)
    return x * db(-17.0 - sound.loudness(x[None]))


def answers(x):
    x = filt(x, "high", 150)
    return x * db(-19.0 - sound.loudness(x))


def rhythm(one, two):
    return set_to(peak(pan(one, -0.78) + pan(two, 0.78), 380, 0.8, -1.5), -16.5, "riff", "chorus1")


def solo(x):
    x = set_to(pan(x, 0.12), -16.0, "solo")
    return x * (1 + (db(-4.0) - 1) * during("chorus3")) + 0.22 * echo(x, 1.5 * BEAT, 0.4, 3)


def chords(x, lick):
    x = set_to(pan(x, -0.35) + 0.6 * pan(np.r_[np.zeros(int(0.013 * SR)), x][:N], 0.6), -21.5, "verse1", "verse2")
    y = pan(lick, 0.25)
    return x, y * db(-20.5 - sound.loudness(y))


def low_end(x, drums):
    x = compress(x, -20, 3.0, 0.012, 0.12)
    x = set_to(np.stack([x, x]), -19.0, "chorus1")
    # The bass makes room for the big drum.
    e = envelope(filt(drums.mean(0), "low", 110, 2), 0.002, 0.09)
    return x * 10 ** (-3.0 * np.clip((e - e.max() + 14) / 12, 0, 1) / 20)


def last_words(lead):
    """The last word of a line flies on through the hall."""
    g = np.zeros(N)
    for h, w in [(f"hook{n}{p}", "um!") for n in (1, 2, 3) for p in "ab"] + [("tag1", "um!"), ("tag2", "um!"), ("active", "stärkt!"), ("belly", "Bauch!"), ("now", "le!")] + [(f"plus{n}", w) for n in (1, 2, 3) for w in ("nus,", "null,", "plus,")]:
        a, e = word(h, w)
        g[int((a - 0.05) * SR):int((e + 0.1) * SR)] = 1
    return 0.20 * echo(np.convolve(g, np.ones(480) / 480, "same") * lead, 1.5 * BEAT, 0.5, 3) + 0.055 * echo(lead * (1 - during(*CHORUS)), BEAT / 2, 0.3, 2)


def air():
    """What an empty room sounds like, before and after the music."""
    noises.rng.start("air")
    x = np.stack([low(noise(30.0)[:30 * SR], 380, 1) for _ in range(2)])
    x = np.tile(x, (1, N // x.shape[1] + 1))[:, :N]
    x = x * np.interp(np.arange(N) / SR, [0, 0.3, START["riff"] - 0.05, START["riff"], END + 0.2, END + 1.2, song.LENGTH], [0.3, 1, 1, 0, 0, 1, 1])
    return x * db(-52.0 - sound.loudness(x[:, :12 * SR]))


def master(x, folder, name, begin=None):
    """Glue, a little warmth, and as loud as it may be. The record begins
    later than the film."""
    x = compress(x, -14, 1.7, 0.020, 0.20)
    x = peak(peak(peak(shelf(x, 90, 0.5), 150, 0.6, 3.5), 1500, 0.6, -2.5), 9500, 0.6, 2.5)
    x = x * db(-12.6 - sound.loudness(x[:, int(START["riff"] * SR):int(END * SR)]))
    x, cut = sound.limit(x, -1.3)
    t = np.arange(N) / SR
    x = x * np.clip(t / 0.05, 0, 1) * np.clip((song.LENGTH - t) / 0.35, 0, 1)
    if name == "song":
        # "Today we will do it ... loud."
        a = LINE["seven"].start + 3.35 if begin is None else begin
        x = x[:, int(a * SR):] * np.clip((t[int(a * SR):] - a) / 0.08, 0, 1)
    wavfile.write(f"{folder}/{name}.wav", SR, x.T.astype(np.float32))
    return f"{name}: {sound.loudness(x):.1f} LUFS, peak {20 * math.log10(np.abs(x).max()):.1f} dB, limiter up to {cut:.1f} dB"


def main(folder):
    with ThreadPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        do = pool.submit
        b = dict(zip(names := ("rhythm1", "rhythm2", "lead", "lick", "clean", "bass", "drums", "stomps"), pool.map(lambda k: load(f"{folder}/band/{k}.wav"), names)))
        v = dict(zip(names := ("lead", "double", "choir", "shout", "speech", "class_speech"), pool.map(lambda k: load(f"{folder}/stems/{k}.wav"), names)))
        q = dict(lead=do(singer, v["lead"]), double=do(doubles, v["double"]), choir=do(choir, v["choir"]), shout=do(shouts, v["shout"]), speech=do(spoken, v["speech"]), others=do(answers, v["class_speech"]),
                 guitars=do(rhythm, b["rhythm1"], b["rhythm2"]), solo=do(solo, b["lead"]), chords=do(chords, b["clean"], b["lick"]), bass=do(low_end, b["bass"], b["drums"]),
                 drums=do(lambda x: set_to(x, -16.3, "chorus1", "chorus2") * (1 + (db(-1.5) - 1) * during("verse1", "verse2")), b["drums"]), stomps=do(set_to, b["stomps"], -18.5, "class"), air=do(air), film=do(effects, True), song=do(effects, False))
        q = {k: f.result() for k, f in q.items()}
        clean, lick = q.pop("chords")
        lead = q["lead"]
        key = lead + 0.5 * q["choir"].sum(0) + 0.3 * q["shout"].sum(0) + q["speech"]
        q["guitars"], clean, q["drums"], q["solo"] = do(step_back, q["guitars"], key, 7.5), do(step_back, clean, key, 4.0), do(step_back, q["drums"], key, 3.5), do(step_back, q["solo"], q["speech"], 7.0)
        far = do(room, 0.20 * lead + 0.10 * q["double"].sum(0) + 0.20 * q["choir"].sum(0) + 0.24 * q["shout"].sum(0), 1.5, 4200, 0.022)
        hall = do(room, 0.30 * q["speech"] + 0.34 * q["others"].sum(0), 0.7, 4200)
        wings = do(last_words, lead)
        guitars, clean, q["drums"], q["solo"] = q["guitars"].result(), clean.result(), q["drums"].result(), q["solo"].result()
        near = do(room, 0.35 * q["drums"].mean(0) + 0.10 * guitars.mean(0) + 0.5 * clean.mean(0) + 0.6 * lick.mean(0) + 0.35 * q["solo"].mean(0) + 0.55 * q["stomps"].mean(0), 1.1, 5200)
        wet = {k: do(room, q[k][1], 1.0, 4200) for k in ("film", "song")}
        voices = np.stack([lead, lead]) + q["double"] + q["choir"] + q["shout"] + far.result() + wings.result()
        everybody = guitars + q["solo"] + clean + lick + q["bass"] + q["drums"] + q["stomps"] + near.result()
        talk = np.stack([q["speech"]] * 2) + q["others"] + hall.result() + q["air"]
        out = [do(master, everybody + voices + talk + 0.9 * (q[k][0] + wet[k].result()), folder, k) for k in ("film", "song")]
        for f in out:
            print(f.result())
        parts = dict(lead=np.stack([lead, lead]), double=q["double"], choir=q["choir"], shout=q["shout"], guitars=guitars, solo=q["solo"], clean=clean, bass=q["bass"], drums=q["drums"], far=far.result(), near=near.result(),
                     voices=voices, band=everybody)
        print("LUFS      " + "".join(f"{s[:8]:>9}" for s in START))
        during_ = lambda x, s: sound.loudness(x[:, int(START[s] * SR):int((START[s] + song.BARS[s] * song.BAR) * SR)])
        for k, r in zip(parts, pool.map(lambda x: [during_(x, s) for s in START], parts.values())):
            print(f"{k:10}" + "".join(f"{y:9.1f}" for y in r))
        # How clearly the voice stands in front, where consonants live.
        voice, rest = pool.map(lambda x: band(x.mean(0), 1000, 4000, 2), (voices, everybody))
        print("voice/band 1-4 kHz" + "".join(f"  {s} {during_(voice[None], s) - during_(rest[None], s):+.1f}" for s in START if s not in ("riff", "break", "end")))


if __name__ == "__main__":
    main(*sys.argv[1:])
