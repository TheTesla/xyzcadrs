//! Act 1: three axes, one line of code, and what becomes of it.

use crate::beat::{ease, glide, hit, mix, out, pulse, ramp, spring};
use crate::march::{add, mix3, pixel, unit, Cam, Lamp, Scene, Surf, P3};
use crate::shapes::{cube, gyroid, melt, sponge};
use crate::simd::{turn, v, F, V};

pub const FLOOR: f32 = -1.32;
/// Distance of the copies in the lattice.
const GAP: f32 = 3.0;
pub const RED: P3 = [1.0, 0.035, 0.02];
pub const GREEN: P3 = [0.04, 1.0, 0.10];
pub const BLUE: P3 = [0.05, 0.16, 1.0];
pub const AXES: [P3; 3] = [RED, GREEN, BLUE];

/// A rectangular studio lamp as mirrored by a surface.
#[inline(always)]
pub fn softbox(d: V, at: P3, wide: P3, half: (f32, f32), rough: F) -> F {
    let (c, u) = (V::from(at), V::from(wide));
    let w = c.cross(u);
    let k = d.dot(c);
    let inv = 1.0 / k.max(1e-3);
    let soft = rough * 0.85 + 0.035;
    let edge = |x: F, h: f32| {
        let t = ((h + soft - x.abs()) / (soft * 2.0)).sat();
        t * t * (3.0 - t * 2.0) * (h / (soft * 0.55 + h))
    };
    k.gt(0.0).pick(edge(d.dot(u) * inv, half.0) * edge(d.dot(w) * inv, half.1), 0.0)
}

/// Light around a product on a black stage.
#[inline(always)]
pub fn studio(d: V, rough: F, power: f32, front: P3) -> V {
    let top = softbox(d, [0.0, 0.2, 0.979_8], [1.0, 0.0, 0.0], (0.95, 0.42), rough) * 3.2;
    let left = softbox(d, [-0.83, -0.45, 0.33], [0.476_6, -0.879_1, 0.0], (0.20, 0.95), rough) * 2.6;
    let right = softbox(d, [0.90, 0.18, 0.40], [-0.196_1, 0.980_6, 0.0], (0.13, 1.1), rough) * 3.4;
    let back = softbox(d, [0.25, 0.95, 0.18], [0.967_1, -0.254_5, 0.0], (1.2, 0.07), rough) * 2.2;
    // A large soft one next to the camera, for surfaces that face it.
    let flat = unit([front[0], front[1], 0.0]);
    let (s, c) = (0.42f32.sin(), 0.42f32.cos());
    let near = [flat[0] * c - flat[1] * s, flat[0] * s + flat[1] * c, 0.0];
    let near = unit([near[0], near[1], 0.42]);
    let wide = unit([-near[1], near[0], 0.0]);
    let front = softbox(d, near, wide, (0.42, 0.26), rough) * 0.9;
    let up = d.z * 0.5 + 0.5;
    let base = up * up * 0.030 + 0.006;
    (v(1.0, 0.97, 0.93) * top
        + v(0.62, 0.78, 1.0) * left
        + v(1.0, 0.80, 0.62) * right
        + v(0.75, 0.85, 1.0) * back
        + v(1.0, 0.94, 0.88) * front
        + v(0.75, 0.85, 1.0) * base)
        * power
}

/// Light of a glowing line along an axis from `from` to `to`.
#[inline(always)]
pub fn laser(o: V, d: V, far: F, before: F, axis: usize, (from, to): (f32, f32), width: f32) -> F {
    if to <= from {
        return 0.0.into();
    }
    let pick = |p: V| match axis {
        0 => (p.x, p.y, p.z),
        1 => (p.y, p.z, p.x),
        _ => (p.z, p.x, p.y),
    };
    let ((oa, o1, o2), (da, d1, d2)) = (pick(o), pick(d));
    let t = (-(o1 * d1 + o2 * d2) / (d1 * d1 + d2 * d2).max(1e-6)).max(0.0).min(far);
    let (q1, q2, s) = (o1 + d1 * t, o2 + d2 * t, oa + da * t);
    let over = s - s.clamp(from, to);
    let r2 = q1 * q1 + q2 * q2 + over * over;
    let w = ((t + before) * 0.0011).max(width);
    let fade = (1.0 - s * s * (1.0 / (REACH * REACH))).sat();
    ((r2 / (w * w) * -1.0).exp() * 9.0 + w * 0.10 / (r2 + 0.02)) * (fade * fade)
}

