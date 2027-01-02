//! Light: every pixel follows a few paths from the eye to the lamps.
//!
//! Sixteen rays travel together. They belong to pixels about four apart but share
//! their place in the pattern of random numbers, so they stay close to each
//! other after a bounce; the other fifteen groups fill the gaps in between.

use demo::film::{Develop, Film};
use demo::march::{add, cross, dot as dot3, mul, unit, P3};
use demo::simd::{hash, v, F, M, V};
use rayon::prelude::*;

use crate::denoise::denoise;
use crate::paint::{Map, Paint, Stuff};
use crate::things::{back, dot, turn, Things};

#[derive(Clone, Copy, Default)]
pub struct Cam {
    pub eye: P3,
    pub right: P3,
    pub up: P3,
    pub ahead: P3,
    /// Tangent of half the height; for the spyhole the angle at its rim.
    pub half: f32,
    pub focus: f32,
    /// Radius of the lens.
    pub lens: f32,
    pub fish: bool,
}

#[derive(Clone, Copy, Default)]
pub struct Look {
    pub cam: Cam,
    pub sky: P3,
    pub zenith: P3,
    pub ambient: P3,
    /// Haze per meter, and the light it always has.
    pub haze: f32,
    pub mist: P3,
    /// Share of color without any patch of color.
    pub tone: f32,
    pub samples: usize,
    pub seed: u32,
}

#[derive(Clone, Copy)]
pub struct Lamp {
    pub at: P3,
    pub radius: f32,
    pub rgb: P3,
    pub dir: P3,
    /// Cosines where the cone starts to fade and where it ends; -1 -1 = ball.
    pub cone: [f32; 2],
    /// How much of it the haze shows.
    pub shaft: f32,
}

/// A patch where color returns: a ball, or one side of a plane.
#[derive(Clone, Copy)]
pub struct Tone {
    pub plane: bool,
    pub at: P3,
    pub radius: f32,
    pub soft: f32,
    /// For one group of things only; 0 = for all without a group.
    pub group: u8,
    pub share: f32,
}

pub struct Scene {
    pub look: Look,
    pub develop: Develop,
    pub things: Things,
    pub stuff: Vec<Stuff>,
    pub lamps: Vec<Lamp>,
    pub tones: Vec<Tone>,
}

/// Random numbers for a packet.
struct Dice {
    x: F,
    y: F,
    rank: u32,
    sample: u32,
    samples: u32,
    tile: u32,
    dim: u32,
    seed: u32,
}

fn mix32(mut h: u32) -> u32 {
    h ^= h >> 16;
    h = h.wrapping_mul(0x7feb_352d);
    h ^= h >> 15;
    h = h.wrapping_mul(0x846c_a68b);
    h ^ h >> 16
}

fn part(h: u32) -> f32 {
    (h >> 8) as f32 / 16_777_216.0
}

impl Dice {
    /// Two numbers, nearly the same for the whole packet.
    #[inline(always)]
    fn two(&mut self) -> (F, F) {
        self.dim += 1;
        let k = mix32(self.tile.wrapping_mul(0x9e37_79b9) ^ self.dim.wrapping_mul(0x85eb_ca6b) ^ self.seed);
        let rank = (self.rank.wrapping_mul((k >> 4) | 1).wrapping_add(k >> 9)) & 15;
        let i = (rank * self.samples + self.sample) as f32;
        let (a, b) = (i * 0.754_877_7 + part(k), i * 0.569_840_3 + part(mix32(k ^ 0x5bd1)));
        let wide = 1.0 / (16.0 * self.samples as f32).sqrt();
        let z = F::from((self.dim * 64 + self.sample + (self.seed & 0xfff) * 4096) as f32);
        let (u, w) = (hash(self.x, self.y, z), hash(self.y, self.x + 4099.0, z));
        ((u * wide + a).fract(), (w * wide + b).fract())
    }

    /// One number, the same for the whole packet.
    fn one(&mut self) -> f32 {
        self.dim += 1;
        let k = mix32(self.tile.wrapping_mul(0x9e37_79b9) ^ self.dim.wrapping_mul(0xc2b2_ae35) ^ self.seed);
        let rank = (self.rank.wrapping_mul((k >> 4) | 1).wrapping_add(k >> 9)) & 15;
        ((rank * self.samples + self.sample) as f32 * 0.618_034 + part(k)).fract()
    }

