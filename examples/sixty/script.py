"""The song as a play: what the stage in `../eight` has to know about scenes
and lines. Here every line comes from the song, with its time."""

import math

import song

TITLE = song.TITLE
LENGTH = song.LENGTH
FILM = [("hall", 0.0, song.LENGTH)]
CHAPTERS = [(t, song.START[a] if a else 0.0, song.START[b] if b else song.LENGTH) for t, a, b in (
    ("Nur eine Zahl", None, "verse1"), ("Unter der Schwelle", "verse1", "chorus1"), ("60 mV pro Dekade", "chorus1", "steps"), ("Ein Zehntel, ein Hundertstel, ein Tausendstel", "steps", "verse2"),
    ("Differenzpaar und Stromspiegel", "verse2", "chorus2"), ("60 dB", "chorus2", "howl"), ("Es pfeift", "howl", "chorus3"), ("60 Grad", "chorus3", "solo"), ("Solo mit Spiegel", "solo", "chorus4"),
    ("Dreimal sechzig", "chorus4", "end"), ("Und die Klausur?", "end", None))]


def opens(t):
    """A mouth is there before the first vowel: consonants come before the beat."""
    return max(math.floor((t - 1 / 6) * 12 + 1e-6) / 12, 0.0)


SCENES = [("hall", [{"id": x.id, "who": x.who, "text": x.text, "english": x.english, "how": "", "gap": 0.0, "over": 0.0, "note": None, "read": song.TAKES[x.take][1],
                     "at": opens(x.start)} for x in song.LINES])]


def speaks(name, line):
    """Does this line come out of this puppet's mouth? The class are all but
    the professor, and a few have something to ask."""
    who = line["who"]
    return name == who or who == "all" or who == "class" and name != "prof"
