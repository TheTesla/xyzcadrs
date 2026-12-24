//! Video rendering: frame order, parallelism, encoders and error handling.

use std::path::{Path, PathBuf};
use std::process::Command;

use xyzcadrs::raster::Style;
use xyzcadrs::video::render_video_with;
use xyzcadrs::{render_frame, Camera, Error, Frame, Light, VideoOptions};

/// Ball whose radius grows from 4 mm by 1 mm per frame.
fn growing(p: [f64; 3], f: Frame) -> u8 {
    let r = 4.0 + f.index as f64;
    u8::from(p[0] * p[0] + p[1] * p[1] + p[2] * p[2] < r * r)
}

fn camera(_: Frame) -> Camera {
    Camera::orbit([0.0; 3], 60.0, 20.0, 20.0)
}

fn lights(_: Frame) -> Vec<Light> {
    vec![Light::ambient(1.0)]
}

fn options(frames: usize) -> VideoOptions {
    VideoOptions {
        frames,
        fps: 10.0,
        res: 1.0,
        style: Style {
            width: 96,
            height: 64,
            background: [0.0; 3],
            ..Style::default()
        },
        ..VideoOptions::default()
    }
}

fn temp_dir(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("xyzcadrs_{name}_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

fn files(dir: &Path) -> Vec<String> {
    let mut names: Vec<String> = std::fs::read_dir(dir)
        .unwrap()
        .map(|e| e.unwrap().file_name().into_string().unwrap())
        .collect();
    names.sort();
    names
}

fn have_ffmpeg() -> bool {
    let found = Command::new("ffmpeg").arg("-version").output().is_ok();
    if !found {
        eprintln!("ffmpeg not found, encoder test skipped");
    }
    found
}

fn lit(rgb: &[u8]) -> usize {
    rgb.chunks(3).filter(|p| p[0] > 90).count()
}

#[test]
fn still_parts_are_meshed_once() {
    use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
    let calls = AtomicUsize::new(0);
    let field = |p: [f64; 3], f: Frame| {
        if f.part == 0 {
            calls.fetch_add(1, Relaxed);
            return u8::from(p.iter().all(|c| c.abs() < 4.0));
        }
        u8::from((p[0] - f.time).hypot(p[1]).hypot(p[2]) < 5.0)
    };
    let dir = std::env::temp_dir().join(format!("xyzcadrs-still-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let camera = |_: Frame| Camera::look_at([40.0, 30.0, 20.0], [0.0; 3]);
    let lights = |_: Frame| vec![Light::ambient(0.5)];
    let mut counts = Vec::new();
    let mut images = Vec::new();
    for still in [vec![], vec![0]] {
        calls.store(0, Relaxed);
        let mut o = VideoOptions {
            frames: 4,
            parts: 2,
            still,
            ..VideoOptions::default()
        };
        (o.style.width, o.style.height) = (64, 48);
        let name = dir.join("f%d.png");
        xyzcadrs::render_video(&field, &camera, &lights, name, &o).unwrap();
        counts.push(calls.load(Relaxed));
        images.push(std::fs::read(dir.join("f3.png")).unwrap());
        o.still = vec![2];
        assert!(xyzcadrs::render_frame(&field, &camera, &lights, o.frame(0), &o).is_err());
    }
    std::fs::remove_dir_all(&dir).unwrap();
    assert_eq!(counts[0], 4 * counts[1]);
    assert!(images[0] == images[1], "same picture");
}

#[test]
fn png_sequence_has_every_frame_in_order() {
    let dir = temp_dir("png");
    for parallel in [1, 3, 0] {
        let o = VideoOptions {
            parallel,
            ..options(8)
        };
        let mut seen = Vec::new();
        let summary = render_video_with(
            &growing,
            &camera,
            &lights,
            dir.join("f_%03d.png"),
            &o,
            &mut |done| {
                seen.push(done);
                true
            },
        )
        .unwrap();
        assert_eq!((summary.frames, summary.empty_frames), (8, 0));
        assert_eq!((seen[0], *seen.last().unwrap()), (0, 8));
        assert_eq!(files(&dir).len(), 8, "only images are written");
        for i in 0..8 {
            let file = std::fs::File::open(dir.join(format!("f_{i:03}.png"))).unwrap();
            let mut reader = png::Decoder::new(file).read_info().unwrap();
            let mut rgb = vec![0; reader.output_buffer_size()];
            reader.next_frame(&mut rgb).unwrap();
            let single = render_frame(&growing, &camera, &lights, o.frame(i), &o).unwrap();
            assert!(rgb == single.rgb, "frame {i}, parallel {parallel}");
        }
        for name in files(&dir) {
            std::fs::remove_file(dir.join(name)).unwrap();
        }
    }
    std::fs::remove_dir(&dir).unwrap();
}

#[test]
fn encoded_videos_decode_to_the_rendered_frames() {
    if !have_ffmpeg() {
        return;
    }
    let dir = temp_dir("enc");
    let o = options(9);
    for ext in ["mp4", "mov", "mkv", "webm", "gif"] {
        let path = dir.join(format!("-a:b.{ext}"));
        render_video_with(&growing, &camera, &lights, &path, &o, &mut |_| true).unwrap();
        let mut input = std::ffi::OsString::from("file:");
        input.push(&path);
        let out = Command::new("ffmpeg")
            .args(["-loglevel", "error", "-i"])
            .arg(input)
            .args(["-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
            .output()
            .unwrap();
        let frame_size = 96 * 64 * 3;
        assert_eq!(out.stdout.len(), 9 * frame_size, "{ext}");
        for (i, decoded) in out.stdout.chunks(frame_size).enumerate() {
            let img = render_frame(&growing, &camera, &lights, o.frame(i), &o).unwrap();
            let (a, b) = (lit(decoded) as f64, lit(&img.rgb) as f64);
            assert!((a - b).abs() < 0.05 * b, "{ext} frame {i}: {a} vs {b}");
        }
    }
    assert_eq!(files(&dir).len(), 5, "no temporary files left");
    std::fs::remove_dir_all(&dir).unwrap();
}

#[test]
fn failures_keep_an_existing_video() {
    if !have_ffmpeg() {
        return;
    }
    let dir = temp_dir("keep");
    let path = dir.join("v.mp4");
    std::fs::write(&path, "old").unwrap();
    let cancelled = render_video_with(&growing, &camera, &lights, &path, &options(50), &mut |d| {
        d == 0
    });
    assert!(matches!(cancelled, Err(Error::Cancelled)));
    let bad_camera = |f: Frame| match f.index {
        5 => Camera::look_at([0.0; 3], [0.0; 3]),
        _ => camera(f),
    };
    let failed = render_video_with(
        &growing,
        &bad_camera,
        &lights,
        &path,
        &options(9),
        &mut |_| true,
    );
    assert!(matches!(failed, Err(Error::InvalidVideo(_))));
    assert_eq!(files(&dir), ["v.mp4"]);
    assert_eq!(std::fs::read(&path).unwrap(), b"old");
    std::fs::remove_dir_all(&dir).unwrap();
}

#[test]
fn frames_without_material_are_empty() {
    let dir = temp_dir("empty");
    let late = |p: [f64; 3], f: Frame| if f.time < 0.2 { 0 } else { growing(p, f) };
    let mut o = options(4);
    (o.min_val, o.max_val, o.eval_limit) = (-50.0, 50.0, 100_000);
    let path = dir.join("%d.png");
    let s = render_video_with(&late, &camera, &lights, &path, &o, &mut |_| true).unwrap();
    assert_eq!((s.frames, s.empty_frames), (4, 2));
    let never = |_: [f64; 3], _: Frame| 0u8;
    let r = render_video_with(&never, &camera, &lights, &path, &o, &mut |_| true);
    assert!(matches!(r, Err(Error::NoSolidFound { .. })));
    std::fs::remove_dir_all(&dir).unwrap();
}

#[test]
fn bad_output_settings_are_explained() {
    let run = |name: &str, o: &VideoOptions| {
        render_video_with(&growing, &camera, &lights, name, o, &mut |_| true)
            .unwrap_err()
            .to_string()
    };
    assert!(run("x.avi", &options(2)).contains("unknown video format"));
    assert!(run("x.png", &options(2)).contains("placeholder"));
    assert!(run("x_%d.png", &options(0)).contains("at least 1 frame"));
    let mut odd = options(2);
    odd.style.width = 95;
    assert!(run("x.mp4", &odd).contains("even width"));
    let mut missing = options(2);
    missing.ffmpeg = Some("/nonexistent/ffmpeg".into());
    assert!(run("x.mp4", &missing).contains("Install ffmpeg"));
}

#[test]
fn separate_parts_are_all_drawn() {
    // Two disjoint balls and a third part that is never there.
    let field = |p: [f64; 3], f: Frame| {
        let y = [-15.0, 15.0, f64::NAN][f.part];
        u8::from(p[0].powi(2) + (p[1] - y).powi(2) + p[2].powi(2) < 25.0)
    };
    let mut o = options(1);
    (o.min_val, o.max_val, o.eval_limit) = (-50.0, 50.0, 100_000);
    let front = |_: Frame| Camera::orbit([0.0; 3], 60.0, 0.0, 0.0);
    let mut draw = |parts| {
        o.parts = parts;
        render_frame(&field, &front, &lights, o.frame(0), &o)
    };
    let (one, all) = (draw(1).unwrap(), draw(3).unwrap());
    for (x, in_one, in_all) in [(25, true, true), (70, false, true), (48, false, false)] {
        assert_eq!(one.pixel(x, 32)[0] > 90, in_one, "x {x}");
        assert_eq!(all.pixel(x, 32)[0] > 90, in_all, "x {x}");
    }
    assert!(draw(0).is_err());
}

#[test]
fn known_inside_points_and_part_resolutions() {
    use xyzcadrs::video::Inside;
    let field = |p: [f64; 3], f: Frame| {
        let y = [-15.0, 15.0][f.part];
        u8::from(p[0].powi(2) + (p[1] - y).powi(2) + p[2].powi(2) < 25.0)
    };
    let front = |_: Frame| Camera::orbit([0.0; 3], 60.0, 0.0, 0.0);
    let mut o = options(1);
    o.parts = 2;
    let draw = |o: &VideoOptions| render_frame(&field, &front, &lights, o.frame(0), o).unwrap();
    let searched = draw(&o);
    // Second point is wrong: that part is searched as usual.
    o.inside = Some(Inside::new(|f| [[0.0, -14.0, 1.0], [0.0; 3]][f.part]));
    assert!(draw(&o) == searched);
    // The point replaces the search: nothing else can find the part here.
    o.eval_limit = 1;
    assert!(lit(&draw(&o).rgb) * 2 <= lit(&searched.rgb) + 8);
    o.eval_limit = 0;
    o.part_res = vec![0.5];
    assert!(draw(&o) != searched);
    o.part_res = vec![0.0];
    assert!(render_frame(&field, &front, &lights, o.frame(0), &o).is_err());
}