/// Lasers are invisible beyond this distance from the origin.
const REACH: f32 = 44.0;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Kind {
    Ball,
    Screw,
    Spikes,
    Gyroid,
    Drops,
    Sponge,
}

pub struct Stage {
    t: f64,
    /// Smallest visible detail at the distance 1.
    tiny: f32,
    cam: Cam,
    lamps: Vec<Lamp>,
    shape: (Kind, Kind, f32),
    size: f32,
    spin: (f32, f32),
    tilt: (f32, f32),
    phase: f32,
    wave: f32,
    drops: Vec<(P3, f32)>,
    /// Progress of the holes along x, y and z.
    drill: [f32; 3],
    /// Progress of the levels of the sponge; the first one is `drill`.
    holes: [f32; 5],
    fresh: [f32; 6],
    /// Copies along x, y and z.
    copies: [f32; 3],
    beams: [(f32, f32, f32); 3],
    rings: Vec<(f32, f32)>,
    light: f32,
    core: f32,
}

impl Stage {
    pub fn at(t: f64) -> Stage {
        use Kind::*;
        // ---- what is on stage
        let morph = |list: &[(f64, Kind, f64)]| {
            let i = list.iter().rposition(|k| k.0 <= t).unwrap_or(0);
            let before = if i == 0 { list[0].1 } else { list[i - 1].1 };
            (before, list[i].1, spring(t, list[i].0, list[i].2).clamp(0.0, 1.15))
        };
        let shape = morph(&[
            (-1.0, Ball, 1.0),
            (16.0, Screw, 1.2),
            (20.0, Spikes, 1.0),
            (24.0, Gyroid, 1.2),
            (32.0, Drops, 1.0),
            (40.0, Sponge, 1.2),
        ]);
        let grow = spring(t, 12.0, 1.6);
        let bump = if (16.0..60.0).contains(&t) { 0.035 * pulse(t, 1.0, 5.0) } else { 0.0 };
        let size = (grow + bump).max(1e-3);

        // Balls that part and meet again.
        let n = [1, 2, 3, 5, 6, 7, 8, 8][((t - 32.0).max(0.0) as usize).min(7)];
        // More balls, smaller balls, without a step.
        let many = 1.0 + (1..8).map(|i| glide(t, 31.0 + first(i) as f64, 31.5 + first(i) as f64)).sum::<f32>();
        let small = mix(1.0, 0.74, glide(t, 32.6, 33.4)) / many.powf(0.42);
        let drops = (0..n)
            .map(|i| {
                let a = i as f32 * 2.399_963 + 0.9 * (t as f32 - 32.0);
                let b = i as f32 * 1.7 + 1.35 * (t as f32 - 32.0);
                // The first two leave the middle together.
                let born = spring(t, 31.0 + first(i.max(1)) as f64, 1.0);
                let far = (0.62 + 0.20 * (b * 1.3).sin()) * born;
                let r = small * if i == 0 { 1.0 } else { mix(0.3, 1.0, born) };
                ([far * a.cos(), far * a.sin(), far * 0.85 * b.sin()], r * (1.0 + 0.10 * pulse(t, 1.0, 5.0)))
            })
            .collect();

        // ---- drilling: one hole per beat, then level by level
        let drill = [44.0, 45.0, 46.0].map(|a| out(ramp(t, a, a + 0.45)));
        let holes = [0.0, 48.0, 52.0, 56.0, 58.0]
            .map(|a| if a == 0.0 { 1.0 } else { out(ramp(t, a, a + 0.9)) });
        let fresh = [0.0, 44.0, 48.0, 52.0, 56.0, 58.0]
            .map(|a| if a == 0.0 { 0.0 } else { hit(t, a, 0.9) });
        let copies = [60.0, 61.0, 62.0].map(|a| 26.0 * ramp(t, a, a + 1.0).powf(1.6));

        // ---- lasers: shot on the beat, then fading to thin lines
        let beams = std::array::from_fn(|i| {
            let shot = 4.0 + i as f64;
            let head = ramp(t, shot, shot + 0.55);
            let power = 0.20 + 1.6 * hit(t, shot, 1.3) + 0.35 * pulse(t, 1.0, 4.0) * ramp(t, 7.0, 7.1);
            let again = 2.6 * hit(t, 44.0 + i as f64, 1.6) + 2.6 * hit(t, 60.0 + i as f64, 1.4);
            let calm = mix(1.0, 0.45, glide(t, 12.0, 14.0));
            if t < shot {
                (0.0, 0.0, 0.0)
            } else {
                (-REACH, REACH * (2.0 * head - 1.0), power * calm + again)
            }
        });
        // Each bass drum sends a ring over the floor.
        let rings = (0..3)
            .map(|k| {
                let start = t.floor() - k as f64;
                let on = start >= 16.0 || (7.0..16.0).contains(&start) && start as i64 % 4 == 3;
                let age = (t - start) as f32;
                (age * 5.2, if on { 0.9 * (-1.3 * age).exp() } else { 0.0 })
            })
            .collect();

        // ---- camera
        let u = t as f32;
        let turn = -1.12 + 0.055 * (u.min(40.0) - 8.0) + 0.5 * glide(t, 16.0, 40.0)
            - 0.36 * glide(t, 39.0, 44.0)
            - 2.15 * glide(t, 46.0, 62.0);
        let away = mix(6.4, 4.7, glide(t, 2.0, 15.0)) - 0.45 * glide(t, 40.0, 44.0) + 0.2 * glide(t, 47.0, 58.0)
            + 9.0 * glide(t, 59.9, 62.0);
        let high = mix(0.9, 1.25, glide(t, 4.0, 16.0))
            + 0.35 * (0.21 * u).sin() * ramp(t, 16.0, 20.0)
            + 0.75 * glide(t, 40.0, 44.0)
            + 0.3 * glide(t, 46.0, 52.0)
            + 4.0 * glide(t, 59.9, 62.0);
        let orbit = [away * turn.cos(), away * turn.sin(), high];
        // In the lattice the way leads along the gaps between the copies.
        const MID: f32 = GAP / 2.0;
        let gap = [MID, mix(-10.9, -5.0 * MID, glide(t, 61.6, 63.2)), 3.0 * MID];
        let pos = mix3(orbit, gap, glide(t, 60.8, 62.0));
        let aim = mix3([0.0, 0.0, 0.0], [MID, 6.0, 3.0 * MID], glide(t, 61.9, 63.2));
        // The last beat: in front of a hole and straight into it.
        let side = glide(t, 63.15, 63.55);
        let dive = ramp(t, 63.5, 64.0).powi(2);
        let way = [-MID * side, 1.5 * dive, -MID * side];
        let (pos, aim) = (add(pos, way), add(aim, way));
        let kick = if (16.0..60.0).contains(&t) { 0.5 * pulse(t, 1.0, 6.0) } else { 0.0 };
        let wide = 34.0 - kick + 24.0 * ease(ramp(t, 60.0, 62.5)) + 44.0 * ramp(t, 63.4, 64.0).powi(2);
        let cam = Cam::new(pos, aim, wide).lens(mix(0.022, 0.0, glide(t, 60.0, 61.0)), (away - 0.75).max(0.5));

        let light = mix(0.0, 1.0, glide(t, 11.6, 13.0)) * mix(1.0, 0.30, glide(t, 60.2, 61.6));
        let key = 2.4 * light;
        let mut lamps = vec![
            Lamp::far([-0.55, -0.5, 0.9], [key, key * 0.96, key * 0.9], 0.10),
            Lamp::far([0.7, 0.75, 0.35], [0.5 * key, 0.62 * key, 0.9 * key], 0.06),
        ];
        let core: f32 = ramp(t, 24.0, 24.6) * (1.0 - ramp(t, 31.6, 32.2)) * (1.0 + 1.1 * pulse(t, 1.0, 3.5));
        if core > 0.0 {
            // Shines through the holes of the gyroid onto the floor.
            lamps.push(Lamp::at([0.0; 3], [7.0 * core, 3.3 * core, 1.1 * core], 0.07).bulb(0.3));
        }
        Stage {
            t,
            tiny: if t < 60.0 { 1.6 } else { 2.6 } * pixel(cam.fov),
            cam,
            lamps,
            shape,
            size,
            spin: spin(u).sin_cos(),
            tilt: (0.42 * (0.37 * u).sin() * (1.0 - glide(t, 39.0, 41.0))).sin_cos(),
            phase: u,
            wave: 1.0 + 0.6 * pulse(t, 1.0, 4.0),
            drops,
            drill,
            holes,
            fresh,
            copies,
            beams,
            rings,
            light,
            core,
        }
    }

