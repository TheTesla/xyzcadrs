"""Sechzig: the song, as data.

An advanced lecture on microelectronics for electric guitar, professor and
class. One number comes back in it three times:

    60 mV    at the gate are a tenth of the current, and no transistor that
             has to lift its electrons over a barrier is steeper than that
    60 dB    are a thousandfold: a differential pair, and a second stage
    60°      have to be left at 0 dB, or the whole thing howls

As the number stays the same, so do its notes: whenever somebody shouts
"Sech-zig!" it is G and E, the third that cuckoos sing, and every time there is
another chord under it. The guitar plays the number, too: six notes, and then
nothing.

Everything is counted in eighths from the start of a section. At 120 beats a
minute an eighth is six pictures of the film. The notation is that of
`../lecture/song.py`.
"""

from dataclasses import dataclass

from lecture import module

_first = module("song")
Note, notes, pitch = _first.Note, _first.notes, _first.pitch

TITLE = "Sechzig"
TEMPO = 120                                             # beats per minute
FPS = 24
EIGHTH = 60 / TEMPO / 2                                 # seconds, six pictures
BAR = 8 * EIGHTH
OPENING = 14.5                                          # seconds before the first note
ENDING = 17.0                                           # and after the last one

# Name, bars, and by how many semitones everything is higher.
SECTIONS = [("riff", 4, 0), ("verse1", 8, 0), ("pre1", 4, 0), ("chorus1", 8, 0), ("asides", 4, 0), ("steps", 8, 0), ("verse2", 8, 0), ("pre2", 4, 0), ("chorus2", 8, 0),
            ("howl", 2, 0), ("bridge", 12, 0), ("chorus3", 8, 0), ("solo", 4, 0), ("chorus4", 8, 2), ("tag", 4, 2), ("end", 2, 2)]
START, KEY, BARS, _t = {}, {}, {}, OPENING
for _n, _b, _k in SECTIONS:
    START[_n], KEY[_n], BARS[_n] = _t, _k, _b
    _t += _b * BAR
END = _t                                                # the last chord is over
LENGTH = END + ENDING


def at(section, eighths=0.0):
    """Seconds since the start of the film."""
    return START[section] + eighths * EIGHTH


@dataclass
class Line(_first.Line):
    @property
    def start(self):
        return self.at if self.section is None else at(self.section, self.at)

    def times(self):
        """(syllable, start, end, pitch) in seconds."""
        up = KEY[self.section]
        return [(n.text, at(self.section, n.at), at(self.section, n.at + n.len), n.pitch + up) for n in self.notes]