    /// One number, different for each ray.
    #[inline(always)]
    fn each(&mut self) -> F {
        self.dim += 1;
        hash(self.x, self.y, F::from((self.dim * 64 + self.sample + (self.seed & 0xfff) * 4096) as f32))
    }
}

/// Two directions across `n`.
#[inline(always)]
fn frame(n: V) -> (V, V) {
    let s = n.z.lt(0.0).pick(-1.0, 1.0);
    let a = -1.0 / (s + n.z);
    let b = n.x * n.y * a;
    (v(s * n.x * n.x * a + 1.0, s * b, -(s * n.x)), v(b, n.y.fma(n.y * a, s), -n.y))
}

#[inline(always)]
fn luma(c: V) -> F {
    c.x * 0.2126 + c.y * 0.7152 + c.z * 0.0722
}

#[inline(always)]
fn unit_v(a: V) -> V {
    a * dot(a, a).max(1e-20).rsqrt()
}

/// Everything about the points where rays end.
struct Place {
    p: V,
    /// Direction of the shape, and with its texture.
    flat: V,
    n: V,
    paint: Paint,
    tone: F,
}

const FAR: f32 = 400.0;

impl Scene {
    fn sky(&self, d: V) -> V {
        let t = d.y.max(0.0).sqrt();
        V::from(self.look.sky) + (V::from(self.look.zenith) - V::from(self.look.sky)) * t
    }

    fn place(&self, maps: &[Map], o: V, d: V, t: F, id: F, live: M, width: f32, fine: bool) -> Place {
        let p = o + d * t;
        let black = v(0.0, 0.0, 0.0);
        let mut out = Place { p, flat: -d, n: -d, paint: Paint::none(), tone: F::from(1.0) };
        let _ = black;
        let ids = id.store();
        let mut left = live;
        for i in 0..16 {
            if left.0 >> i & 1 == 0 {
                continue;
            }
            let mine = live & (id - ids[i]).abs().lt(0.5);
            left = left & !mine;
            let thing = &self.things.all[ids[i] as usize];
            let h = (t * width).max(4e-4);
            let q = turn(&thing.rot, v(p.x - thing.at[0], p.y - thing.at[1], p.z - thing.at[2]));
            let wide = mine.pick(h, 0.0).top();
            let some = self.things.around(thing, q, wide * 4.0 + 1e-3, mine);
            let flat = self.things.normal(thing, &some, q, h * 0.7);
            let nq = turn(&thing.rot, flat);
            let shapes = self.things.of(thing);
            let which = self.things.which(thing, &some, q);
            let ws = which.store();
            let mut open = mine;
            for j in 0..16 {
                if open.0 >> j & 1 == 0 {
                    continue;
                }
                let here = mine & (which - ws[j]).abs().lt(0.5);
                open = open & !here;
                let s = &shapes[ws[j] as usize];
                let flip = if s.twin { q.x.lt(0.0).pick(-1.0, 1.0) } else { F::from(1.0) };
                let inside = s.inside(q);
                let ns = v(nq.x * flip, nq.y, nq.z);
                let ns = if s.turned { turn(&s.rot, ns) } else { ns };
                let stuff = &self.stuff[s.mat as usize];
                let (paint, tilt) = stuff.paint(maps, s, inside, ns, fine);
                out.paint.put(here, &paint);
                if fine && (stuff.bump > 0.0 || stuff.clay > 0.0) {
                    let b = ns - (tilt - ns * dot(ns, tilt));
                    let b = if s.turned { back(&s.rot, b) } else { b };
                    let b = back(&thing.rot, v(b.x * flip, b.y, b.z));
                    out.n = here.pick3(unit_v(b), out.n);
                } else {
                    out.n = here.pick3(flat, out.n);
                }
            }
            out.flat = mine.pick3(flat, out.flat);
            let mut tone = F::from(if thing.group == 0 { self.look.tone } else { thing.tone });
            for r in self.tones.iter().filter(|r| r.group == thing.group) {
                let (x, y, z) = (p.x - r.at[0], p.y - r.at[1], p.z - r.at[2]);
                let far = if r.plane {
                    // `at` is a direction here, `radius` how far along it.
                    p.x * r.at[0] + p.y * r.at[1] + p.z * r.at[2]
                } else {
                    dot(v(x, y, z), v(x, y, z)).sqrt()
                };
                tone = tone.max(far.step(r.radius, r.radius - r.soft.max(1e-4)) * r.share);
            }
            out.tone = mine.pick(tone, out.tone);
        }
        out
    }

