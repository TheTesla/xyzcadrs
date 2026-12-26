//! Video rendering: animate a time-dependent field.
//!
//! Three stateless functions describe the scene at a point in time: the
//! field, the camera and the light sources. Every frame is meshed and drawn
//! independently of the others, so several frames are computed in parallel.
//! The meshes stay in memory, no STL or OBJ file is written.
//!
//! ```no_run
//! use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};
//!
//! // A ball that grows by 1 mm per second.
//! let field = |p: [f64; 3], frame: Frame| {
//!     let r = 5.0 + frame.time;
//!     u8::from(p[0] * p[0] + p[1] * p[1] + p[2] * p[2] < r * r)
//! };
//! let camera = |frame: Frame| Camera::orbit([0.0; 3], 50.0, 36.0 * frame.time, 25.0);
//! let lights = |_: Frame| vec![
//!     Light::ambient(0.2),
//!     Light::directional([-1.0, -0.5, -1.0], 0.8),
//! ];
//! let options = VideoOptions { frames: 100, fps: 25.0, res: 0.3, ..Default::default() };
//! render_video(&field, &camera, &lights, "ball.mp4", &options).unwrap();
//! ```

use std::ffi::OsString;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::mpsc::sync_channel;
use std::sync::Arc;
use std::thread::JoinHandle;
use std::time::Instant;

use rayon::prelude::*;

use crate::error::{Error, Result};
use crate::mesh::{render_fixed_lattice, MeshResult};
use crate::raster::{rasterize, Camera, Image, Light, Style};
use crate::render::{DEFAULT_EVAL_LIMIT, DEFAULT_MAX_VAL, DEFAULT_MIN_VAL};

/// Point in time passed to the field, camera and light functions.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Frame {
    /// Frame number, starting at 0.
    pub index: usize,
    /// Time in seconds: `index / fps`.
    pub time: f64,
    /// Number of the part the field is asked for, below
    /// [`VideoOptions::parts`]. Always 0 for camera and lights.
    pub part: usize,
}

/// Time-dependent material field: like [`crate::Field`] plus the frame.
pub trait TimeField: Fn([f64; 3], Frame) -> u8 + Sync {}
impl<T: Fn([f64; 3], Frame) -> u8 + Sync> TimeField for T {}

/// Camera as a function of time.
pub trait CameraFn: Fn(Frame) -> Camera + Sync {}
impl<T: Fn(Frame) -> Camera + Sync> CameraFn for T {}

/// Light sources as a function of time.
pub trait LightsFn: Fn(Frame) -> Vec<Light> + Sync {}
impl<T: Fn(Frame) -> Vec<Light> + Sync> LightsFn for T {}

/// Function returning a point inside the material of part [`Frame::part`].
#[derive(Clone)]
pub struct Inside(Arc<dyn Fn(Frame) -> [f64; 3] + Send + Sync>);

impl Inside {
    /// Wrap a function of the frame and the part.
    pub fn new(f: impl Fn(Frame) -> [f64; 3] + Send + Sync + 'static) -> Self {
        Inside(Arc::new(f))
    }
}

impl std::fmt::Debug for Inside {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("Inside(..)")
    }
}

/// Settings of a video.
#[derive(Debug, Clone)]
pub struct VideoOptions {
    /// Number of frames.
    pub frames: usize,
    /// Frames per second.
    pub fps: f64,
    /// Number of separate parts in the scene. Each part is meshed on its
    /// own (one connected surface each) with its number in [`Frame::part`],
    /// so parts may move independently, touch or overlap.
    pub parts: usize,
    /// Raster resolution of the meshes in mm.
    pub res: f64,
    /// Resolutions of the single parts; parts beyond the end of the list use
    /// `res`.
    pub part_res: Vec<f64>,
    /// A known point inside each part replaces the search for its surface,
    /// which is much faster. Where the point turns out not to lie in
    /// material, the part is searched as usual.
    pub inside: Option<Inside>,
    /// Parts that never change, e.g. the scenery. They are meshed only once
    /// per video, as in frame 0.
    pub still: Vec<usize>,
    /// Image size, antialiasing and colors.
    pub style: Style,
    /// Search volume for the surface, see [`crate::render()`]. The search
    /// runs for every frame: if the origin lies in air, bounds that fit the
    /// part tightly make the video several times faster.
    pub min_val: f64,
    /// See `min_val`.
    pub max_val: f64,
    /// Evaluation budget of the surface search per frame, 0 = unlimited.
    /// Frames in which it finds no material show the empty background.
    pub eval_limit: usize,
    /// Frames computed at the same time; 0 = one per CPU thread. Fewer
    /// frames need less memory.
    pub parallel: usize,
    /// Path of the ffmpeg program; `None` searches it in `PATH`.
    pub ffmpeg: Option<PathBuf>,
}