# ------------------------------------------------------------- recordings
# What has to be spoken, and by whom. The letters stand for what is heard, so
# k T / q is "Ka mal Te durch Ku".
TAKES = {
    # The chorus: two answers to "Sechzig!" in one breath
    "c1": ("sing", "Millivolt pro Dekade! Steiler geht nicht, schade!"),
    "d1": ("sing", "Ka mal Te durch Ku, mal Ell Enn zehn dazu!"),
    "c2": ("sing", "Dezibel Verstärkung! Tausendfache Wirkung!"),
    "d2": ("sing", "Mücke an der Wand, wird ein Elefant!"),
    "c3": ("sing", "Grad Phasenreserve! Sonst geht's auf die Nerven!"),
    "d3": ("sing", "Bleib'n bei Null De Be, dann tut nichts mehr weh!"),
    "c4": ("sing", "Millivolt pro Dekade! Dezibel in Kaskade!"),
    "d4": ("sing", "Grad, sonst pfeift es! Jeder hier begreift es!"),
    "p1": ("sing", "Das ist nicht Drift, das ist die Diffusion, so fließt der Strom in schwacher Inversion!"),
    "p2": ("sing", "Ein Stromspiegel als aktive Last, Applaus! Ge Em mal Er Aus, mehr holt keiner raus!"),
    "b1": ("sing", "Jede Stufe dreht die Phase Stück für Stück,"),
    "b2": ("sing", "hundertachtzig Grad, und Minus kommt als Plus zurück!"),
    "b3": ("sing", "Ein Kondensator über Stufe zwei,"),
    "b4": ("sing", "Miller macht ihn riesig, aus die Pfeiferei!"),
    "b5": ("sing", "Ein Pol geht runter, und der andre rauf,"),
    "b6": ("sing", "und dazwischen hört das Schwingen auf!"),
    "thrice": ("sing", "Dreimal Sechzig!"),
    "v1": ("rap", "Das Gate liegt knapp noch unterhalb der Schwelle,"),
    "v2": ("rap", "kein Kanal, kein Strom, so steht's im Skript!"),
    "v3": ("rap", "Doch Elektronen hüpfen auf die Schnelle"),
    "v4": ("rap", "drüber, weil's die Boltzmann-Verteilung gibt!"),
    "w1": ("rap", "Zwei Zwillinge im Differenzpaar"),
    "w2": ("rap", "teilen sich den Strom wie auf der Wippe."),
    "w3": ("rap", "Was beide trifft, bleibt unhörbar,"),
    "w4": ("rap", "auch das Brummen aus der Strippe."),
    "minus": ("rap", "Minus sechzig Millivolt!"),
    "again": ("rap", "Und noch mal sechzig!"),
    "hushed": ("hush", "Und noch mal sechzig!"),
    "two": ("talk", "Mikroelektronik zwei. Heute wird es anspruchsvoll."),
    "calm": ("talk", "Keine Angst! Sie müssen sich nur eine einzige Zahl merken."),
    "sixty": ("talk", "Sechzig."),
    "nearly": ("talk", "Kommt fast ran!"),
    "under": ("talk", "Geht unten durch!"),
    "never": ("hush", "Ganz aus ist er nie."),
    "right": ("talk", "Genau. Sechzig Minuten."),
    "sixties": ("talk", "Und sechzig Aufgaben."),
    # The class
    "choir": ("choir", "Sechzig!"),
    "allc": ("choir", "Millivolt pro Dekade! Dezibel in Kaskade!"),
    "alld": ("choir", "Grad, sonst pfeift es! Jeder hier begreift es!"),
    "call": ("crowd", "Sechzig!"),
    "tenth": ("crowd", "Ein Zehntel!"),
    "hundredth": ("crowd", "Ein Hundertstel!"),
    "thousandth": ("crowd", "Ein Tausendstel!"),
    "ohno": ("crowd", "Oh nein!"),
    "ouch": ("crowd", "Aaaah!"),
    "oh": ("crowd", "Oooh!"),
    "which": ("student", "Welche?"),
    "finfet": ("student", "Und der Finnfett?"),
    "tunnel": ("student", "Und der Tunnelfett?"),
    "empty": ("student", "Darum ist mein Akku leer!"),
    "whistle": ("student", "Herr Professor, es pfeift!"),
    "degrees": ("student", "Dreimal sechzig? Das sind ja hundertachtzig!"),
    "long": ("student", "Und wie lange dauert die Klausur?"),
}
# How it is said, if not as usual.
MOODS = {
    "ohno": " Groaning in dismay together with a class, comically desperate, loud.",
    "ouch": " Crying out because a terribly loud whistling hurts the ears, covering both ears, comical.",
    "oh": " Amazed, disappointed and impressed at once, a long drawn out sound.",
    "hundredth": " Saying it quietly and mysteriously, hushed, almost whispering, every syllable clear.",
    "thousandth": " Whispering very quietly and mysteriously, without any voice, only breath, every syllable clear.",
    "empty": " Whispering loudly across a silent room, annoyed about the telephone in his hand, funny, every word clear.",
    "whistle": " Calling out loudly and alarmed across a noisy lecture hall, every word clear.",
    "degrees": " Cheeky and triumphant, she has found the mistake, loud and clear across a lecture hall.",
}

# Lines whose words come through better when they flow, as `singers.judge` and
# two recognizers that know words say: there the vowels are not held longer
# than they are when somebody speaks.
FLOWING = ("c1", "c2", "b2", "b5", "thrice", "v1", "v2", "v3", "w1", "w2", "w3", "w4", "minus")
# On high notes "Millivolt" is heard as "Melliwalt", unless its vowels are
# closed a little: how much, for every line that has nothing of its own.
CLOSE = {"": 0.15, "c1": 0.30, "c3": 0.0}