    /// Light of a lamp at points, without shadow: where it comes from, how
    /// far that is, and its color.
    #[inline(always)]
    fn beam(&self, l: &Lamp, p: V, shift: Option<(F, F)>) -> (V, F, F) {
        let mut to = v(l.at[0] - p.x, l.at[1] - p.y, l.at[2] - p.z);
        // The cone starts in the middle of the lamp, whichever point of it
        // sends the light. A lamp is picked by what its middle sends: where
        // that is next to nothing, the rest must not be much.
        let cone = if l.cone[1] > -1.0 {
            let u = unit_v(to);
            (-(u.x * l.dir[0] + u.y * l.dir[1] + u.z * l.dir[2])).step(l.cone[1], l.cone[0])
        } else {
            F::from(1.0)
        };
        if let Some((a, b)) = shift {
            let (r, (s, c)) = (a.sqrt() * l.radius, (b * F::TAU).sin_cos());
            let (x, y) = frame(unit_v(to));
            to = to + x * (r * c) + y * (r * s);
        }
        let d2 = dot(to, to).max(1e-4);
        let k = d2.rsqrt();
        (to * k, d2 * k, (d2 + l.radius * l.radius).inv() * cone)
    }

    /// Light that comes straight from lamps.
    fn lamps(&self, a: &Place, to_eye: V, picks: usize, dice: &mut Dice, live: M) -> V {
        let mut sum = v(0.0, 0.0, 0.0);
        let n = self.lamps.len().min(48);
        let mut share = [0f32; 48];
        let mut all = 0.0;
        for (i, l) in self.lamps[..n].iter().enumerate() {
            let (dir, far, e) = self.beam(l, a.p, None);
            let bright = l.rgb[0] * 0.3 + l.rgb[1] * 0.6 + l.rgb[2] * 0.1;
            // The middle of a large lamp can be below the horizon while much
            // of it is above: rarely picked, it would leave bright specks.
            let high = dot(dir, a.n) + far.inv() * l.radius;
            let e = live.pick(e * (high + 0.15).max(0.0) * bright, 0.0);
            // Single rays near a lamp must not count for too little.
            share[i] = e.sum() / 16.0 + 0.6 * e.top();
            all += share[i];
        }
        if all <= 1e-9 {
            return sum;
        }
        let f0 = mix3(v(a.paint.f0, a.paint.f0, a.paint.f0), a.paint.base, a.paint.metal);
        let nv = dot(a.n, to_eye).max(0.02);
        let white = a.paint.base * ((1.0 - a.paint.metal) * std::f32::consts::FRAC_1_PI);
        let rim = (1.0 - nv) * (1.0 - nv) * (1.0 - nv) * a.paint.sheen;
        let start = a.p + a.flat * 2.5e-3;
        let u = dice.one();
        let mut k = 0;
        let mut done = 0.0;
        for i in 0..n {
            done += share[i];
            // The same lamp can be picked more than once.
            while k < picks && (u + k as f32) / (picks as f32) * all <= done {
                k += 1;
                let l = &self.lamps[i];
                let (dir, far, e) = self.beam(l, start, Some(dice.two()));
                let nl = dot(a.n, dir);
                let lit = live & nl.gt(0.0) & dot(a.flat, dir).gt(0.0) & e.gt(1e-7);
                if !lit.any() {
                    continue;
                }
                let free = self.things.free(start, dir, far - l.radius * 0.5 - 0.004, 28, lit);
                if !free.any() {
                    continue;
                }
                let weight = all / (share[i] * picks as f32);
                let half = unit_v(dir + to_eye);
                let (nh, vh) = (dot(a.n, half).max(0.0), dot(to_eye, half).max(0.0));
                let fres = {
                    let t = 1.0 - vh;
                    let t2 = t * t;
                    f0 + (v(1.0, 1.0, 1.0) - f0) * (t2 * t2 * t)
                };
                // A large lamp gives a broad highlight.
                let r = a.paint.rough;
                let r = (r * r + l.radius * 0.5 * far.inv()).min(1.0);
                let r2 = (r * r).max(1e-5);
                let b = nh.fma(nh * (r2 - 1.0), 1.0);
                let spread = r2 * (b * b * std::f32::consts::PI).max(1e-9).inv();
                let g = 0.25 / (nl.fma(1.0 - r * 0.5, r * 0.5) * nv.fma(1.0 - r * 0.5, r * 0.5));
                let gloss = fres * (spread * g);
                let e = free.pick(e * nl * weight, 0.0);
                let c = (white * (1.0 - fres.y) + white * rim) + gloss;
                sum += c * V::from(l.rgb) * e;
            }
        }
        sum
    }

