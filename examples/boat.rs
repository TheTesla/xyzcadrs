//! An inflatable boat is pumped up at a lake, then somebody rows it.
//! `cargo run --release --example boat [out.mp4] [from] [to]` (seconds)
//!
//! The coated fabric does not stretch: a flat hose and a round one have the
//! same circumference. Air spreads from the valve in both directions along
//! the hose, folds smooth out as the pressure rises. 1 unit = 10 cm.
mod shapes;

use shapes::*;
use std::f64::consts::{PI, TAU};
use xyzcadrs::raster::Style;
use xyzcadrs::video::Inside;
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

const LENGTH: f64 = 50.0;
const FPS: f64 = 24.0;
/// The boat is on the water from here on.
const AFLOAT: f64 = 35.0;

const SAND: u8 = 1;
const STONE: u8 = 2;
const WATER: u8 = 3;
const HULL: u8 = 4;
const TRIM: u8 = 5;
const KEEL: u8 = 6;
const FLOOR: u8 = 7;
const SEAT: u8 = 8;
const ROPE: u8 = 9;
const RUBBER: u8 = 10;
const PUMP: u8 = 11;
const METAL: u8 = 12;
const WOOD: u8 = 13;
const REED: u8 = 14;
const FOREST: u8 = 15;
const HILL: u8 = 16;
const LAMP: u8 = 17;
const WET: u8 = 18;
const SKIN: u8 = 19;
const HAIR: u8 = 20;
const STRAW: u8 = 21;
const VEST: u8 = 22;
const SHIRT: u8 = 23;
const JEANS: u8 = 24;
const LIP: u8 = 25;
const CHEEK: u8 = 26;

fn colors() -> Vec<(u8, V)> {
    vec![
        (SAND, [0.80, 0.71, 0.55]),
        (STONE, [0.53, 0.51, 0.48]),
        (WATER, [0.13, 0.27, 0.31]),
        (HULL, [0.93, 0.47, 0.10]),
        (TRIM, [0.95, 0.94, 0.90]),
        (KEEL, [0.17, 0.19, 0.22]),
        (FLOOR, [0.36, 0.40, 0.44]),
        (SEAT, [0.25, 0.29, 0.34]),
        (ROPE, [0.12, 0.17, 0.34]),
        (RUBBER, [0.09, 0.09, 0.10]),
        (PUMP, [0.80, 0.16, 0.13]),
        (METAL, [0.70, 0.72, 0.74]),
        (WOOD, [0.68, 0.48, 0.28]),
        (REED, [0.47, 0.55, 0.28]),
        (FOREST, [0.31, 0.43, 0.37]),
        (HILL, [0.56, 0.67, 0.74]),
        (LAMP, [0.35, 0.95, 0.40]),
        (WET, [0.55, 0.47, 0.35]),
        (SKIN, [0.93, 0.72, 0.58]),
        (HAIR, [0.36, 0.20, 0.11]),
        (STRAW, [0.90, 0.77, 0.49]),
        (VEST, [0.97, 0.80, 0.10]),
        (SHIRT, [0.20, 0.45, 0.68]),
        (JEANS, [0.22, 0.30, 0.46]),
        (LIP, [0.78, 0.30, 0.30]),
        (CHEEK, [0.94, 0.58, 0.50]),
    ]
}

fn gloss() -> Vec<(u8, f64)> {
    vec![
        (SAND, 0.0),
        (STONE, 0.05),
        (WATER, 1.0),
        (HULL, 0.55),
        (TRIM, 0.45),
        (KEEL, 0.45),
        (FLOOR, 0.3),
        (SEAT, 0.4),
        (ROPE, 0.0),
        (RUBBER, 0.3),
        (PUMP, 0.6),
        (METAL, 0.9),
        (WOOD, 0.35),
        (REED, 0.05),
        (FOREST, 0.0),
        (HILL, 0.0),
        (WET, 0.35),
        (SKIN, 0.12),
        (HAIR, 0.15),
        (STRAW, 0.0),
        (VEST, 0.25),
        (SHIRT, 0.0),
        (JEANS, 0.0),
    ]
}

// -------------------------------------------------------------------- noise
fn hash(x: i64, y: i64) -> f64 {
    let mut h = (x.wrapping_mul(374_761_393) ^ y.wrapping_mul(668_265_263)) as u64;
    h = (h ^ (h >> 13)).wrapping_mul(1_274_126_177_848_359);
    ((h ^ (h >> 29)) & 0xF_FFFF) as f64 / f64::from(0xF_FFFF)
}

/// Smooth noise in 0..1 with features of size 1.
fn noise(x: f64, y: f64) -> f64 {
    let (i, j) = (x.floor(), y.floor());
    let (u, v) = (x - i, y - j);
    let (u, v) = (u * u * (3.0 - 2.0 * u), v * v * (3.0 - 2.0 * v));
    let (i, j) = (i as i64, j as i64);
    let a = hash(i, j) * (1.0 - u) + hash(i + 1, j) * u;
    let b = hash(i, j + 1) * (1.0 - u) + hash(i + 1, j + 1) * u;
    a * (1.0 - v) + b * v
}

/// Sharp ridges like creases in fabric, 0..1.
fn creases(x: f64, y: f64) -> f64 {
    let r = 1.0 - (2.0 * noise(x, y) - 1.0).abs();
    r * r * r
}

// --------------------------------------------------------------------- boat
/// Radius of the filled hose, half length and half width of its centre line.
const R: f64 = 1.9;
const HALF: [f64; 2] = [9.6, 4.6];
const CORNER: f64 = 4.1;
/// The valve sits on top of the hose at the stern.
const VALVE: [f64; 2] = [-8.4, -3.4];

#[derive(Clone, Copy)]
struct Pose {
    t: f64,
    /// Filling: hose, floor, seats (0..1, up to 1 = firm).
    hose: f64,
    floor: f64,
    seats: f64,
    /// Little jolt with each stroke of the pump.
    jolt: f64,
    pumping: f64,
    /// Position on the water, heading and tilt.
    at: V,
    heading: f64,
    tilt: [f64; 2],
    /// Hose at the valve, the rowlocks and the bow; the same for all points.
    valve: Section,
    locks: [Section; 2],
    nose: Section,
    /// Oars: swing (positive = blades towards the bow), blades in the water.
    sweep: f64,
    dip: f64,
    /// Leaning of the rower, waving at the end.
    lean: f64,
    wave: f64,
    /// Places where blades left the water, and how long ago.
    rings: [V; 8],
}

