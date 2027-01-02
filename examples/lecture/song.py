"""Kehrt sich um: the song, as data.

A lecture on the bipolar transistor for electric guitar, professor and class.
Everything is counted in eighths from the start of a section. At 144 beats a
minute a beat is ten pictures of the film, so sound and picture share one grid.

A note is written `syllable/pitch/length`. Pitch and length may be left out:
then the pitch is the last one and the length one eighth. A syllable with a
hyphen belongs to the next one, `C=ze` is written C and sounds ze, `.2` is a
rest. The melody of the second line is that of the first one upside down,
because that is what the song is about:

    Zwischen aktiv normal und Sättigung         A A A C#   C# C# A  E  F# E
    kehrt sich die Basis-Kollektor-Spannung um  E E E C#   C# C# C# E  A  G# A
"""

from dataclasses import dataclass

TITLE = "Kehrt sich um"
TEMPO = 144                                             # beats per minute
FPS = 24
EIGHTH = 60 / TEMPO / 2                                 # seconds, five pictures
BAR = 8 * EIGHTH
OPENING = 16.0                                          # seconds before the first note
ENDING = 15.0                                           # and after the last one

# Name, bars, and by how many semitones everything is higher.
SECTIONS = [("riff", 4, 0), ("verse1", 8, 0), ("pre1", 6, 0), ("chorus1", 12, 0), ("break", 2, 0), ("verse2", 8, 0), ("pre2", 6, 0),
            ("chorus2", 12, 0), ("lab", 8, 0), ("solo", 8, 0), ("class", 4, 0), ("chorus3", 12, 2), ("tag", 4, 2), ("end", 2, 2)]
START, KEY, BARS, _t = {}, {}, {}, OPENING
for _n, _b, _k in SECTIONS:
    START[_n], KEY[_n], BARS[_n] = _t, _k, _b
    _t += _b * BAR
END = _t                                                # the last chord is over
LENGTH = END + ENDING


def at(section, eighths=0.0):
    """Seconds since the start of the film."""
    return START[section] + eighths * EIGHTH


NAMES = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}


def pitch(name):
    """A3 -> 57, as MIDI counts."""
    return NAMES[name[:-1]] + 12 * (int(name[-1]) + 1)


@dataclass
class Note:
    text: str                                           # as it is written, "-" if the word goes on
    sound: str                                          # letters that are to be heard
    at: float                                           # eighths since the start of the line
    len: float
    pitch: int


def notes(line, first=0.0):
    out, t, p = [], first, None
    for w in line.split():
        if w[0] == ".":
            t += float(w[1:])
            continue
        s, *o = w.split("/")
        n = 1.0
        for q in o:
            if q[0].isdigit():
                n = float(q)
            else:
                p = pitch(q)
        text, _, sound = s.partition("=")
        out.append(Note(text, (sound or text).strip("-?!,.:…–").replace("'", "").lower(), t, n, p))
        t += n
    return out


@dataclass
class Line:
    id: str
    who: str                                            # prof, class, all, student
    section: str                                        # None: spoken, `at` is in seconds
    at: float                                           # eighths, of the first syllable
    text: str                                           # empty: somebody else has it on the screen
    english: str
    take: str = None                                    # which recording: several lines may share one
    notes: list = None                                  # None: just spoken
    rank: int = 0                                       # 0 is the best take, 1 the next one

    @property
    def start(self):
        return self.at if self.section is None else at(self.section, self.at)

    def times(self):
        """(syllable, start, end, pitch) in seconds."""
        up = KEY[self.section]
        return [(n.text, at(self.section, n.at), at(self.section, n.at + n.len), n.pitch + up) for n in self.notes]