    /// Coordinates that turn with the thing, and its size there.
    #[inline(always)]
    fn local(&self, p: V) -> (V, F) {
        let mut q = p;
        let mut size = F::from(self.size);
        if self.copies[0] > 0.0 {
            // Endless rows: only the nearest copy counts.
            let cell = |x: F, n: f32| {
                let i = (x * (1.0 / GAP)).round().clamp(-n.ceil(), n.ceil());
                (x - i * GAP, (n + 1.0 - i.abs()).sat())
            };
            let (x, a) = cell(q.x, self.copies[0]);
            let (y, b) = cell(q.y, self.copies[1]);
            let (z, c) = cell(q.z, self.copies[2]);
            q = v(x, y, z);
            size = size * a.min(b).min(c).max(0.02);
            return (q * (1.0 / size), size);
        }
        let (y, z) = turn(q.y, q.z, self.tilt);
        let (x, y) = turn(q.x, y, self.spin);
        (v(x, y, z) * (1.0 / self.size), size)
    }

    /// Directions in the system that turns with the thing, and back.
    #[inline(always)]
    fn inward(&self, d: V) -> V {
        if self.copies[0] > 0.0 {
            return d;
        }
        let (y, z) = turn(d.y, d.z, self.tilt);
        let (x, y) = turn(d.x, y, self.spin);
        v(x, y, z)
    }
    #[inline(always)]
    fn outward(&self, d: V) -> V {
        if self.copies[0] > 0.0 {
            return d;
        }
        let (x, y) = turn(d.x, d.y, (-self.spin.0, self.spin.1));
        let (y, z) = turn(y, d.z, (-self.tilt.0, self.tilt.1));
        v(x, y, z)
    }