impl Default for VideoOptions {
    fn default() -> Self {
        VideoOptions {
            frames: 100,
            fps: 25.0,
            parts: 1,
            res: 0.5,
            part_res: Vec::new(),
            inside: None,
            still: Vec::new(),
            style: Style::default(),
            min_val: DEFAULT_MIN_VAL,
            max_val: DEFAULT_MAX_VAL,
            eval_limit: DEFAULT_EVAL_LIMIT,
            parallel: 0,
            ffmpeg: None,
        }
    }
}

impl VideoOptions {
    /// The point in time of frame number `index`.
    pub fn frame(&self, index: usize) -> Frame {
        Frame {
            index,
            time: index as f64 / self.fps,
            part: 0,
        }
    }

    fn check(&self) -> Result<()> {
        if !(self.fps > 0.0 && self.fps.is_finite()) {
            return Err(Error::InvalidVideo(format!(
                "fps must be positive, got {}",
                self.fps
            )));
        }
        for &res in self.part_res.iter().chain([&self.res]) {
            if res <= 0.0 || res.is_nan() {
                return Err(Error::InvalidResolution(res));
            }
        }
        if self.parts == 0 {
            return Err(Error::InvalidVideo("a scene needs at least 1 part".into()));
        }
        if let Some(part) = self.still.iter().find(|&&p| p >= self.parts) {
            return Err(Error::InvalidVideo(format!(
                "still part {part} does not exist, the scene has {} parts",
                self.parts
            )));
        }
        self.style.check()
    }
}

/// Result of a video render.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct VideoSummary {
    /// Frames written.
    pub frames: usize,
    /// Frames without any material (background only).
    pub empty_frames: usize,
}

/// Three-point default lighting that moves along with the camera.
pub fn default_lights(camera: &Camera) -> Vec<Light> {
    vec![
        Light::ambient(0.18),
        Light::directional([-0.5, 0.35, -1.0], 0.55),
        Light::point(camera.position, 0.45),
    ]
}

/// Render one frame, e.g. as a preview. See [`Image::write_png`].
pub fn render_frame(
    field: &dyn TimeField,
    camera: &dyn CameraFn,
    lights: &dyn LightsFn,
    frame: Frame,
    options: &VideoOptions,
) -> Result<Image> {
    options.check()?;
    let still = vec![None; options.parts];
    draw(field, camera, lights, frame, options, &still).map(|(img, _)| img)
}

/// Mesh one part of a frame; `None` if it is not in the scene.
pub fn mesh_part(
    field: &dyn TimeField,
    frame: Frame,
    part: usize,
    o: &VideoOptions,
) -> Result<Option<MeshResult>> {
    let frame = Frame { part, ..frame };
    let f = |p: [f64; 3]| field(p, frame);
    let res = *o.part_res.get(part).unwrap_or(&o.res);
    let inside = o.inside.as_ref().map(|i| (i.0)(frame));
    match render_fixed_lattice(&f, res, o.min_val, o.max_val, o.eval_limit, inside) {
        Ok(m) => Ok(Some(m)),
        Err(Error::NoSolidFound { .. }) => Ok(None),
        Err(e) => Err(e),
    }
}