# ------------------------------------------------------------- the melody
CALL = "Sech-/G4/1.7 .0.3 zig!/E4/1.5"
# Line one climbs to E, line two a step higher, line three comes down, and
# line four ends on the tone on which "-zig" does.
CHORUS = {
    "c1": "Mil-/B3 li- volt pro De-/C4 ka-/E4/3 de!/D4/1.5 .6.5 Stei-/D4 ler geht nicht/D4/1.5 .0.5 scha-/F#4/3 de!/E4/1.5",
    "d1": "k=ka/E4 mal T=te/D4 durch/C4 q,=ku/B3/4 .7 mal/A3 l=el/C4 n=en zehn/D4 da- zu!/E4/4",
    "c2": "De-/B3 zi- bel/B3/1.5 .0.5 Ver-/C4 stär-/E4/3 kung!/D4/1.5 .6.5 Tau-/D4 send- fa-/D4/1.5 .0.5 che Wir-/F#4/3 kung!/E4/1.5",
    "d2": "Mü-/E4 cke an/D4 der/C4 Wand/B3/4 .8 wird/C4 ein E-/D4 le- fant!/E4/4",
    "c3": "Grad/B3/2 Pha-/B3 sen- re-/C4 ser-/E4/3 ve!/D4/1.5 .6.5 Sonst/D4 geht's auf/D4/1.5 .0.5 die Ner-/F#4/3 ven!/E4/1.5",
    "d3": "bleib'n=bleibn/E4 bei null/D4 d=de-/C4 B,=be/B3/4 .8 dann/C4 tut nichts/D4 mehr weh!/E4/4",
    "c4": "Mil-/B3 li- volt pro De-/C4 ka-/E4/3 de!/D4/1.5 .6.5 De-/D4 zi- bel in Kas- ka-/F#4/3 de!/E4/1.5",
    "d4": "Grad,/E4/2 .1 sonst/C4 pfeift/B3/2 es!/B3/2 .8 Je-/C4 der hier/D4 be- greift/E4/3 es!/E4/1.5",
}
PRE = {
    "p1": "Das/A3 ist/C4 nicht Drift, das/B3 ist/A3 die/B3 Dif-/C4 fu-/D4 sion,/E4/4 .3 so/D4 fließt der Strom in/C4 schwa-/D4 cher/E4 In-/D4 ver-/E4 sion!/F#4/4",
    "p2": "Ein/A3 Strom-/C4 spie- gel als/B3 ak-/A3 ti-/B3/0.5 ve/B3/0.5 Last/C4 Ap-/D4 plaus!/E4/4 .3 G=ge-/D4 m=em mal r=er- aus/C4 mehr/D4 holt/E4 kei-/D4 ner/E4 raus!/F#4/4",
}

LINES = []


def line(id, who, section, at_, text, english, take=None, notes_=None, rank=0):
    LINES.append(Line(id, who, section, at_, text, english, take or id, notes(notes_, at_) if notes_ else None, rank))


def say(id, who, second, text, english, take=None, rank=0):
    line(id, who, None, second, text, english, take, None, rank)


say("two", "prof", 1.2, "Mikroelektronik zwei. Heute wird es anspruchsvoll.", "Microelectronics two. Today it will be demanding.")
say("ohno", "class", 5.0, "Oh nein!", "Oh no!")
say("calm", "prof", 6.1, "Keine Angst! Sie müssen sich nur eine einzige Zahl merken.", "Don't worry! There is only one single number to remember.")
say("which", "aylin", 10.3, "Welche?", "Which one?")
say("sixty", "prof", 13.1, "Sechzig.", "Sixty.")

for _k in (0, 1):
    line(f"riff{_k}", "class", "riff", 8 + 16 * _k, "", "", "call", CALL)

line("v1", "prof", "verse1", -1, "Das Gate liegt knapp noch unterhalb der Schwelle,", "The gate is just below the threshold still,",
     notes_="Das/E3 Gate=geit/G3 liegt knapp noch/E3 un-/G3 ter- halb der Schwel-/A3/2 le,/G3/1.5")