    /// Light that haze sends to the eye on the way to the first surface.
    fn shafts(&self, o: V, d: V, far: F, dice: &mut Dice) -> V {
        let mut sum = v(0.0, 0.0, 0.0);
        let dens = self.look.haze;
        let n = self.lamps.len().min(48);
        let mut share = [0f32; 48];
        let mut all = 0.0;
        for (i, l) in self.lamps[..n].iter().enumerate().filter(|(_, l)| l.shaft > 0.0) {
            // Light grows with how close the rays pass the lamp.
            let w = v(l.at[0] - o.x, l.at[1] - o.y, l.at[2] - o.z);
            let along = dot(w, d).max(0.0).min(far);
            let q = w - d * along;
            let bright = l.rgb[0] * 0.3 + l.rgb[1] * 0.6 + l.rgb[2] * 0.1;
            share[i] = ((dot(q, q) + 0.02).sqrt().inv()).sum() * bright * l.shaft;
            all += share[i];
        }
        if all <= 1e-9 {
            return sum;
        }
        let u = dice.one() * all;
        let mut done = 0.0;
        for i in 0..n {
            done += share[i];
            if share[i] == 0.0 || u > done {
                continue;
            }
            let l = &self.lamps[i];
            let w = v(l.at[0] - o.x, l.at[1] - o.y, l.at[2] - o.z);
            let mid = dot(w, d);
            let away = (dot(w, w) - mid * mid).max(1e-4).sqrt();
            let k = away.inv();
            let (a, b) = ((-mid * k).atan2(F::from(1.0)), ((far - mid) * k).atan2(F::from(1.0)));
            let (r, s) = dice.two();
            let angle = a.mix(b, r);
            let (si, co) = angle.sin_cos();
            let t = (mid + away * si * co.max(1e-3).inv()).max(0.0).min(far);
            let p = o + d * t;
            let (dir, dist, e) = self.beam(l, p, Some((s, r)));
            let lit = e.gt(1e-6);
            let free = self.things.free(p, dir, dist - l.radius * 0.5 - 0.004, 20, lit);
            // Density of the chosen place along the ray, times its light.
            let g = (b - a) * away * (1.0 + (si * co.max(1e-3).inv()).sq());
            let e = free.pick(e * g * (all / share[i] * l.shaft * dens / (4.0 * std::f32::consts::PI)), 0.0);
            sum = V::from(l.rgb) * (e * (t * -dens).exp()).min(6.0);
            break;
        }
        sum
    }