    /// Smallest detail worth drawing at a point, in local units.
    #[inline(always)]
    fn tiny(&self, p: V, size: F) -> F {
        (p - V::from(self.cam.pos)).len() * self.tiny / size + 1e-4
    }

    #[inline(always)]
    fn kind(&self, k: Kind, p: V, tiny: F) -> F {
        match k {
            Kind::Ball => p.len() - 1.0,
            Kind::Screw => {
                let flat = (p.x * p.x + p.y * p.y).sqrt();
                let a = p.y.atan2(p.x);
                let w = (p.z * 11.0 + a * 3.0 - self.phase * 4.2).sin();
                let r = p.len();
                (r - 1.0 - w * (flat * 2.0).sat() * (0.085 * self.wave)) * 0.62
            }
            Kind::Spikes => {
                let k = 7.5;
                let w = (p.x * k + self.phase * 0.9).sin() * (p.y * k).sin() * (p.z * k).sin();
                (p.len() - 1.0 - w * (0.17 * self.wave)) * 0.5
            }
            Kind::Gyroid => {
                let k = 5.6;
                let g = gyroid(p * k + v(self.phase * 0.55, 0.0, 0.0));
                let shell = (g.abs() - 0.36) * (1.0 / (1.55 * k));
                let r = p.len();
                // Room for the light in the middle.
                shell.max(r - 1.02).max(0.5 - r).min(r - 0.2)
            }
            Kind::Drops => {
                let mut d = F::from(9.0);
                for (at, r) in &self.drops {
                    d = melt(d, (p - V::from(*at)).len() - *r, 0.38);
                }
                d * 0.9
            }
            Kind::Sponge => self.sponge(p, tiny).0,
        }
    }