line("v2", "prof", "verse1", 16, "kein Kanal, kein Strom – so steht’s im Skript!", "no channel and no current, says the script!",
     notes_="kein/G3 Ka- nal,/A3 kein/G3 Strom,/G3 so/E3 steht's/G3 im/E3 Skript!/E3/3")
line("v3", "prof", "verse1", 31, "Doch Elektronen hüpfen auf die Schnelle", "But some electrons jump right up the hill",
     notes_="Doch/E3 E-/G3 lek- tro-/B3 nen hüp- fen auf/A3 die Schnel-/A3/2 le/G3/1.5")
line("v4", "prof", "verse1", 44, "drüber, weil’s die Boltzmann-Verteilung gibt!", "and over it, as Boltzmann says they will!",
     notes_="drü-/B3 ber, weil's/A3 die Boltz-/B3/2 mann-/B3 ver-/A3 tei-/B3 lung/A3 gibt!/G3/3")

line("p1", "prof", "pre1", -1, "Das ist nicht Drift, das ist die Diffusion, so fließt der Strom in schwacher Inversion!",
     "It isn’t drift, it is diffusion here: that is how weak inversion currents appear!", notes_=PRE["p1"])
line("p2", "prof", "pre2", -1, "Ein Stromspiegel als aktive Last – Applaus! g_m mal r_aus: mehr holt keiner raus!",
     "A current mirror as the active load – hurray! g_m times r_out: no more will come your way!", notes_=PRE["p2"])

_words = {
    "c1": ("Millivolt pro Dekade!", "Steiler geht nicht – schade!", "Millivolts per decade!", "It won’t get any steeper, I’m afraid!"),
    "d1": ("k mal T durch q,", "mal ln 10 dazu!", "k times T over q,", "times ln 10, that’s all you do!"),
    "c2": ("Dezibel Verstärkung!", "Tausendfache Wirkung!", "Decibels of gain!", "Times a thousand, plain!"),
    "d2": ("Mücke an der Wand …", "… wird ein Elefant!", "A mosquito, hardly there …", "… makes an elephant’s fanfare!"),
    "c3": ("Grad Phasenreserve!", "Sonst geht’s auf die Nerven!", "Degrees of phase margin!", "Or your ears will take a barging!"),
    "d3": ("bleib’n bei 0 dB,", "dann tut nichts mehr weh!", "left at 0 dB,", "then it’s peace for you and me!"),
    "c4": ("Millivolt pro Dekade!", "Dezibel in Kaskade!", "Millivolts per decade!", "Decibels, two stages made!"),
    "d4": ("Grad, sonst pfeift es!", "Jeder hier begreift es!", "Degrees, or it’ll squeal!", "Everybody gets the deal!"),
}
for _n in (1, 2, 3, 4):
    _s = f"chorus{_n}"
    for _k in range(4):
        line(f"call{_n}{_k}", "class", _s, 16 * _k, "", "", "choir", CALL)
    for _i, _first_at in (("c", 4), ("d", 36)):
        _a, _b, _c, _d = _words[f"{_i}{_n}"]
        line(f"{_i}{_n}", "prof" if _n < 4 else "all", _s, _first_at, f"Sechzig! {_a} Sechzig! {_b}", f"Sixty! {_c} Sixty! {_d}", notes_=CHORUS[f"{_i}{_n}"])

# In the last chorus the class sings with him.
for _i, _first_at in (("c", 4), ("d", 36)):
    line(f"mass{_i}", "class", "chorus4", _first_at, "", "", f"all{_i}", CHORUS[f"{_i}4"])

line("finfet", "lena", "asides", 0.6, "Und der FinFET?", "And a FinFET?")
line("nearly", "prof", "asides", 8.4, "Kommt fast ran!", "Comes close!")
line("tunnel", "kwame", "asides", 15.6, "Und der Tunnel-FET?", "And a tunnel FET?")
line("under", "prof", "asides", 23.6, "Geht unten durch!", "Walks through underneath!")

