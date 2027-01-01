//! Act 4: foil balloons on a stage of moving columns. The balloons come from
//! a cloth simulation, everything around them is a formula again.

use crate::beat::{ease, glide, hit, mix, out, pulse, ramp, seconds};
use crate::foil::{word, Foil, THICK};
use crate::march::{add, cross, mix3, mul, unit, Cam, Lamp, Scene, Surf, P3};
use crate::mesh::{Hit, Mesh};
use crate::shapes::cube;
use crate::simd::{hash, turn16, v, F, M, V};
use crate::stage::{softbox, BLUE, GREEN, RED};

pub const START: f64 = 128.0;
/// The word is complete.
pub const FULL: f64 = 136.0;
/// The music ends.
pub const LAST: f64 = 160.0;
/// The last letter gets a leak, flies off, and is gone.
pub const LEAK: f64 = 163.5;
pub const GONE: f64 = 167.3;
/// Nothing but the end title.
pub const BLACK: f64 = 167.75;

const SILVER: P3 = [0.90, 0.92, 0.96];
/// What else for a library in this language.
const RUST: P3 = [1.0, 0.33, 0.07];
const PAINT: [P3; 8] = [
    [1.0, 0.045, 0.03],
    [0.05, 0.85, 0.12],
    [0.05, 0.20, 1.0],
    SILVER,
    SILVER,
    SILVER,
    RUST,
    RUST,
];

/// Height of all letters.
const TALL: f32 = 1.45;
const GAP: f32 = 0.10;

/// Width of a column of the floor.
const CELL: f32 = 0.62;
/// No column is higher than this.
const ROOF: f32 = 6.2;
const RING: (P3, f32) = ([0.0, 7.5, 3.1], 4.3);

/// Place and stretch of a letter.
#[derive(Clone, Copy)]
struct Pose {
    place: P3,
    /// Turn around the vertical axis and lean to the side, as (sin, cos).
    yaw: (f32, f32),
    lean: (f32, f32),
    size: P3,
}

/// The same for 16 rays, each at its own moment.
struct Poses {
    place: V,
    yaw: (F, F),
    lean: (F, F),
    shrink: V,
}

impl Pose {
    #[inline(always)]
    fn to(&self, next: &Pose, k: F) -> Poses {
        let one = |a: f32, b: f32| F::from(a) + k * (b - a);
        let two = |a: (f32, f32), b: (f32, f32)| (one(a.0, b.0), one(a.1, b.1));
        let three = |a: P3, b: P3| v(one(a[0], b[0]), one(a[1], b[1]), one(a[2], b[2]));
        Poses {
            place: three(self.place, next.place),
            yaw: two(self.yaw, next.yaw),
            lean: two(self.lean, next.lean),
            shrink: three(self.size.map(|x| 1.0 / x), next.size.map(|x| 1.0 / x)),
        }
    }
}

impl Poses {
    #[inline(always)]
    fn inward(&self, d: V) -> V {
        let (x, y) = turn16(d.x, d.y, self.yaw);
        let (x, z) = turn16(x, d.z, self.lean);
        v(x * self.shrink.x, y * self.shrink.y, z * self.shrink.z)
    }
    /// Normals, back to the world.
    #[inline(always)]
    fn outward(&self, n: V) -> V {
        let n = v(n.x * self.shrink.x, n.y * self.shrink.y, n.z * self.shrink.z);
        let (x, z) = turn16(n.x, n.z, (-self.lean.0, self.lean.1));
        let (x, y) = turn16(x, n.y, (-self.yaw.0, self.yaw.1));
        v(x, y, z)
    }
}

/// What a letter does at a beat.
struct Act {
    pose: Pose,
    /// Seconds since it began to fill, None: at rest.
    age: Option<f32>,
    /// How round the strokes are, 1 = full of air.
    fat: f32,
}

struct Letter {
    /// None: at rest.
    now: Option<Mesh>,
    foil: &'static Foil,
    /// In the middle, at the beginning and at the end of the exposure.
    pose: Pose,
    from: Pose,
    to: Pose,
    tag: f32,
    fat: f32,
}

/// A spotlight from the back of the stage.
struct Beam {
    from: P3,
    to: P3,
    color: P3,
}