impl Pose {
    fn new(t: f64) -> Self {
        let fill = |a: f64, b: f64| {
            // A pump delivers evenly; the last bit takes longer.
            let u = ((t - a) / (b - a)).clamp(0.0, 1.0);
            1.0 - (1.0 - u).powf(1.35)
        };
        let pumping = during(t, 3.4, 3.7, 32.0, 32.3);
        let afloat = t >= AFLOAT;
        let s = t - AFLOAT;
        // Rowing: short pull, slower return with the blades in the air.
        let row = 1.0 - ease(t, ROWED, ROWED + 0.8);
        let stroke = (s / STROKE + 0.9).rem_euclid(1.0);
        let swing = if stroke < PULL {
            (PI * stroke / PULL).cos()
        } else {
            -(PI * (stroke - PULL) / (1.0 - PULL)).cos()
        };
        let dip = ease(stroke, 0.0, 0.06) * (1.0 - ease(stroke, PULL - 0.05, PULL + 0.03));
        let way = progress(s);
        let mut pose = Pose {
            t,
            hose: fill(3.6, 21.5),
            floor: fill(20.5, 26.5),
            seats: fill(26.0, 31.8),
            jolt: pumping * (TAU * 7.0 * t).sin(),
            pumping,
            at: if afloat {
                [
                    -6.0 + way * HEADING.cos(),
                    52.0 + way * HEADING.sin(),
                    WATER_LEVEL - 1.05 + 0.10 * (1.3 * s).sin(),
                ]
            } else {
                [0.0; 3]
            },
            heading: if afloat { HEADING } else { 0.0 },
            tilt: if afloat {
                [0.022 * (1.1 * s + 0.7).sin(), 0.03 * (1.45 * s).sin()]
            } else {
                [0.0; 2]
            },
            valve: Section::default(),
            locks: [Section::default(); 2],
            nose: Section::default(),
            sweep: 0.52 * swing * row,
            dip: dip * row,
            lean: 0.06 + 0.26 * swing * row,
            wave: ease(t, ROWED + 0.6, ROWED + 1.3),
            rings: [[0.0, 0.0, -1.0]; 8],
        };
        pose.valve = section(VALVE[0], VALVE[1], &pose);
        pose.locks = [-1.0, 1.0].map(|side| section(-0.6, side * HALF[1], &pose));
        pose.nose = section(HALF[0], 0.0, &pose);
        if afloat {
            let last = ((s / STROKE + 0.9 - PULL).floor() - 0.9 + PULL) * STROKE;
            for (i, ring) in pose.rings.iter_mut().enumerate() {
                let when = last - STROKE * (i / 2) as f64;
                if when + AFLOAT < ROWED + 0.3 {
                    let side = if i % 2 == 0 { -1.0 } else { 1.0 };
                    let d = yaw([-4.9, 12.2 * side, 0.0], HEADING);
                    let w = progress(when);
                    *ring = [
                        -6.0 + w * HEADING.cos() + d[0],
                        52.0 + w * HEADING.sin() + d[1],
                        s - when,
                    ];
                }
            }
        }
        pose
    }

    fn local(&self, p: V) -> V {
        let q = yaw(sub(p, self.at), -self.heading);
        roll(pitch(q, -self.tilt[0]), -self.tilt[1])
    }

    fn world(&self, q: V) -> V {
        let q = pitch(roll(q, self.tilt[1]), self.tilt[0]);
        add(self.at, yaw(q, self.heading))
    }
}

/// Course on the water, seconds per stroke, share of the pull, last stroke.
const HEADING: f64 = 0.55;
const STROKE: f64 = 2.7;
const PULL: f64 = 0.42;
const ROWED: f64 = 46.2;

/// Distance rowed after `s` seconds: faster during each pull.
fn progress(s: f64) -> f64 {
    let stop = ROWED - AFLOAT + 0.5;
    let over = (s - stop).max(0.0);
    let speed = 2.5;
    let surge = 0.22 * (TAU * (s.min(stop) / STROKE + 0.45)).sin();
    // Glides on when the rowing ends.
    speed * s.min(stop) + surge + speed * 3.0 * (1.0 - (-over / 3.0).exp())
}

/// Signed distance to the centre line of the hose (negative inside).
fn outline(x: f64, y: f64) -> f64 {
    // The bow is a bit narrower.
    let y = y * (1.0 + 0.012 * (x + 9.0).max(0.0));
    let (qx, qy) = (x.abs() - HALF[0] + CORNER, y.abs() - HALF[1] + CORNER);
    qx.max(0.0).hypot(qy.max(0.0)) + qx.max(qy).min(0.0) - CORNER
}

/// Length of a quarter of the centre line.
const QUARTER: f64 = HALF[0] + HALF[1] - 2.0 * CORNER + CORNER * PI / 2.0;

/// Position along the hose as angle around the boat, and as length.
fn along(x: f64, y: f64) -> (f64, f64) {
    let (ax, ay) = (x.abs(), y.abs());
    let (sx, sy) = (HALF[0] - CORNER, HALF[1] - CORNER);
    let bend = CORNER * PI / 2.0;
    // Within one quarter, starting at the bow or stern.
    let s = if ax > sx && ay > sy {
        sy + CORNER * (ay - sy).atan2(ax - sx)
    } else if ax > sx {
        ay
    } else {
        sy + bend + sx - ax
    };
    let s = if x < 0.0 { QUARTER * 2.0 - s } else { s };
    let s = if y < 0.0 { -s } else { s };
    (s * PI / (2.0 * QUARTER), s)
}

/// State of the hose at one place.
#[derive(Clone, Copy, Default)]
struct Section {
    fill: f64,
    /// Half width, half height, height of the centre.
    a: f64,
    b: f64,
    z: f64,
}

/// Folds of slack fabric lying on the ground: height above the sand.
fn slack(x: f64, y: f64) -> f64 {
    let broad = creases(0.42 * x + 3.0, 0.5 * y + 0.13 * x);
    let fine = creases(1.25 * x + 0.4 * y, 1.1 * y - 0.3 * x + 9.0);
    // Straight creases from being folded in the bag.
    let fold = |d: f64| (-(d / 0.22).powi(2)).exp();
    let folds = fold(x - 4.3) + fold(x + 4.1) + 0.8 * fold(y - 0.4);
    0.62 * broad + 0.16 * fine + 0.30 * folds
}

