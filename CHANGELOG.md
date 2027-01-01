# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the versioning aims at [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Video rendering**: fields with the time as additional parameter are
  rendered straight to `.mp4`, `.mov`, `.mkv`, `.webm`, `.gif` (via ffmpeg) or
  a PNG sequence, without STL/OBJ files. Camera and light sources are
  functions of time too; frames are computed in parallel. A scene may consist
  of several separately moving parts, each with its own resolution;
  directional lights can cast shadows. Optional
  ambient occlusion, glossy materials and a sky gradient. Rust:
  `render_video`, `render_frame`, modules `video` and `raster`; CLI:
  `xyzcadrs video`; Python: `render_video`, `render_frame`, `Camera`, `Light`.
  Not exposed in the C, C++, Go and Cython bindings yet. New dependency:
  `png`.
- **Moving fields and inflation in one Blender scene** (`xyzcadrs.physics`):
  `animate(field, res)` shows a field `f(p, t)` in Blender, either meshed anew
  in every frame (any topology) or, with `topology="fixed"`, as one mesh that
  follows the surface and therefore collides with cloth. `inflate(obj,
  air=...)` turns a closed mesh into a chamber whose amount of air is a
  function of the same time. `watch=` hands values of the simulation back to a
  field; `bake()` stores a live object as Alembic file, so that the scene works
  without the script. Example: `examples/blender/hybrid.py`. Rust: module
  `track`, `video::mesh_part` is public now.
- **Blender examples** (`examples/blender`): `pump.py` inflates a boat with a
  hand pump (cloth simulation with the amount of air tied to the strokes),
  `gospel.py` is a film with jointed figures. Parts are meshed once and moved
  by Blender; bone weights come from the implicit primitives.
- **Two films that need no mesh**, with renderers that follow the light through
  the formulas. They are examples with a Cargo package of their own, not part
  of the library: `examples/demo`, a music video (`f(x, y, z, t)` with
  AVX-512, motion blur and depth of field; balloons from `xyzcadrs.physics`),
  and `examples/eight`, a puppet film with path tracing, screenplay, voices,
  noises and music.
- **Merging of coplanar polygons before export** (opt-in): flat faces are
  reduced to the few triangles their outline needs, without T-junctions, so
  watertight meshes stay watertight (hex nut at 0.2 mm: 57448 -> 2796
  triangles). Rust: `MeshResult::merge_planes(tol)`,
  `render_and_save_with(..., Some(tol))`; CLI: `render --merge-planes[=TOL]`;
  Python: `merge_tol=` for `render`, `render_and_save` and the compatibility
  `renderAndSave`. Not exposed in the C, C++, Go and Cython bindings yet.

## [0.4.0] - 2026-11-06

### Added

- **Blender bridge** (`xyzcadrs.blender`): `render_to_blender(field, res,
  params=(), ...)` renders a field straight into Blender objects — no STL
  intermediate, no filesystem. `mesh_to_blender(mesh, ...)` converts an
  existing `render()` result. Objects carry one material per material id
  with the library's preview palette; `split_materials=True` creates one
  object per material group; `objects_to_collection()` moves results into
  their own collection. Verified headless in Blender 5.3 (flatpak):
  watertight by per-face edge census (every edge used exactly twice),
  vertex/polygon counts pinned to the parity table, palette colors as
  specified.
- Native `render()` accepts the `params` positional like
  `render_and_save` (adaptation stays Python-side).

## [0.3.0] - 2026-10-27

### Added

- **Drop-in compatibility layer**: the wheel ships a module `xyzcad`
  (`xyzcad.render.renderAndSave` / `mesh_surface_function`) with the
  original's signatures, so existing programs keep importing
  `from xyzcad import render` unchanged while the Rust renderer runs
  underneath. Verified end-to-end from a fresh wheel install: a
  fuzzyometry part renders with identical counters (1444 cubes / 0
  repairs) through the old import path. Do not install the original
  xyzcad in the same environment (import-name collision).
- `tools/install_python_binding.sh`: one-command installer — venv with a
  PyO3-compatible Python (3.9–3.13, probed explicitly), maturin/numba/
  numpy, rustup bootstrap if cargo is missing, wheel build and render
  self-test. Tested end-to-end from an empty directory.
- `render_and_save(field, filename, res, params=())`: params is now the
  4th positional argument, matching the original's
  `renderAndSave(fun, fn, res, partpl)` call shape.
- PyPI-ready packaging (PEP 621 metadata via maturin).

## [0.2.0] - 2026-10-27

### Added

- **Python bindings** (`python/`, PyO3 + maturin): render fields written as
  numba `njit` dispatchers — the compiled machine code is called directly
  through a `numba.cfunc` trampoline (no GIL, no per-point Python
  overhead); plain Python callables use the original xyzcad calling
  convention (single 3-tuple argument). Includes `render`, `render_and_save`,
  `validate`, `write_stl`, `write_obj`, a pytest suite pinned to the
  original's counters, and a benchmark script (`python/benchmarks/`).
  Warm renders are ~4.1–4.3x faster than the original numba renderer; cold
  starts drop from ~25 s of renderer JIT to well under a second.
- **C ABI** (`c-api/`): `libxyzcadrs_c` (shared + static) exposing render
  (STL/OBJ), validation and summary/stat structs with a thread-safe field
  callback `uint8_t (*)(double, double, double, void*)`. Panics are caught
  at the boundary; errors are reported through caller-provided buffers.
- **C++ header** (`c-api/include/xyzcadrs.hpp`): RAII wrapper with
  `std::function` fields and exception-based error reporting.
- **Cython bindings** (`bindings/cython/`): Python-callable trampoline plus
  zero-overhead C-level fields passed as PyCapsules.
- **Go bindings** (`bindings/go/`): cgo package with an exported trampoline
  and a field registry (concurrent fields supported).
- `docs/BINDINGS.md`: build/run instructions and parity matrix for all
  bindings.
- The Rust entry points now accept `&dyn Field` trait objects, which makes
  embedding (FFI, interpreters) straightforward without generics.

### Changed

- Renderer entry points (`render`, `render_and_save`, `render_mesh`, seed
  and flood functions) take `&dyn Field` instead of generic `F: Field`.

## [0.1.0] - 2026-10-27

Initial release: a from-scratch Rust port of
[xyzcad](https://github.com/TheTesla/xyzcad) (Python + numba).

### Added

- `Field` trait: parts are plain Rust functions `f([x, y, z]) -> u8`
  (0 = air, 1..=255 = material id) — no JIT warm-up, no macro machinery.
- Full rendering pipeline ported 1:1 from the original: hierarchical seed
  search, chaotic-bisection surface refinement, surface flood fill with
  corner-value reuse, marching cubes polygonisation from the original
  256-entry triangle lookup table, boundary-loop repair.
- Bit-exact behaviour parity with the Python original, pinned by tests
  (cube/point/edge/surface-point/polygon counters for five field/resolution
  combinations).
- Multi-material support with the original's group semantics.
- Binary STL export, colored OBJ + MTL export (uses the standard `Kd`
  diffuse statement; the original emitted the non-standard `Kb`).
- Built-in STL reader and mesh statistics (watertightness, volume, bbox,
  degenerate facets) used by tests and the `validate` CLI command.
- CLI with `render`, `validate` and `list` subcommands.
- Seed-search evaluation budget (guards against hangs on fields without
  material; 0 disables it).
- Parallel cut-point refinement and per-material meshing via rayon.
- GitHub Actions CI (rustfmt, clippy `-D warnings`, tests, release build).
