//! f(x, y, z, t): a music video made of implicit functions.

use demo::{beat, film, flight, march, stage, watch, word};
use demo::film::Develop;
use demo::march::{draw, Cam, Quality};
use rayon::prelude::*;

fn arg(name: &str) -> Option<String> {
    let args: Vec<String> = std::env::args().collect();
    let key = format!("--{name}=");
    args.iter().find_map(|a| a.strip_prefix(&key).map(str::to_string))
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).filter(|a| !a.starts_with("--")).collect();
    let (w, h) = arg("size")
        .and_then(|s| s.split_once('x').map(|(a, b)| (a.parse().unwrap(), b.parse().unwrap())))
        .unwrap_or((960, 540));
    let samples = arg("spp").map_or(4, |s| s.parse().unwrap());
    let fps: f64 = arg("fps").map_or(60.0, |s| s.parse().unwrap());
    let error = arg("error").map_or(0.012, |s| s.parse().unwrap());
    let q = Quality { width: w, height: h, samples, error };
    march::LINES.store(h, std::sync::atomic::Ordering::Relaxed);
    match args[0].as_str() {
        // demo sheet out.png beat beat ...: also with another camera, see `other`
        "sheet" => {
            let times: Vec<f64> = args[2..].iter().map(|a| a.parse().unwrap()).collect();
            let cols = arg("cols").map_or(3, |s| s.parse().unwrap()).min(times.len());
            let rows = times.len().div_ceil(cols);
            let mut all = vec![0u8; w * cols * h * rows * 3];
            for (i, b) in times.iter().enumerate() {
                let t0 = std::time::Instant::now();
                let rgb = picture(*b, q, fps, i as u32);
                println!("beat {b}: {:.2} s", t0.elapsed().as_secs_f32());
                let (x0, y0) = (i % cols * w, i / cols * h);
                for y in 0..h {
                    let to = ((y0 + y) * w * cols + x0) * 3;
                    all[to..to + w * 3].copy_from_slice(&rgb[y * w * 3..(y + 1) * w * 3]);
                }
            }
            film::write_png(&args[1], w * cols, h * rows, &all);
        }
        // demo film folder [first last]: segments of two seconds, those that
        // are there already are kept.
        "film" => {
            let all = (beat::seconds(beat::BEATS) * fps).round() as usize;
            let number = |i: usize| args.get(i).map(|a| a.parse::<usize>().unwrap());
            let size = (2.0 * fps) as usize;
            let (first, last) = (number(2).unwrap_or(0), number(3).unwrap_or(all.div_ceil(size)));
            std::fs::create_dir_all(&args[1]).expect("cannot create the folder");
            for part in first..last.min(all.div_ceil(size)) {
                let path = format!("{}/{part:03}.mkv", args[1]);
                if std::path::Path::new(&path).exists() {
                    continue;
                }
                let t0 = std::time::Instant::now();
                let now = format!("{path}.part");
                let frames = part * size..((part + 1) * size).min(all);
                let n = frames.len();
                encode(&now, (w, h), fps, frames.map(|i| picture(beat::beat(i as f64 / fps), q, fps, i as u32)));
                std::fs::rename(&now, &path).expect("cannot rename the segment");
                println!("{path}: {:.2} s per picture", t0.elapsed().as_secs_f32() / n as f32);
            }
        }
        other => panic!("unknown command {other}"),
    }
}

/// Let ffmpeg store pictures, almost without loss.
fn encode(path: &str, (w, h): (usize, usize), fps: f64, pictures: impl Iterator<Item = Vec<u8>>) {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let mut child = Command::new("ffmpeg")
        .args(["-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24"])
        .args(["-s", &format!("{w}x{h}"), "-r", &fps.to_string(), "-i", "-"])
        .args(["-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-pix_fmt", "yuv444p"])
        .args(["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"])
        .args(["-vf", "scale=out_color_matrix=bt709", "-f", "matroska", path])
        .stdin(Stdio::piped())
        .spawn()
        .expect("cannot start ffmpeg");
    let mut to = child.stdin.take().unwrap();
    for rgb in pictures {
        to.write_all(&rgb).expect("ffmpeg has stopped");
    }
    drop(to);
    assert!(child.wait().unwrap().success(), "ffmpeg failed");
}