# ------------------------------------------------------------- recordings
# What has to be spoken, and by whom. Sung lines need the notes to know their
# syllables; the letters stand for what is heard, so U-C-E is "u ze e".
TAKES = {
    "hook": ("sing", "Zwischen aktiv normal und Sättigung kehrt sich die Basis-Kollektor-Spannung um!"),
    "tag": ("sing", "Kehrt sich die Basis-Kollektor-Spannung um!"),
    "plus": ("sing", "Erst minus, dann null, dann plus, und mit dem Verstärken ist Schluss!"),
    "ask1": ("sing", "Basis-Emitter-Diode?"),
    "ask2": ("sing", "Basis-Kollektor-Diode?"),
    "active": ("sing", "Aktiv normal: So wird verstärkt!"),
    "belly": ("sing", "Die Ladung steht der Basis bis zum Bauch!"),
    "v1": ("rap", "Drei Schichten Silizium: En, Pe, En!"),
    "v2": ("rap", "Das müssen Sie im Halbschlaf noch erkennen!"),
    "v3": ("rap", "Ein kleiner Strom fließt in die Basis rein,"),
    "v4": ("rap", "mal hundert, schon ist er nicht mehr klein!"),
    "w1": ("rap", "Mehr Strom in die Basis, der Kollektorstrom steigt,"),
    "w2": ("rap", "bis der Widerstand oben die Zähne zeigt!"),
    "w3": ("rap", "U, Ce, E: fünf Volt, drei, null Komma sieben!"),
    "w4": ("rap", "von U, Be, Ce ist gar nichts mehr geblieben!"),
    "morning": ("talk", "Guten Morgen! Mikroelektronik, elektronische Bauelemente und Schaltungen."),
    "seven": ("talk", "Kapitel sieben: der Bipolartransistor. Das machen wir heute mal ... laut."),
    "count": ("sing", "En! Pe! En!"),
    "soft": ("talk", "Leise gespielt: aktiv normal."),
    "loud": ("talk", "Laut gespielt: Sättigung!"),
    "here": ("talk", "Genau hier kehrt sie sich um!"),
    "now": ("sing", "Und jetzt alle!"),
    "mosfet": ("talk", "Beim MOSFET heißt Sättigung genau das Gegenteil."),
    "yes": ("talk", "Doch!"),
    "exam": ("talk", "Und das ist klausurrelevant."),
    # The class
    "on": ("crowd", "Leitet!"),
    "off": ("crowd", "Sperrt!"),
    "both": ("crowd", "Leitet auch!"),
    "satt": ("crowd", "Sättigung!"),
    "um": ("crowd", "Um! Um!"),
    "minus": ("crowd", "Minus!"),
    "zero": ("crowd", "Null!"),
    "more": ("crowd", "Plus!"),
    "no": ("crowd", "Nein!"),
    "oh": ("crowd", "Oooh!"),
    "question": ("student", "Und beim MOSFET?"),
}

# ------------------------------------------------------------- the melody
HOOK = ("Zwi-/A3 schen ak- tiv/C#4/2 nor- mal und/A3 Sät-/E4/3 ti-/F#4 gung/E4/3 .1 "
        "kehrt/E4 sich die Ba-/C#4 sis- Kol- lek- tor-/E4 Span-/A3/3 nung/G#3 um!/A3/2")
TAG = "kehrt/E4 sich die Ba-/C#4 sis- Kol- lek- tor-/E4 Span-/A3/3 nung/G#3 um!/A3/3"
LAST = "kehrt/E4 sich die Ba-/C#4 sis- Kol- lek- tor-/E4 Span-/A3/2 nung/G#3/2 um!/A3/10"
# The tone of the key is zero volts: minus is below it, plus is above.
PLUS = ("Erst/F#3 mi-/F#3/3 nus,/3 .1 dann/A3 null,/5 .2 dann/B3 plus,/E4/3 .1 "
        "und/E4 mit dem/D4 Ver- stär-/C#4/2 ken ist/B3 Schluss!/2")
ASK1 = "Ba-/F#3 sis- E- mit-/A3 ter- Di- o-/D4 de?/A3"
ASK2 = "Ba-/G#3 sis- Kol- lek-/B3 tor- Di- o-/E4 de?/B3"

LINES, SECTION_LINES = [], {}


def line(id, who, section, at_, text, english, take=None, notes_=None, rank=0):
    LINES.append(Line(id, who, section, at_, text, english, take or id, notes(notes_, at_) if notes_ else None, rank))


def say(id, who, second, text, english, take=None, rank=0):
    line(id, who, None, second, text, english, take, None, rank)


_hook = ("Zwischen aktiv normal und Sättigung kehrt sich die Basis-Kollektor-Spannung um!",
         "From forward active to saturation the base-collector voltage turns around!")

say("morning", "prof", 1.0, "Guten Morgen! Mikroelektronik, elektronische Bauelemente und Schaltungen.",
    "Good morning! Microelectronics, electronic devices and circuits.")
say("seven", "prof", 6.2, "Kapitel sieben: der Bipolartransistor. Das machen wir heute mal … laut.",
    "Chapter seven: the bipolar transistor. Today we will do it … loud.")
line("count", "prof", "riff", -8, "N! P! N!", "N! P! N!", notes_="N!=en/A3/2 P!=pe/A3/2 N!=en/E4/2")

line("v1", "prof", "verse1", -1, "Drei Schichten Silizium: N, P, N!", "Three layers of silicon: N, P, N!",
     notes_="Drei/E3 Schich- ten Si- li-/G3 zi- um:/E3 .2 N,=en/A3/2 P,=pe/G3/2 N!=en/A3/3")