fn section(x: f64, y: f64, s: &Pose) -> Section {
    let (angle, _) = along(x, y);
    let (valve, _) = along(VALVE[0], VALVE[1]);
    let mut way = (angle - valve).abs();
    if way > PI {
        way = TAU - way;
    }
    // The air front moves away from the valve in both directions.
    let lag = 0.42 * way / PI + 0.10 * (noise(3.0 * angle + 20.0, 1.0) - 0.5);
    let u = ((s.hose * 1.42 - lag) / 0.98).clamp(0.0, 1.0);
    // Pinched at the old folds until the pressure opens them.
    let pinch = (-((x - 4.3) / 0.7).powi(2)).exp() + (-((x + 4.1) / 0.7).powi(2)).exp();
    let u = (u - 0.22 * pinch * u * (1.0 - u) * 2.0).clamp(0.0, 1.0);
    let round = u.powf(0.62);
    let b = 0.17 + (R - 0.17) * round + 0.012 * s.jolt * u * (1.0 - u) * 4.0;
    // Constant circumference of the ellipse (Euler's approximation).
    let a = (2.0 * R * R - b * b).max(0.01).sqrt() * (1.0 + 0.10 * (1.0 - b / R));
    // Rises at the bow when firm.
    let bow = 1.1 * ease(x, 4.5, 11.0) * u * u;
    Section {
        fill: u,
        a,
        b,
        z: b + bow + 0.22 * (1.0 - u) + (1.0 - u).powf(1.6) * slack(x, y),
    }
}

/// Height of the seats above the ground and their radii.
fn seat(y: f64, s: &Pose, hose: &Section) -> (f64, f64, f64) {
    let r = 1.15;
    let u = (s.seats * 1.25 - 0.25 * (y + 4.0).abs() / 8.0).clamp(0.0, 1.0);
    let b = 0.09 + (r - 0.09) * u.powf(0.62);
    let a = (2.0 * r * r - b * b).max(0.01).sqrt() * (1.0 + 0.1 * (1.0 - b / r));
    // Hangs from the hose at both ends and sags while it is empty.
    let sag = (1.0 - u) * (1.0 - (y / 4.6).powi(2)).max(0.0);
    let z = 0.45 + hose.fill * (1.75 - 0.35 * sag) + b * (1.0 - hose.fill);
    (z, a, b)
}

const SEATS: [f64; 2] = [-3.9, 2.6];

fn boat(p: V, s: &Pose) -> u8 {
    let q = s.local(p);
    let [x, y, z] = q;
    if !(-0.6..6.5).contains(&z) || x.abs() > 14.5 || y.abs() > 9.5 {
        return 0;
    }
    let d = outline(x, y);
    if d > 4.2 {
        return 0;
    }
    let c = section(x, y, s);
    let (_, len) = along(x, y);
    let loose = 1.0 - c.fill;
    let mut out = Blend::new();

    // Hose with puckers: the slack fabric gathers across the hose, and on
    // the inside of the bends a little of that stays even when it is firm.
    let e = [d / c.a, (z - c.z) / c.b];
    let k = e[0].hypot(e[1]);
    let phi = e[1].atan2(e[0]);
    let gather = creases(2.6 * len, 1.3 * phi + 5.0) + 0.6 * creases(5.5 * len, 2.0 * phi);
    let bend = ease(x.abs(), HALF[0] - CORNER, HALF[0] - 1.5) * ease(-e[0], 0.1, 0.8);
    let pucker = gather * (0.26 * loose.powf(0.8) * c.b.min(1.0) + 0.07 * bend * c.fill);
    let hose = (k - 1.0) * c.b.min(c.a) + pucker;
    let (deg, rim) = (phi.to_degrees(), c.fill > 0.02);
    // Position of the stripe across the hose, steady also for a flat one.
    let across = e[0] / (1.0 + (k - 1.0) * c.fill);
    let skin = match deg {
        _ if e[1] > 0.0 && (0.788..0.914).contains(&across) => TRIM,
        a if (-140.0..-14.0).contains(&a) => KEEL,
        // Wide rubbing strip on the outside.
        a if (-14.0..-2.0).contains(&a) && rim => RUBBER,
        _ => HULL,
    };
    let strip = if skin == RUBBER { 0.05 * c.fill } else { 0.0 };
    // Welded seams across the hose.
    let seam = (len / (QUARTER / 3.0)).rem_euclid(1.0);
    let weld = if (seam - 0.5).abs() < 0.035 {
        0.03
    } else {
        0.0
    };
    out.put(hose - strip - weld, skin, 0.0);

    // Floor with lengthwise air chambers.
    if d < -0.45 * c.a {
        let u = (s.floor * 1.3 - 0.3 * (x + 9.0).max(0.0) / 18.0).clamp(0.0, 1.0);
        let chamber = (PI * y / 1.15).cos().abs().sqrt();
        let thick = 0.13 + 0.55 * u.powf(0.7) * chamber;
        let lift = 0.42 * c.fill + 0.75 * ease(x, 4.5, 10.5) * c.fill;
        let wrinkled = (1.0 - u) * (0.35 + 0.65 * loose) * slack(x + 0.4, y);
        let mid = 0.10 + lift + 0.8 * wrinkled + 0.35 * thick;
        let gathers = 0.05 * (1.0 - u) * creases(2.2 * x, 2.4 * y);
        out.put(((z - mid).abs() - thick + gathers) * 0.8, FLOOR, 0.12);
    }

    // Two seats across.
    for x0 in SEATS {
        if y.abs() < 4.3 && (x - x0).abs() < 2.4 {
            let (h, a, b) = seat(y, s, &c);
            let e = [(x - x0) / a, (z - h - loose * 0.8 * slack(x, y)) / b];
            let phi = e[1].atan2(e[0]);
            let ends = ease(y.abs(), 2.0, 4.2);
            let soft = 1.0 - s.seats;
            let gather = creases(1.7 * y + x0, 1.4 * phi) * (0.16 * soft + 0.05 * ends);
            out.put(
                (e[0].hypot(e[1]) - 1.0) * b.min(a) + gather * b.min(1.0),
                SEAT,
                0.0,
            );
        }
    }

    // Safety line along the outside, held by eyelets.
    let piece = (len / (QUARTER / 4.5)).rem_euclid(1.0);
    let (sn, cs) = 0.62_f64.sin_cos();
    let eye = [c.a * cs + 0.06, c.z + c.b * sn];
    let sag = 4.0 * piece * (1.0 - piece);
    let line = [
        eye[0] + 0.10 + 0.13 * sag * c.fill,
        (eye[1] - 0.62 * sag * c.fill).max(0.12 + loose * 0.5),
    ];
    if out.d > -0.3 {
        out.put((d - line[0]).hypot(z - line[1]) - 0.12, ROPE, 0.0);
    }
    let near = piece.min(1.0 - piece) * QUARTER / 4.5;
    let pad = near.hypot(1.0 * ((d - eye[0]).hypot(z - eye[1])));
    out.put(pad - 0.27, RUBBER, 0.02);

    // Valve.
    let v = s.valve;
    if (x - VALVE[0]).abs() < 1.0 && (y - VALVE[1]).abs() < 1.0 {
        let top = [VALVE[0], VALVE[1], v.z + v.b];
        let base = sub(top, [0.0, 0.0, 0.12]);
        out.put(
            limb(q, base, add(base, [0.0, 0.0, 0.06]), 0.42, 0.42),
            RUBBER,
            0.02,
        );
        out.put(
            limb(q, base, add(top, [0.0, 0.0, 0.32]), 0.25, 0.22),
            RUBBER,
            0.02,
        );
    }

    // Rowlocks and grab handle at the bow.
    for (y0, here) in [-1.0, 1.0].into_iter().zip(s.locks) {
        if (x + 0.6).abs() > 1.4 {
            continue;
        }
        let at = [-0.6, y0 * (HALF[1] - 0.05), here.z + here.b];
        out.put(egg(q, at, [0.75, 0.5, 0.16]), RUBBER, 0.02);
        out.put(
            limb(q, at, add(at, [0.0, 0.0, 0.45]), 0.2, 0.17),
            RUBBER,
            0.03,
        );
    }
    let nose = s.nose;
    let grip = |y: f64| {
        let up = 0.38 * nose.fill * (1.0 - (y / 0.9).powi(2)).max(0.0).sqrt();
        [HALF[0] + 0.2, y, nose.z + nose.b * 0.99 + up]
    };
    let bow = if x > 8.5 && y.abs() < 1.8 { 4 } else { 0 };
    for i in -bow..bow {
        let (a, b) = (grip(0.225 * f64::from(i)), grip(0.225 * f64::from(i + 1)));
        out.put(limb(q, a, b, 0.13, 0.13), RUBBER, 0.02);
    }
    out.material()
}