pub struct Word {
    t: f64,
    cam: Cam,
    lamps: Vec<Lamp>,
    letters: Vec<Letter>,
    paper: Mesh,
    beams: Vec<Beam>,
    kick: f32,
    /// Height of the waves in the floor.
    power: f32,
    /// The same between the letters and the eye.
    front: f32,
    ring: f32,
    light: f32,
}

/// Middle of each letter and its scale.
fn row() -> [(f32, f32); 8] {
    let w = word();
    let k: [f32; 8] = std::array::from_fn(|i| TALL / w[i].height);
    let total: f32 = (0..8).map(|i| w[i].width * k[i]).sum::<f32>() + 7.0 * GAP;
    let mut x = -0.5 * total;
    std::array::from_fn(|i| {
        let wide = w[i].width * k[i];
        x += wide + GAP;
        (x - GAP - 0.5 * wide, k[i])
    })
}

/// Height of a jump and how much the letter is stretched.
fn jump(u: f32, high: f32) -> (f32, f32) {
    // In the air for 0.86 of the time, squashed after the landing.
    let x = (u / 0.86).min(1.0);
    let z = 4.0 * high * x * (1.0 - x);
    let fast = (1.0 - 2.0 * x).abs();
    let crouch = (-u * 7.0).exp() * (u * 16.0).cos();
    (z, 1.0 + 0.10 * fast * (if u < 0.86 { 1.0 } else { 0.0 }) - 0.20 * crouch.max(-0.3))
}

/// The dance of the letters.
fn act(i: usize, t: f64, (x, k): (f32, f32)) -> Option<Act> {
    let born = START + i as f64;
    let age = seconds(t - born) as f32;
    let mut place = [x, 0.0, 0.0];
    let (mut yaw, mut lean) = (0.0, 0.0);
    let mut tall = 1.0;
    let mut time = None;
    let mut fat = 1.0;
    if t < born - 0.55 || i == 0 && t < born {
        return None;
    } else if t < born {
        // An empty bag falls from above, turning.
        let s = ((born - t) / 0.55) as f32;
        place[2] = 5.5 * (1.0 - (1.0 - s).powi(2));
        yaw = 5.0 * s * s;
        time = Some(0.0);
        fat = 0.05;
    } else if age < 1.6 {
        time = Some(age);
        fat = (0.05 + age / 0.45).min(1.0);
        // The foil gets round faster than it can land.
        place[2] = 0.34 * (4.0 * (age / 0.42) * (1.0 - age / 0.42)).max(0.0);
        tall = 1.0 + 0.16 * (-5.0 * age).exp() * (17.0 * age).sin();
        lean = 0.09 * (-3.2 * age).exp() * (12.0 * age + i as f32).sin();
    }
    let beat = t.floor();
    let part = (t - beat) as f32;
    let n = beat as i64;
    if (FULL..144.0).contains(&t) {
        // Left, right: every other letter.
        if (n + i as i64) % 2 == 0 {
            let (z, s) = jump(part, 0.62);
            (place[2], tall) = (z, s);
            lean = 0.16 * (part * 3.3).sin() * (1.0 - part) * if n % 4 < 2 { 1.0 } else { -1.0 };
        } else {
            tall = 1.0 - 0.13 * (-6.0 * part).exp() * (15.0 * part).cos();
        }
    } else if (144.0..152.0).contains(&t) {
        // A wave runs through the word, each letter turns once.
        let s = (t - 144.0 - i as f64 * 0.25).rem_euclid(4.0) as f32;
        let s = if t - 144.0 < i as f64 * 0.25 { 9.0 } else { s / 1.7 };
        if s < 1.0 {
            let (z, a) = jump(s, 1.25);
            (place[2], tall) = (z, a);
            yaw = std::f32::consts::TAU * ease((s / 0.86).min(1.0));
        } else {
            tall = 1.0 - 0.09 * (-6.0 * part).exp() * (15.0 * part).cos();
        }
    } else if (152.0..LAST).contains(&t) {
        let high = if n % 4 == 3 { 1.35 } else { 0.75 };
        let (z, a) = jump(part, high);
        (place[2], tall) = (z, a);
        lean = 0.13 * (part * 3.3).sin() * (1.0 - part) * if (n + i as i64) % 2 == 0 { 1.0 } else { -1.0 };
        if n % 4 == 3 {
            yaw = std::f32::consts::TAU * ease((part / 0.86).min(1.0));
        }
    } else if t >= LAST {
        let s = seconds(t - LAST) as f32;
        tall = 1.0 - 0.20 * (-4.0 * s).exp() * (13.0 * s).cos();
        lean = 0.035 * (-1.2 * s).exp() * (5.0 * s + i as f32).sin();
    }
    let mut size = [k / tall.sqrt(), k / tall.sqrt(), k * tall];
    if i == 7 && t >= LEAK {
        if t >= GONE {
            return None;
        }
        let s = (t - LEAK) as f32;
        let trouble = ramp(t, LEAK, LEAK + 0.7);
        if t < LEAK + 0.7 {
            // It trembles, something is wrong here.
            lean += 0.10 * trouble * (s * 41.0).sin();
            yaw += 0.12 * trouble * (s * 33.0).sin();
            place[2] += 0.05 * trouble * (s * 27.0).sin().abs();
            size = size.map(|x| x * (1.0 + 0.05 * trouble));
        } else {
            let a = s - 0.7;
            // Up, round and round like a pinwheel, and then straight past the eye.
            let soft = |x: f32| ease(x.clamp(0.0, 1.0));
            let w = 3.3 * a + 0.30 * (6.0 * a).sin();
            let r = 0.95 * soft(a / 0.7) * (1.0 - 0.85 * soft((a - 1.4) / 0.9));
            yaw = 0.50 * (1.7 * w).sin();
            lean = 1.4 * w;
            let half = 0.5 * TALL;
            let free = [
                x - 1.55 * a + r * 1.3 * (w.cos() - 1.0),
                -0.75 * a - 0.22 * a * a,
                half + 2.0 * soft(a / 1.3) + r * w.sin(),
            ];
            // Just right of the camera. First it finds the way, then it gets fast.
            let past = [-0.28, -8.95, 1.12];
            let f = ((a - 1.35) / 1.75).clamp(0.0, 1.0);
            let (side, along) = (1.0 - (1.0 - f) * (1.0 - f), f * f * (1.45 - 0.45 * f));
            let middle = [
                mix(free[0], past[0], side),
                mix(free[1], past[1], along),
                mix(free[2], past[2], side),
            ];
            // It turns around its middle and not around its foot.
            place = add(middle, [
                half * lean.sin() * yaw.cos(),
                half * lean.sin() * yaw.sin(),
                -half * lean.cos(),
            ]);
            let left = 1.0 - ramp(t, LEAK + 0.5, GONE - 0.2);
            time = Some(0.62 * left + 0.05);
            fat = 0.4 + 0.6 * left;
        }
    }
    Some(Act { pose: Pose { place, yaw: yaw.sin_cos(), lean: lean.sin_cos(), size }, age: time, fat })
}