/// Add the material groups of `part` to `scene`, which is only drawn: the
/// merged polygon list and the counters stay those of the first part.
fn append(scene: &mut MeshResult, part: MeshResult) {
    let shift = scene.vertices.len() as u32;
    scene.vertices.extend(part.vertices);
    for (material, mut polys) in part.groups {
        polys.iter_mut().flatten().for_each(|v| *v += shift);
        scene.groups.push((material, polys));
    }
}

/// The image of a frame and whether it is empty. `still` holds the meshes of
/// the parts that are already known.
fn draw(
    field: &dyn TimeField,
    camera: &dyn CameraFn,
    lights: &dyn LightsFn,
    frame: Frame,
    o: &VideoOptions,
    still: &[Option<Option<MeshResult>>],
) -> Result<(Image, bool)> {
    let mut mesh: Option<MeshResult> = None;
    for (part, known) in still.iter().enumerate() {
        let next = match known {
            Some(known) => known.clone(),
            None => mesh_part(field, frame, part, o)?,
        };
        match (&mut mesh, next) {
            (Some(scene), Some(m)) => append(scene, m),
            (None, next) => mesh = next,
            (_, None) => {}
        }
    }
    let img = rasterize(mesh.as_ref(), &camera(frame), &lights(frame), &o.style)?;
    Ok((img, mesh.is_none()))
}

/// Render a video to `path`. The extension selects the format:
///
/// * `*.mp4`, `*.mov`, `*.mkv` (H.264), `*.webm` (VP9), `*.gif` — encoded by
///   the external program `ffmpeg`,
/// * `*.png` — one image per frame, no ffmpeg needed; the name needs a
///   placeholder for the frame number, e.g. `frame_%04d.png`.
///
/// Progress is printed to stdout, use [`render_video_with`] to replace that.
pub fn render_video(
    field: &dyn TimeField,
    camera: &dyn CameraFn,
    lights: &dyn LightsFn,
    path: impl AsRef<Path>,
    options: &VideoOptions,
) -> Result<VideoSummary> {
    let path = path.as_ref();
    let t0 = Instant::now();
    let summary = render_video_with(field, camera, lights, path, options, &mut |done| {
        let t = t0.elapsed().as_secs_f64();
        println!("[{t:9.4}] frame {done}/{}", options.frames);
        true
    })?;
    let t = t0.elapsed().as_secs_f64();
    println!("[{t:9.4}] wrote {}", path.display());
    Ok(summary)
}

/// [`render_video`] without output to stdout. `progress` is called on the
/// calling thread with the number of finished frames, also once with 0 before
/// the first one; returning `false` stops with [`Error::Cancelled`].
///
/// A video file appears under its name only when it is complete.
pub fn render_video_with(
    field: &dyn TimeField,
    camera: &dyn CameraFn,
    lights: &dyn LightsFn,
    path: impl AsRef<Path>,
    options: &VideoOptions,
    progress: &mut dyn FnMut(usize) -> bool,
) -> Result<VideoSummary> {
    options.check()?;
    if options.frames == 0 {
        return Err(Error::InvalidVideo("a video needs at least 1 frame".into()));
    }
    let mut sink = Sink::open(path.as_ref(), options)?;
    let batch = match options.parallel {
        0 => rayon::current_num_threads(),
        n => n,
    };
    // Frames are computed batch by batch in parallel; meanwhile a thread
    // feeds the previous batch to the encoder in the right order.
    let empty_frames = std::thread::scope(|scope| {
        let (tx, rx) = sync_channel::<(usize, Vec<Image>)>(0);
        let sink = &mut sink;
        let writer = scope.spawn(move || -> Result<()> {
            for (first, images) in rx {
                sink.write(first, &images)?;
            }
            Ok(())
        });
        let mut compute = || -> Result<usize> {
            let mut empty = 0;
            let mut done = 0;
            if !progress(0) {
                return Err(Error::Cancelled);
            }
            let still = (0..options.parts)
                .into_par_iter()
                .map(|part| match options.still.contains(&part) {
                    true => mesh_part(field, options.frame(0), part, options).map(Some),
                    false => Ok(None),
                })
                .collect::<Result<Vec<_>>>()?;
            while done < options.frames {
                let end = (done + batch).min(options.frames);
                let drawn: Vec<(Image, bool)> = (done..end)
                    .into_par_iter()
                    .with_max_len(1)
                    .map(|i| draw(field, camera, lights, options.frame(i), options, &still))
                    .collect::<Result<_>>()?;
                empty += drawn.iter().filter(|(_, e)| *e).count();
                let images = drawn.into_iter().map(|(img, _)| img).collect();
                if tx.send((done, images)).is_err() {
                    break; // the writer failed and reports why
                }
                done = end;
                if !progress(done) {
                    return Err(Error::Cancelled);
                }
            }
            Ok(empty)
        };
        let computed = compute();
        drop(tx);
        let written = writer.join().expect("video writer thread panicked");
        let empty = computed?;
        written?;
        Ok::<usize, Error>(empty)
    })?;
    if empty_frames == options.frames {
        return Err(Error::NoSolidFound {
            min_val: options.min_val,
            max_val: options.max_val,
            budget: options.eval_limit,
        });
    }
    sink.finish()?;
    Ok(VideoSummary {
        frames: options.frames,
        empty_frames,
    })
}

