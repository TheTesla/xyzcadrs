"""The song as a play: what `../eight` has to know about scenes and lines.

The stage of the puppet film asks a module called `script` who speaks when. In
this folder the answer comes from the song, where every line has its time."""

import math

import song

TITLE = song.TITLE
LENGTH = song.LENGTH
FILM = [("hall", 0.0, song.LENGTH)]
CHAPTERS = [(t, song.START[a] if a else 0.0, song.START[b] if b else song.LENGTH) for t, a, b in (
    ("Hörsaal 7", None, "riff"), ("Drei Schichten", "riff", "pre1"), ("Aktiv normal", "pre1", "chorus1"), ("Kehrt sich um", "chorus1", "verse2"), ("Die Zähne des Widerstands", "verse2", "pre2"),
    ("Bis zum Bauch", "pre2", "chorus2"), ("Kehrt sich um", "chorus2", "lab"), ("Das Oszilloskop", "lab", "solo"), ("Gitarrensolo", "solo", "class"), ("Und jetzt alle", "class", "end"), ("Und beim MOSFET?", "end", None))]


def opens(t):
    """A mouth is there before the first vowel: consonants come before the beat."""
    return max(math.floor((t - 1 / 6) * 12 + 1e-6) / 12, 0.0)


SCENES = [("hall", [{"id": x.id, "who": x.who, "text": x.text, "english": x.english, "how": "", "gap": 0.0, "over": 0.0, "note": None, "read": song.TAKES[x.take][1],
                     "at": opens(x.start)} for x in song.LINES])]


def speaks(name, line):
    """Does this line come out of this puppet's mouth? Everybody who is not
    the professor is the class, and one of them has a question."""
    who = line["who"]
    return name == dict(prof="prof", student="aylin").get(who, name) if who != "class" else name != "prof"