/// Highest point of the valve in world coordinates.
fn valve_top(s: &Pose) -> V {
    let v = s.valve;
    s.world([VALVE[0], VALVE[1], v.z + v.b + 0.32])
}

// -------------------------------------------------------------------- shore
const WATER_LEVEL: f64 = -1.1;
const PUMP_AT: V = [-14.5, -8.6, 0.0];

fn shore(x: f64, y: f64) -> f64 {
    let line = 20.0 + 2.5 * (0.09 * x).sin() + 1.2 * (0.23 * x + 1.0).sin();
    let mut h = -2.6 * ease(y, line - 11.0, line + 9.0);
    let dry = 1.0 - ease(y, line - 7.0, line - 3.0);
    // Flat where the boat lies, uneven around it.
    let calm = ease((x / 15.0).hypot(y / 10.0), 0.8, 1.5);
    h += dry * (0.12 + 0.88 * calm) * 0.55 * (noise(0.21 * x + 7.0, 0.23 * y) - 0.5);
    h += dry * 0.13 * (noise(0.9 * x, 0.9 * y) - 0.5);
    h += dry * 0.05 * (noise(2.7 * x, 2.7 * y) - 0.5);
    // Footprints from the pump to the water.
    for i in 0..9 {
        let k = f64::from(i);
        let side = if i % 2 == 0 { 0.55 } else { -0.55 };
        let (cx, cy) = (-18.5 - 0.35 * k + side, -9.0 + 2.9 * k);
        let print = ((x - cx) / 0.5).powi(2) + ((y - cy) / 1.25).powi(2);
        h -= 0.2 * (1.0 - print).max(0.0).sqrt() - 0.05 * (-(print - 1.4).powi(2) * 6.0).exp();
    }
    h
}

fn beach([x, y, z]: V) -> u8 {
    if x.abs() > 90.0 || !(-48.0..34.0).contains(&y) || z < -4.5 {
        return 0;
    }
    let h = shore(x, y);
    // Pebbles, half buried; none under the boat.
    let (i, j) = ((x / 1.7).floor(), (y / 1.7).floor());
    let r = |k: i64| hash(i as i64 * 3 + k * 101, j as i64 * 7 - k * 57);
    let oars = (-6.0..14.0).contains(&x) && (-14.5..-9.5).contains(&y);
    let free = (x.abs() > 15.5 || y.abs() > 9.5) && !oars;
    if r(1) > 0.80 && free {
        let size = 0.27 + 0.32 * r(2).powi(3);
        let c = [
            (i + 0.3 + 0.4 * r(3)) * 1.7,
            (j + 0.3 + 0.4 * r(4)) * 1.7,
            h + 0.1 * size,
        ];
        if egg([x, y, z], c, [size * 1.25, size, size * 0.75]) < 0.0 {
            return STONE;
        }
    }
    if z < h {
        if h < WATER_LEVEL + 0.55 {
            WET
        } else {
            SAND
        }
    } else {
        0
    }
}

fn waves(x: f64, y: f64, t: f64) -> f64 {
    let calm = 0.35 + 0.65 * ease(y, 20.0, 45.0);
    let wave = |kx: f64, ky: f64, w: f64, a: f64| a * (kx * x + ky * y + w * t).sin();
    let swell = wave(0.21, -0.35, 1.3, 0.085) + wave(-0.33, -0.27, 1.5, 0.06);
    let chop = wave(0.9, -0.75, 2.4, 0.026)
        + wave(-0.55, -1.15, 2.6, 0.026)
        + wave(1.4, 0.4, 2.9, 0.014)
        + wave(-1.7, -1.3, 3.4, 0.010);
    let gusts = 0.4 + 1.2 * noise(0.06 * x + 0.1 * t, 0.045 * y);
    calm * (swell + gusts * chop)
}

/// Rings where the blades left the water and ripples along the hull.
fn wake(x: f64, y: f64, s: &Pose) -> f64 {
    if s.t < AFLOAT {
        return 0.0;
    }
    let mut h = 0.0;
    for [cx, cy, age] in s.rings {
        let r = (x - cx).hypot(y - cy);
        let front = 0.7 + 2.6 * age;
        if age >= 0.0 && r < front + 2.0 {
            let shape = (-((r - 0.6 * front) / (0.45 * front)).powi(2)).exp();
            h += 0.17 * (-0.55 * age).exp() * shape * (3.4 * (r - front)).cos();
        }
    }
    let q = s.local([x, y, WATER_LEVEL]);
    let d = outline(q[0], q[1]) - 1.6;
    if (0.0..7.0).contains(&d) {
        let bow = 0.4 + 0.6 * ease(q[0], -8.0, 8.0);
        h += 0.09 * bow * (-0.45 * d).exp() * (2.3 * d - 3.0 * s.t).cos();
    }
    h.clamp(-0.22, 0.22)
}