impl Word {
    /// The stage at a beat; it stands for a time of this width.
    pub fn at(t: f64, wide: f64) -> Word {
        let w = word();
        let row = row();
        let u = (t - START) as f32;
        let sec = seconds(t - START) as f32;
        let letters = (0..8)
            .filter_map(|i| {
                let a = act(i, t, row[i])?;
                let near = |t: f64| act(i, t, row[i]).map_or(a.pose, |b| b.pose);
                Some(Letter {
                    now: a.age.and_then(|s| w[i].at(s)),
                    foil: &w[i],
                    pose: a.pose,
                    from: near(t - 0.5 * wide),
                    to: near(t + 0.5 * wide),
                    tag: i as f32,
                    fat: a.fat,
                })
            })
            .collect();

        // ---- camera
        let cam = if t < FULL {
            // From letter to letter, quickly between the beats.
            let at = |t: f64| {
                let s = (t - START).clamp(0.0, 7.0);
                let i = (s.floor() as usize).min(6);
                let f = (s - i as f64) as f32;
                mix(row[i].0, row[i + 1].0, mix(f, ease(ease(f)), 0.75))
            };
            let x = at(t);
            let back = 3.15 - 0.32 * pulse(t, 1.0, 4.0) + 0.9 * glide(t, 134.6, FULL);
            let pos = [x + 0.75 - 0.10 * u, -back, 0.62 + 0.20 * (0.8 * u).sin()];
            Cam::new(pos, [x + 0.1, 0.0, 0.74], 41.0 - 3.0 * hit(t, START, 1.5)).roll(0.05 * (0.9 * u).sin())
        } else if t < 144.0 {
            let s = ramp(t, FULL, 144.0);
            let a = mix(0.50, -0.42, s);
            let d = mix(5.0, 8.7, out(ramp(t, FULL, 137.6))) - 0.25 * pulse(t, 1.0, 4.0);
            Cam::new([d * a.sin(), -d * a.cos(), 0.75 + 0.5 * s], [0.0, 0.0, 1.05], 44.0)
        } else if t < 152.0 {
            // Up, to see the waves run out, and down again on the other side.
            let s = ramp(t, 144.0, 152.0);
            let a = mix(-0.95, 0.75, s);
            let d = 8.3;
            let z = 1.3 + 4.6 * (std::f32::consts::PI * s).sin();
            Cam::new([d * a.sin(), -d * a.cos(), z], [0.0, 0.6, 0.9], 46.0)
        } else {
            let s = ramp(t, 152.0, LAST);
            let a = mix(0.22, -0.06, ease(s)) - 0.10 * ramp(t, LAST, 168.0);
            let d = mix(8.9, 7.4, s) - 0.3 * pulse(t, 1.0, 4.0) * (1.0 - ramp(t, LAST, LAST + 1.0))
                + 1.7 * glide(t, LAST, 163.0);
            Cam::new([d * a.sin(), -d * a.cos(), mix(0.55, 0.9, s)], [0.0, 0.0, mix(1.25, 1.1, s)], 46.0)
        };

        // ---- light
        let calm = 1.0 - 0.75 * glide(t, LAST, LAST + 2.5);
        let kick = pulse(t, 1.0, 3.2) * calm;
        let show = glide(t, FULL - 0.3, FULL + 0.3);
        let beams = (0..10)
            .map(|i| {
                let f = i as f32 - 4.5;
                let phase = 0.5 * u + f * 0.7;
                let swing = if t < 144.0 {
                    0.55 * (phase * 0.8).sin()
                } else if t < 152.0 {
                    0.22 * f * (0.6 * u).sin()
                } else {
                    0.16 * f * (0.75 * u).cos() + 0.2 * (1.6 * u).sin()
                };
                let to = unit([swing, -0.30 - 0.18 * (phase * 0.63).cos(), 1.0]);
                let color = [RED, [1.0, 0.25, 0.75], [0.15, 0.75, 1.0], BLUE, GREEN][i % 5];
                let on = show * calm * (0.35 + 0.9 * pulse(t + 0.5 * (i % 2) as f64, 1.0, 2.6));
                Beam { from: [f * 2.1, 6.0, -0.3], to, color: mul(color, 0.16 * on) }
            })
            .collect();
        let flash = hit(t, START, 1.6) + hit(t, FULL, 1.6) + hit(t, 152.0, 1.6) + hit(t, LAST, 1.0);
        let key = (0.9 + 0.8 * flash) * mix(1.0, 0.75, glide(t, LAST, LAST + 3.0));
        let lamps = vec![
            Lamp::far([-0.45, -0.8, 0.95], [1.9 * key, 1.85 * key, 1.75 * key], 0.09),
            Lamp::far([0.85, 0.5, 0.45], mul([1.0, 0.22, 0.62], 1.2 + 1.6 * kick), 0.07).no_shadow(),
            Lamp::far([-0.9, 0.45, 0.4], mul([0.15, 0.6, 1.0], 1.2 + 1.6 * kick), 0.07).no_shadow(),
        ];
        Word {
            t,
            cam,
            lamps,
            letters,
            paper: confetti(t, sec),
            beams,
            kick,
            power: (0.16 * hit(t, START, 0.0) + 0.84 * show) * mix(1.0, 1.35, glide(t, 151.0, 153.0))
                * (1.0 - 0.9 * glide(t, LAST, LAST + 2.5)),
            front: mix(0.20, 1.0, glide(t, 144.0, 145.6) * (1.0 - glide(t, 149.4, 151.2))),
            ring: (0.25 + 1.0 * kick + 1.2 * flash) * (0.25 + 0.75 * show),
            light: 0.85 + 0.5 * flash,
        }
    }

