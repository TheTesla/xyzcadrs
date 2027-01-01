# f(x, y, z, t)

A music video of 84 seconds. Everything in it is a function: the shapes, the
camera, the lights and the sound. The film is made without image files,
recorded sounds and keyframes.

| Beats | Scene | File |
|---|---|---|
| 0–64 | a ball turns into other shapes and at last into a fractal | `stage.rs` |
| 64–96 | a flight through an endless structure that changes on the way | `flight.rs` |
| 96–128 | the movement of a watch, running, and taken apart | `watch.rs` |
| 128–168 | foil balloons on a stage of moving columns | `word.rs`, `letters.py` |
| 168–180 | the name | `overlay.py` |

## How it is made

- **Scenes 1 to 3 have no mesh.** `march.rs` follows a ray of light through a
  distance field `f(x, y, z, t)` until it hits zero. Sixteen rays at a time
  (`simd.rs`), each with its own moment, place on the lens and point of the
  lamps: this gives motion blur, depth of field and soft shadows. This
  renderer is part of the example only; the library draws its videos from
  meshes.
- **The balloons** are strokes as a distance field, meshed by xyzcadrs and
  blown up by Blender's cloth solver (`xyzcadrs.physics.inflate`). Their
  triangles and the fields meet in the same ray (`mesh.rs`, `foil.rs`).
- **The watch runs.** Each wheel turns as fast as its number of teeth asks for,
  a test checks that they mesh, and the ticks are heard at the beats at which
  the escape wheel moves.
- **The music** comes out of `music.py`: drums, strings, voices of the
  synthesizer, room and echo, computed sample by sample.
- **No strobe.** More than three flashes in a second can cause seizures, and
  bright things fly past quickly here. `calm.py` counts them at every place of
  the picture after WCAG 2.3.1 and softly dims the weakest ones, so that no
  place flashes more often than that.
- **`script.py` keeps the time.** What is typed and when is written there
  once; picture, text and sound read it.

## Build it

Needs ffmpeg with x264, Python with numpy, scipy, numba and Pillow, the font
JetBrains Mono, and `bpy` 5 for the balloons. A processor with AVX-512 is
much faster; others work too.

```console
$ python letters.py letters                 # balloons, needs bpy
$ cargo build --release
$ export LETTERS=$PWD/letters
$ target/release/demo sheet look.png 30 70 100 140    # single pictures at beats
$ target/release/demo film parts --size=1920x1080 --spp=16 --error=0.015
$ python music.py sound.wav
$ python overlay.py parts sound.wav demo.mp4
```

`demo film` writes segments of two seconds and keeps those that are there, so
it can be stopped and started again. For a quick look take
`--size=640x360 --spp=4 --fps=30`.

## Show it

`youtube/` holds thumbnails, title, description and settings for an upload.
`poster.py` renders the thumbnails; `--eye`, `--aim` and `--fov` of
`demo sheet` let the camera stand somewhere else than in the film.

```console
$ python poster.py look.jpg watch                # or: gold, word
```
