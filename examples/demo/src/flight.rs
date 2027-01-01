//! Act 2: a flight through endless geometry that changes on the way.
//!
//! The space is one field: a Menger sponge that melts into a gyroid, which in
//! turn hardens into a clockwork without end. All of them leave the line of
//! flight free.

use crate::beat::{glide, hit, mix, pulse};
use crate::march::{add, mix3, mul, pixel, sub, unit, Cam, Lamp, Scene, Surf, P3};
use crate::shapes::{gyroid, sponge};
use crate::simd::{v, F, V};
use crate::stage::film;

/// Width of a cell of the sponge; its corridors are a third of that.
const CELL: f32 = 6.0;
/// Where the worlds change into each other (y).
const MELT: (f32, f32) = (62.0, 74.0);
const HARD: (f32, f32) = (116.0, 126.0);
/// Distance of the gear layers, one is passed per beat.
pub const LAYER: f32 = 5.0;
/// Radius of a gear to the middle of its teeth, half the distance of the axes.
const WHEEL: f32 = 2.5;
const TEETH: f32 = 24.0;
/// Width of a cell of the gyroid.
const CAVE: f32 = 11.0;

/// The line of flight: along y, twice around the corner.
fn path(s: f32) -> P3 {
    // Straight, right turn, one cell across, left turn, straight.
    const R: f32 = 0.85;
    let corner = R * std::f32::consts::FRAC_PI_2;
    let a = 7.0 * CELL - R;
    let b = CELL - 2.0 * R;
    if s < a {
        return [0.0, s, 0.0];
    }
    let s = s - a;
    if s < corner {
        let w = s / R;
        return [R * (1.0 - w.cos()), a + R * w.sin(), 0.0];
    }
    let s = s - corner;
    if s < b {
        return [R + s, a + R, 0.0];
    }
    let s = s - b;
    if s < corner {
        let w = s / R;
        return [R + b + R * w.sin(), a + R + R * (1.0 - w.cos()), 0.0];
    }
    [CELL, a + 2.0 * R + s - corner, 0.0]
}

/// Way covered at a beat.
fn way(t: f64) -> f32 {
    // Fast at the drop, a push with every bass drum, slow at the end.
    let u = (t - 64.0) as f32;
    let whole = u.floor();
    let part = u - whole;
    let push = (1.0 - (-3.0 * part).exp()) / (1.0 - (-3.0f32).exp());
    let cruise = 5.0 * (whole + mix(part, push, 0.35));
    let start = 7.0 * (1.0 - (-0.7 * u.max(0.0)).exp());
    let brake = (t - 92.0).max(0.0) as f32;
    cruise + start - 0.5 * 5.0 * brake * brake / 4.0 * 0.92
}

pub struct Flight {
    t: f64,
    cam: Cam,
    lamps: Vec<Lamp>,
    tiny: f32,
    holes: [f32; 4],
    beat: f32,
    /// Waves of light that run ahead: place and brightness.
    waves: [(f32, f32); 3],
    gears: f32,
    fog: P3,
    /// Light that metal mirrors.
    tint: P3,
}