/// Destination of the finished frames.
enum Sink {
    /// Image sequence: name before and after the number, minimum digits.
    Png(String, String, usize),
    Ffmpeg(Encoder),
}

impl Sink {
    fn open(path: &Path, o: &VideoOptions) -> Result<Self> {
        let bad = |msg: String| Err(Error::InvalidVideo(msg));
        let ext = path.extension().unwrap_or_default();
        let ext = ext.to_string_lossy().to_ascii_lowercase();
        if ext == "png" {
            let name = path.to_string_lossy();
            return match split_pattern(&name) {
                Some((head, tail, digits)) => Ok(Sink::Png(head.into(), tail.into(), digits)),
                None if o.frames == 1 => Err(Error::InvalidVideo(format!(
                    "'{name}' has no frame number placeholder such as %04d; \
                     use render_frame for a single image"
                ))),
                None => bad(format!(
                    "'{name}' needs a placeholder for the frame number, e.g. frame_%04d.png"
                )),
            };
        }
        let bt709 = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p";
        let tags = "-colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1";
        let args = match ext.as_str() {
            "mp4" | "mov" => {
                format!("-vf {bt709} {tags} -c:v libx264 -crf 18 -movflags +faststart")
            }
            "mkv" => format!("-vf {bt709} {tags} -c:v libx264 -crf 18"),
            "webm" => format!("-vf {bt709} {tags} -c:v libvpx-vp9 -crf 24 -b:v 0 -row-mt 1"),
            "gif" => "-vf split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none".into(),
            _ => {
                return bad(format!(
                    "unknown video format '{}', use mp4, mov, mkv, webm, gif or png",
                    path.display()
                ))
            }
        };
        let (w, h) = (o.style.width, o.style.height);
        if ext != "gif" && (w % 2 != 0 || h % 2 != 0) {
            return bad(format!("{ext} needs even width and height, got {w}x{h}"));
        }
        Encoder::start(path, &args, o).map(Sink::Ffmpeg)
    }

    fn write(&mut self, first: usize, images: &[Image]) -> Result<()> {
        match self {
            Sink::Png(head, tail, digits) => {
                images.par_iter().enumerate().try_for_each(|(i, img)| {
                    let n = first + i;
                    img.write_png(format!("{head}{n:0width$}{tail}", width = *digits))
                })
            }
            Sink::Ffmpeg(enc) => images.iter().try_for_each(|img| enc.write(&img.rgb)),
        }
    }

    fn finish(self) -> Result<()> {
        match self {
            Sink::Png(..) => Ok(()),
            Sink::Ffmpeg(enc) => enc.finish(),
        }
    }
}