    /// What sixteen rays see: light, plain color, direction, share of color,
    /// and the light of the haze before it with the way it has come.
    fn see(&self, maps: &[Map], o: V, d: V, live: M, width: f32, dice: &mut Dice) -> (V, V, V, F, V, F) {
        let things = &self.things;
        let (t, id) = things.nearest(true, o, d, F::from(FAR), 1e-4, width * 0.5, 72, live);
        let hit = live & id.gt(-0.5);
        let sky = self.sky(d);
        let mut rgb = sky;
        let mut plain = mix3(sky, v(1.0, 1.0, 1.0), F::from(0.5));
        let mut way = v(0.0, 0.0, 0.0);
        let mut tone = F::from(self.look.tone);
        if hit.any() {
            let a = self.place(maps, o, d, t, id, hit, width, true);
            let back = -d;
            let mut c = a.paint.glow + self.lamps(&a, back, 2, dice, hit);
            // One more ray: as a mirror does, or anywhere.
            let f0 = mix3(v(a.paint.f0, a.paint.f0, a.paint.f0), a.paint.base, a.paint.metal);
            let nv = dot(a.n, back).max(0.0);
            let t5 = {
                let q = 1.0 - nv;
                let q2 = q * q;
                q2 * q2 * q
            };
            let fres = f0 + (v(1.0, 1.0, 1.0) - f0) * (t5 * (1.0 - a.paint.rough).max(0.0));
            let white = a.paint.base * (1.0 - a.paint.metal);
            let (ls, lw) = (luma(fres), luma(white));
            let chance = a.paint.rough.lt(0.45).pick((ls * (ls + lw + 1e-4).inv()).clamp(0.0, 1.0), 0.0);
            let chance = chance.lt(0.03).pick(0.0, chance);
            let mirror = dice.each().lt(chance);
            let (u, w) = dice.two();
            let (s, co) = (w * F::TAU).sin_cos();
            let (x, y) = frame(a.n);
            let r = u.sqrt();
            let wide = unit_v(x * (r * co) + y * (r * s) + a.n * (1.0 - u).max(0.0).sqrt());
            // Rough mirrors spread their light around the reflection.
            let soft = a.paint.rough * a.paint.rough;
            let m = unit_v(a.n + (x * co + y * s) * (r * soft));
            let refl = d - m * (dot(d, m) * 2.0);
            let dir = unit_v(mirror.pick3(refl, wide));
            let share = mirror.pick3(fres * chance.max(1e-3).inv(), white * (1.0 - chance).max(1e-3).inv());
            let go = hit & dot(dir, a.flat).gt(0.0);
            if go.any() {
                let start = a.p + a.flat * (t * width).max(2.5e-3);
                let (t2, id2) = things.nearest(false, start, dir, F::from(60.0), 5e-4, 3e-3, 32, go);
                let met = go & id2.gt(-0.5);
                let mut l = self.sky(dir);
                if met.any() {
                    let b = self.place(maps, start, dir, t2, id2, met, 3e-3, false);
                    let amb = V::from(self.look.ambient) * b.paint.base;
                    let e = self.lamps(&b, -dir, 1, dice, met) + b.paint.glow + amb;
                    l = met.pick3(e, l);
                }
                let top = luma(l).max(1e-6);
                l = l * (top.min(6.0) * top.inv());
                let zero = v(0.0, 0.0, 0.0);
                c += go.pick3(l * share, zero);
            }
            rgb = hit.pick3(c, rgb);
            let shown = mix3(a.paint.base, v(1.0, 1.0, 1.0), ls.sat() * a.paint.metal * 0.5) + a.paint.glow;
            plain = hit.pick3(v(shown.x.min(1.0), shown.y.min(1.0), shown.z.min(1.0)), plain);
            way = hit.pick3(a.n, way);
            tone = hit.pick(a.tone, tone);
        }
        let far = hit.pick(t, 40.0);
        let mut haze = v(0.0, 0.0, 0.0);
        if self.look.haze > 0.0 {
            let keep = (far * -self.look.haze).exp();
            rgb = rgb * keep + V::from(self.look.mist) * (1.0 - keep);
            haze = self.shafts(o, d, far, dice);
            let grey = luma(haze);
            haze = v(grey.mix(haze.x, tone), grey.mix(haze.y, tone), grey.mix(haze.z, tone));
        }
        let grey = luma(rgb);
        let rgb = v(grey.mix(rgb.x, tone), grey.mix(rgb.y, tone), grey.mix(rgb.z, tone));
        let g = luma(plain);
        let plain = v(g.mix(plain.x, tone), g.mix(plain.y, tone), g.mix(plain.z, tone));
        (rgb, plain, way, tone, haze, far)
    }

