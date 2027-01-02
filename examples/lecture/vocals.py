"""Who sings what, and with whom: from the recordings to the voices of the mix.

    vocals.py SONG_FOLDER        lead, doubles, choir, shouts and speech as
                                 48 kHz files in SONG_FOLDER/stems, and for the
                                 film how long a line is and what the lips do

`singers.py judge` has put the takes of every line in order; what a line needs
more than its best take stands here."""

import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from glob import glob

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

import script
import singers
import song
import voices
from song import KEY, LINES

SR = 48000
N = round(song.LENGTH * SR)
LEAD = 0.3
THIRD = {song.pitch(a): song.pitch(b) for a, b in {"A3": "C#4", "C#4": "E4", "E4": "G#4", "F#4": "A4", "G#3": "B3", "B3": "D4", "D4": "F#4", "F#3": "A3"}.items()}
BUS = dict(lead=1, double=2, choir=2, shout=2, speech=1, class_speech=2)
HALF = 10                                               # syllables of the hook before "kehrt sich"
# How many of the class sing along, and whether some of them sing a third above.
CHOIR = dict(hook1b=(5, 0), hook2a=(4, 0), hook2b=(9, 2), crowd=(13, 2), hook3a=(9, 4), hook3b=(11, 5), tag1=(9, 4), tag2=(12, 6))
# chosen.json in the song's folder: takes that are better than their points.
CHOSEN = {}


def level(x):
    """Loudness of a voice while it is there."""
    n = SR // 50
    e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    return float(np.sqrt((e[e > 0.25 * e.max()] ** 2).mean())) if e.max() > 0 else 1.0


def plan(choice, folder):
    """Every voice of every line: file, line, notes and how to sing them."""
    r, jobs = random.Random(8), []

    def add(file, line, bus, db=0.0, pan=0.0, notes=None, **how):
        jobs.append(dict(file=file, line=line.id, start=line.start, bus=bus, db=db, pan=pan, notes=notes, how=how))

    def rows(take):
        """What was chosen by hand, or has the most points, or is just there."""
        return CHOSEN.get(take) or [q["file"] for q in choice.get(take, []) if "/takes/" in q["file"] or take != "hook"] or sorted(glob(f"{folder}/takes/{take}_*.wav"))

    def best(take, n=0):
        return rows(take)[min(n, len(rows(take)) - 1)]
    for x in LINES:
        kind = song.TAKES[x.take][0]
        if x.notes is None:
            if kind == "crowd":
                for k, q in enumerate(rows(x.take)[:9]):
                    add(q, x, "class_speech", r.uniform(-4, 0), r.uniform(-0.8, 0.8), late=abs(r.gauss(0, 0.02)) * (k > 0))
            else:
                add(best(x.take, x.rank), x, "class_speech" if kind == "student" else "speech", pan=0.15 if kind == "student" else 0.0)
            continue
        up, big = KEY[x.section], x.section.startswith("chorus") or x.section == "tag"
        if kind == "crowd":
            # A take twice, with another throat: a class of twelve is thirty.
            for k, q in enumerate([q for q in choice[x.take] if q["points"] > choice[x.take][0]["points"] - 1.0][:9]):
                for m in range(2):
                    add(q["file"], x, "shout", r.uniform(-4, 0) - 3 * m, r.uniform(-0.9, 0.9) if k or m else 0.0, x.notes, own=True, flow=True, up=r.uniform(-0.5, 0.5) + (r.choice((-2.5, 2.0)) if m else 0),
                        late=abs(r.gauss(0, 0.014)) if k or m else 0.0)
            continue
        if x.who in ("prof", "all"):
            how = singers.manner(x.take)
            if x.take == "count" and "count" in CHOSEN:
                # The best "N, P, N" is at the end of the first verse.
                add(CHOSEN["count"][0], x, "lead", notes=x.notes, skip=7, flow=True, own=True)
                continue
            add(best(x.take, x.rank), x, "lead", 0.0, notes=x.notes, up=up, **how)
            if big:
                for side, n in ((-0.75, 1), (0.75, 2)):
                    add(best(x.take, x.rank + n), x, "double", 0.0, side, x.notes, up=up, late=0.012 + 0.008 * n, off=0.05 * (1 if n == 1 else -1), **how)
        if x.id in CHOIR or x.take == "hook" and x.who == "class":
            n, thirds = CHOIR[x.id]
            tag = x.take == "tag"
            class_ = [q for q in choice["hook"] if "/cast/" in q["file"]][:9]
            for k in range(n):
                q = class_[k % len(class_)]
                notes = [replace(v, pitch=THIRD[v.pitch]) for v in x.notes] if k >= n - thirds else x.notes
                add(q["file"], x, "choir", r.uniform(-2.5, 0), (-1) ** k * r.uniform(0.25, 0.95), notes, up=up + q["up"], late=0.004 + abs(r.gauss(0, 0.011)), off=r.gauss(0, 0.07), tremble=r.uniform(0.15, 0.35),
                    formant=0.12 + (0.05 * r.choice((-1, 1)) if k >= len(class_) else 0), skip=HALF if tag else 0)
    return jobs