    #[inline(always)]
    fn sponge(&self, p: V, tiny: F) -> (F, F) {
        let q = p * (1.0 / HALF);
        let a = q.abs();
        let solid = cube(q, [1.0; 3], 0.022);
        let bars = [a.y.max(a.z), a.z.max(a.x), a.x.max(a.y)];
        let mut d = solid;
        let mut level = F::from(0.0);
        for (bar, h) in bars.into_iter().zip(self.drill) {
            if h > 0.0 {
                let c = h / 3.0 - bar;
                level = c.gt(d).pick(1.0, level);
                d = d.max(c);
            }
        }
        if self.holes[1] > 0.0 {
            // Smaller holes: start with the second level.
            let (e, l) = sponge(q * 3.0, d * 3.0, &self.holes[1..], tiny * (3.0 / HALF));
            level = l.gt(0.0).pick(l + 1.0, level);
            d = e * (1.0 / 3.0);
        }
        (d * HALF, level)
    }
}

/// Angle of the thing: from beat 38 to 43 it swings in line with the axes.
fn spin(u: f32) -> f32 {
    const PACE: f32 = 0.34;
    let (a, b) = (38.0, 43.0);
    if u < a {
        return PACE * u;
    }
    let goal = 10.0 * std::f32::consts::FRAC_PI_2;
    let x = ((u - a) / (b - a)).min(1.0);
    let (x2, x3) = (x * x, x * x * x);
    let start = PACE * a;
    (2.0 * x3 - 3.0 * x2 + 1.0) * start + (x3 - 2.0 * x2 + x) * (b - a) * PACE + (3.0 * x2 - 2.0 * x3) * goal
}

/// Light of hot metal, 1 = just cut.
#[inline(always)]
fn ember(h: F) -> V {
    v(h * 3.6, h * h * 1.15, h * h * h * 0.35)
}

/// Half the size of the cube.
const HALF: f32 = 0.86;

/// Number of the beat in which ball `i` joins.
fn first(i: usize) -> usize {
    [0, 2, 3, 4, 4, 5, 6, 7][i]
}

/// Colors of a thin film: soap, oil, annealed steel.
#[inline(always)]
pub fn film(x: F) -> V {
    let c = |shift: f32| ((x + shift) * F::TAU).cos() * 0.5 + 0.5;
    v(c(0.0), c(0.33), c(0.67))
}

impl Scene for Stage {
    const FAR: f32 = 90.0;

    fn cam(&self) -> Cam {
        self.cam
    }
    fn seen(&mut self, cam: Cam) {
        self.cam = cam;
    }

    #[inline(always)]
    fn dist(&self, p: V) -> F {
        let (q, size) = self.local(p);
        let tiny = self.tiny(p, size);
        let (a, b, m) = self.shape;
        let d = if m >= 0.999 && m <= 1.001 || a == b {
            self.kind(b, q, tiny)
        } else {
            // All shapes are smaller than this ball. Without it, a change that
            // swings past its end would find surfaces far away.
            (self.kind(a, q, tiny).mix(self.kind(b, q, tiny), m) * 0.8).max(q.len() - 2.0)
        };
        let mut d = d * size;
        for (x, n) in [p.x, p.y, p.z].into_iter().zip(self.copies) {
            if n > 0.0 {
                // A larger copy may wait behind the border of the cell.
                d = d.min(GAP * 0.5 - x.wrap(GAP).abs() + 0.58);
            }
        }
        d
    }

