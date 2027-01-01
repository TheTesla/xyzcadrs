//! f(x, y, z, t): a music video made of implicit functions.

mod beat;
mod film;
mod flight;
mod march;
mod shapes;
mod simd;
mod stage;
mod watch;

use film::Develop;
use march::{draw, Quality};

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
    let q = Quality { width: w, height: h, samples };
    march::LINES.store(h, std::sync::atomic::Ordering::Relaxed);
    match args[0].as_str() {
        // demo sheet out.png beat beat ...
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
        other => panic!("unknown command {other}"),
    }
}

/// The picture at a beat, exposed for half the time until the next one.
fn picture(b: f64, q: Quality, fps: f64, seed: u32) -> Vec<u8> {
    let open = beat::beat(0.5 / fps);
    let mut film = if b < 64.0 {
        show(b, open, q, seed, stage::Stage::at)
    } else if b < 96.0 {
        show(b, open, q, seed, flight::Flight::at)
    } else {
        show(b, open, q, seed, watch::Watch::at)
    };
    film.settle(q.samples);
    film.develop(&Develop::default(), seed)
}

fn show<S: march::Scene>(
    start: f64,
    open: f64,
    q: Quality,
    seed: u32,
    at: impl Fn(f64) -> S,
) -> film::Film {
    let n = q.samples.min(8);
    let moment = |i: f64| at(start + open * i / n as f64);
    let states: Vec<S> = (0..n).map(|i| moment(i as f64 + 0.5)).collect();
    let cams: Vec<_> = (0..=n).map(|i| moment(i as f64).cam()).collect();
    draw(&states, &cams, q, seed)
}