    /// Height of the column with its middle at `(x, y)`, and its glow.
    #[inline(always)]
    fn column(&self, x: F, y: F) -> (F, F) {
        let dx = (x.abs() - 5.2).max(0.0);
        let far = (dx * dx + y * y).sqrt();
        // Every beat sends a wave from the letters to the edge of the world.
        let f = (far * (-1.0 / 7.0) + (self.t - START) as f32).fract();
        let fall = (f * -3.4).exp();
        let front = ((f - 0.90) * 10.0).sat();
        let wave = fall + front * (1.0 - fall);
        let near = (y * -1.0).step(0.4, 2.4) * (1.0 - self.front);
        let share = far.step(0.9, 4.5) * (1.0 - near);
        let odd = hash((x * (1.0 / CELL)).round(), (y * (1.0 / CELL)).round(), 3.0.into());
        let hill = ((far - 9.0).max(0.0) * 0.19).min(3.6) * (odd * 0.5 + 0.75);
        let high = share * (wave * 0.85 + odd * 0.30) * self.power + hill;
        (high, wave * share * self.power)
    }

    #[inline(always)]
    fn floor_dist(&self, p: V) -> F {
        let above = p.z - ROOF;
        if !above.lt(0.25).any() {
            return above;
        }
        let (i, j) = ((p.x * (1.0 / CELL)).floor(), (p.y * (1.0 / CELL)).floor());
        // Farther columns are at least half a cell away.
        let mut d = F::from(0.5 * CELL).max(above);
        for a in [0.0, 1.0] {
            for b in [0.0, 1.0] {
                let (x, y) = ((i + a) * CELL, (j + b) * CELL);
                let (high, _) = self.column(x, y);
                let q = v(p.x - x, p.y - y, p.z - high + 4.0);
                d = d.min(cube(q, [CELL * 0.5 - 0.012, CELL * 0.5 - 0.012, 4.0], 0.03));
            }
        }
        d
    }