    #[inline(always)]
    fn surf(&self, p: V, n: V, view: V) -> Surf {
        let (q, size) = self.local(p);
        let nv = (-n.dot(view)).sat();
        let mut s = Surf::new(n, [0.86, 0.87, 0.90], 1.0, 0.06);
        let weight = |k: Kind| {
            let (a, b, m) = self.shape;
            let m = m.clamp(0.0, 1.0);
            (if a == k { 1.0 - m } else { 0.0 }) + (if b == k { m } else { 0.0 })
        };
        let blend = |s: &mut Surf, w: f32, color: V, rough: F, glow: V| {
            s.color = s.color.mix(color, w);
            s.rough = s.rough.mix(rough, w);
            s.glow = s.glow.mix(glow, w);
        };
        let none = v(0.0, 0.0, 0.0);
        let w = weight(Kind::Screw);
        if w > 0.0 {
            let c = film(nv * 0.9 + q.z * 0.25 + self.phase * 0.03) * 0.75 + v(0.22, 0.22, 0.25);
            blend(&mut s, w, c, 0.08.into(), none);
        }
        let w = weight(Kind::Spikes);
        if w > 0.0 {
            let c = film(nv * 1.5 + q.len() * 1.1 + 0.1) * 0.8 + v(0.12, 0.10, 0.16);
            blend(&mut s, w, c, 0.10.into(), none);
        }
        let w = weight(Kind::Gyroid);
        if w > 0.0 {
            let inner = q.len().lt(0.3);
            let c = inner.pick3(v(0.0, 0.0, 0.0), v(1.0, 0.64, 0.24));
            let g = inner.pick3(v(9.0, 4.6, 1.5) * (self.core * 1.4), none);
            blend(&mut s, w, c, 0.17.into(), g);
        }
        let w = weight(Kind::Sponge);
        if w > 0.0 {
            let (_, level) = self.sponge(q, self.tiny(p, size));
            let mut c = v(0.52, 0.53, 0.56);
            let mut g = none;
            // Deep inside there is light.
            let deep = (q.dot(q) * -1.9).exp();
            let paint: [P3; 5] =
                [[1.0, 0.70, 0.30], [1.0, 0.40, 0.12], [1.0, 0.13, 0.22], [0.62, 0.12, 0.85], [0.10, 0.45, 1.0]];
            for (i, k) in paint.iter().enumerate() {
                let here = level.gt(i as f32 + 0.5) & level.lt(i as f32 + 1.5);
                c = here.pick3((*k).into(), c);
                let f = if i == 0 { 0.0 } else { 2.2 * self.fresh[i + 1] };
                g = here.pick3(V::from(*k) * (deep * (0.9 + f) + 0.02), g);
            }
            // Walls that have just been cut glow and cool down.
            let a = q.abs() * (1.0 / HALF);
            let bars = [a.y.max(a.z), a.z.max(a.x), a.x.max(a.y)];
            for (i, bar) in bars.into_iter().enumerate() {
                let heat = hit(self.t, 44.0 + i as f64, 0.62);
                if heat > 0.02 {
                    let wall = level.gt(0.5) & level.lt(1.5) & (bar - self.drill[i] / 3.0).abs().lt(0.012);
                    let inner = 1.0 - a.x.max(a.y).max(a.z).sq() * 0.45;
                    g += wall.pick3(ember(inner * (1.25 * heat)), none);
                }
            }
            // Traces of the milling cutter on the faces.
            let skin = level.lt(0.5);
            if skin.any() {
                let m = self.inward(n);
                let (ax, ay, az) = (m.x.abs(), m.y.abs(), m.z.abs());
                let (on_x, on_z) = (ax.gt(ay.max(az)), az.gt(ax.max(ay)));
                let along = on_x.pick(q.y, q.x);
                let across = on_z.pick(q.y, q.z);
                const LANE: f32 = 0.344;
                let b = across.wrap(LANE);
                let root = (0.22 * 0.22 - b * b).max(1e-4).sqrt();
                let foot = (p - V::from(self.cam.pos)).len() * self.tiny;
                let fine = (1.0 - foot * (1.3 / 0.020)).sat();
                let wave = ((along - root) * (F::TAU / 0.020)).sin() * (fine * 0.050) + b * (0.22 * fine);
                let (da, db) = (wave, wave * b / root);
                let shift = on_x.pick3(v(0.0, da, db), on_z.pick3(v(da, db, 0.0), v(da, 0.0, db)));
                s.normal = skin.pick3((n + self.outward(shift) * w).unit(), s.normal);
            }
            blend(&mut s, w, c, level.gt(0.5).pick(0.22, 0.17), g);
        }
        // ---- floor with the grid of a CAD window
        let down = p.z.lt(FLOOR + 1e-3);
        if down.any() {
            let eye = (p - V::from(self.cam.pos)).len();
            let foot = eye * 0.0011 / view.z.abs().max(0.06);
            let line = |x: F, every: f32, w: f32| {
                let r = x.wrap(every).abs();
                let t = ((foot + w - r) / foot).sat();
                t * (w / (foot * 0.5 + w))
            };
            let fine = line(p.x, 0.5, 0.0035).max(line(p.y, 0.5, 0.0035)) * 0.35;
            let bold = line(p.x, 2.5, 0.006).max(line(p.y, 2.5, 0.006));
            let grid = fine.max(bold);
            let r = (p.x * p.x + p.y * p.y).sqrt();
            let dim = (r * -0.16).exp() * ramp(self.t, 1.5, 5.0);
            let mut glow = v(0.10, 0.16, 0.26) * (grid * dim * 0.55);
            for (radius, power) in &self.rings {
                if *power > 0.01 {
                    let w = (r - *radius) * (1.0 / (0.16 + 0.05 * radius));
                    let ring = (w * w * -1.0).exp() * *power;
                    glow += v(0.45, 0.75, 1.0) * (ring * (grid * 2.6 + 0.05));
                }
            }
            // Light of the lasers on the ground.
            for (i, (from, to, power)) in self.beams.iter().enumerate() {
                if i < 2 && to > from {
                    let (a, b) = if i == 0 { (p.y, p.x) } else { (p.x, p.y) };
                    let on = b.gt(*from) & b.lt(*to);
                    let k = on.pick(0.05 / (a * a + 1.3), 0.0) * *power;
                    glow += V::from(AXES[i]) * k;
                } else if to > from {
                    glow += V::from(AXES[2]) * (0.03 / (r * r + 0.02) * *power);
                }
            }
            // The light in the gyroid shines through its holes.
            let mut f = Surf::new(n, [0.018, 0.019, 0.022], 0.0, 0.10);
            f.glow = glow;
            // The ground fades into the dark.
            f.mirror = (r * -0.11).exp() * 0.75;
            s = f.or(down, s);
        }
        s
    }

