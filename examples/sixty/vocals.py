"""Who sings what in this song, and with whom. How it is done: see
../lecture/vocals.py.

    vocals.py SONG_FOLDER
"""

import random
import sys
from dataclasses import replace
from glob import glob

import lecture
import singers
import song
from song import KEY, LINES

_first = lecture.module("vocals")
BUS = dict(lead=1, double=2, choir=2, shout=2, speech=1, class_speech=2, student=2, hush=1)
CHOSEN = _first.CHOSEN
TONES = {"Em": (4, 7, 11), "C": (0, 4, 7), "G": (7, 11, 2), "D": (2, 6, 9), "Am": (9, 0, 4), "B": (11, 3, 6), "E": (4, 8, 11), "C#": (1, 5, 8)}
# How many of the class sing "Sechzig!" in each chorus, and how many of them above the others.
CALLS = dict(riff=(7, 0), chorus1=(9, 0), chorus2=(12, 2), chorus3=(14, 4), chorus4=(18, 6), tag=(18, 7), end=(18, 8))


def above(note, section):
    """The next tone of the chord that is at least a third higher."""
    c = next(c for a, n, c in song.chords(section) if a <= note.at % (8 * song.BARS[section]) < a + n)
    return replace(note, pitch=next(p for p in range(note.pitch + 3, note.pitch + 12) if p % 12 in TONES[c]))


def plan(choice, folder):
    """Every voice of every line: file, line, notes and how to sing them."""
    r, jobs = random.Random(60), []

    def add(file, line, bus, db=0.0, pan=0.0, notes=None, **how):
        jobs.append(dict(file=file, line=line.id, start=line.start, bus=bus, db=db, pan=pan, notes=notes, how=how))

    def rows(take):
        """What was chosen by hand, or has the most points, or is just there."""
        return CHOSEN.get(take) or [q["file"] for q in choice.get(take, [])] or sorted(glob(f"{folder}/takes/{take}_*.wav"))

    def best(take, n=0):
        return rows(take)[min(n, len(rows(take)) - 1)]

    def several(x, take, n, thirds, db=0.0):
        """The class in unison, and some of them higher."""
        low = {q["file"]: q["up"] for q in choice[take]}
        good = rows(take)
        for k in range(n):
            q = good[k % len(good)]
            notes = [above(v, x.section) for v in x.notes] if k >= n - thirds else x.notes
            # One of them stands in front: the consonants are his.
            add(q, x, "choir", db + (r.uniform(-2.5, 0) if k else 3.0), (-1) ** k * r.uniform(0.15, 0.95) if k else 0.0, notes, up=KEY[x.section] + low.get(q, 0), late=(0.002 + abs(r.gauss(0, 0.008))) * (k > 0),
                off=r.gauss(0, 0.07), tremble=r.uniform(0.10, 0.30), formant=0.12 + (0.05 * r.choice((-1, 1)) if k >= len(good) else 0))

    def shouts(x, take, n, db=0.0):
        """They keep their own tune, and every take is there twice, with
        another throat: a class of twelve is thirty."""
        for k, q in enumerate(rows(take)[:n]):
            for m in range(2):
                add(q, x, "shout", db + r.uniform(-4, 0) - 3 * m, r.uniform(-0.9, 0.9) if k or m else 0.0, x.notes, own=True, flow=True, up=r.uniform(-0.5, 0.5) + (r.choice((-2.5, 2.0)) if m else 0), late=abs(r.gauss(0, 0.009)) if k or m else 0.0)

    for x in LINES:
        kind = song.TAKES[x.take][0]
        if x.notes is None or kind == "hush":
            if kind == "crowd":
                for k, q in enumerate(rows(x.take)[:12]):
                    add(q, x, "class_speech", r.uniform(-4, 0), r.uniform(-0.8, 0.8) if k else 0.0, late=abs(r.gauss(0, 0.03)) * (k > 0))
            elif kind == "hush":
                add(best(x.take), x, "hush")
            else:
                add(best(x.take, x.rank), x, "student" if kind == "student" else "speech", pan=0.15 if kind == "student" else 0.0)
        elif kind == "choir":
            call = x.take == "choir"
            n, thirds = CALLS[x.section] if call else (12, 5)
            several(x, x.take, n, thirds)
            if call:
                shouts(x, "call", 6, -7.0)
        elif kind == "crowd":
            # The word itself is sung as well, as a shout alone is mostly noise.
            call = x.take == "call"
            shouts(x, x.take, 9, 0.0 if call else 3.5)
            if call and x.section in CALLS:
                several(x, "choir", *CALLS[x.section], db=1.0)
        else:
            how = singers.manner(x.take)
            up = KEY[x.section]
            add(best(x.take, x.rank), x, "lead", notes=x.notes, up=up, **how)
            if x.section.startswith("chorus") or x.section == "tag" or x.take in ("p1", "p2", "b5", "b6"):
                for side, n in ((-0.75, 1), (0.75, 2)):
                    # In the last choruses one of his two shadows sings above him.
                    notes = [above(v, x.section) for v in x.notes] if x.section in ("chorus3", "chorus4") and n == 1 else x.notes
                    add(best(x.take, x.rank + n), x, "double", 0.0, side, notes, up=up, late=0.012 + 0.008 * n, off=0.05 * (1 if n == 1 else -1), **how)
    return jobs


if __name__ == "__main__":
    _first.BUS.clear()
    _first.BUS.update(BUS)
    _first.plan = plan
    _first.main(*sys.argv[1:])