    #[inline(always)]
    fn ring_dist(&self, p: V) -> F {
        let (c, r) = RING;
        let (x, y, z) = (p.x - c[0], p.y - c[1], p.z - c[2]);
        let q = (x * x + z * z).sqrt() - r;
        (q * q + y * y).sqrt() - 0.06
    }
}

/// Numbers 0..1 that belong to a piece of paper.
fn luck(i: u32, k: u32) -> f32 {
    let mut h = i.wrapping_mul(0x9e37_79b9) ^ k.wrapping_mul(0x85eb_ca6b);
    h ^= h >> 15;
    h = h.wrapping_mul(0x2c1b_3c6d);
    h ^= h >> 12;
    h = h.wrapping_mul(0x297a_2d39);
    h ^= h >> 15;
    (h >> 8) as f32 / (1u32 << 24) as f32
}

/// Shots of confetti: beat and number of pieces.
const SHOTS: [(f64, u32); 4] = [(FULL, 1500), (144.0, 900), (152.0, 1500), (LAST, 2200)];

/// All pieces at a beat. Each one is a formula of its age.
fn confetti(t: f64, sec: f32) -> Mesh {
    let (mut points, mut dirs, mut faces, mut tags) = (vec![], vec![], vec![], vec![]);
    for (shot, (start, count)) in SHOTS.iter().enumerate() {
        let age = seconds(t - start) as f32;
        if !(0.0..9.0).contains(&age) {
            continue;
        }
        for i in 0..*count {
            let id = i + 10_000 * (shot as u32 + 1);
            let r = |k: u32| luck(id, k);
            let side = if i % 2 == 0 { 1.0 } else { -1.0 };
            let speed = 7.0 + 13.0 * r(0);
            let a = 1.05 + 0.45 * (r(1) - 0.5);
            let fast = [
                -side * speed * a.cos() * (0.5 + 1.1 * r(2)),
                speed * (r(3) - 0.62) * 0.42,
                speed * a.sin(),
            ];
            // Thrown against the air, then sinking.
            let (drag, sink) = (0.42 + 0.25 * r(4), 0.75 + 0.55 * r(5));
            let s = drag * (1.0 - (-age / drag).exp());
            let sway = 0.16 * ramp(age as f64, 0.3, 1.2);
            let mut p = [
                side * 5.6 + fast[0] * s + sway * (3.1 * sec + 6.3 * r(6)).sin(),
                -0.6 + fast[1] * s + sway * (2.7 * sec + 6.3 * r(7)).cos(),
                0.1 + (fast[2] + sink) * s - sink * age,
            ];
            if p[2] < 0.012 {
                // Only the stage in the middle is flat enough to lie on.
                if p[1].abs() > 1.0 || p[0].abs() > 5.4 {
                    continue;
                }
                p[2] = 0.012;
            }
            let lie = (1.0 - p[2] / 0.10).clamp(0.0, 1.0);
            let spin = (5.0 + 9.0 * r(8)) * sec + 6.3 * r(9);
            let axis = unit([r(10) - 0.5, r(11) - 0.5, 0.35 * (r(12) - 0.5)]);
            let start = unit([r(13) - 0.5, r(14) - 0.5, r(15) - 0.5]);
            let (sn, cs) = spin.sin_cos();
            let b = unit(cross(axis, start));
            let free = add(mul(cross(b, axis), cs), mul(b, sn));
            let n = unit(mix3(free, [0.05 * (r(13) - 0.5), 0.05 * (r(14) - 0.5), 1.0], lie));
            let side_a = unit(cross(n, [r(15) + 0.1, 0.3, 0.2]));
            let side_b = cross(n, side_a);
            let (la, lb) = (0.045 + 0.02 * r(16), 0.026 + 0.012 * r(17));
            let at = points.len() as u32;
            for (x, y) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
                points.push(add(p, add(mul(side_a, x * la), mul(side_b, y * lb))));
                // Slightly bent, so that light runs over it.
                dirs.push(unit(add(n, mul(side_a, 0.35 * x))));
            }
            faces.push([at, at + 1, at + 2]);
            faces.push([at, at + 2, at + 3]);
            tags.push(10.0 + (i % 6) as f32);
        }
    }
    Mesh::new(&points, &dirs, &faces, |i| tags[i / 2])
}

