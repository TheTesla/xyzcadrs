# Um acht gehen die Lichter aus

*The lights go out at eight.* A puppet film of nine and a half minutes, in
German, with German and English subtitles.

Herbert Brömmel, retired from the railways, hears everything through his wall
and understands nothing. On one side lives Ruth Blum, 81, who is Jewish and
repairs motorcycles; above him live Tom and Emil with their daughter Mia, who
is six and at times a dinosaur. They are up to something. Brömmel writes it
all down, as a detective has to, and sends it to friends he has never met.
His world is black and white; the colors wait on the other side of the door.

The film makes fun of a conspiracy theory, never of the people it is about.
They need not be nice to have a right to live there, and one of them says so.

## What is true

People and plot are invented. This is not: in December 1993 somebody in
Billings, Montana, threw a stone through the window of a child's bedroom
because a menorah could be seen in it. The Billings Gazette printed a menorah
to cut out, and thousands of neighbors who were not Jewish put it in their
windows ([Daily Montanan](https://dailymontanan.com/2023/12/12/the-christmas-menorahs-story-of-love-and-courage-republished-on-30th-anniversary-of-antisemitism-in-billings/),
[Facing History](https://www.facinghistory.org/resource-library/not-our-town)).

The eight windows of the house take the colors of the first rainbow flag,
sewn in San Francisco in 1978
([GLBT Historical Society](https://glbthistory.org/rainbow-flag)): hot pink,
red, orange, yellow, green, turquoise, indigo, violet. A candlestick for
Hanukkah has eight lights, too, and a ninth one that lights the others.

Whoever needs help in Germany: [verband-brg.de](https://verband-brg.de)
(counselling after right-wing, racist, antisemitic and anti-queer violence),
[report-antisemitism.de](https://report-antisemitism.de), 116 006 (victims'
helpline of the Weisser Ring), 110 (police).

## How it is made

There is no modelled mesh, no recorded noise and no recorded voice. Only the
instruments of the music come from a sound font.

- **Everything to be seen is a distance field.** Egg shapes, limbs, boxes and
  cones, melted into each other (`src/things.rs`), and materials with yarn,
  wood grain and frost (`src/paint.rs`). A path tracer follows the light
  through them (`src/draw.rs`), with paper lanterns, candles, fog and a lens.
  It belongs to the example; the library draws its videos from meshes. What
  noise is left goes through [Open Image Denoise](https://www.openimagedenoise.org).
- **The puppets** (`puppets.py`) have bones, hands that reach for a point and
  feet that stay where they stand. Like puppets that somebody moves by hand
  they change their pose twelve times a second; only the camera moves at 24.
  `check.py` looks at every pose of the film: knees that bend backwards, feet
  that slide, hands that do not arrive, heads that turn too fast, people who
  stand between the camera and somebody who speaks.
- **Black and white is a place.** Each thing knows in whose world it is, and
  light carries it: behind Brömmel's door the colors begin
  (`Picture.color` in `kit.py`).
- **The voices** (`voices.py`) belong to nobody: Qwen3-TTS invents them from a
  description. A speech recogniser checks the words, a second network
  whether it is still the same person, and the resonances of the recording
  move the lips.
- **The noises** (`noises.py`) are formulas, from the footstep in the snow to
  the purring of the cat. In the mix (`sound.py`) they and the music step back
  as far as each line needs to be understood.
- **The music** (`music.py`) is made of one tune of eight notes, one for each
  window. As long as Brömmel's window is dark, the eighth note is missing.
- **`script.py` is the screenplay.** Lines and pauses are written there once;
  picture, mouths, noises, music, notes and subtitles take their time from it.

## Build it

Needs ffmpeg, Rust, Python with numpy, scipy, numba and Pillow, the library of
Open Image Denoise, FluidSynth with the sound font FluidR3, the packages
qwen-tts, sherpa-onnx and praat-parselmouth for the voices, and some fonts from
[Google Fonts](https://fonts.google.com) (their names are in `maps.py` and
`titles.py`).

```console
$ cargo build --profile quick
$ export WORK=$PWD/work FONTS=$PWD/fonts OIDN=.../libOpenImageDenoise.so
$ python film.py photos                         # what hangs on Brömmel's board
$ python voices.py cast say                     # then choose: voices.py judge say
$ python voices.py speak say && python voices.py choose say
$ python music.py music && python sound.py music sound.wav
$ python check.py                               # does everybody move like a person?
$ python cut.py draw look --size=640x360 --spp=2 --every=6    # a first look
$ python cut.py draw parts --size=1280x720
$ python cut.py finish parts sound.wav film.mp4
```

Without recordings the film assumes how long each line will take, so scenes
can be staged before anybody has spoken:

```console
$ python film.py list                           # all shots and their times
$ python film.py stills look.bin party && target/quick/eight still look.bin look.png
```

## Show it

`youtube/` holds thumbnails, title, description, subtitles and settings for an
upload. The puppets pose for the thumbnails (`poster.py`), closer to the camera
than in any picture of the film:

```console
$ python poster.py look.jpg wall                 # or: cake, house
```
