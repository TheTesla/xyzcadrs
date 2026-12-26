//! Python bindings for xyzcadrs (`xyzcadrs._native`).
//!
//! Fields are accepted in two forms:
//!
//! 1. **Native**: any object exposing an integer attribute `address` holding
//!    the address of a C function `uint8_t f(double x, double y, double z)`.
//!    The object is kept alive for the duration of the render. The Python
//!    package builds such an object around numba `njit` dispatchers via
//!    `numba.cfunc`, so compiled field functions run at machine speed with
//!    no GIL interaction and no per-point Python overhead.
//! 2. **Callable**: any Python callable `f(x, y, z)` returning `bool` or an
//!    `int` in `0..=255`. Called once per field probe with the GIL
//!    re-acquired per call; Python exceptions abort the render with the
//!    original exception.
//!
//! Material values are clamped to `0..=255` (values `<= 0` mean air).

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Instant;

use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyList};
use rayon::prelude::*;

use xyzcadrs::export::polygons_to_triangles;
use xyzcadrs::field::Field;
use xyzcadrs::mesh::{render_with_log_offset, MeshResult};
use xyzcadrs::raster::{LightKind, Style};
use xyzcadrs::render::{check_merge_tol, merge_message};
use xyzcadrs::validate::{read_stl, stats};
use xyzcadrs::video::{mesh_part, render_video_with, Frame, Inside, TimeField, VideoOptions};
use xyzcadrs::{render_frame as draw_frame, Camera, Light};

type RawFieldFn = extern "C" fn(f64, f64, f64) -> u8;

/// Native time-dependent field: `uint8_t f(double x, double y, double z,
/// double t)`.
type RawTimeFieldFn = extern "C" fn(f64, f64, f64, f64) -> u8;

/// Stage log with elapsed seconds plus a front-end offset, same format as
/// the Rust front ends and the Python original.
fn log(t0: Instant, offset: f64, msg: &str) {
    println!("[{:9.4}] {}", t0.elapsed().as_secs_f64() + offset, msg);
}

/// Field source accepted from Python.
enum PyField {
    /// C-level field: call through the machine-code pointer, no GIL.
    Native { f: RawFieldFn, _keepalive: PyObject },
    /// Python callable: re-acquire the GIL per probe.
    Python { obj: PyObject },
}

fn adapt_field(py: Python, field: PyObject) -> PyResult<PyField> {
    match field.getattr(py, "address") {
        Ok(addr) => {
            let addr: usize = addr.extract(py)?;
            if addr == 0 {
                return Err(PyValueError::new_err(
                    "field.address is 0 (native code not compiled yet?)",
                ));
            }
            let f: RawFieldFn = unsafe { std::mem::transmute(addr) };
            Ok(PyField::Native {
                f,
                _keepalive: field,
            })
        }
        Err(_) => Ok(PyField::Python { obj: field }),
    }
}

/// Run `body` with the adapted field. The GIL is released for the duration;
/// the Python-callable path re-acquires it per probe.
fn with_field<T: Send>(
    py: Python,
    field: PyObject,
    body: impl FnOnce(&(dyn Field + Sync)) -> PyResult<T> + Send,
) -> PyResult<T> {
    match adapt_field(py, field)? {
        PyField::Native { f, _keepalive } => {
            let closure = move |p: [f64; 3]| f(p[0], p[1], p[2]);
            py.allow_threads(|| body(&closure))
        }
        PyField::Python { obj } => {
            let errored = Arc::new(AtomicBool::new(false));
            let err_slot: Arc<Mutex<Option<PyErr>>> = Arc::new(Mutex::new(None));
            let errored2 = Arc::clone(&errored);
            let err_slot2 = Arc::clone(&err_slot);
            let closure = move |p: [f64; 3]| -> u8 {
                if errored2.load(Ordering::Relaxed) {
                    return 0;
                }
                Python::with_gil(|py| {
                    // Original xyzcad calling convention: the callable
                    // receives ONE 4-tuple argument (x, y, z, params) with
                    // the default empty params, like renderAndSave does.
                    match obj
                        .call1(py, ((p[0], p[1], p[2], ()),))
                        .and_then(|v| v.extract::<i64>(py))
                    {
                        Ok(v) => v.clamp(0, 255) as u8,
                        Err(e) => {
                            errored2.store(true, Ordering::Relaxed);
                            let mut slot = err_slot2.lock().unwrap();
                            slot.get_or_insert(e);
                            0
                        }
                    }
                })
            };
            let result = py.allow_threads(|| body(&closure));
            if let Some(e) = err_slot.lock().unwrap().take() {
                return Err(e);
            }
            result
        }
    }
}