impl Scene for Word {
    const FAR: f32 = 60.0;
    const STEPS: usize = 100;
    const PACE: f32 = 0.95;
    const TRIS: bool = true;

    fn cam(&self) -> Cam {
        self.cam
    }
    fn seen(&mut self, cam: Cam) {
        self.cam = cam;
    }

    #[inline(always)]
    fn dist(&self, p: V) -> F {
        self.floor_dist(p).min(self.ring_dist(p))
    }

    #[inline(always)]
    fn trek(&self, o: V, d: V, near: f32, far: F, _limit: F, _pixel: f32, _steps: usize) -> (F, M) {
        // From column to column.
        let flip = |x: F| x.lt(0.0).pick(-1.0, 1.0);
        let solid = |x: F| x.abs().lt(1e-6).pick(1e-6, x);
        let d = v(solid(d.x), solid(d.y), solid(d.z));
        let (sx, sy) = (flip(d.x), flip(d.y));
        // Nothing is higher than the roof.
        let enter = (F::from(ROOF) - o.z) / d.z;
        let down = d.z.lt(0.0);
        let mut t = (down & enter.gt(near)).pick(enter, near);
        let mut i = ((o.x + d.x * t) * (1.0 / CELL)).round();
        let mut j = ((o.y + d.y * t) * (1.0 / CELL)).round();
        let border = |i: F, s: F, o: F, d: F| ((i + s * 0.5) * CELL - o) / d;
        let (mut tx, mut ty) = (border(i, sx, o.x, d.x), border(j, sy, o.y, d.y));
        let (wx, wy) = ((F::from(CELL) / d.x).abs(), (F::from(CELL) / d.y).abs());
        let (mut way, mut hit) = (far, M::NONE);
        let mut on = t.lt(far);
        for _ in 0..130 {
            let next = tx.min(ty);
            let (high, _) = self.column(i * CELL, j * CELL);
            let wall = (o.z + d.z * t).lt(high);
            let top = (high - o.z) / d.z;
            let here = on & (wall | (down & top.lt(next)));
            way = here.pick(wall.pick(t, top), way);
            hit = hit | here;
            on = on & !here & next.lt(far) & (down | (o.z + d.z * next).lt(ROOF));
            if !on.any() {
                break;
            }
            let across = tx.lt(ty);
            i += across.pick(sx, 0.0);
            j += across.pick(0.0, sy);
            tx += across.pick(wx, 0.0);
            ty += across.pick(0.0, wy);
            t = next;
        }
        hit = hit & way.lt(far);
        way = hit.pick(way, far);
        // The ring of light is flat.
        let (c, r) = RING;
        let at = (F::from(c[1]) - o.y) / d.y;
        let (x, z) = (o.x + d.x * at - c[0], o.z + d.z * at - c[2]);
        let ring = at.gt(near) & at.lt(way) & ((x * x + z * z).sqrt() - r).abs().lt(0.055);
        (ring.pick(at, way), hit | ring)
    }

