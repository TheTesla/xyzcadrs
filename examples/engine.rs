//! Assembly of a single-cylinder engine (half section), which then runs.
//! `cargo run --release --example engine [out.mp4] [seconds]` (needs ffmpeg)
//!
//! Every part is one field in its installed position; `path` moves it there.
//! The crank axis is x, the cylinder axis z.
use std::f64::consts::TAU;
use xyzcadrs::raster::Style;
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

const CRANK: f64 = 10.0; // crank radius
const ROD: f64 = 36.0; // length of the connecting rod
const START: f64 = 15.4; // the engine starts running (s)
const LENGTH: f64 = 22.0;

const ALUMINIUM: u8 = 1;
const STEEL: u8 = 2;
const ROD_STEEL: u8 = 3;
const PISTON: u8 = 4;
const BRASS: u8 = 5;
const CERAMIC: u8 = 6;
const HEAD: u8 = 7;
const FLYWHEEL: u8 = 8;

fn hyp(a: f64, b: f64) -> f64 {
    a.hypot(b)
}

/// Distance from the segment (0, z0)..(0, z1) in a plane.
fn segment(y: f64, z: f64, z0: f64, z1: f64) -> f64 {
    hyp(y, z - z.clamp(z0, z1))
}

fn solid(inside: bool, material: u8) -> u8 {
    if inside {
        material
    } else {
        0
    }
}