/// Split a file name at its `%d` or `%04d` placeholder.
fn split_pattern(name: &str) -> Option<(&str, &str, usize)> {
    let (head, rest) = name.split_once('%')?;
    let (digits, tail) = rest.split_once('d')?;
    let width = match digits {
        "" => 0,
        // `%4d` would pad with spaces, only zero padding is supported.
        _ => digits
            .strip_prefix('0')?
            .parse()
            .ok()
            .filter(|n| *n <= 20)?,
    };
    Some((head, tail, width))
}

/// Running ffmpeg process fed with raw images. It writes to a temporary
/// file, which is renamed at the end or deleted if anything fails.
struct Encoder {
    child: Child,
    stdin: Option<ChildStdin>,
    stderr: Option<JoinHandle<String>>,
    temp: PathBuf,
    path: PathBuf,
    finished: bool,
}

impl Encoder {
    fn start(path: &Path, args: &str, o: &VideoOptions) -> Result<Self> {
        let stem = path.file_stem().unwrap_or_default().to_string_lossy();
        let ext = path.extension().unwrap_or_default().to_string_lossy();
        let pid = std::process::id();
        let temp = path.with_file_name(format!("{stem}.part{pid}.{ext}"));
        let program = o.ffmpeg.clone().unwrap_or_else(|| "ffmpeg".into());
        // "file:" keeps names with ':' or a leading '-' from being misread.
        let mut out = OsString::from("file:");
        out.push(&temp);
        let mut child = Command::new(&program)
            .args(["-hide_banner", "-loglevel", "error", "-y"])
            .args(["-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size"])
            .arg(format!("{}x{}", o.style.width, o.style.height))
            .arg("-framerate")
            .arg(o.fps.to_string())
            .args(["-i", "pipe:0"])
            .args(args.split(' '))
            .arg(out)
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| {
                Error::Encoder(format!(
                    "cannot run '{}' ({e}). Install ffmpeg (https://ffmpeg.org) or write \
                     an image sequence such as frame_%04d.png, which works without it",
                    program.display()
                ))
            })?;
        let stdin = child.stdin.take();
        let mut pipe = child.stderr.take().expect("stderr is piped");
        let stderr = std::thread::spawn(move || {
            let mut text = Vec::new();
            let _ = pipe.read_to_end(&mut text);
            String::from_utf8_lossy(&text).trim().to_string()
        });
        Ok(Encoder {
            child,
            stdin,
            stderr: Some(stderr),
            temp,
            path: path.to_path_buf(),
            finished: false,
        })
    }

    fn write(&mut self, bytes: &[u8]) -> Result<()> {
        let stdin = self.stdin.as_mut().expect("encoder is running");
        match stdin.write_all(bytes) {
            Ok(()) => Ok(()),
            // ffmpeg quit early: its own message explains more than "broken pipe".
            Err(e) => {
                self.wait()?;
                Err(e.into())
            }
        }
    }

    /// Close the input and wait for ffmpeg to end.
    fn wait(&mut self) -> Result<()> {
        drop(self.stdin.take());
        let status = self.child.wait()?;
        let message = self.stderr.take().and_then(|t| t.join().ok());
        if status.success() {
            Ok(())
        } else {
            let message = message.unwrap_or_default();
            Err(Error::Encoder(format!(
                "ffmpeg failed ({status}): {message}"
            )))
        }
    }

    fn finish(mut self) -> Result<()> {
        self.wait()?;
        std::fs::rename(&self.temp, &self.path)?;
        self.finished = true;
        Ok(())
    }
}

impl Drop for Encoder {
    fn drop(&mut self) {
        if !self.finished {
            drop(self.stdin.take());
            let _ = self.child.kill();
            let _ = self.child.wait();
            let _ = std::fs::remove_file(&self.temp);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::split_pattern;

    #[test]
    fn frame_number_placeholders() {
        assert_eq!(split_pattern("a/f_%04d.png"), Some(("a/f_", ".png", 4)));
        assert_eq!(split_pattern("%d.png"), Some(("", ".png", 0)));
        assert_eq!(split_pattern("plain.png"), None);
        assert_eq!(split_pattern("100%_red.png"), None);
        assert_eq!(split_pattern("%4d.png"), None);
    }
}