    /// Draw the picture: light per pixel, and the share of color.
    pub fn draw(&self, maps: &[Map], w: usize, h: usize, quality: i32) -> Film {
        const T: usize = 16;
        let c = self.look.cam;
        let (tx, ty) = (w.div_ceil(T), h.div_ceil(T));
        let samples = self.look.samples.max(1);
        let size = 2.0 * c.half / h as f32;
        type Cell = ([P3; 256], [P3; 256], [P3; 256], [f32; 256], [P3; 256], [f32; 256]);
        let tiles: Vec<Box<Cell>> = (0..tx * ty)
            .into_par_iter()
            .map(|tile| {
                let (x0, y0) = (tile % tx * T, tile / tx * T);
                let mut out: Box<Cell> = Box::new(([[0.0; 3]; 256], [[0.0; 3]; 256], [[0.0; 3]; 256], [0.0; 256], [[0.0; 3]; 256], [0.0; 256]));
                // Every cell of four by four pixels is shuffled in its own way,
                // or the noise would look like a fabric to the denoiser.
                let cells: [u32; 16] = std::array::from_fn(|k| mix32((tile as u32 * 16 + k as u32).wrapping_mul(0x9e37_79b9) ^ 0x51ed));
                for rank in 0..16usize {
                    let spot: [(usize, usize); 16] = std::array::from_fn(|k| {
                        let q = cells[k] as usize;
                        let (i, j) = if q & 1 == 0 { (rank % 4, rank / 4) } else { (rank / 4, rank % 4) };
                        let (i, j) = (if q & 2 == 0 { i } else { 3 - i }, if q & 4 == 0 { j } else { 3 - j });
                        (4 * (k % 4) + (i + (q >> 3)) % 4, 4 * (k / 4) + (j + (q >> 5)) % 4)
                    });
                    let px: [f32; 16] = std::array::from_fn(|k| (x0 + spot[k].0) as f32);
                    let py: [f32; 16] = std::array::from_fn(|k| (y0 + spot[k].1) as f32);
                    let live = M((0..16).fold(0, |m, k| {
                        m | u16::from(px[k] < w as f32 && py[k] < h as f32) << k
                    }));
                    if !live.any() {
                        continue;
                    }
                    let (px, py) = (F::load(&px), F::load(&py));
                    for s in 0..samples {
                        let mut dice = Dice {
                            x: px,
                            y: py,
                            rank: rank as u32,
                            sample: s as u32,
                            samples: samples as u32,
                            tile: tile as u32,
                            dim: 0,
                            seed: self.look.seed,
                        };
                        let (u, q) = dice.two();
                        // A pixel gathers light like a small tent.
                        let tent = |u: F| u.lt(0.5).pick((u * 2.0).sqrt() - 1.0, 1.0 - ((1.0 - u) * 2.0).max(0.0).sqrt());
                        let x = (px + 0.5 + tent(u) * 0.8 - w as f32 * 0.5) * size;
                        let y = (h as f32 * 0.5 - py - 0.5 - tent(q) * 0.8) * size;
                        let mut live = live;
                        let (o, d);
                        if c.fish {
                            let r = (x * x + y * y).sqrt();
                            live = live & r.lt(c.half);
                            let (si, co) = r.sin_cos();
                            let k = si * r.max(1e-5).inv();
                            d = V::from(c.right) * (x * k) + V::from(c.up) * (y * k) + V::from(c.ahead) * co;
                            o = V::from(c.eye);
                        } else {
                            let to = V::from(c.ahead) + V::from(c.right) * x + V::from(c.up) * y;
                            if c.lens > 0.0 {
                                let (a, b) = dice.two();
                                let (r, (si, co)) = (a.sqrt() * c.lens, (b * F::TAU).sin_cos());
                                let shift = V::from(c.right) * (r * co) + V::from(c.up) * (r * si);
                                o = V::from(c.eye) + shift;
                                d = unit_v(to * c.focus - shift);
                            } else {
                                o = V::from(c.eye);
                                d = unit_v(to);
                            }
                        }
                        let (rgb, plain, way, tone, haze, far) = self.see(maps, o, d, live, size, &mut dice);
                        let put = |to: &mut [P3; 256], c: V, top: f32| {
                            let c = [c.x.store(), c.y.store(), c.z.store()];
                            for k in 0..16 {
                                if live.0 >> k & 1 == 1 {
                                    let at = spot[k].1 * T + spot[k].0;
                                    for n in 0..3 {
                                        let x = c[n][k];
                                        to[at][n] += if x.is_finite() { x.min(top) } else { 0.0 } / samples as f32;
                                    }
                                }
                            }
                        };
                        put(&mut out.0, rgb, 60.0);
                        put(&mut out.1, plain, 1.0);
                        put(&mut out.2, way, 1.0);
                        put(&mut out.4, haze, 20.0);
                        let (t, l) = (tone.store(), far.store());
                        for k in 0..16 {
                            let at = spot[k].1 * T + spot[k].0;
                            out.3[at] += t[k] / samples as f32;
                            out.5[at] += l[k].max(0.05).ln() / samples as f32;
                        }
                    }
                }
                out
            })
            .collect();
        let mut film = Film::new(w, h);
        film.tone = vec![1.0; w * h];
        let (mut plain, mut way) = (vec![[0f32; 3]; w * h], vec![[0f32; 3]; w * h]);
        // The haze, and where it ends: the logarithm of that way, and the
        // share of color.
        let mut haze = vec![[0f32; 5]; w * h];
        let lines = film.rgb.par_chunks_mut(w).zip(film.tone.par_chunks_mut(w));
        lines.zip(plain.par_chunks_mut(w)).zip(way.par_chunks_mut(w)).enumerate().for_each(|(y, (((rgb, tone), p), n))| {
            for x in 0..w {
                let (cell, at) = (&tiles[y / T * tx + x / T], y % T * T + x % T);
                (rgb[x], p[x], n[x], tone[x]) = (cell.0[at], cell.1[at], cell.2[at], cell.3[at]);
            }
        });
        haze.par_chunks_mut(w).enumerate().for_each(|(y, line)| {
            for (x, p) in line.iter_mut().enumerate() {
                let (cell, at) = (&tiles[y / T * tx + x / T], y % T * T + x % T);
                let q = cell.4[at];
                *p = [q[0], q[1], q[2], cell.5[at], cell.3[at]];
            }
        });
        if quality > 0 {
            denoise(w, h, &mut film.rgb, &plain, &way, quality);
            if self.look.haze > 0.0 {
                tame(&mut haze, w, h);
                haze = calm(&haze, w, h);
            }
        }
        film.rgb.par_iter_mut().zip(&haze).for_each(|(c, q)| {
            for n in 0..3 {
                c[n] += q[n];
            }
        });
        film
    }
}