    #[inline(always)]
    fn bulk(&self, p: V, limit: F) -> F {
        self.floor_dist(p).min(self.veil(p, limit))
    }

    #[inline(always)]
    fn veil(&self, p: V, _limit: F) -> F {
        let mut d = F::from(3.0);
        for l in &self.letters {
            let k = l.pose.size[0];
            let half = 0.5 * l.foil.width * k + 0.1;
            let at = l.pose.place;
            let (x, y, z) = (p.x - at[0], p.y - at[1], p.z - at[2]);
            // A ball around the letter comes first.
            let ball = (x * x + y * y + (z - 0.7).sq()).sqrt() - (half + 0.35);
            let near = ball.max(0.0) + 0.02;
            if !near.lt(d.min(0.8)).any() {
                d = d.min(near.max(0.05));
                continue;
            }
            let q = l.pose.to(&l.pose, 0.0.into()).inward(v(x, y, z));
            let mut r2 = F::from(1e6);
            for b in &l.foil.bones {
                let (dx, dz) = (b[2] - b[0], b[3] - b[1]);
                let (px, pz) = (q.x - b[0], q.z - b[1]);
                let h = ((px * dx + pz * dz) * (1.0 / (dx * dx + dz * dz + 1e-9))).sat();
                let (ex, ez) = (px - h * dx, pz - h * dz);
                r2 = r2.min(ex * ex + ez * ez);
            }
            d = d.min(((r2 + q.y * q.y).sqrt() - THICK * 0.9 * l.fat) * (k * 0.95));
        }
        d
    }

    #[inline(always)]
    fn cast(&self, o: V, d: V, near: f32, on: M, moment: F, hit: &mut Hit) {
        for l in &self.letters {
            let pose = l.from.to(&l.to, moment);
            let (ol, dl) = (pose.inward(o - pose.place), pose.inward(d));
            let mut h = Hit::none(hit.way);
            let mesh = l.now.as_ref().unwrap_or(&l.foil.rest);
            mesh.cast(ol, dl, near, on, &mut h);
            if h.on.any() {
                hit.way = h.on.pick(h.way, hit.way);
                hit.normal = h.on.pick3(pose.outward(h.normal), hit.normal);
                hit.tag = h.on.pick(l.tag, hit.tag);
                hit.on = hit.on | h.on;
            }
        }
        self.paper.cast(o, d, near, on, hit);
    }

    #[inline(always)]
    fn skin(&self, _p: V, n: V, _view: V, tag: F) -> Surf {
        let mut c = V::from(SILVER);
        for (i, k) in PAINT.iter().enumerate() {
            c = (tag - i as f32).abs().lt(0.5).pick3((*k).into(), c);
        }
        for (i, k) in [RED, GREEN, BLUE, [1.0, 0.62, 0.12], SILVER, [1.0, 0.12, 0.6]].iter().enumerate() {
            c = (tag - (10 + i) as f32).abs().lt(0.5).pick3((*k).into(), c);
        }
        let paper = tag.gt(9.0);
        let mut s = Surf::new(n, c, 1.0, paper.pick(0.22, 0.085));
        s.glow = paper.pick3(c * 0.05, v(0.0, 0.0, 0.0));
        s
    }