def work(part):
    """All voices that come out of one recording."""
    out, file = [], part[0]["file"]
    takes = {}
    for j in part:
        if j["notes"] is None:
            x, sr = voices.load(file)
            x = voices.trimmed(x, sr, 0.0, 0.25)
            x = np.r_[np.zeros(round(LEAD * sr)), x]
            at = j["start"] + j["how"].get("late", 0.0) - LEAD
        else:
            # A take knows its own syllables, even if only some are sung.
            whole = singers.first_line(song_of(file))
            if whole.id not in takes:
                takes[whole.id] = singers.Take(file, whole.notes)
            t = takes[whole.id]
            sr = t.sr
            x = singers.sing(t, j["notes"], lead=LEAD, **j["how"])[0]
            at = j["start"] - LEAD
        x = resample_poly(x, SR // sr, 1)
        out.append((j["line"], j["bus"], j["pan"], round(at * SR), (x * 10 ** ((j["db"] - 20) / 20) / level(x)).astype(np.float32)))
    return out


def song_of(file):
    """Which text is spoken in a file."""
    return "hook" if "/cast/" in file else os.path.basename(file).split("_")[0]


def main(folder):
    import film                                         # noqa: F401  puts the stage on the path
    choice = json.load(open(f"{folder}/choice.json"))
    if os.path.exists(f"{folder}/chosen.json"):
        CHOSEN.update({k: [f"{folder}/takes/{n}.wav" for n in v] for k, v in json.load(open(f"{folder}/chosen.json")).items()})
    jobs = plan(choice, folder)
    files = {}
    for j in jobs:
        files.setdefault(j["file"], []).append(j)
    stems = {b: np.zeros((c, N), np.float32) for b, c in BUS.items()}
    alone = {}
    with ProcessPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        for rows in pool.map(work, sorted(files.values(), key=len, reverse=True)):
            for line, bus, pan, a, x in rows:
                b = min(N - a, len(x))
                if a < 0:
                    x, b, a = x[-a:], b + a, 0
                q = (pan + 1) * math.pi / 4
                for s, g in zip(stems[bus], (math.cos(q), math.sin(q)) if BUS[bus] == 2 else (1.0,)):
                    s[a:a + b] += g * x[:b]
                if bus != "double":
                    alone.setdefault(line, []).append((pan, a, x[:b]))
    os.makedirs(f"{folder}/stems", exist_ok=True)
    for b, x in stems.items():
        wavfile.write(f"{folder}/stems/{b}.wav", SR, x.T)
        print(f"{b:13} peak {np.abs(x).max():.2f}")
    # For the film: the mouth follows who is heard best.
    work_ = f"{folder}/work/voices"
    os.makedirs(work_, exist_ok=True)
    lengths, lips = {}, {}
    for line in script.SCENES[0][1]:
        pan, a, x = min(alone[line["id"]], key=lambda q: abs(q[0]))
        at = round(line["at"] * SR)
        on = np.flatnonzero(np.abs(x) > 0.02 * np.abs(x).max())
        y = np.zeros(max(a + on[-1] + SR // 10 - at, SR // 4), np.float32)
        i, j = max(at, a), min(a + len(x), at + len(y))
        y[i - at:j - at] = x[i - a:j - a]
        lengths[line["id"]] = len(y) / SR
        lips[line["id"]] = voices.lips(resample_poly(y, 1, 2).astype(float), SR // 2, 1.0 if line["who"] in ("prof", "all") else 1.08)
    json.dump(lengths, open(f"{work_}/lengths.json", "w"), indent=1)
    json.dump(lips, open(f"{work_}/lips.json", "w"))
    print(len(jobs), "voices from", len(files), "recordings")


if __name__ == "__main__":
    main(*sys.argv[1:])