impl Flight {
    pub fn at(t: f64) -> Flight {
        let s = way(t);
        let pos = path(s);
        let ahead = path(s + 1.5);
        let u = (t - 64.0) as f32;
        // Look ahead, sway a little.
        let sway = [0.05 * (0.9 * u).sin(), 0.0, 0.06 * (0.7 * u + 1.0).sin()];
        let look = add(unit(sub(ahead, pos)), sway);
        let roll = 0.55 * (0.24 * u).sin()
            + 1.571 * (glide(t, 71.6, 72.9) + glide(t, 79.5, 81.0) - glide(t, 87.5, 89.0))
            + 0.5 * glide(t, 90.0, 96.0);
        let wide = 78.0 + 26.0 * hit(t, 64.0, 0.9) + 5.0 * pulse(t, 1.0, 5.0);
        let wide = mix(wide, 52.0, glide(t, 92.5, 96.0));
        let cam = Cam::new(pos, add(pos, look), wide).roll(roll);
        let p = pulse(t, 1.0, 3.2);
        // Windows open with the beat.
        let holes = [
            1.0,
            mix(0.62, 1.0, pulse(t, 1.0, 2.0)),
            mix(0.5, 1.0, pulse(t + 0.5, 1.0, 2.0)),
            mix(0.4, 1.0, pulse(t, 0.5, 2.0)),
        ];
        let waves = std::array::from_fn(|k| {
            let start = t.floor() - k as f64;
            let age = (t - start) as f32;
            (pos[1] + 1.0 + 26.0 * age, if start >= 64.0 { (-0.9 * age).exp() } else { 0.0 })
        });
        let a = [0.030, 0.010, 0.050];
        let b = [0.030, 0.008, 0.012];
        let c = [0.008, 0.013, 0.022];
        let fog = mix3(mix3(a, b, glide(t, 74.0, 78.0)), c, glide(t, 84.5, 88.0));
        let tint = mix3([0.10, 0.06, 0.16], [0.75, 0.50, 0.34], glide(t, 74.0, 78.0));
        let tint = mix3(tint, [0.95, 0.86, 0.74], glide(t, 84.5, 88.0));
        let lamp = mix3([1.0, 0.86, 0.78], [1.0, 0.80, 0.55], glide(t, 74.0, 78.0));
        let lamps = vec![
            Lamp::at(add(pos, [0.25, 0.3, 0.35]), mul(lamp, 3.0 + 2.5 * p), 0.05).no_shadow(),
            Lamp::at(add(pos, mul(unit(sub(ahead, pos)), 9.0)), mul(mix3([1.0, 0.25, 0.45], [0.3, 0.75, 1.0], glide(t, 84.0, 87.0)), 16.0 + 14.0 * p), 0.08),
        ];
        let day = 2.6 * glide(t, 85.0, 88.0);
        let mut lamps = lamps;
        if day > 0.0 {
            lamps.push(Lamp::far([-0.55, -0.6, 0.65], [day, 0.86 * day, 0.66 * day], 0.05));
            lamps.push(Lamp::far([0.8, -0.35, -0.3], [0.25 * day, 0.40 * day, 0.60 * day], 0.05).no_shadow());
        }
        Flight {
            t,
            tiny: 1.7 * pixel(wide),
            cam,
            lamps,
            holes,
            beat: p,
            waves,
            gears: 0.42 * u,
            fog,
            tint,
        }
    }

    #[inline(always)]
    fn sponge(&self, p: V, tiny: F) -> (F, F) {
        let k = 2.0 / CELL;
        let (d, level) = sponge(p * k, F::from(-9.0), &self.holes, tiny * k);
        (d * (1.0 / k), level)
    }

    #[inline(always)]
    fn gyroid(&self, p: V) -> F {
        // The flight follows a line on which the function is constantly 1.
        let k = F::TAU / CAVE;
        let q = v((p.x - CELL) * k, p.y * k, p.z * k + std::f32::consts::FRAC_PI_2);
        (gyroid(q) - 0.12) * (1.0 / (1.75 * k))
    }

