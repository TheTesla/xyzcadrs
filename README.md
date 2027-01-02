# xyzcadrs — functional/implicit CAD in Rust

[![CI](https://github.com/TheTesla/xyzcadrs/actions/workflows/ci.yml/badge.svg)](https://github.com/TheTesla/xyzcadrs/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0--or--later-blue.svg)](LICENSE)

A Rust port of [xyzcad](https://github.com/TheTesla/xyzcad) — an easy-to-use
CAD system that turns a **function of space** into a watertight,
3D-printable mesh.

Describe your part as a plain Rust function `f(x, y, z) -> material`
(`0` = air, `1..=255` = material id) and the renderer produces the
isosurface mesh: a flood fill walks the whole surface, a 256-entry
marching-cubes lookup table polygonises it, and every cut point is refined
onto the exact surface by bisection. No JIT warm-up, no build-time code
generation — the field is just a closure.

![Threaded rod rendered from a sine-thread field](docs/images/threaded_rod.png)

## Features

- **Fields as closures** — boolean or multi-material; booleans, SDFs,
  CSG-by-hand (intersection/subtraction in the function body), helical
  threads, anything expressible as `fn([f64; 3]) -> u8`.
- **Watertight STL export** — binary STL with computed facet normals.
  The test suite verifies watertightness, analytic volume (sphere: within
  0.1 %) and bounding boxes for every example.
- **Multi-material OBJ export** — one `usemtl` group per material id and a
  companion MTL file with per-material colors (using the standard `Kd`
  statement — the Python original emitted the non-standard `Kb`, which most
  viewers ignore).
- **Behaviour parity with the Python original** — the raster semantics,
  corner conventions, lookup table and repair mechanism are ported 1:1 and
  pinned by tests against reference counters measured on the original.
- **Fast** — ~4–5× faster than the warm numba renderer, and ~200× faster
  than a cold start (no compilation step). Cut-point refinement and
  per-material meshing are parallelised with rayon.
- **Merging of flat faces** (optional) — coplanar polygons become a few large
  triangles before the file is written; the mesh stays watertight.
- **Video rendering** — animate a field over time; camera and light sources
  are functions of time as well. Frames are computed in parallel and no
  STL/OBJ is written.
- **Built-in mesh validation** — STL reader + watertightness/volume/bbox
  statistics, exposed as `xyzcadrs validate <file>`.

## Installation

### From PyPI (recommended)

```console
pip install xyzcadrs
```

Requires Python 3.9–3.13 (3.14 is not supported by the compiler backend
yet) and a platform with prebuilt wheels (Linux x86-64, macOS, Windows —
otherwise pip compiles from source, which needs Rust).

### Existing programs keep working unchanged

The wheel ships a compatibility layer under the original import name:

```python
from xyzcad import render                      # unchanged imports
render.renderAndSave(fun, fn, res, partpl)     # unchanged call
```

`xyzcad.render.renderAndSave` and `xyzcad.render.mesh_surface_function`
have the same signatures as the original and produce bit-identical meshes —
the Rust renderer runs underneath. Do **not** install the original xyzcad
into the same environment (both provide the `xyzcad` import name; the last
installed wins).

### From source

```console
git clone https://github.com/TheTesla/xyzcadrs.git
bash xyzcadrs/tools/install_python_binding.sh   # creates venv + self-test
```

The script picks a compatible Python automatically, bootstraps Rust (only
a build tool, needed once) and verifies the installation with a render.

## Quick start

### As a library

```rust
use xyzcadrs::render_and_save;

fn main() {
    // A solid sphere of radius 10 mm.
    let ball = |p: [f64; 3]| {
        if 100.0 > p[0] * p[0] + p[1] * p[1] + p[2] * p[2] { 1 } else { 0 }
    };

    render_and_save(&ball, "sphere.stl", 0.3).unwrap();
}
```

`render_and_save` picks the export format from the file extension:
`*.stl` writes a binary STL, `*.obj` writes a triangulated OBJ + MTL pair.
It returns the render summary (cube/point/edge/polygon counters) and prints
progress lines like the original.

### As a CLI

```console
$ cargo install --path .          # or: cargo build --release
$ xyzcadrs list                   # built-in example fields
$ xyzcadrs render torus --res 0.3 -o torus.stl
$ xyzcadrs render split-box --res 0.4 -o split_box.obj
$ xyzcadrs validate sphere.stl
file                 sphere.stl
triangles            41816
vertices (welded)    20910
degenerate triangles 0
watertight           true
volume                4186.951 mm3
bbox x               -9.998 .. 9.998
...
```

### Merging flat faces

Marching cubes emits at least one polygon per raster cube, even on perfectly
flat faces. Plane merging removes that surplus before the STL/OBJ is written.
It is off by default; the tolerance (mm) is the largest allowed distance of a
vertex from its plane, `1e-5` is a good value for lossless merging:

```console
$ xyzcadrs render hex-nut --merge-planes -o nut.stl        # tolerance 1e-5
$ xyzcadrs render hex-nut --merge-planes=0.001 -o nut.stl
```

```rust
xyzcadrs::render_and_save_with(&field, "part.stl", 0.2, Some(1e-5))?;
```

```python
xyzcadrs.render_and_save(field, "part.stl", 0.2, merge_tol=1e-5)
```

| Example (default res) | triangles | merged |
| --- | ---: | ---: |
| split-box | 49992 | 88 |
| hex-nut | 57448 | 2796 |
| rounded-box | 37596 | 4684 |
| threaded-rod | 156108 | 138380 |
| sphere | 41816 | 41808 |

Only planes are recognised; curved surfaces keep their triangles unless the
tolerance is raised above their deviation from flat.

### Rendering videos

![Hex nut growing layer by layer](docs/images/printed_nut.gif)

Three stateless functions of time describe an animation: the field gets the
point in time as an additional parameter, a second function returns the
camera position and orientation, a third one the light sources. The meshes
stay in memory, no STL or OBJ is written.

```rust
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

// frame.time = seconds, frame.index = frame number
let field = |p: [f64; 3], frame: Frame| {
    let r = 5.0 + frame.time;
    u8::from(p[0] * p[0] + p[1] * p[1] + p[2] * p[2] < r * r)
};
let camera = |frame: Frame| Camera::orbit([0.0; 3], 50.0, 36.0 * frame.time, 25.0);
let lights = |_: Frame| vec![
    Light::ambient(0.2),
    Light::directional([-1.0, -0.5, -1.0], 0.8),
];
let options = VideoOptions { frames: 100, fps: 25.0, res: 0.3, ..Default::default() };
render_video(&field, &camera, &lights, "ball.mp4", &options)?;
```

```python
from numba import njit
from xyzcadrs import Camera, Light, render_video

@njit
def field(p, t):                      # t in seconds
    x, y, z = p[:3]
    return 1 if x*x + y*y + z*z < (5.0 + t)**2 else 0

def camera(t):
    return Camera.orbit((0, 0, 0), 50, azimuth=36*t, elevation=25)

def lights(t):
    return [Light.ambient(0.2), Light.directional((-1, -0.5, -1), 0.8)]

render_video(field, "ball.mp4", 0.3, camera, lights, duration=4, fps=25)
```

With `time_unit="frames"` the Python functions receive the frame number
instead of seconds. The CLI renders the animated built-in examples:

```console
$ xyzcadrs video printed-nut -o nut.mp4
$ xyzcadrs video ripple-torus --size 640x480 -o torus.gif
```

- **Formats:** `.mp4`, `.mov`, `.mkv`, `.webm` and `.gif` need the program
  [ffmpeg](https://ffmpeg.org) in the `PATH`. A pattern such as
  `frame_%04d.png` writes single images without it.
- **Camera:** `Camera::look_at(position, target)`,
  `looking_along(position, direction)` or `orbit(target, distance, azimuth,
  elevation)`; field of view and up direction are adjustable.
- **Lights:** ambient, directional and point lights, each with its own color.
  Directional lights can cast shadows (`with_shadow()`, Python:
  `shadow=True`).
- **Look:** `occlusion` darkens folds and corners, `gloss` makes materials
  mirror the sky, `sky` adds a gradient to the background.
- **Scenery:** parts listed in `still` never change and are meshed only once.
- **Speed:** all CPU threads work on different frames. If the origin lies in
  air, set the search volume (`min_val`/`max_val`) to the size of the part:
  the surface is searched anew for every frame.
- **Several parts:** pass a list of fields in Python, or set `parts` in Rust
  and distinguish them by `frame.part`. The parts move independently;
  `examples/engine.rs` assembles an engine from ten of them,
  `examples/film.rs` is a short film with people and animals,
  `examples/tefillin.rs` shows a man putting on tefillin, `examples/boat.rs`
  an inflatable boat being pumped up,
  `examples/santa.rs` a rabbi with a second job in December. Each part can
  have its own resolution (`part_res`, Python: a list as `res`). A function
  that names a point `inside` each part saves the search for its surface.
- **Limitation:** each part is one connected surface. If a part splits during
  the animation, only one of the pieces stays visible.

`render_frame` renders a single image, which is handy to check camera and
lights first.

### Moving fields and inflated cloth in Blender

`xyzcadrs.physics` puts time-dependent fields and Blender's cloth simulation
into one scene. All of them share the time `t` in seconds:

```python
import xyzcadrs.physics as xph

# Meshed anew in every frame: the topology may change.
xph.animate(pump, 0.2, name="Pump")

# One mesh that follows the surface, so it can push the cloth.
xph.animate(jumper, 0.2, name="Jumper", topology="fixed", collide=True)

# Chamber from any closed mesh; the amount of air is a function of t too.
xph.inflate(mattress, air=lambda t: min(0.2 + 0.1 * t, 1.1))
xph.simulate()

# A field that reads the simulation: p[3] is the position of vertex 17.
hose = xph.animate(hose_field, 0.2, name="Hose",
                   watch=lambda: xph.position(mattress, 17))

xph.bake(hose, "hose.abc")          # makes the .blend independent of Python
```

| | `topology="free"` | `topology="fixed"` |
|---|---|---|
| shape may split, merge, open holes | yes | no (raises an error) |
| pushes cloth, motion blur | no | yes |
| computed | when a frame is shown | once, stored as `.pc2` |
| reads the simulation (`watch`) | yes | no |

Cloth pushes back only on what `watch` tells a field; a moving field does not
yield by itself. The complete example is `examples/blender/hybrid.py`.

### Three films without meshes

The folders `examples/demo`, `examples/eight` and `examples/lecture` go one
step further: they follow the light through the formulas themselves, with
renderers of their own that are not part of the library.
[`demo`](examples/demo/README.md) is a music video of 84 seconds: a ball
becomes a fractal, a flight through an endless structure, the running movement
of a watch, and balloons inflated by Blender.
[`eight`](examples/eight/README.md) is a puppet film of ten minutes about a
neighbor who hears everything through the wall and understands nothing.
[`lecture`](examples/lecture/README.md) is a song about the transistor, with a
professor whose electric guitar goes through the very circuit that he draws on
the blackboard.

## Examples

All examples live in `examples/` and render in well under a second
(`cargo run --release --example <name>`).

### Sphere — the canonical xyzcad example

```rust
let sphere = |p: [f64; 3]| {
    if 100.0 > p[0] * p[0] + p[1] * p[1] + p[2] * p[2] { 1 } else { 0 }
};
```

![Sphere](docs/images/sphere.png)

### Rounded box — signed distance field with edge rounding

```rust
// |p| box distance with 3 mm rounding: q = |p| - half + r,
// d = length(max(q, 0)) + min(max(qx, qy, qz), 0) - r
```

![Rounded box](docs/images/rounded_box.png)

### Torus

```rust
let d = (12.0 - (p[0] * p[0] + p[1] * p[1]).sqrt()).powi(2) + p[2] * p[2];
let inside = d < 4.0 * 4.0;
```

![Torus](docs/images/torus.png)

### Threaded rod — a true helical sine thread

The crest radius oscillates with the helix phase `z/pitch - theta/(2*pi)`,
the same construction as fuzzyometry's `fz_thread`:

```rust
let theta = p[1].atan2(p[0]);
let phase = 2.0 * PI * (z / 2.5 - theta / (2.0 * PI));
let inside = radial < 5.8 + 0.6 * phase.sin();
```

![Threaded rod](docs/images/threaded_rod.png)

### Hex nut — boolean composition

Hexagonal prism (16 mm across flats) minus an 8 mm bore, written directly
into the field function:

```rust
let hex = ax <= 8.0 && ay <= 8.0 && az <= 8.0;   // three axis pairs at 60°
let nut = thick && hex && radial >= 4.0;
```

![Hex nut](docs/images/hex_nut.png)

### Two materials — colored OBJ

A box split into material 1 (x < 0) and material 2 (x ≥ 0). Each material
becomes one OBJ group with its own MTL color:

![Two-material split box](docs/images/split_box.png)

## Bindings

The renderer is not limited to Rust — a C ABI layer
([`c-api/`](c-api/)) makes it available from many languages:

- **Python with numba `njit` fields** — write fields exactly like in the
  original xyzcad; the compiled machine code is called directly by the Rust
  renderer (no GIL, no per-point overhead). ~4x faster than the warm numba
  renderer, with no renderer JIT at all. See [`docs/BINDINGS.md`](docs/BINDINGS.md).
- **C** — plain `libxyzcadrs_c` with a function-pointer field API
  ([`c-api/include/xyzcadrs.h`](c-api/include/xyzcadrs.h)).
- **C++** — RAII header with `std::function` fields
  ([`c-api/include/xyzcadrs.hpp`](c-api/include/xyzcadrs.hpp)).
- **Cython** — Python-callable trampoline or zero-overhead `cdef` fields
  ([`bindings/cython/`](bindings/cython/)).
- **Go** — cgo binding with an exported trampoline
  ([`bindings/go/`](bindings/go/)).

Every binding is covered by parity tests against the Python original —
details, build instructions and benchmark numbers in
[`docs/BINDINGS.md`](docs/BINDINGS.md).

## How it works

1. **Seed search** — probe a hierarchically refined grid over
   `[-1000, 1000]³` until two points with different field values are found,
   then converge onto the surface with the original's chaotic-bisection
   walk.
2. **Flood fill** — walk from the seed cube across all faces that carry
   differing corner values, collecting the 8 corner values of every visited
   raster cube (edge length = resolution). Corner values of the entered
   face are reused instead of re-evaluating the field.
3. **Meshing** — deduplicate raster points and edges, find all edges cut by
   the surface (endpoints with different values), refine each cut point
   onto the exact isosurface (24-step bisection, parallelised), and
   polygonise every cube from the triangle lookup table indexed by its
   8-bit corner mask.
4. **Repair** — boundary loops (directed edges whose reversal is missing)
   are chained and closed with extra polygons.
5. **Export** — fan triangulation per polygon; binary STL (all materials
   merged) or grouped, colored OBJ + MTL.

Details, conventions and the parity verification method are documented in
[docs/ALGORITHM.md](docs/ALGORITHM.md).

## Differences from the Python original

| Aspect | xyzcad (Python) | xyzcadrs (Rust) |
| --- | --- | --- |
| Field definition | `numba`-jitted function, 4-tuple input, int-cast return | plain closure `Fn([f64; 3]) -> u8`, no JIT |
| Cold start | ~24 s per new field (numba compilation) | none |
| Warm render speed | baseline | ~4–5× faster (sphere r=10, res 0.3: 0.43 s → 0.11 s) |
| Point values | derived from cube corners (point-reflected corner, nets out to the field value) | field evaluated directly at the point (equivalent output, see docs) |
| OBJ MTL diffuse | `Kb` (non-standard, ignored by most viewers) | `Kd` |
| Empty-field seed search | scans the full hierarchical grid (hangs) | same scan, capped by an evaluation budget (error instead of hang) |
| Determinism | Python set/dict iteration order leaks into repair loops and vertex order | fully deterministic output |
| Repair on degenerate fields | loop decomposition depends on set order | same algorithm, deterministic start order |

Everything else — raster quantization, corner/mask/edge conventions, the
lookup table, single-connected-surface limitation, material group
semantics — is ported exactly and pinned by parity tests.

## Performance

Measured on a 16-thread i7 Alder Lake laptop, sphere r = 10 mm, total wall
time including STL writing:

| Resolution | Python (warm numba) | xyzcadrs (release binary) | Speed-up |
| --- | --- | --- | --- |
| 0.3 mm | 0.423 s | 0.106 s | 4.0× |
| 0.15 mm | 1.942 s | 0.427 s | 4.5× |

The first Python run additionally pays ~24 s of numba compilation per new
field function; the Rust binary has no compilation step at run time.

## Testing

```console
$ cargo test
```

- **Unit tests** — grid quantization, seed search, corner-value semantics,
  lookup-table invariants, color table, triangulation.
- **Parity tests** — five field/resolution combinations pinned against
  counters measured on the Python original, plus a per-cut-edge usage
  invariant (every cut edge is used by exactly 4 cube polygons).
- **Integration tests** — every example is rendered, re-read from disk and
  checked for watertightness, degenerate facets, analytic volume (sphere
  within 0.1 %, torus within 0.2 %, hex nut within 0.2 %) and bounding box.

## Limitations

- **One connected surface per render** — the flood fill walks a single
  surface; disjoint solids render only the first one found (inherited from
  the original, see docs).
- The raster lattice is anchored at the seed, so cube counts vary slightly
  with the seed position (same as the original).
- Fields whose origin lies in air trigger a deep seed scan (millions of
  evaluations) before material is found — identical to the original, but
  bounded by the evaluation budget in the Rust version.
- Degenerate geometry (thin slits, tangential contacts) can produce
  non-manifold corners; the repair stage closes the boundary loops, but
  heavily degenerate fields may keep defects — same failure mode as the
  original.

## License

AGPL-3.0-or-later, matching the original xyzcad. See [LICENSE](LICENSE).