fn lake([x, y, z]: V, s: &Pose) -> u8 {
    let inside = x.abs() < 300.0 && y > 6.0 && y < 215.0 && z > WATER_LEVEL - 2.5;
    // Below the beach the water ends, so the shore line comes out by itself.
    let height = z - WATER_LEVEL;
    let wet = height < -0.6 || (height < 0.6 && height < waves(x, y, s.t) + wake(x, y, s));
    if wet && s.t >= AFLOAT && height > -2.0 {
        // No water inside the boat.
        let q = s.local([x, y, z]);
        if q[2] > 0.3 && outline(q[0], q[1]) < -0.5 {
            return 0;
        }
    }
    u8::from(inside && wet) * WATER
}

/// Wooded far shore.
fn forest([x, y, z]: V) -> u8 {
    if x.abs() > 420.0 || z < -4.0 {
        return 0;
    }
    // On the right the shore bends towards the viewer.
    let bank = 215.0 - 0.9 * (x - 120.0).max(0.0);
    if !(bank - 3.0..bank + 17.0).contains(&y) {
        return 0;
    }
    let tree = noise(0.33 * x, 3.0) * 4.5 + 2.4 * noise(0.9 * x, 8.0);
    let h = 6.0 + 9.0 * noise(0.022 * x + 4.0, 1.0) + tree;
    let front = bank + 1.8 * noise(0.4 * x, 0.45 * z) + 0.28 * z.max(0.0);
    u8::from(z < h && y > front) * FOREST
}

fn hills([x, y, z]: V) -> u8 {
    if x.abs() > 600.0 || !(300.0..310.0).contains(&y) || z < -5.0 {
        return 0;
    }
    let h = 16.0 + 34.0 * noise(0.011 * x + 2.3, 5.0) + 5.0 * noise(0.05 * x, 2.0);
    u8::from(z < h) * HILL
}

/// Clumps of reed: x, y, seed.
const REEDS: [V; 7] = [
    [30.0, 15.5, 1.0],
    [34.5, 17.0, 2.0],
    [39.0, 14.5, 3.0],
    [-34.0, 14.0, 4.0],
    [-39.0, 16.0, 5.0],
    [26.5, 18.0, 6.0],
    [-44.0, 13.0, 7.0],
];

fn reed(p: V, [x, y, seed]: V, t: f64) -> u8 {
    let q = sub(p, [x, y, shore(x, y)]);
    if q[0].hypot(q[1]) > 5.0 {
        return 0;
    }
    let mut d = egg(q, [0.0, 0.0, -0.2], [1.3, 1.1, 0.5]);
    let mut m = REED;
    for i in 0..15 {
        let h = |k: i64| hash(seed as i64 * 31 + i, k);
        let (sn, c) = (TAU * h(1)).sin_cos();
        let r = 0.95 * h(2).sqrt();
        let tall = 3.6 + 3.6 * h(3);
        let sway = 0.25 * (1.1 * t + seed + 3.0 * h(4)).sin() + 0.35;
        let foot = [r * c, r * sn, -0.1];
        let lean = [1.2 * r * c + sway, 1.2 * r * sn, tall];
        let mid = add(mix(foot, lean, 0.55), [-0.25 * sway - 0.1 * c, 0.0, 0.2]);
        d = d.min(limb(q, foot, mid, 0.13, 0.10));
        d = d.min(limb(q, mid, lean, 0.10, 0.05));
        if i % 4 == 0 {
            let head = limb(q, mix(mid, lean, 0.72), lean, 0.2, 0.17);
            if head < d {
                (d, m) = (head, WOOD);
            }
        }
    }
    if d < 0.0 {
        m
    } else {
        0
    }
}

// --------------------------------------------------------------------- pump
fn pump(p: V, s: &Pose) -> u8 {
    let shake = [0.012 * s.jolt, 0.010 * s.jolt, 0.0];
    let q = yaw(sub(p, add(PUMP_AT, shake)), -0.35);
    let mut out = Blend::new();
    out.put(
        cuboid(sub(q, [0.0, 0.0, 0.95]), [1.5, 1.0, 0.85], 0.32),
        PUMP,
        0.0,
    );
    out.put(
        cuboid(sub(q, [0.0, 0.0, 0.2]), [1.6, 1.1, 0.2], 0.12),
        RUBBER,
        0.0,
    );
    out.put(
        cuboid(sub(q, [0.0, 0.0, 1.0]), [1.54, 1.04, 0.09], 0.05),
        RUBBER,
        0.0,
    );
    // Handle.
    for x in [-0.85, 0.85] {
        out.put(
            limb(q, [x, 0.0, 1.7], [0.9 * x, 0.0, 2.35], 0.15, 0.15),
            RUBBER,
            0.05,
        );
    }
    out.put(
        limb(q, [-0.77, 0.0, 2.4], [0.77, 0.0, 2.4], 0.18, 0.18),
        RUBBER,
        0.05,
    );
    // Pressure gauge in front, needle rises with the pressure.
    out.put(
        limb(q, [-0.6, -0.9, 1.05], [-0.6, -1.08, 1.05], 0.42, 0.42),
        RUBBER,
        0.0,
    );
    let dial = [q[0] + 0.6, q[2] - 1.05];
    if dial[0].hypot(dial[1]) < 0.36 && q[1] < -1.0 && q[1] > -1.53 {
        let level = (s.hose + s.floor + s.seats) / 3.0;
        let (sn, c) = (2.2 - 4.0 * level + 0.03 * s.jolt).sin_cos();
        let on = dial[0] * -sn + dial[1] * c > 0.0 && (dial[0] * c + dial[1] * sn).abs() < 0.045;
        out.put(-0.01, if on { PUMP } else { TRIM }, 0.0);
        out.m = if on { PUMP } else { TRIM };
    }
    // Switch, lit while running.
    let light = if s.pumping > 0.1 { LAMP } else { STONE };
    out.put(ball(q, [0.45, -1.0, 1.35], 0.17), light, 0.0);
    // Air outlet.
    out.put(
        limb(q, [1.4, 0.0, 0.95], [2.0, 0.0, 0.95], 0.36, 0.34),
        METAL,
        0.0,
    );
    out.material()
}