    #[inline(always)]
    fn sky(&self, d: V, rough: F) -> V {
        studio(d, rough, self.light, self.cam.pos)
    }

    #[inline(always)]
    fn backdrop(&self, d: V) -> V {
        let up = (d.z * 2.2).sat();
        v(0.0035, 0.005, 0.010).mix(v(0.0008, 0.001, 0.002), up)
    }

    fn lamps(&self) -> &[Lamp] {
        &self.lamps
    }

    fn floor(&self) -> Option<f32> {
        (self.t < 60.0).then_some(FLOOR)
    }

    #[inline(always)]
    fn haze(&self, o: V, d: V, far: F, before: F) -> V {
        let mut sum = v(0.0, 0.0, 0.0);
        for (i, (from, to, power)) in self.beams.iter().enumerate() {
            if to > from {
                sum += V::from(AXES[i]) * (laser(o, d, far, before, i, (*from, *to), 0.006) * *power);
            }
        }
        if self.core > 0.0 {
            // Glow around the light in the middle, seen through the holes.
            let t = (-o.dot(d)).max(0.0).min(far);
            let r2 = (o + d * t).dot(o + d * t);
            sum += v(1.0, 0.50, 0.16) * (self.core * 0.035 / (r2 + 0.05));
        }
        sum
    }

    #[inline(always)]
    fn air(&self, far: F) -> (F, V) {
        // Distance swallows the endless rows.
        let (k, c) = if self.t > 59.0 { (0.030, 3.0) } else { (0.018, 1.0) };
        ((far * -k).exp(), v(0.0035, 0.005, 0.010) * c)
    }
}