    /// Layers of meshing gears; also returns what is there: 1 gear, 2 hub,
    /// 3 axle, 4 inlay.
    #[inline(always)]
    fn clockwork(&self, p: V) -> (F, F) {
        const D: f32 = 2.0 * WHEEL;
        // The line of flight passes between four gears.
        let (x, z) = (p.x - CELL - WHEEL, p.z - WHEEL);
        let (i, k) = ((x * (1.0 / D)).round(), (z * (1.0 / D)).round());
        let j = (p.y * (1.0 / LAYER)).round();
        let (x, z, y) = (x - i * D, z - k * D, p.y - j * LAYER);
        // Neighbours turn the other way, half a tooth ahead.
        let odd = ((i + k) * 0.5).fract().gt(0.25);
        let way = odd.pick(-1.0, 1.0);
        let layer = (j * 0.5).fract().gt(0.25).pick(-1.0, 1.0);
        let r = (x * x + z * z).sqrt();
        let a = z.atan2(x) + way * layer * self.gears + odd.pick(std::f32::consts::PI / TEETH, 0.0);
        let pitch = F::TAU / TEETH;
        let u = a.wrap(pitch) * r;
        // Tooth: narrower towards the tip.
        let half = 0.168 - (r - WHEEL) * 0.33;
        let tooth = ((u.abs() - half) * 0.94).max(r - (WHEEL + 0.20));
        let body = r - (WHEEL - 0.24);
        let rim = tooth.min(body).max((WHEEL - 0.72) - r);
        // Five curved spokes.
        let b = (a + (r - 1.0) * 0.28).wrap(F::TAU / 5.0) * r;
        let spoke = (b.abs() - 0.15 - r * 0.035).max(r - (WHEEL - 0.6));
        let hub = r - 0.44;
        let flat = rim.min(spoke);
        let thick = y.abs() - 0.26;
        let wheel = flat.max(thick);
        let hub = hub.max(y.abs() - 0.46);
        let axle = r - 0.17;
        let d = wheel.min(hub).min(axle) * 0.9;
        let id = axle.lt(wheel.min(hub)).pick(3.0, hub.lt(wheel).pick(2.0, 1.0));
        (d, id)
    }

    #[inline(always)]
    fn stage(&self, p: V) -> (F, F) {
        (p.y.step(MELT.0, MELT.1), p.y.step(HARD.0, HARD.1))
    }
}

impl Scene for Flight {
    const FAR: f32 = 70.0;
    const STEPS: usize = 120;
    const PACE: f32 = 0.92;

    fn cam(&self) -> Cam {
        self.cam
    }
    fn seen(&mut self, cam: Cam) {
        self.cam = cam;
    }

    #[inline(always)]
    fn dist(&self, p: V) -> F {
        let (a, b) = self.stage(p);
        let mut d = F::from(0.0);
        if a.lt(1.0).any() {
            let tiny = (p - V::from(self.cam.pos)).len() * self.tiny + 1e-4;
            d = self.sponge(p, tiny).0;
        }
        if (a.gt(0.0) & b.lt(1.0)).any() {
            d = d.mix(self.gyroid(p), a);
        }
        if b.gt(0.0).any() {
            d = d.mix(self.clockwork(p).0, b);
        }
        d
    }