/// Corrugated hose from the pump to the valve as a polyline.
fn air_hose(s: &Pose) -> [V; 41] {
    let from = add(PUMP_AT, yaw([1.9, 0.0, 0.95], 0.35));
    let to = valve_top(s);
    let out = add(from, yaw([3.0, 0.0, -0.2], 0.35));
    let above = add(to, [-0.7, -0.8, 2.6]);
    std::array::from_fn(|i| {
        let u = i as f64 / 40.0;
        let (a, b, c) = (mix(from, out, u), mix(out, above, u), mix(above, to, u));
        let mut p = mix(mix(a, b, u), mix(b, c, u), u);
        // The middle rests on the sand.
        let ground = shore(p[0], p[1]) + 0.36;
        p[2] = (p[2] - 1.5 * (PI * u).sin().powi(2)).max(ground);
        p[2] += 0.012 * s.jolt * (9.0 * u).sin();
        p
    })
}

fn hose_field(p: V, line: &[V; 41]) -> u8 {
    let mut best = (f64::MAX, 0.0);
    let mut way = 0.0;
    for w in line.windows(2) {
        let (pa, ba) = (sub(p, w[0]), sub(w[1], w[0]));
        let l = len(ba);
        let u = (dot(pa, ba) / (l * l)).clamp(0.0, 1.0);
        let d = len(sub(pa, mul(ba, u)));
        if d < best.0 {
            best = (d, way + u * l);
        }
        way += l;
    }
    let rib = 0.035 * (TAU * best.1 / 0.3).sin();
    let end = best.1 > way - 0.75;
    let r = if end { 0.36 } else { 0.27 + rib };
    if best.0 < r {
        if end {
            RUBBER
        } else {
            STONE
        }
    } else {
        0
    }
}

/// Oar lying in the sand, later in the rowlock.
fn oar(p: V, i: usize, s: &Pose) -> u8 {
    let side = if i == 0 { -1.0 } else { 1.0 };
    let (a, b) = oar_ends(i, s);
    let q = if s.t >= AFLOAT { s.local(p) } else { p };
    let axis = unit(sub(b, a));
    let l = len(sub(b, a));
    let d = sub(q, a);
    let u = dot(d, axis);
    let up = across(axis, [0.0, 0.0, 1.0]);
    // The blade is upright in the water and flat in the air.
    let (sn, c) = (s.dip * PI / 2.0).sin_cos();
    let flat = add(mul(up, c), mul(cross(axis, up), sn));
    let wide = cross(axis, flat);
    let (h, w) = (dot(d, flat), dot(d, wide));
    let mut out = Blend::new();
    out.put(limb(q, a, mix(a, b, 0.8), 0.17, 0.17), WOOD, 0.0);
    out.put(limb(q, a, mix(a, b, 0.1), 0.2, 0.2), RUBBER, 0.0);
    let blade = [
        (u - 0.87 * l) / (0.14 * l),
        w / 0.72,
        (h - 0.06 * w * w * side) / 0.11,
    ];
    let k = (blade[0].powi(4) + blade[1].powi(4) + blade[2].powi(2)).powf(0.25);
    let tip = if u > 0.93 * l { TRIM } else { WOOD };
    out.put((k - 1.0) * 0.11, tip, 0.05);
    out.material()
}

/// From the boat to the rower, who sits on the front seat and looks to the
/// stern, and back again.
fn seat_frame([x, y, z]: V) -> V {
    [2.6 - x, -y, z]
}

const HIP: V = [0.0, 0.0, 4.35];

struct Rower {
    head: V,
    turn: f64,
    arms: [Arm; 2],
}

impl Rower {
    fn new(s: &Pose) -> Self {
        let arms = [0, 1].map(|i| {
            // Oar 0 is at her left hand.
            let y = if i == 0 { 1.0 } else { -1.0 };
            let (grip, blade) = oar_ends(i, s);
            let hold = seat_frame(mix(grip, blade, 0.045));
            let shoulder = Self::torso(s, [0.05, 1.45 * y, 4.75]);
            let mut target = add(hold, [-0.72, 0.12 * y, 0.36]);
            let mut pole = [-0.3, 0.9 * y, -0.6];
            let mut palm = [0.35, 0.0, -1.0];
            let mut curl = 0.95;
            if i == 0 {
                let sway = 0.75 * (7.5 * s.t).sin() * s.wave;
                target = mix(target, [1.2, 3.3 + sway, 12.6], s.wave);
                pole = mix(pole, [0.0, 1.0, -0.6], s.wave);
                palm = mix(palm, [1.0, 0.25, 0.0], s.wave);
                curl *= 1.0 - 0.93 * s.wave;
            }
            let mut arm = Arm::reach(shoulder, target, pole, palm, curl);
            arm.thumb = y;
            arm
        });
        Rower {
            head: Self::torso(s, [0.15, 0.0, 7.35]),
            turn: 0.30 + 0.30 * s.wave,
            arms,
        }
    }

    /// Point of the upright upper body, leaning with the stroke.
    fn torso(s: &Pose, q: V) -> V {
        add(HIP, pitch(q, -s.lean))
    }

    fn body(&self, p: V, s: &Pose) -> u8 {
        let mut b = Blend::new();
        let q = pitch(sub(p, HIP), s.lean);
        for y in [-1.0, 1.0] {
            let knee = [2.85, 1.25 * y, 4.35];
            let ankle = [4.75, 1.15 * y, 2.35];
            b.put(limb(p, [0.0, 0.75 * y, 4.15], knee, 0.92, 0.70), JEANS, 0.2);
            b.put(limb(p, knee, ankle, 0.70, 0.46), JEANS, 0.1);
            let shoe = pitch(sub(p, ankle), 0.25);
            b.put(
                egg(shoe, [0.42, 0.0, -0.30], [1.05, 0.52, 0.45]),
                TRIM,
                0.05,
            );
        }
        b.put(egg(p, [-0.1, 0.0, 4.2], [1.25, 1.5, 1.0]), JEANS, 0.25);
        // Shirt, above it the life vest with straps.
        b.put(
            limb(q, [0.0, 0.0, 0.6], [0.0, 0.0, 3.6], 1.22, 1.30),
            SHIRT,
            0.25,
        );
        b.put(
            limb(q, [0.0, -1.2, 4.55], [0.0, 1.2, 4.55], 0.72, 0.72),
            SHIRT,
            0.6,
        );
        let shell = {
            let mut t = Blend::new();
            t.put(
                limb(q, [0.0, 0.0, 0.6], [0.0, 0.0, 3.6], 1.22, 1.30),
                SHIRT,
                0.0,
            );
            t.put(
                limb(q, [0.0, -1.2, 4.55], [0.0, 1.2, 4.55], 0.72, 0.72),
                SHIRT,
                0.6,
            );
            t.d
        };
        let neck = q[0] > 0.0 && q[1].abs() < 0.12 + 0.42 * (q[2] - 3.7).max(0.0);
        let arms = q[1].abs() < 1.55 - 0.25 * (q[2] - 3.4).max(0.0);
        if (0.75..5.0).contains(&q[2]) && arms {
            let puff = 0.27 + 0.05 * (TAU * q[2] / 1.35).cos();
            if !neck && !(q[0] > 0.0 && q[1].abs() < 0.07) {
                b.put(shell - puff, VEST, 0.0);
            }
            if (q[2].rem_euclid(1.35) - 0.68).abs() < 0.12 && q[2] < 3.6 {
                b.put(shell - 0.33, KEEL, 0.0);
            }
        }
        b.put(
            limb(q, [0.0, 0.0, 4.9], [0.1, 0.0, 6.3], 0.52, 0.5),
            SKIN,
            0.2,
        );
        self.head(p, s, &mut b);
        b.material()
    }