/// Another camera than that of the film, for posters:
/// --eye=x,y,z --aim=x,y,z --fov=degrees --lens=radius --focus=distance
fn other() -> Option<Cam> {
    let point = |name: &str| {
        let v: Vec<f32> = arg(name)?.split(',').map(|q| q.parse().unwrap()).collect();
        Some([v[0], v[1], v[2]])
    };
    let number = |name: &str, or: f32| arg(name).map_or(or, |q| q.parse().unwrap());
    Some(Cam::new(point("eye")?, point("aim")?, number("fov", 38.0)).lens(number("lens", 0.0), number("focus", 0.0)))
}

/// The picture at a beat, exposed for half the time until the next one.
fn picture(b: f64, q: Quality, fps: f64, seed: u32) -> Vec<u8> {
    let look = look(b);
    if look.fade >= 1.0 {
        return vec![0; q.width * q.height * 3];
    }
    let open = beat::beat(0.5 / fps);
    let mut film = if b < 64.0 {
        show(b, open, 64, q, seed, |t, _| stage::Stage::at(t))
    } else if b < 96.0 {
        show(b, open, 64, q, seed, |t, _| flight::Flight::at(t))
    } else if b < word::START {
        show(b, open, 64, q, seed, |t, _| watch::Watch::at(t))
    } else {
        show(b, open, 8, q, seed, word::Word::at)
    };
    film.settle(q.samples);
    film.develop(&look, seed)
}

/// Flashes, glow and fades.
fn look(t: f64) -> Develop {
    use demo::beat::{glide, hit, pulse, ramp};
    let mut d = Develop::default();
    let drop = (64.0..92.0).contains(&t) || (word::FULL..word::LAST).contains(&t);
    let p = if drop { pulse(t, 1.0, 5.0) } else { 0.0 };
    d.fringe = 1.0 + 5.0 * p;
    d.exposure = 1.0 + 0.10 * p;
    d.flash = 0.85 * hit(t, 64.0, 3.5) + 0.30 * ramp(t, 63.7, 64.0).powi(2) * if t < 64.0 { 1.0 } else { 0.0 }
        + 0.90 * hit(t, word::START, 4.0)
        + 0.30 * hit(t, word::FULL, 4.0)
        + 0.30 * hit(t, 152.0, 4.0)
        + 0.40 * hit(t, word::LAST, 2.5);
    d.flash = d.flash.min(1.0);
    (d.bloom, d.streak) = match t {
        t if t < 64.0 => (0.075, 0.10),
        t if t < 96.0 => (0.07, 0.06),
        t if t < word::START => (0.055, 0.05),
        _ => (0.085, 0.16),
    };
    d.fade = (1.0 - glide(t, 0.0, 1.5)).max(0.0);
    if (96.0..word::START).contains(&t) {
        // Out of the white noise into the silence, and dark before the drop.
        d.fade = (1.0 - ramp(t, 96.0, 96.25)).max(glide(t, 127.45, 127.85));
    }
    if t >= word::BLACK {
        d.fade = 1.0;
    }
    d
}

fn show<S: march::Scene>(
    start: f64,
    open: f64,
    n: usize,
    q: Quality,
    seed: u32,
    at: impl Fn(f64, f64) -> S + Sync,
) -> film::Film {
    let moment = |i: f64| {
        let mut s = at(start + open * i / n as f64, open / n as f64);
        if let Some(cam) = other() {
            s.seen(cam);
        }
        s
    };
    let states: Vec<S> = (0..n).into_par_iter().map(|i| moment(i as f64 + 0.5)).collect();
    let cams: Vec<_> = (0..=n).map(|i| moment(i as f64).cam()).collect();
    draw(&states, &cams, q, seed)
}