    #[inline(always)]
    fn surf(&self, p: V, n: V, _view: V) -> Surf {
        let none = v(0.0, 0.0, 0.0);
        let ring = self.ring_dist(p).lt(0.05);
        // Slightly inside, a wall lies between two columns.
        let q = p - n * 0.06;
        let (x, y) = ((q.x * (1.0 / CELL)).round() * CELL, (q.y * (1.0 / CELL)).round() * CELL);
        let (high, glow) = self.column(x, y);
        let mut s = Surf::new(n, [0.016, 0.017, 0.022], 0.0, 0.14);
        // Light between the columns.
        let side = 0.5 + 0.5 * (y.atan2(x) * 2.0 + 0.12 * (self.t - START) as f32).sin();
        let tint = v(1.0, 0.07, 0.42).mix(v(0.06, 0.45, 1.0), side);
        let wall = (1.0 - n.z * 1.6).sat();
        let deep = ((p.z - high) * 2.6).min(0.0).exp();
        let edge = {
            let (ex, ey) = ((p.x - x).abs(), (p.y - y).abs());
            let rim = ex.max(ey);
            rim.step(CELL * 0.5 - 0.075, CELL * 0.5 - 0.03) * (1.0 - wall)
        };
        let base = (self.kick * 0.25 + 0.10) * self.power;
        s.glow = tint * (wall * deep * (glow * 3.2 + base) + edge * (glow * 1.1 + 0.05 * self.power));
        s.glow = ring.pick3(v(1.0, 0.90, 0.78) * (5.5 * self.ring), s.glow);
        s.color = ring.pick3(none, s.color);
        s
    }

    #[inline(always)]
    fn sky(&self, d: V, rough: F) -> V {
        let top = softbox(d, [0.0, -0.25, 0.968_2], [1.0, 0.0, 0.0], (1.5, 0.28), rough) * 3.4;
        let strip = softbox(d, [0.0, -0.80, 0.60], [1.0, 0.0, 0.0], (1.3, 0.10), rough) * 2.4;
        let left = softbox(d, [-0.88, -0.35, 0.32], [0.369_6, -0.929_2, 0.0], (0.16, 0.9), rough) * 2.8;
        let right = softbox(d, [0.88, -0.35, 0.32], [0.369_6, 0.929_2, 0.0], (0.16, 0.9), rough) * 2.8;
        let up = d.z * 0.5 + 0.5;
        (v(1.0, 0.97, 0.93) * top
            + v(1.0, 0.95, 0.88) * strip
            + v(0.25, 0.70, 1.0) * left
            + v(1.0, 0.25, 0.60) * right)
            * self.light
            + v(0.16, 0.14, 0.30) * (up * up * 0.16 + 0.015)
    }

    #[inline(always)]
    fn backdrop(&self, d: V) -> V {
        let low = (1.0 - d.z.abs() * 1.8).sat();
        v(0.0025, 0.0022, 0.006) + v(0.030, 0.010, 0.045) * (low * low * (0.35 + 0.65 * self.kick))
    }

    fn lamps(&self) -> &[Lamp] {
        &self.lamps
    }

    #[inline(always)]
    fn haze(&self, o: V, d: V, far: F, _before: F) -> V {
        let mut sum = v(0.0, 0.0, 0.0);
        for b in &self.beams {
            if b.color.iter().all(|c| *c < 1e-4) {
                continue;
            }
            // Closest points of the ray and the axis of the cone.
            let (from, to) = (V::from(b.from), V::from(b.to));
            let w = o - from;
            let k = d.dot(to);
            let (dw, tw) = (d.dot(w), to.dot(w));
            let den = (1.0 - k * k).max(1e-4);
            let t = ((k * tw - dw) / den).max(0.0).min(far);
            let s = (tw + t * k).max(0.0);
            let gap = w + d * t - to * s;
            let wide = s * 0.050 + 0.07;
            let r2 = gap.dot(gap) / (wide * wide);
            sum += V::from(b.color) * ((r2 * -1.6).exp() * (s * -0.085).exp() / (wide * den.sqrt()) * 0.45);
        }
        // The air around the ring of light.
        let (c, r) = RING;
        let t = ((F::from(c[1]) - o.y) / d.y).max(0.0);
        let on = d.y.gt(1e-3) & t.lt(far + 0.5);
        let (x, z) = (o.x + d.x * t - c[0], o.z + d.z * t - c[2]);
        let q = (x * x + z * z).sqrt() - r;
        sum + v(1.0, 0.72, 0.55) * on.pick(0.05 / (q * q + 0.16), 0.0) * (self.ring * 0.35)
    }

    #[inline(always)]
    fn air(&self, far: F) -> (F, V) {
        ((far * -0.022).exp(), v(0.012, 0.005, 0.020) * (0.6 + 0.6 * self.kick))
    }

    fn nook(&self) -> f32 {
        0.45
    }
}