fn mesh_to_dict(py: Python, mesh: &MeshResult) -> PyResult<PyObject> {
    let dict = PyDict::new_bound(py);
    let vertices: Vec<[f64; 3]> = mesh.vertices.clone();
    let vertex_list = PyList::new_bound(py, vertices.iter().map(|v| vec![v[0], v[1], v[2]]));
    dict.set_item("vertices", vertex_list)?;
    let groups = PyList::empty_bound(py);
    for (mat, polys) in &mesh.groups {
        let group = PyDict::new_bound(py);
        group.set_item("material", *mat)?;
        group.set_item("polygons", polys)?;
        groups.append(group)?;
    }
    dict.set_item("groups", groups)?;
    dict.set_item("polygons", &mesh.polygons)?;
    let summary = summary_to_dict(py, mesh, 0)?;
    dict.set_item("summary", summary)?;
    Ok(dict.into())
}

fn summary_to_dict(py: Python, mesh: &MeshResult, triangles: usize) -> PyResult<PyObject> {
    let dict = PyDict::new_bound(py);
    let s = &mesh.summary;
    dict.set_item("cubes", s.cubes)?;
    dict.set_item("materials", s.materials)?;
    dict.set_item("cube_points", s.cube_points)?;
    dict.set_item("cube_edges", s.cube_edges)?;
    dict.set_item("surface_points", s.surface_points)?;
    dict.set_item("filtered_cubes", s.filtered_cubes)?;
    dict.set_item("polygons", s.polygons)?;
    dict.set_item("repaired_polygons", s.repaired_polygons)?;
    dict.set_item("triangles_written", triangles)?;
    Ok(dict.into())
}

/// Render and, with `merge_tol` set, merge coplanar polygons.
fn render_merged(
    f: &(dyn Field + Sync),
    res: f64,
    min_val: f64,
    max_val: f64,
    eval_limit: usize,
    log_offset: f64,
    merge_tol: Option<f64>,
) -> PyResult<MeshResult> {
    let value_err = |e: xyzcadrs::Error| PyValueError::new_err(e.to_string());
    let t0 = Instant::now();
    check_merge_tol(merge_tol).map_err(value_err)?;
    let mut mesh = render_with_log_offset(f, res, min_val, max_val, eval_limit, log_offset)
        .map_err(value_err)?;
    if let Some(tol) = merge_tol {
        let stats = mesh.merge_planes(tol).map_err(value_err)?;
        log(t0, log_offset, &merge_message(&stats));
    }
    Ok(mesh)
}

/// Render a material field and write the mesh to `filename`.
///
/// `field` is either a numba `njit` dispatcher (wrapped automatically to a
/// native machine-code callback by the Python package), an object with an
/// `address` attribute pointing to a `uint8_t f(double, double, double)` C
/// function, or any Python callable receiving a single 4-tuple argument
/// `(x, y, z, params)` with empty params — the original xyzcad calling
/// convention. The export format follows the extension (`.stl` / `.obj`).
/// `merge_tol` (mm) merges coplanar polygons before the export. Returns the
/// render summary as a dict.
#[pyfunction]
#[pyo3(signature = (field, filename, res, *, min_val = -1000.0, max_val = 1000.0, eval_limit = 0, log_offset = 0.0, merge_tol = None))]
fn render_and_save(
    py: Python,
    field: PyObject,
    filename: &str,
    res: f64,
    min_val: f64,
    max_val: f64,
    eval_limit: usize,
    log_offset: f64,
    merge_tol: Option<f64>,
) -> PyResult<PyObject> {
    let t0 = Instant::now();
    let filename = filename.to_string();
    let (mesh, written) = with_field(py, field, move |f| {
        let mesh = render_merged(f, res, min_val, max_val, eval_limit, log_offset, merge_tol)?;
        let lower = filename.to_ascii_lowercase();
        let written = if lower.ends_with(".obj") {
            let base = &filename[..filename.len() - 4];
            let written = xyzcadrs::export::write_obj(base, &mesh.vertices, &mesh.groups)
                .map_err(|e| PyValueError::new_err(e.to_string()))?;
            log(t0, log_offset, &format!("wrote {base}.obj (+ .mtl)"));
            written
        } else {
            let stem = filename.strip_suffix(".stl").unwrap_or(&filename);
            let out = format!("{stem}.stl");
            let written = xyzcadrs::export::write_stl(&out, &mesh.vertices, &mesh.polygons)
                .map_err(|e| PyValueError::new_err(e.to_string()))?;
            log(t0, log_offset, &format!("wrote {out}"));
            written
        };
        xyzcadrs::render::report(&mesh.summary, written);
        log(t0, log_offset, "Done.");
        Ok((mesh, written))
    })?;
    summary_to_dict(py, &mesh, written)
}