line("v2", "prof", "verse1", 15, "Das müssen Sie im Halbschlaf noch erkennen!", "You have to know that even half asleep!",
     notes_="Das/G3 müs- sen Sie im Halb-/A3 schlaf/G3 noch er-/F#3 ken-/F#3/2 nen!/D3/2")
line("v3", "prof", "verse1", 31, "Ein kleiner Strom fließt in die Basis rein,", "A little current flows into the base,",
     notes_="Ein/E3 klei- ner Strom/G3 fließt in/A3 die Ba-/C4 sis/A3 rein,/A3/4")
line("v4", "prof", "verse1", 47, "mal hundert, schon ist er nicht mehr klein!", "times a hundred, now it's small no more!",
     notes_="mal/G3 hun-/B3 dert,/G3 .1 schon/G3 ist er nicht/A3 mehr klein!/A3/4")

for _p, _n in (("pre1", 1), ("pre2", 2)):
    line(f"ask1{_n}", "prof", _p, 0, "Basis-Emitter-Diode?", "Base-emitter diode?", "ask1", ASK1, _n - 1)
    line(f"on{_n}", "class", _p, 8, "Leitet!", "Conducts!", "on", "Lei-/A3/2 tet!/D4/2")
    line(f"ask2{_n}", "prof", _p, 16, "Basis-Kollektor-Diode?", "Base-collector diode?", "ask2", ASK2, _n - 1)
line("off", "class", "pre1", 24, "Sperrt!", "Blocks!", notes_="Sperrt!/E4/3")
line("active", "prof", "pre1", 32, "Aktiv normal: So wird verstärkt!", "Forward active: that's how you amplify!",
     notes_="Ak-/A3 tiv nor- mal:/C#4/2 So wird ver-/B3 stärkt!/E4/4")
line("both", "class", "pre2", 24, "Leitet auch!", "Conducts, too!", notes_="Lei-/B3 tet auch!/E4/3")
line("belly", "prof", "pre2", 31, "Die Ladung steht der Basis bis zum Bauch!", "The charge has filled the base up to the brim!",
     notes_="Die/A3 La- dung steht der Ba-/C#4 sis bis zum/B3 Bauch!/E4/3")
line("satt", "class", "pre2", 44, "Sättigung!", "Saturation!", notes_="Sät-/E4 ti- gung!/2")

for _c, _n in (("chorus1", 1), ("chorus2", 2), ("chorus3", 3)):
    line(f"hook{_n}a", "prof" if _n < 3 else "all", _c, 0, *_hook, "hook", HOOK, (_n - 1) % 2)
    line(f"um{_n}a", "class", _c, 30, "Um! Um!", "Around! Around!", "um", "Um!/A3 um!")
    line(f"plus{_n}", "prof", _c, 31, "Erst minus, dann null, dann plus – und mit dem Verstärken ist Schluss!",
         "First minus, then zero, then plus – no more amplifying for us!", "plus", PLUS, _n - 1)
    # The class shouts the three signs with him.
    line(f"minus{_n}", "class", _c, 32, "", "", "minus", "Mi-/F#3 nus!/F#3/2")
    line(f"zero{_n}", "class", _c, 40, "", "", "zero", "Null!/A3/3")
    line(f"more{_n}", "class", _c, 48, "", "", "more", "Plus!/E4/3")
    line(f"hook{_n}b", "all", _c, 64, *_hook, "hook", HOOK, _n % 2)
    line(f"um{_n}b", "class", _c, 94, "Um! Um!", "Around! Around!", "um", "Um!/A3 um!")
for _k in range(2):
    line(f"umr{_k}", "class", "break", 6 + 8 * _k, "Um! Um!", "Around! Around!", "um", "Um!/A3 um!")

line("w1", "prof", "verse2", -1, "Mehr Strom in die Basis, der Kollektorstrom steigt,", "More current in the base, collector current climbs,",
     notes_="Mehr/E3 Strom in die Ba-/G3/2 sis,/E3 der Kol- lek-/A3 tor- strom steigt,/C4/2.5")
line("w2", "prof", "verse2", 14, "bis der Widerstand oben die Zähne zeigt!", "until the resistor above shows its teeth!",
     notes_="bis/G3 der Wi- der- stand o-/B3 ben die Zäh-/A3 ne zeigt!/A3/4")
line("w3", "prof", "verse2", 32, "U-C-E: fünf Volt … drei … null Komma sieben –", "V-C-E: five volts … three … zero point seven –",
     notes_="U-=u/C4 C-=ce E:=e/1.5 .0.5 fünf/A3 Volt…/1 drei…/G3/1.5 .0.5 null/E3 Kom- ma sie-/2 ben/1.5")
line("w4", "prof", "verse2", 47, "von U-B-C ist gar nichts mehr geblieben!", "of V-B-C there's nothing left at all!",
     notes_="von/G3 U-=u B-=be C=ze ist gar/A3 nichts mehr ge- blie-/F#3/2 ben!/E3/2")