    fn head(&self, p: V, s: &Pose, b: &mut Blend) {
        let h = yaw(sub(p, self.head), -self.turn);
        if len(h) > 6.0 {
            return;
        }
        b.put(egg(h, [0.0; 3], [1.42, 1.32, 1.52]), SKIN, 0.1);
        b.put(ball(h, [1.42, 0.0, -0.12], 0.20), SKIN, 0.12);
        let blink = (s.t % 3.1) < 0.13;
        for y in [-1.0, 1.0] {
            let tall = if blink { 0.05 } else { 0.27 };
            b.put(
                egg(h, [1.27, 0.47 * y, 0.16], [0.18, 0.18, tall]),
                KEEL,
                0.02,
            );
            if !blink {
                b.put(ball(h, [1.44, 0.42 * y, 0.27], 0.075), TRIM, 0.0);
            }
            let brow = limb(
                h,
                [1.33, 0.28 * y, 0.60],
                [1.18, 0.72 * y, 0.56],
                0.07,
                0.05,
            );
            b.put(brow, HAIR, 0.02);
            b.put(ball(h, [1.05, 0.78 * y, -0.28], 0.27), CHEEK, 0.05);
            // Smile.
            let smile = limb(h, [1.33, 0.0, -0.66], [1.20, 0.42 * y, -0.50], 0.085, 0.05);
            b.put(smile, LIP, 0.0);
            // Hair at the sides.
            b.put(
                egg(h, [0.0, 1.22 * y, -0.15], [0.62, 0.32, 1.05]),
                HAIR,
                0.1,
            );
        }
        b.put(ball(h, [-0.16, 0.0, 0.16], 1.48), HAIR, 0.05);
        // Ponytail, swings with the stroke.
        let swing = 0.9 * s.lean;
        let tail = [
            [-1.45, 0.0, 0.10],
            [-2.05, 0.05, -0.55],
            [-2.05 + swing, 0.10, -1.75],
            [-1.80 + 1.6 * swing, 0.05, -2.80],
        ];
        for (w, r) in tail.windows(2).zip([0.34, 0.46, 0.38]) {
            b.put(limb(h, w[0], w[1], r, r - 0.08), HAIR, 0.12);
        }
        b.put(ball(h, tail[0], 0.36), LIP, 0.03);
        // Straw hat with a ribbon.
        let k = [h[0] + 0.28 * (h[2] - 0.9), h[1], h[2] - 0.22 * h[0]];
        let r = k[0].hypot(k[1]);
        let weave = 0.02 * (16.0 * r).sin();
        let edge = k[2] - 0.92 + 0.035 * (r - 1.2).max(0.0).powi(2);
        b.put((r - 2.55).max(edge.abs() - 0.11) + weave, STRAW, 0.0);
        let crown = egg(k, [0.0, 0.0, 0.95], [1.50, 1.45, 1.30]).max(0.9 - k[2]);
        b.put(crown, STRAW, 0.08);
        if (1.02..1.42).contains(&k[2]) {
            b.put(crown - 0.07, LIP, 0.0);
        }
    }

    fn arm(&self, p: V, i: usize) -> u8 {
        let a = &self.arms[i];
        let mut b = Blend::new();
        b.put(limb(p, a.shoulder, a.elbow, 0.62, 0.42), SKIN, 0.05);
        b.put(limb(p, a.elbow, a.wrist, 0.42, 0.29), SKIN, 0.1);
        let sleeve = mix(a.shoulder, a.elbow, 0.45);
        b.put(limb(p, a.shoulder, sleeve, 0.72, 0.66), SHIRT, 0.0);
        a.put_hand(&mut b, p, SKIN);
        b.material()
    }
}

/// Grip and blade end; in boat coordinates once it floats.
fn oar_ends(i: usize, s: &Pose) -> (V, V) {
    if s.t >= AFLOAT {
        let side = if i == 0 { -1.0 } else { 1.0 };
        let lock = s.locks[i];
        let pin = [-0.6, side * HALF[1], lock.z + lock.b + 0.5];
        let (sn, c) = s.sweep.sin_cos();
        let dir = unit([sn, side * c, -0.16 - 0.24 * s.dip]);
        (sub(pin, mul(dir, 4.2)), add(pin, mul(dir, 9.8)))
    } else {
        let y = -11.6 - 1.3 * i as f64;
        let lift = |x: f64, y: f64| shore(x, y) + 0.2;
        let (a, b) = ([-4.0 + 1.5 * i as f64, y], [9.8 + 1.5 * i as f64, y + 1.1]);
        (
            [a[0], a[1], lift(a[0], a[1])],
            [b[0], b[1], lift(b[0], b[1])],
        )
    }
}

// -------------------------------------------------------------------- scene
const FIRST_REED: usize = 9;
/// Body and arms of the rower.
const ROWER: usize = FIRST_REED + REEDS.len();
const PARTS: usize = ROWER + 3;

fn scene(p: V, part: usize, s: &Pose, hose: &[V; 41], rower: &Rower) -> u8 {
    match part {
        0 => beach(p),
        1 => lake(p, s),
        2 => forest(p),
        3 => hills(p),
        4 => boat(p, s),
        5 => pump(p, s),
        6 if s.t < AFLOAT => hose_field(p, hose),
        6 => 0,
        7 | 8 => oar(p, part - 7, s),
        ROWER.. => {
            let q = seat_frame(s.local(p));
            match part - ROWER {
                _ if s.t < AFLOAT => 0,
                0 => rower.body(q, s),
                i => rower.arm(q, i - 1),
            }
        }
        i => reed(p, REEDS[i - FIRST_REED], s.t),
    }
}