/// Now and then a single ray meets the haze right before a lamp, and its pixel
/// outshines everything around it. Smoothed, that would be a pale square. So no
/// pixel may be brighter than thirty times the mean of the 25 by 25 around it.
fn tame(haze: &mut [[f32; 5]], w: usize, h: usize) {
    const R: usize = 12;
    // Sums of all that is above and to the left.
    let mut sums = vec![0f64; (w + 1) * (h + 1)];
    for y in 0..h {
        let mut line = 0.0;
        for x in 0..w {
            line += haze[y * w + x][..3].iter().sum::<f32>() as f64;
            sums[(y + 1) * (w + 1) + x + 1] = sums[y * (w + 1) + x + 1] + line;
        }
    }
    haze.par_chunks_mut(w).enumerate().for_each(|(y, line)| {
        let (top, low) = (y.saturating_sub(R) * (w + 1), (y + R + 1).min(h) * (w + 1));
        for (x, q) in line.iter_mut().enumerate() {
            let (left, right) = (x.saturating_sub(R), (x + R + 1).min(w));
            let all = sums[low + right] - sums[top + right] - sums[low + left] + sums[top + left];
            // What is left of rounding may be less than nothing.
            let most = (30.0 * all / ((low - top) / (w + 1) * (right - left)) as f64).max(1e-9);
            let me = q[..3].iter().sum::<f32>() as f64;
            if me > most {
                q[..3].iter_mut().for_each(|c| *c *= (most / me) as f32);
            }
        }
    });
}

/// Smooth the light of the haze. It changes slowly over the picture, except
/// where something stands before something else; its noise repeats every four
/// pixels, so a window of eight by eight takes it away.
fn calm(from: &[[f32; 5]], w: usize, h: usize) -> Vec<[f32; 5]> {
    let pass = |from: &[[f32; 5]], across: bool, step: i32| {
        let mut to = vec![[0f32; 5]; w * h];
        to.par_chunks_mut(w).enumerate().for_each(|(y, line)| {
            for (x, out) in line.iter_mut().enumerate() {
                let me = from[y * w + x];
                let (mut sum, mut all) = ([0f32; 3], 0f32);
                for i in -4..4 {
                    // Half a pixel to the left, half to the right.
                    let i = (if (x + y) % 2 == 0 { i } else { i + 1 }) * step;
                    let (x, y) = if across { (x as i32 + i, y as i32) } else { (x as i32, y as i32 + i) };
                    if x < 0 || y < 0 || x >= w as i32 || y >= h as i32 {
                        continue;
                    }
                    let q = from[y as usize * w + x as usize];
                    let (a, b) = ((q[3] - me[3]) * 7.0, (q[4] - me[4]) * 4.0);
                    let k = 1.0 / (1.0 + (a * a + b * b) * (a * a + b * b));
                    for n in 0..3 {
                        sum[n] += q[n] * k;
                    }
                    all += k;
                }
                *out = [sum[0] / all, sum[1] / all, sum[2] / all, me[3], me[4]];
            }
        });
        to
    };
    let a = pass(from, true, 1);
    let a = pass(&a, false, 1);
    // Once more, wider: what is left are faint clouds.
    let a = pass(&a, true, 3);
    let a = pass(&a, false, 3);
    // On an outline a pixel has nobody like itself around it and keeps its
    // noise: there it may be as bright as the third of its eight neighbours.
    let mut to = a.clone();
    to.par_chunks_mut(w).enumerate().skip(1).take(h.saturating_sub(2)).for_each(|(y, line)| {
        let light = |q: &[f32; 5]| q[0] + q[1] + q[2];
        for x in 1..w.saturating_sub(1) {
            let mut top = [0f32; 3];
            for at in [(y - 1) * w + x - 1, (y - 1) * w + x, (y - 1) * w + x + 1, y * w + x - 1, y * w + x + 1, (y + 1) * w + x - 1, (y + 1) * w + x, (y + 1) * w + x + 1] {
                let mut q = light(&a[at]);
                for t in &mut top {
                    if q > *t {
                        std::mem::swap(t, &mut q);
                    }
                }
            }
            let me = light(&line[x]);
            if me > top[2] {
                line[x][..3].iter_mut().for_each(|c| *c *= top[2] / me);
            }
        }
    });
    to
}