    #[inline(always)]
    fn surf(&self, p: V, n: V, view: V) -> Surf {
        let (a, b) = self.stage(p);
        let none = v(0.0, 0.0, 0.0);
        let from = (p - V::from(self.cam.pos)).len();
        let nv = (-n.dot(view)).sat();
        let mut s = Surf::new(n, [0.5; 3], 1.0, 0.2);
        if a.lt(1.0).any() {
            let (_, level) = self.sponge(p, from * self.tiny + 1e-4);
            let paint: [P3; 4] = [[0.30, 0.31, 0.36], [1.0, 0.52, 0.16], [1.0, 0.12, 0.25], [0.35, 0.16, 1.0]];
            let mut c = V::from(paint[0]);
            let mut g = none;
            for (i, k) in paint.iter().enumerate().skip(1) {
                let here = level.gt(i as f32 + 0.5) & level.lt(i as f32 + 1.5);
                c = here.pick3((*k).into(), c);
                g = here.pick3(V::from(*k) * (0.10 + 0.55 * self.beat), g);
            }
            s.color = c;
            s.glow = g;
            s.rough = level.gt(1.5).pick(0.25, 0.20);
        }
        if a.gt(0.0).any() {
            let c = film(nv * 0.75 + p.y * 0.016 + 0.35) * 0.60 + v(0.20, 0.11, 0.05);
            s.color = s.color.mix(c, a);
            // Contour lines, like the layers of a 3D print.
            let foot = from * (self.tiny * 0.8) / (1.0 - n.y * n.y).max(0.02).sqrt() + 1e-4;
            let lines = |every: f32, w: f32| {
                let r = p.y.wrap(every).abs();
                ((foot + w - r) / foot).sat() * (w / (foot * 0.5 + w))
            };
            let run = ((p.y * 0.10 - self.t as f32) * F::TAU).cos() * 0.5 + 0.5;
            let run = run * run * run;
            let heat = v(1.0, 0.10, 0.22).mix(v(1.0, 0.62, 0.20), run);
            let bright = lines(0.55, 0.012) * (run * 3.2 + 0.30) + lines(5.0, 0.05) * 1.6;
            s.glow = s.glow.mix(heat * bright, a);
            s.rough = s.rough.mix(0.12, a);
        }
        if b.gt(0.0).any() {
            let (_, id) = self.clockwork(p);
            let gold = v(1.0, 0.66, 0.26);
            let steel = v(0.66, 0.70, 0.78);
            let layer = (p.y * (0.5 / LAYER)).round() * 2.0 - (p.y * (1.0 / LAYER)).round();
            let wheel = layer.abs().gt(0.5).pick3(steel, gold);
            let c = id.gt(2.5).pick3(v(0.55, 0.57, 0.62), id.gt(1.5).pick3(v(0.9, 0.05, 0.10), wheel));
            s.color = s.color.mix(c, b);
            s.rough = s.rough.mix(0.20, b);
            let ruby = id.gt(1.5) & id.lt(2.5);
            s.glow = s.glow.mix(ruby.pick3(v(0.9, 0.01, 0.04) * (0.10 + 0.55 * self.beat), none), b);
        }
        // Waves of light run along the walls.
        for (at, power) in &self.waves {
            if *power > 0.02 {
                // Wheels are flat and light up as a whole. There the wave is
                // wide and dim, or it would flash in single pictures.
                let w = (p.y - *at) * (b * (0.38 - 3.2) + 3.2);
                let bright = (b * (0.30 - 2.2) + 2.2) * *power;
                let c = v(1.0, 0.42, 0.55).mix(v(1.0, 0.62, 0.30), a).mix(v(0.5, 0.8, 1.0), b);
                s.glow += c * ((w * w * -1.0).exp() * bright * from.step(2.0, 7.0));
            }
        }
        s
    }

    #[inline(always)]
    fn sky(&self, d: V, rough: F) -> V {
        // Metal needs something to mirror: bands of light around the way.
        let band = |x: F, w: f32| {
            let t = (1.0 - x.abs() / (rough * 0.9 + w)).sat();
            t * t * (w / (rough * 0.45 + w))
        };
        let side = d.x.atan2(d.z);
        let a = band((side * 3.0).sin() * 0.33 + d.y * 0.25, 0.10);
        let c = band(d.y - 0.55, 0.16) + band(d.y + 0.70, 0.10);
        let k = d.y.max(0.0).sq().sq();
        V::from(self.fog) * (2.2 + d.z * 0.8)
            + V::from(self.tint) * (a * 1.5 + c * 1.1)
            + v(1.0, 0.55, 0.45) * (k * (0.25 + 0.25 * self.beat))
    }

    #[inline(always)]
    fn backdrop(&self, _d: V) -> V {
        V::from(self.fog)
    }

    fn lamps(&self) -> &[Lamp] {
        &self.lamps
    }

    #[inline(always)]
    fn air(&self, far: F) -> (F, V) {
        ((far * -0.038).exp(), V::from(self.fog) * (1.0 + 0.5 * self.beat))
    }

    fn nook(&self) -> f32 {
        0.5
    }
}

/// Distance of the camera to the nearest wall at a beat.
#[cfg(test)]
fn room(t: f64) -> f32 {
    let f = Flight::at(t);
    crate::march::dist_at(&f, f.cam.pos)
}

#[cfg(test)]
mod tests {
    #[test]
    fn the_flight_hits_nothing() {
        let (mut least, mut when) = (9.0, 0.0);
        for i in 0..3200 {
            let t = 64.0 + i as f64 * 0.01;
            let r = super::room(t);
            if r < least {
                (least, when) = (r, t);
            }
        }
        assert!(least > 0.25, "only {least} left at beat {when}");
    }
}