line("soft", "prof", "lab", 0, "Leise gespielt: aktiv normal.", "Played softly: forward active.")
line("loud", "prof", "lab", 32, "Laut gespielt: Sättigung!", "Played loud: saturation!")
line("here", "prof", "solo", 8, "Genau hier kehrt sie sich um!", "Right here it turns around!")
line("now", "prof", "solo", 58, "Und jetzt alle!", "And now everybody!", notes_="Und/E4 jetzt al-/E4/2 le!/2")

line("crowd", "class", "class", 0, *_hook, "hook", HOOK)
line("umc", "class", "class", 30, "Um! Um!", "Around! Around!", "um", "Um!/A3 um!")
line("tag1", "all", "tag", 0, "Kehrt sich die Basis-Kollektor-Spannung um!", "The base-collector voltage turns around!", "tag", TAG)
line("tag2", "all", "tag", 16, "Kehrt sich die Basis-Kollektor-Spannung um!", "The base-collector voltage turns around!", "tag", LAST, 1)

say("question", "student", END + 1.2, "Und beim MOSFET?", "And with a MOSFET?")
say("mosfet", "prof", END + 2.8, "Beim MOSFET heißt Sättigung genau das Gegenteil.", "With a MOSFET, saturation means the exact opposite.")
say("no", "class", END + 6.2, "Nein!", "No!")
say("yes", "prof", END + 7.0, "Doch!", "Yes!")
say("oh", "class", END + 7.7, "Oooh!", "Oooh!")
say("exam", "prof", END + 9.3, "Und das ist klausurrelevant.", "And that will be in the exam.")

# ----------------------------------------------------------- the harmony
# One chord a bar; "D:3 E:1 A" are three hits on eighths 0, 3 and 4. All of it
# in A, sections higher up are moved as a whole.
VERSE = "A A G D A A G D:4,E".split()
HOOK_CHORDS = ["A", "E", "F#m", "D:3,E:1,A"]
CHORDS = {
    "riff": HOOK_CHORDS, "verse1": VERSE, "verse2": VERSE, "break": ["A", "G:4,D"],
    "pre1": ["D", "D", "E", "E", "F#m:3,A", "E"], "pre2": ["D", "D", "E", "E", "F#m:4,A", "E"],
    "chorus1": HOOK_CHORDS + ["D", "A", "E", "E"] + HOOK_CHORDS,
    "lab": ["A", "A", "A", "E", "A", "A", "F#m", "D:3,E:1,A"], "solo": ["A", "E", "F#m", "D", "A", "E", "F#m", "D:4,E"],
    "class": HOOK_CHORDS, "tag": HOOK_CHORDS[2:] + ["F#m", "D:2,E:2,A"], "end": ["A", "A"],
}
CHORDS["chorus2"] = CHORDS["chorus3"] = CHORDS["chorus1"]


def chords(section):
    """(eighth, length, name) of every chord."""
    out = []
    for b, bar in enumerate(CHORDS[section]):
        t, parts = 0, bar.split(",")
        for i, p in enumerate(parts):
            name, _, n = p.partition(":")
            n = int(n) if n else 8 - t
            out.append((8 * b + t, n, name))
            t += n
        assert t == 8, (section, b, bar)
    assert len(CHORDS[section]) == BARS[section], section
    return out


def check():
    """Notes inside their section, no two lines of one singer at once."""
    for s, _, _ in SECTIONS:
        chords(s)
    for who in ("prof", "class"):
        rows = sorted((n.at * EIGHTH + START[x.section], (n.at + n.len) * EIGHTH + START[x.section], x.id, n.text)
                      for x in LINES if x.notes and x.who in (who, "all") for n in x.notes)
        for a, b in zip(rows, rows[1:]):
            assert a[1] <= b[0] + 1e-6, f"{a[2]} {a[3]} runs into {b[2]} {b[3]}"
    for x in LINES:
        assert x.take in TAKES, x.take
        if x.notes:
            lowest, highest = min(n.pitch for n in x.notes), max(n.pitch for n in x.notes)
            assert pitch("D3") <= lowest and highest <= pitch("F#4"), (x.id, lowest, highest)


if __name__ == "__main__":
    check()
    print(f"{TITLE}: {LENGTH:.1f} s, {round(LENGTH * FPS)} pictures, {sum(BARS.values())} bars, {len(LINES)} lines from {len(TAKES)} recordings")
    for s, b, _ in SECTIONS:
        t = START[s]
        print(f"{int(t // 60)}:{t % 60:05.2f} {s:8} {b:2} bars  {' '.join(x.id for x in LINES if x.section == s)}")