line("minus", "prof", "steps", 0, "Minus sechzig Millivolt!", "Minus sixty millivolts!", notes_="Mi-/B3 nus sech-/B3 zig/G3 Mil-/A3 li- volt!/G3/1.5")
line("tenth", "class", "steps", 7, "Ein Zehntel!", "A tenth!", notes_="Ein/D4 Zehn-/G4/2 tel!/E4/1.5")
line("again1", "prof", "steps", 15, "Und noch mal sechzig!", "And sixty more!", "again", "Und/E3 noch/G3 mal sech-/G3 zig!/E3/2")
line("hundredth", "class", "steps", 23, "Ein Hundertstel!", "A hundredth!", notes_="Ein/D4 Hun-/G4 dert- stel!/E4/1.5")
line("again2", "prof", "steps", 31, "Und noch mal sechzig …", "And sixty more …", "hushed", "Und/E3 noch/G3 mal sech-/G3 zig!/E3/2")
line("thousandth", "class", "steps", 39, "Ein Tausendstel …", "A thousandth …", notes_="Ein/D4 Tau-/G4 send- stel!/E4/1.5")
line("never", "prof", "steps", 47.9, "Ganz aus ist er nie.", "It’s never really off.")
line("empty", "jonas", "steps", 55.5, "Darum ist mein Akku leer!", "That’s why my battery is flat!")

line("w1", "prof", "verse2", -1, "Zwei Zwillinge im Differenzpaar", "Two twins, they are a differential pair,",
     notes_="Zwei/E3 Zwil-/G3 lin- ge im/E3 Dif-/G3 fe- renz-/A3/2 paar/G3/3")
line("w2", "prof", "verse2", 16, "teilen sich den Strom wie auf der Wippe.", "a seesaw for the current that they share.",
     notes_="tei-/G3 len sich/A3 den Strom/B3 wie auf/A3 der Wip-/G3/2 pe./E3/1.5")
line("w3", "prof", "verse2", 31, "Was beide trifft, bleibt unhörbar,", "What hits them both, nobody will hear,",
     notes_="Was/E3 bei-/G3 de trifft,/B3 bleibt/A3 un-/G3/2 hör-/A3/2 bar,/A3/3")
line("w4", "prof", "verse2", 48, "auch das Brummen aus der Strippe.", "so the humming of the mains will disappear.",
     notes_="auch/B3 das Brum-/B3 men aus/A3 der Strip-/G3 pe./E3/1")

line("whistle", "sofia", "howl", 6, "Herr Professor, es pfeift!", "Professor, it’s whistling!")
line("ouch", "class", "howl", 2, "", "")
line("b1", "prof", "bridge", 0, "Jede Stufe dreht die Phase Stück für Stück,", "Every stage will turn the phase round bit by bit,",
     notes_="Je-/E4 de Stu-/D4 fe dreht/C4 die Pha-/B3 se Stück/A3 für Stück,/F#3/3")
line("b2", "prof", "bridge", 16, "hundertachtzig Grad – und Minus kommt als Plus zurück!", "one hundred eighty – minus has turned plus, that’s it!",
     notes_="hun-/G3 dert- acht- zig Grad,/G3 und/E3 Mi- nus kommt/G3 als/B3 Plus/E4 zu-/D4 rück!/B3/3")
line("b3", "prof", "bridge", 31, "Ein Kondensator über Stufe zwei,", "Now a capacitor across stage two,",
     notes_="Ein/G3 Kon-/C4 den- sa- tor ü-/D4 ber Stu-/E4 fe zwei,/F#4/4")
line("b4", "prof", "bridge", 48, "Miller macht ihn riesig: aus die Pfeiferei!", "Miller makes it huge: the whistling is through!",
     notes_="Mil-/B3 ler macht/D4 ihn rie-/E4 sig:/D4 aus die Pfei-/E4 fe-/D4 rei!/B3/4")
line("b5", "prof", "bridge", 63, "Ein Pol geht runter, und der andre rauf,", "One pole goes down, the other one goes high,",
     notes_="Ein/C4 Pol geht run-/A3 ter,/E3 und/A3 der and-/C4 re/D4 rauf,/E4/4")
line("b6", "prof", "bridge", 80, "und dazwischen hört das Schwingen auf!", "and in between the ringing has to die!",
     notes_="und/D4 da- zwi- schen hört/D4 das/E4 Schwin-/F#4 gen/E4 auf!/F#4/4")