fn mix3(a: V, b: V, t: F) -> V {
    v(a.x.mix(b.x, t), a.y.mix(b.y, t), a.z.mix(b.z, t))
}

/// A camera at `eye` that looks at `aim`.
pub fn cam(eye: P3, aim: P3, roll: f32) -> Cam {
    let ahead = unit([aim[0] - eye[0], aim[1] - eye[1], aim[2] - eye[2]]);
    let right = unit(cross(ahead, [0.0, 1.0, 0.0]));
    let up = cross(right, ahead);
    let (s, c) = roll.sin_cos();
    let _ = dot3;
    Cam {
        eye,
        right: add(mul(right, c), mul(up, s)),
        up: add(mul(up, c), mul(right, -s)),
        ahead,
        ..Cam::default()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::things::{kind, Prim, Thing, ADD};

    /// Behind the top of a wall hangs a large lamp, and only its upper edge
    /// shines on the front. No pixel there may outshine the others.
    #[test]
    fn no_specks_from_a_lamp_half_below_the_horizon() {
        let same = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0];
        let wall = Prim {
            kind: kind::BOX,
            op: ADD,
            turned: false,
            twin: false,
            mat: 0,
            k: 0.0,
            at: [0.0; 3],
            rot: same,
            size: [4.0, 0.6, 0.02, 0.0],
            round: 0.0,
            shell: 0.0,
        };
        let thing = Thing {
            first: 0,
            count: 1,
            tone: 1.0,
            group: 0,
            seen: true,
            casts: true,
            at: [0.0; 3],
            rot: same,
            lo: [0.0; 3],
            hi: [0.0; 3],
        };
        let lamp = |at, radius, light: f32| Lamp {
            at,
            radius,
            rgb: [light; 3],
            dir: [0.0, -1.0, 0.0],
            cone: [-1.0, -1.0],
            shaft: 0.0,
        };
        let mut look = Look { cam: cam([0.0, 0.0, -2.0], [0.0; 3], 0.0), tone: 1.0, samples: 4, ..Look::default() };
        (look.cam.half, look.cam.focus) = (0.2, 2.0);
        let scene = Scene {
            look,
            develop: Develop::default(),
            things: Things::new(vec![thing], vec![wall]),
            stuff: vec![Stuff { a: [0.3; 3], b: [0.3; 3], rough: 0.8, f0: 0.04, map: -1, ..Stuff::default() }],
            lamps: vec![lamp([-0.2, 1.4, 0.17], 0.5, 2.7), lamp([-2.6, 2.6, -1.2], 0.4, 7.0)],
            tones: vec![],
        };
        let film = scene.draw(&[], 128, 128, 0);
        let light = film.rgb.iter().map(|c| c[1]);
        let (mean, most) = (light.clone().sum::<f32>() / film.rgb.len() as f32, light.fold(0.0, f32::max));
        assert!(mean > 0.01, "the wall is dark: {mean}");
        assert!(most < 5.0 * mean, "a pixel shines {:.1} times as bright as the wall", most / mean);
    }
}