/// Render a material field and return the mesh as a dict with
/// `vertices`, `groups` (one dict per material with `material` and
/// `polygons`), `polygons` and `summary`.
#[pyfunction]
#[pyo3(signature = (field, res, *, min_val = -1000.0, max_val = 1000.0, eval_limit = 0, log_offset = 0.0, merge_tol = None))]
fn render(
    py: Python,
    field: PyObject,
    res: f64,
    min_val: f64,
    max_val: f64,
    eval_limit: usize,
    log_offset: f64,
    merge_tol: Option<f64>,
) -> PyResult<PyObject> {
    let mesh = with_field(py, field, move |f| {
        render_merged(f, res, min_val, max_val, eval_limit, log_offset, merge_tol)
    })?;
    mesh_to_dict(py, &mesh)
}

/// Camera as passed by the Python package: position, target, up, fov.
type PyCamera = ([f64; 3], [f64; 3], [f64; 3], f64);
/// Light: kind (`ambient`, `directional`, `point`), placement, color, shadow.
type PyLight = (String, [f64; 3], [f64; 3], bool);

/// Video settings, passed as one dict by the Python package.
#[derive(FromPyObject)]
#[pyo3(from_item_all)]
struct PyVideoOptions {
    fps: f64,
    part_res: Vec<f64>,
    shadow_map: u32,
    sky: Option<[f64; 3]>,
    gloss: Vec<(u8, f64)>,
    occlusion: f64,
    still: Vec<usize>,
    width: u32,
    height: u32,
    samples: u32,
    background: [f64; 3],
    colors: Vec<(u8, [f64; 3])>,
    crease_angle: f64,
    min_val: f64,
    max_val: f64,
    eval_limit: usize,
    parallel: usize,
    parts: usize,
    ffmpeg: Option<std::path::PathBuf>,
}

impl PyVideoOptions {
    fn into_options(self, frames: usize) -> VideoOptions {
        VideoOptions {
            frames,
            fps: self.fps,
            parts: self.parts,
            part_res: self.part_res,
            still: self.still,
            style: Style {
                width: self.width,
                height: self.height,
                samples: self.samples,
                background: self.background,
                colors: self.colors,
                crease_angle: self.crease_angle,
                shadow_map: self.shadow_map,
                sky: self.sky,
                gloss: self.gloss,
                occlusion: self.occlusion,
            },
            min_val: self.min_val,
            max_val: self.max_val,
            eval_limit: self.eval_limit,
            parallel: self.parallel,
            ffmpeg: self.ffmpeg,
            ..VideoOptions::default()
        }
    }
}

fn to_camera((position, target, up, fov): PyCamera) -> Camera {
    Camera {
        position,
        target,
        up,
        fov,
    }
}

fn to_lights(lights: Vec<PyLight>) -> PyResult<Vec<Light>> {
    lights
        .into_iter()
        .map(|(kind, at, color, shadow)| {
            let kind = match kind.as_str() {
                "ambient" => LightKind::Ambient,
                "directional" => LightKind::Directional(at),
                "point" => LightKind::Point(at),
                _ => {
                    return Err(PyValueError::new_err(format!(
                        "unknown light kind '{kind}'"
                    )))
                }
            };
            Ok(Light {
                kind,
                color,
                shadow,
            })
        })
        .collect()
}

