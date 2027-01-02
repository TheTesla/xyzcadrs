# Kehrt sich um

*Turns around.* A lecture on the bipolar transistor as a song: three minutes
for electric guitar, professor and class, in German, with German and English
subtitles. All of it exists for one sentence that nobody is to forget before
the exam:

> Zwischen aktiv normal und Sättigung
> kehrt sich die Basis-Kollektor-Spannung um!
>
> *From forward active to saturation the base-collector voltage turns around!*

## What is taught

| npn transistor | forward active (*aktiv normal*) | the edge | saturation (*Sättigung*) |
|---|---|---|---|
| base-emitter diode | conducts | conducts | conducts |
| base-collector diode | blocks | | conducts, too |
| *U*<sub>BC</sub> = *U*<sub>BE</sub> − *U*<sub>CE</sub> | **< 0** | **= 0** | **> 0** |
| *U*<sub>CE</sub> at 5 V and 1 kΩ | 3 V, for example | 0.7 V | 0.1 V |
| it is good for | amplifying | | switching, and rock music |

And the trap at the end: with a MOSFET, *saturation* is the name of the region
that amplifies.

The song is made of what it tells:

- **The second line is the first one turned around.** Where the melody of
  "Zwischen aktiv normal und Sättigung" goes up, that of "kehrt sich die
  Basis-Kollektor-Spannung um" goes down, and lands where it started.
- **The tone of the key is zero volts.** In "erst minus, dann null, dann plus"
  the professor sings a note below it, the tone itself, and one above.
- **The guitar really goes through two transistors** (`band.py`). Verses are
  played softly, both stay in the forward active region, the sound is clean.
  In the chorus each of them saturates once in every period. The flat tops
  that it cuts are the distortion.

## How it is made

There is no modelled mesh, no recorded instrument and no recorded voice.

- **One transistor for everything** (`transistor.py`): the equations of Ebers
  and Moll, a collector resistor, 5 V. They draw the curves on the blackboard,
  move the operating point along the load line, turn the needle of the
  amplifier, show the two voltages on the displays, and distort the guitar.
- **One curve tells the story** (`score.py`): the base current over the time of
  the song. Arrow, light, resistor, oscilloscope and the electrons in the base
  follow it. Blue is minus, red is plus.
- **The band** (`band.py`) is calculated: strings that are plucked, a pickup, the
  two transistor stages, a cabinet, bass and drums.
- **Professor and class cannot sing** (`singers.py`), and none of them exists.
  Qwen3-TTS invents the voices from a description and speaks the words. A
  recogniser finds every letter in the recording; each vowel is moved to its
  note and held as long as the note, the consonants stay as they are, and the
  vocoder WORLD puts the melody in the place of the speech melody. Then the
  recogniser listens again, and the takes that it still understands are used.
  The mix (`mix.py`) lets the guitars step back where consonants live.
- **Inside of the transistor** (`inside.py`) the ground is as high as the energy
  that an electron needs to be there. In the forward active region the collector
  is a slide; in saturation it is flat, and the base fills up, first to the
  knees of the professor and then to his belly.
- **Renderer, puppets and stage** are those of [the puppet film](../eight/README.md);
  new are the hall, the professor, his guitar, and a class of twelve
  (`hall.py`, `people.py`). Both hands are measured on the guitar: the left one
  is at the fret that is heard, and a lamp in the neck shows it. 144 beats a
  minute are ten pictures a beat, so nobody is ever beside the beat.

## Build it

It needs what the puppet film needs, without the sound font, and for the
letters a wav2vec2 model for German that writes characters (`CTC` is its
folder). Commands run in this folder; the renderer is built in `../eight`.

```console
$ (cd ../eight && cargo build --profile quick)
$ export EIGHT=$PWD/../eight/target/quick/eight OIDN=.../libOpenImageDenoise.so
$ export FONTS=$PWD/fonts WORK=$PWD/sing/work CTC=$PWD/wav2vec2
$ python transistor.py                          # when does the voltage turn around?
$ python song.py                                # the plan of the song
$ python band.py sing/band
$ python singers.py cast sing                   # then choose three voices for sing/voice
$ python singers.py record sing && python singers.py letters sing
$ python singers.py sing sing && python singers.py judge sing
$ python vocals.py sing && python mix.py sing   # sing/song.wav, sing/film.wav
$ python check.py                               # does everybody move like a person?
$ python cut.py draw look --size=640x360 --spp=2 --every=6    # a first look
$ python cut.py draw parts --size=1920x1080
$ python cut.py finish parts sing/film.wav film.mp4
```

Without any recording the film can be staged all the same, mouths closed:

```console
$ python film.py list                           # all shots and their times
$ python film.py stills look.bin c1_arrow && $EIGHT still look.bin look.png
```