fn inside(part: usize, s: &Pose, hose: &[V; 41]) -> V {
    match part {
        ROWER => s.world(seat_frame(HIP)),
        i if i > ROWER => {
            let arm = Rower::new(s).arms[i - ROWER - 1];
            s.world(seat_frame(mix(arm.shoulder, arm.elbow, 0.7)))
        }
        0 => [0.0, 0.0, -2.0],
        1 => [0.0, 60.0, WATER_LEVEL - 1.0],
        2 => [0.0, 228.0, 1.0],
        3 => [0.0, 305.0, 3.0],
        4 => {
            let v = s.valve;
            s.world([VALVE[0], VALVE[1], v.z + v.b + 0.1])
        }
        5 => add(PUMP_AT, [0.0, 0.0, 0.9]),
        6 => hose[8],
        7 | 8 => {
            let (a, b) = oar_ends(part - 7, s);
            let mid = mix(a, b, 0.4);
            if s.t >= AFLOAT {
                s.world(mid)
            } else {
                mid
            }
        }
        i => {
            let [x, y, _] = REEDS[i - FIRST_REED];
            [x, y, shore(x, y) - 0.2]
        }
    }
}

fn resolutions() -> Vec<f64> {
    let mut res = vec![0.3, 0.9, 1.0, 2.5, 0.08, 0.07, 0.06, 0.08, 0.08];
    res.resize(ROWER, 0.12);
    res.resize(PARTS, 0.06);
    res
}

fn camera(t: f64, s: &Pose) -> Camera {
    let shot = |a: f64, b: f64, from: [V; 2], to: [V; 2], fov: f64| {
        let u = ease(t, a, b);
        Camera::look_at(mix(from[0], to[0], u), mix(from[1], to[1], u)).with_fov(fov)
    };
    match t {
        // The flat boat at the lake.
        t if t < 6.0 => shot(
            0.0,
            6.0,
            [[-14.0, -42.0, 17.0], [-1.0, 2.0, 0.8]],
            [[-17.0, -33.0, 13.0], [-3.0, 0.0, 0.8]],
            36.0,
        ),
        // Air enters at the valve.
        t if t < 11.0 => shot(
            6.0,
            11.0,
            [[-19.5, -14.5, 6.0], [-8.6, -2.6, 0.8]],
            [[-17.5, -16.0, 6.4], [-7.6, -2.2, 1.2]],
            36.0,
        ),
        // Low along the side.
        t if t < 16.0 => shot(
            11.0,
            16.0,
            [[-6.0, -17.5, 3.6], [2.5, -2.0, 1.2]],
            [[3.0, -17.5, 4.0], [4.5, -2.0, 1.5]],
            42.0,
        ),
        // From above: hose firm, floor fills.
        t if t < 26.2 => shot(
            16.0,
            26.2,
            [[10.0, -23.0, 17.0], [0.5, 0.0, 0.8]],
            [[-8.0, -21.0, 18.0], [-0.5, 0.2, 0.8]],
            40.0,
        ),
        // The seats.
        t if t < 31.8 => shot(
            26.2,
            31.8,
            [[-12.5, -9.0, 9.0], [-1.8, 0.0, 1.6]],
            [[-11.5, -11.0, 8.2], [-1.6, 0.0, 1.6]],
            42.0,
        ),
        t if t < AFLOAT => shot(
            31.4,
            AFLOAT,
            [[17.0, -30.0, 9.0], [-1.0, 1.0, 1.4]],
            [[11.0, -32.0, 8.0], [-1.5, 1.0, 1.6]],
            38.0,
        ),
        // On the water.
        _ => {
            // Moves along with the boat and comes closer.
            let u = ease(t, AFLOAT, LENGTH - 1.5);
            let boat = [s.at[0], s.at[1], WATER_LEVEL];
            let from = mix([-19.0, -35.5, 9.0], [-19.5, -25.0, 10.5], u);
            let to = mix([0.5, 0.0, 4.8], [0.0, 0.0, 5.7], u);
            Camera::look_at(add(boat, from), add(boat, to)).with_fov(38.0)
        }
    }
}

fn lights() -> Vec<Light> {
    vec![
        Light::ambient(0.42).with_color([0.86, 0.96, 1.15]),
        Light::directional([0.62, 0.55, -0.72], 0.95)
            .with_color([1.0, 0.93, 0.80])
            .with_shadow(),
        // Light scattered back from the sand.
        Light::directional([0.1, 0.3, 1.0], 0.10).with_color([1.0, 0.85, 0.65]),
    ]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let out = args.next().unwrap_or_else(|| "boat.mp4".into());
    let mut number = |default: f64| args.next().map_or(default, |s| s.parse().expect("seconds"));
    let (from, to) = (number(0.0), number(LENGTH));
    let fps = std::env::var("FILM_FPS").map_or(FPS, |s| s.parse().expect("FILM_FPS"));

    let frames = ((to - from) * fps).round() as usize;
    let times: Vec<f64> = (0..frames).map(|i| from + i as f64 / fps).collect();
    let poses: Vec<Pose> = times.iter().map(|&t| Pose::new(t)).collect();
    let hoses: Vec<_> = poses.iter().map(air_hose).collect();
    let rowers: Vec<_> = poses.iter().map(Rower::new).collect();
    let (known, lines) = (poses.clone(), hoses.clone());
    let options = VideoOptions {
        frames,
        fps,
        parts: PARTS,
        part_res: resolutions(),
        inside: Some(Inside::new(move |f| {
            inside(f.part, &known[f.index], &lines[f.index])
        })),
        // The air hose is missing on the water: do not search for it long.
        still: vec![0, 2, 3],
        min_val: -700.0,
        max_val: 700.0,
        eval_limit: 10_000,
        style: Style {
            background: [0.80, 0.88, 0.93],
            sky: Some([0.30, 0.53, 0.80]),
            colors: colors(),
            gloss: gloss(),
            occlusion: 1.3,
            crease_angle: 50.0,
            shadow_map: 8192,
            ..Style::default()
        },
        ..VideoOptions::default()
    };
    let field = |p: V, f: Frame| {
        scene(
            p,
            f.part,
            &poses[f.index],
            &hoses[f.index],
            &rowers[f.index],
        )
    };
    let camera = |f: Frame| camera(times[f.index], &poses[f.index]);
    render_video(&field, &camera, &|_| lights(), &out, &options).unwrap();
}