/// Run `body` with a time-dependent field and without the GIL. `fields` holds
/// one field per part, `times[i]` is the value passed to them for frame `i`.
/// `body` also receives a flag that is set as soon as a field has raised a
/// Python exception.
fn with_time_field<T: Send>(
    py: Python,
    fields: Vec<PyObject>,
    times: &[f64],
    body: impl FnOnce(&dyn TimeField, &AtomicBool) -> xyzcadrs::Result<T> + Send,
) -> PyResult<T> {
    with_moving_parts(py, fields, |f, failed| {
        let call = |p: [f64; 3], frame: Frame| f(p, frame.part, times[frame.index]);
        body(&call, failed)
    })
}

/// Field of several parts: point, number of the part, time.
type MovingParts<'a> = &'a (dyn Fn([f64; 3], usize, f64) -> u8 + Sync);

/// Like [`with_time_field`], for any time.
fn with_moving_parts<T: Send>(
    py: Python,
    fields: Vec<PyObject>,
    body: impl FnOnce(MovingParts, &AtomicBool) -> xyzcadrs::Result<T> + Send,
) -> PyResult<T> {
    enum Part {
        Native(RawTimeFieldFn),
        Python(PyObject),
    }
    let mut parts = Vec::with_capacity(fields.len());
    // `fields` stays alive until the end, and with it the native code.
    for field in &fields {
        parts.push(match field.getattr(py, "address") {
            Ok(address) => {
                let address: usize = address.extract(py)?;
                if address == 0 {
                    return Err(PyValueError::new_err("field.address is 0"));
                }
                Part::Native(unsafe { std::mem::transmute::<usize, RawTimeFieldFn>(address) })
            }
            Err(_) => Part::Python(field.clone_ref(py)),
        });
    }
    let failed = AtomicBool::new(false);
    let error: Mutex<Option<PyErr>> = Mutex::new(None);
    let call = |p: [f64; 3], part: usize, t: f64| -> u8 {
        let callable = match &parts[part] {
            Part::Native(f) => return f(p[0], p[1], p[2], t),
            Part::Python(callable) => callable,
        };
        if failed.load(Ordering::Relaxed) {
            return 0;
        }
        Python::with_gil(|py| {
            let value = callable
                .call1(py, ((p[0], p[1], p[2], ()), t))
                .and_then(|v| v.extract::<i64>(py));
            match value {
                Ok(v) => v.clamp(0, 255) as u8,
                Err(e) => {
                    failed.store(true, Ordering::Relaxed);
                    error.lock().unwrap().get_or_insert(e);
                    0
                }
            }
        })
    };
    let result = py.allow_threads(|| body(&call, &failed));
    if let Some(e) = error.lock().unwrap().take() {
        return Err(e);
    }
    result.map_err(|e| match e {
        xyzcadrs::Error::Io(e) => e.into(),
        xyzcadrs::Error::Encoder(_) => PyRuntimeError::new_err(e.to_string()),
        _ => PyValueError::new_err(e.to_string()),
    })
}