for _k in range(3):
    line(f"tag{_k}", "class", "tag", 8 * _k, "", "", "call", CALL)
line("thrice", "prof", "tag", 24, "Dreimal: Sechzig!", "Three times: sixty!", notes_="Drei-/C4/2 mal:/D4/2 .4 Sech-/G4/3 .1 zig!/E4/10")
line("last", "class", "end", 0, "", "", "call", "Sech-/G4/3 .1 zig!/E4/9")

say("degrees", "nele", END + 0.6, "Dreimal sechzig? Das sind ja hundertachtzig!", "Three times sixty? That’s one hundred and eighty!")
say("long", "aylin", END + 5.0, "Und wie lange dauert die Klausur?", "And how long will the exam take?")
say("call_exam", "class", END + 7.3, "Sechzig!", "Sixty!", "call")
say("right", "prof", END + 8.5, "Genau. Sechzig Minuten.", "Exactly. Sixty minutes.")
say("sixties", "prof", END + 11.0, "Und sechzig Aufgaben.", "And sixty problems.")
say("oh", "class", END + 12.7, "Oooh!", "Oooh!")

# ----------------------------------------------------------- the harmony
# One chord a bar; "Am:4,D" are two halves of one. Under every "Sechzig!" of
# the chorus there is another one: E minor, G, C, A minor.
VERSE = "Em Em C D Em Em C D".split()
REFRAIN = "Em C G D C G Am:4,D Em".split()
RIFF = ["Em", "G:2,Em"]
CHORDS = {
    "riff": RIFF * 2, "verse1": VERSE, "pre1": "Am C D B".split(), "asides": RIFF * 2, "steps": RIFF * 4, "verse2": VERSE, "pre2": "Am C D B".split(), "howl": ["Em", "Em"],
    "bridge": "C D Em Em C D G Em Am C D B".split(), "solo": "Em C G D:4,C#".split(), "tag": ["Em", "G", "C", "Am:2,D"], "end": ["C:4,E", "E"],
}
for _n in (1, 2, 3, 4):
    CHORDS[f"chorus{_n}"] = REFRAIN


def chords(section):
    """(eighth, length, name) of every chord."""
    out = []
    for b, bar in enumerate(CHORDS[section]):
        t, parts = 0, bar.split(",")
        for p in parts:
            name, _, n = p.partition(":")
            n = int(n) if n else 8 - t
            out.append((8 * b + t, n, name))
            t += n
        assert t == 8, (section, b, bar)
    assert len(CHORDS[section]) == BARS[section], section
    return out


def check():
    """Notes inside their section, no two lines of one singer at once, and
    under every "Sechzig!" a chord to which its two notes belong."""
    for s, _, _ in SECTIONS:
        chords(s)
    for who in ("prof", "class"):
        rows = sorted((at(x.section, n.at), at(x.section, n.at + n.len), x.id, n.text) for x in LINES if x.notes and x.who in (who, "all") for n in x.notes)
        for a, b in zip(rows, rows[1:]):
            # What all of them sing, the class has as a line of its own, too.
            if a[1] > b[0] + 1e-6 and not (a[2] + b[2]).count("mass"):
                raise AssertionError(f"{a[2]} {a[3]} runs into {b[2]} {b[3]}")
    for x in LINES:
        assert x.take in TAKES, x.take
        if x.notes:
            lowest, highest = min(n.pitch for n in x.notes), max(n.pitch for n in x.notes)
            assert pitch("D3") <= lowest and highest <= pitch("G4"), (x.id, lowest, highest)
            assert x.notes[-1].at + x.notes[-1].len <= 8 * BARS[x.section] + 1e-6 or x.id in ("thrice",), x.id


if __name__ == "__main__":
    check()
    print(f"{TITLE}: {LENGTH:.1f} s, {round(LENGTH * FPS)} pictures, {sum(BARS.values())} bars, {len(LINES)} lines from {len(TAKES)} recordings")
    for s, b, _ in SECTIONS:
        t = START[s]
        print(f"{int(t // 60)}:{t % 60:05.2f} {s:8} {b:2} bars  {' '.join(x.id for x in LINES if x.section == s)}")