fn crankcase([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(y, z);
    let shell = x.abs() < 24.0 && r < 22.0 && !(x.abs() < 19.0 && r < 18.5);
    let bearing = x.abs() > 18.0 && x.abs() < 27.0 && r < 9.0;
    let flange = hyp(x, y) < 20.0 && z > 15.0 && z < 21.8;
    let foot = x.abs() < 28.0 && y < 25.0 && z > -25.0 && z < -20.0;
    let bore = (z > 0.0 && hyp(x, y) < 12.3) || r < 5.2;
    solid(
        y > 0.0 && (shell || bearing || flange || foot) && !bore,
        ALUMINIUM,
    )
}

/// One half of the built-up crankshaft; `side` -1 carries the crank pin.
fn crank_half([x, y, z]: [f64; 3], side: f64) -> u8 {
    let u = x * side;
    let r = hyp(y, z);
    let pin = hyp(y, z - CRANK);
    let journal = u > 8.0 && u < 38.0 && r < 5.0;
    let web =
        u > 5.0 && u < 9.5 && (segment(y, z, 0.0, CRANK) < 6.5 || (r < 16.5 && z < -0.6 * y.abs()));
    if side < 0.0 {
        solid(journal || web || (u < 5.5 && u > -9.0 && pin < 4.0), STEEL)
    } else {
        solid((journal || web) && pin > 4.2, STEEL)
    }
}

/// Connecting rod with the crank pin at the origin.
fn rod([x, y, z]: [f64; 3]) -> u8 {
    let (big, small) = (hyp(y, z), hyp(y, z - ROD));
    let eyes = x.abs() < 4.4 && (big < 7.0 || small < 5.0);
    let shank = z > 0.0 && z < ROD && y.abs() < 4.6 - 0.05 * z && x.abs() < 2.8;
    let recess = z > 9.0 && z < ROD - 7.5 && y.abs() < 2.6 - 0.05 * z && x.abs() > 1.2;
    solid(
        (eyes || shank && !recess) && big > 4.2 && small > 3.1,
        ROD_STEEL,
    )
}

/// Piston with the piston pin at the origin.
fn piston([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(x, y);
    let groove = [3.6, 6.2].iter().any(|g| (z - g).abs() < 0.6) && r > 11.0;
    let hollow = z < 5.2 && r < 9.8 && (x.abs() < 5.0 || hyp(y, z) > 5.0);
    solid(
        z > -7.0 && z < 9.0 && r < 11.9 && !groove && !hollow && hyp(y, z) > 3.0,
        PISTON,
    )
}

fn piston_pin([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(y, z);
    solid(x.abs() < 11.0 && r < 2.9 && r > 1.2, BRASS)
}

fn cylinder([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(x, y);
    let fin = z > 27.0 && (z - 27.0).rem_euclid(4.0) < 1.6 && r < 21.0;
    let flange = z < 25.0 && r < 20.0;
    solid(
        y > 0.0 && z > 22.0 && z < 58.0 && r > 12.1 && (r < 14.8 || fin || flange),
        ALUMINIUM,
    )
}

fn head([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(x, y);
    let plate = z < 64.0 && r < 21.0;
    let fin = z < 72.0 && (y - 2.0).rem_euclid(4.0) < 1.7 && r < 20.0 && r > 6.5;
    let chamber = r * r + (z - 53.0).powi(2) < 81.0;
    solid(
        y > 0.0 && z > 58.2 && (plate || fin) && !chamber && r > 3.0,
        HEAD,
    )
}

fn spark_plug([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(x, y);
    let hex = (0..3)
        .map(|i| {
            let (s, c) = (TAU * f64::from(i) / 6.0).sin_cos();
            (c * x + s * y).abs()
        })
        .fold(0.0, f64::max);
    match z {
        z if !(57.0..84.0).contains(&z) => 0,
        z if z < 59.0 => solid(r < 1.0, STEEL),
        z if z < 65.0 => solid(r < 2.9 - 0.35 * (TAU * z / 1.5).cos().max(0.0), STEEL),
        z if z < 70.0 => solid(hex < 5.2, STEEL),
        z if z < 80.0 => solid(r < 3.0 + 0.35 * (TAU * z / 2.5).sin(), CERAMIC),
        _ => solid(r < 1.8, BRASS),
    }
}

fn flywheel([x, y, z]: [f64; 3]) -> u8 {
    let r = hyp(y, z);
    let a = z.atan2(y).rem_euclid(TAU / 5.0) - TAU / 10.0;
    let hole = hyp(r * a.cos() - 11.5, r * a.sin()) < 3.6;
    let rim = x > 29.5 && x < 37.0 && r > 16.5;
    let disc = x > 31.5 && x < 35.0 && !hole;
    let hub = x > 29.5 && x < 37.0 && r < 7.5;
    solid(r < 20.0 && r > 5.1 && (rim || disc || hub), FLYWHEEL)
}

/// Way points `(time, offset from the installed position)`.
type Path = &'static [(f64, [f64; 3])];

const PARTS: usize = 10;
const PATHS: [Path; PARTS] = [
    // crankcase
    &[(0.0, [0.0, 0.0, 0.0])],
    // crankshaft, left half with the pin
    &[
        (1.0, [-55.0, -50.0, 0.0]),
        (2.2, [0.0, -50.0, 0.0]),
        (5.2, [0.0, -50.0, 0.0]),
        (6.4, [0.0, 0.0, 0.0]),
    ],
    // connecting rod: slides onto the pin
    &[
        (2.0, [100.0, -50.0, 15.0]),
        (3.1, [28.0, -50.0, 0.0]),
        (3.9, [0.0, -50.0, 0.0]),
        (5.2, [0.0, -50.0, 0.0]),
        (6.4, [0.0, 0.0, 0.0]),
    ],
    // crankshaft, right half
    &[
        (3.8, [50.0, -50.0, 0.0]),
        (4.9, [0.0, -50.0, 0.0]),
        (5.2, [0.0, -50.0, 0.0]),
        (6.4, [0.0, 0.0, 0.0]),
    ],
    // piston
    &[
        (6.2, [65.0, -45.0, 5.0]),
        (7.2, [0.0, 0.0, 30.0]),
        (7.9, [0.0, 0.0, 0.0]),
    ],
    // piston pin
    &[
        (7.6, [65.0, -45.0, 30.0]),
        (8.5, [32.0, 0.0, 0.0]),
        (9.1, [0.0, 0.0, 0.0]),
    ],
    // cylinder
    &[
        (8.9, [-65.0, 0.0, 35.0]),
        (10.0, [0.0, 0.0, 42.0]),
        (11.0, [0.0, 0.0, 0.0]),
    ],
    // cylinder head
    &[
        (10.7, [5.0, 0.0, 38.0]),
        (11.2, [0.0, 0.0, 30.0]),
        (12.0, [0.0, 0.0, 0.0]),
    ],
    // spark plug
    &[
        (11.8, [55.0, 0.0, 22.0]),
        (12.7, [0.0, 0.0, 20.0]),
        (14.0, [0.0, 0.0, 0.0]),
    ],
    // flywheel
    &[
        (12.8, [-125.0, -20.0, 45.0]),
        (13.7, [-20.0, -75.0, 10.0]), // passes in front of the engine
        (14.5, [35.0, 0.0, 0.0]),
        (15.1, [0.0, 0.0, 0.0]),
    ],
];

fn smooth(u: f64) -> f64 {
    let u = u.clamp(0.0, 1.0);
    u * u * (3.0 - 2.0 * u)
}

fn offset(path: Path, t: f64) -> [f64; 3] {
    let mut at = path[0].1;
    for w in path.windows(2) {
        let ((t0, _), (t1, to)) = (w[0], w[1]);
        if t > t0 {
            let u = smooth((t - t0) / (t1 - t0));
            at = std::array::from_fn(|i| at[i] + (to[i] - at[i]) * u);
        }
    }
    at
}

/// Crank angle: at rest during the assembly, then up to 0.9 revolutions/s.
fn crank_angle(t: f64) -> f64 {
    let s = (t - START).max(0.0);
    let ramp = s.min(2.0);
    TAU * 0.9 * (ramp * ramp / 4.0 + (s - ramp))
}

/// Rotate around the x axis by `angle`.
fn turn([x, y, z]: [f64; 3], angle: f64) -> [f64; 3] {
    let (s, c) = angle.sin_cos();
    [x, c * y - s * z, s * y + c * z]
}

fn engine(p: [f64; 3], frame: Frame) -> u8 {
    let t = frame.time;
    let o = offset(PATHS[frame.part], t);
    let q: [f64; 3] = std::array::from_fn(|i| p[i] - o[i]);
    let angle = crank_angle(t);
    // Positions of the crank pin and the piston pin.
    let (pin_y, pin_z) = (CRANK * angle.sin(), CRANK * angle.cos());
    let lift = pin_z + (ROD * ROD - pin_y * pin_y).sqrt();
    let on_piston = [q[0], q[1], q[2] - lift];
    match frame.part {
        0 => crankcase(q),
        1 => crank_half(turn(q, angle), -1.0),
        2 => rod(turn(
            [q[0], q[1] - pin_y, q[2] - pin_z],
            -(pin_y / ROD).asin(),
        )),
        3 => crank_half(turn(q, angle), 1.0),
        4 => piston(on_piston),
        5 => piston_pin(on_piston),
        6 => cylinder(q),
        7 => head(q),
        8 => {
            // Screwed in: turns while it moves down the last 20 mm.
            let (s, c) = (o[2].min(20.0) * TAU / 8.0).sin_cos();
            spark_plug([c * q[0] - s * q[1], s * q[0] + c * q[1], q[2]])
        }
        _ => flywheel(turn(q, angle)),
    }
}

fn camera(frame: Frame) -> Camera {
    let t = frame.time;
    let near = smooth((t - 12.5) / 3.5);
    let azimuth = -90.0 + 14.0 + 10.0 * (TAU * t / LENGTH).sin() + 12.0 * near;
    let distance = 345.0 - 125.0 * near;
    let target = [0.0, 0.0, 39.0 - 11.0 * near];
    Camera::orbit(target, distance, azimuth, 14.0 + 6.0 * near).with_fov(30.0)
}

fn lights(frame: Frame) -> Vec<Light> {
    vec![
        Light::ambient(0.2),
        Light::directional([0.6, 0.9, -1.0], 0.65),
        Light::point([-150.0, -120.0, 60.0], 0.25).with_color([0.7, 0.85, 1.0]),
        Light::point(camera(frame).position, 0.25),
    ]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let out = args.next().unwrap_or_else(|| "engine.mp4".into());
    let seconds = args.next().map_or(LENGTH, |s| s.parse().expect("seconds"));
    let fps = 25.0;
    let options = VideoOptions {
        frames: (seconds * fps) as usize,
        fps,
        parts: PARTS,
        res: 0.3,
        style: Style {
            background: [0.13, 0.15, 0.19],
            colors: vec![
                (ALUMINIUM, [0.72, 0.75, 0.79]),
                (STEEL, [0.50, 0.54, 0.60]),
                (ROD_STEEL, [0.20, 0.52, 0.80]),
                (PISTON, [0.90, 0.56, 0.20]),
                (BRASS, [0.88, 0.74, 0.30]),
                (CERAMIC, [0.96, 0.96, 0.94]),
                (HEAD, [0.42, 0.68, 0.52]),
                (FLYWHEEL, [0.76, 0.27, 0.25]),
            ],
            ..Style::default()
        },
        // All parts stay within this volume; no part is smaller than the
        // 2 mm grid that this budget allows for the search.
        min_val: -135.0,
        max_val: 135.0,
        eval_limit: 2_500_000,
        ..VideoOptions::default()
    };
    render_video(&engine, &camera, &lights, &out, &options).unwrap();
}