/// Render a video. `times`, `cameras` and `lights` hold one entry per frame.
/// Returns `(frames, empty_frames)`.
#[pyfunction]
#[pyo3(signature = (fields, filename, times, cameras, lights, options, inside))]
fn render_video(
    py: Python,
    fields: Vec<PyObject>,
    filename: std::path::PathBuf,
    times: Vec<f64>,
    cameras: Vec<PyCamera>,
    lights: Vec<Vec<PyLight>>,
    options: PyVideoOptions,
    inside: Option<Vec<Vec<[f64; 3]>>>,
) -> PyResult<(usize, usize)> {
    let n = times.len();
    if cameras.len() != n || lights.len() != n {
        return Err(PyValueError::new_err(
            "one camera and light list per frame expected",
        ));
    }
    let mut options = options.into_options(n);
    if let Some(points) = inside {
        if points.len() != n || points.iter().any(|p| p.len() != options.parts) {
            return Err(PyValueError::new_err(
                "inside must return one point per part",
            ));
        }
        options.inside = Some(Inside::new(move |f| points[f.index][f.part]));
    }
    let cameras: Vec<Camera> = cameras.into_iter().map(to_camera).collect();
    let lights: Vec<Vec<Light>> = lights.into_iter().map(to_lights).collect::<PyResult<_>>()?;
    let mut interrupt: Option<PyErr> = None;
    let t0 = Instant::now();
    let result = with_time_field(py, fields, &times, |f, failed| {
        let camera = |frame: Frame| cameras[frame.index];
        let lights = |frame: Frame| lights[frame.index].clone();
        render_video_with(f, &camera, &lights, &filename, &options, &mut |done| {
            if done > 0 {
                log(t0, 0.0, &format!("frame {done}/{n}"));
            }
            // Ctrl-C stops the video between two batches of frames.
            interrupt = Python::with_gil(|py| py.check_signals()).err();
            interrupt.is_none() && !failed.load(Ordering::Relaxed)
        })
    });
    if let Some(e) = interrupt {
        return Err(e);
    }
    let summary = result?;
    log(t0, 0.0, &format!("wrote {}", filename.display()));
    Ok((summary.frames, summary.empty_frames))
}

/// Render the single image at `time` to a PNG file.
#[pyfunction]
fn render_frame(
    py: Python,
    fields: Vec<PyObject>,
    filename: std::path::PathBuf,
    time: f64,
    camera: PyCamera,
    lights: Vec<PyLight>,
    options: PyVideoOptions,
) -> PyResult<()> {
    let options = options.into_options(1);
    let camera = to_camera(camera);
    let lights = to_lights(lights)?;
    let frame = options.frame(0);
    with_time_field(py, fields, &[time], |f, failed| {
        let image = draw_frame(f, &|_| camera, &|_| lights.clone(), frame, &options)?;
        if failed.load(Ordering::Relaxed) {
            return Err(xyzcadrs::Error::Cancelled);
        }
        image.write_png(&filename)
    })
}

fn floats(points: &[[f64; 3]]) -> Vec<u8> {
    let all = points.iter().flatten();
    all.flat_map(|&c| (c as f32).to_ne_bytes()).collect()
}

/// Mesh `field(p, t)` at all `times`, in parallel. Returns per time `None`
/// (no material) or `(vertices, triangles, materials)` as raw buffers of
/// float32 x 3, uint32 x 3 and uint8.
#[pyfunction]
#[pyo3(signature = (field, res, times, *, min_val = -1000.0, max_val = 1000.0, eval_limit = 1_000_000_000, inside = None))]
#[allow(clippy::too_many_arguments)]
fn mesh_frames(
    py: Python,
    field: PyObject,
    res: f64,
    times: Vec<f64>,
    min_val: f64,
    max_val: f64,
    eval_limit: usize,
    inside: Option<Vec<[f64; 3]>>,
) -> PyResult<Vec<Option<(PyObject, PyObject, PyObject)>>> {
    if inside.as_ref().is_some_and(|p| p.len() != times.len()) {
        return Err(PyValueError::new_err("one inside point per time expected"));
    }
    let options = VideoOptions {
        res,
        min_val,
        max_val,
        eval_limit,
        inside: inside.map(|points| Inside::new(move |f| points[f.index])),
        ..VideoOptions::default()
    };
    let meshes = with_time_field(py, vec![field], &times, |f, _| {
        (0..times.len())
            .into_par_iter()
            .map(|i| {
                let Some(mesh) = mesh_part(f, options.frame(i), 0, &options)? else {
                    return Ok(None);
                };
                let (mut corners, mut materials) = (Vec::new(), Vec::new());
                for (material, polygons) in &mesh.groups {
                    let triangles = polygons_to_triangles(polygons);
                    materials.resize(materials.len() + triangles.len(), *material);
                    corners.extend(triangles.iter().flatten().flat_map(|c| c.to_ne_bytes()));
                }
                Ok(Some((floats(&mesh.vertices), corners, materials)))
            })
            .collect::<xyzcadrs::Result<Vec<_>>>()
    })?;
    let bytes = |b: Vec<u8>| PyBytes::new_bound(py, &b).into();
    let pack = |(v, t, m)| (bytes(v), bytes(t), bytes(m));
    Ok(meshes.into_iter().map(|mesh| mesh.map(pack)).collect())
}

/// Let a mesh follow the surface of `field(p, t)`; see `xyzcadrs::track`.
/// Returns one raw buffer of float32 x 3 per time.
#[pyfunction]
fn track(
    py: Python,
    field: PyObject,
    vertices: Vec<[f64; 3]>,
    triangles: Vec<[u32; 3]>,
    times: Vec<f64>,
) -> PyResult<Vec<PyObject>> {
    let frames = with_moving_parts(py, vec![field], |f, failed| {
        let mut frames = Vec::with_capacity(times.len());
        let moving = |p: [f64; 3], t: f64| f(p, 0, t);
        xyzcadrs::track::track(&moving, &vertices, &triangles, &times, &mut |_, points| {
            frames.push(floats(points));
            !failed.load(Ordering::Relaxed)
        })?;
        Ok(frames)
    })?;
    let bytes = |b: Vec<u8>| PyBytes::new_bound(py, &b).into();
    Ok(frames.into_iter().map(bytes).collect())
}

/// Validate an STL file. Returns a dict with `triangles`, `vertices`,
/// `degenerate_triangles`, `watertight`, `volume`, `bbox_min`, `bbox_max`.
#[pyfunction]
#[pyo3(signature = (path, weld_decimals = 5))]
fn validate(py: Python, path: &str, weld_decimals: u32) -> PyResult<PyObject> {
    let tris = read_stl(path).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let s = stats(&tris, weld_decimals);
    let dict = PyDict::new_bound(py);
    dict.set_item("triangles", s.triangles)?;
    dict.set_item("vertices", s.vertices)?;
    dict.set_item("degenerate_triangles", s.degenerate_triangles)?;
    dict.set_item("watertight", s.watertight)?;
    dict.set_item("volume", s.volume)?;
    dict.set_item("bbox_min", vec![s.bbox[0][0], s.bbox[0][1], s.bbox[0][2]])?;
    dict.set_item("bbox_max", vec![s.bbox[1][0], s.bbox[1][1], s.bbox[1][2]])?;
    Ok(dict.into())
}

/// Write a binary STL from vertices and polygons (as returned by `render`).
#[pyfunction]
fn write_stl(path: &str, vertices: Vec<Vec<f64>>, polygons: Vec<Vec<u32>>) -> PyResult<usize> {
    let verts = convert_vertices(vertices)?;
    xyzcadrs::export::write_stl(path, &verts, &polygons)
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Write a colored OBJ + MTL pair from vertices and groups (as returned by
/// `render`).
#[pyfunction]
fn write_obj(
    path_base: &str,
    vertices: Vec<Vec<f64>>,
    groups: Vec<(u8, Vec<Vec<u32>>)>,
) -> PyResult<usize> {
    let verts = convert_vertices(vertices)?;
    xyzcadrs::export::write_obj(path_base, &verts, &groups)
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

fn convert_vertices(vertices: Vec<Vec<f64>>) -> PyResult<Vec<[f64; 3]>> {
    vertices
        .into_iter()
        .map(|v| {
            if v.len() == 3 {
                Ok([v[0], v[1], v[2]])
            } else {
                Err(PyValueError::new_err(format!(
                    "vertex must have 3 coordinates, got {}",
                    v.len()
                )))
            }
        })
        .collect()
}

#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(render_and_save, m)?)?;
    m.add_function(wrap_pyfunction!(render, m)?)?;
    m.add_function(wrap_pyfunction!(render_video, m)?)?;
    m.add_function(wrap_pyfunction!(render_frame, m)?)?;
    m.add_function(wrap_pyfunction!(mesh_frames, m)?)?;
    m.add_function(wrap_pyfunction!(track, m)?)?;
    m.add_function(wrap_pyfunction!(validate, m)?)?;
    m.add_function(wrap_pyfunction!(write_stl, m)?)?;
    m.add_function(wrap_pyfunction!(write_obj, m)?)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
