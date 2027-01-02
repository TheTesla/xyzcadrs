//! What surfaces are made of: wool, wood, brick, paper, snow.

use demo::march::P3;
use demo::simd::{hash, v, F, M, V};

use crate::things::{kind, Prim};

pub mod stuff {
    pub const PLAIN: u8 = 0;
    pub const KNIT: u8 = 1;
    pub const WOOD: u8 = 2;
    pub const STRIPES: u8 = 3;
    pub const BRICK: u8 = 4;
    pub const CHECK: u8 = 5;
    pub const SNOW: u8 = 6;
    pub const MAP: u8 = 7;
    pub const GLOWMAP: u8 = 8;
    pub const PLANKS: u8 = 9;
    pub const FELT: u8 = 10;
    pub const TILES: u8 = 11;
    pub const DOTS: u8 = 12;
    pub const SHADE: u8 = 13;
    pub const STONE: u8 = 14;
    pub const HAIR: u8 = 15;
    pub const PAPER: u8 = 16;
    pub const FLAME: u8 = 17;
}

#[derive(Clone, Copy, Default)]
pub struct Stuff {
    pub kind: u8,
    pub a: P3,
    pub b: P3,
    pub rough: f32,
    pub f0: f32,
    pub metal: f32,
    /// Light that fine hairs catch at the rim.
    pub sheen: f32,
    pub glow: f32,
    /// Size of the pattern and its height.
    pub scale: f32,
    pub bump: f32,
    pub map: i32,
    pub size: [f32; 2],
    pub shift: [f32; 2],
    pub extra: f32,
    /// Dents that fingers leave.
    pub clay: f32,
    /// A lamp stands for its light already.
    pub lamp: bool,
}

pub struct Map {
    pub w: usize,
    pub h: usize,
    /// Linear color and cover.
    pub at: Vec<[f32; 4]>,
}

/// The surface at sixteen points.
#[derive(Clone, Copy)]
pub struct Paint {
    pub base: V,
    pub rough: F,
    pub f0: F,
    pub metal: F,
    pub sheen: F,
    pub glow: V,
}

#[inline(always)]
pub fn noise(p: V) -> F {
    let (i, j, k) = (p.x.floor(), p.y.floor(), p.z.floor());
    let f = |a: F| a * a * (3.0 - a * 2.0);
    let (a, b, c) = (f(p.x - i), f(p.y - j), f(p.z - k));
    let at = |x: f32, y: f32, z: f32| hash(i + x, j + y, k + z);
    let line = |y: f32, z: f32| at(0.0, y, z).mix(at(1.0, y, z), a);
    let low = line(0.0, 0.0).mix(line(1.0, 0.0), b);
    let high = line(0.0, 1.0).mix(line(1.0, 1.0), b);
    low.mix(high, c)
}

/// Coordinates on the side that a surface faces: across and up.
#[inline(always)]
fn face(q: V, n: V) -> (F, F) {
    let (x, y, z) = (n.x.abs(), n.y.abs(), n.z.abs());
    let front = z.gt(x) & z.gt(y);
    let top = y.gt(x) & !front;
    (top.pick(q.x, front.pick(q.x, q.z)), top.pick(q.z, q.y))
}

/// Around the y axis, as often as it fits, and up.
#[inline(always)]
fn around(q: V, s: &Stuff, p: &Prim) -> (F, F) {
    let r = match p.kind {
        kind::BOX => p.size[0].max(p.size[2]),
        _ => p.size[0].max(if p.kind == kind::LIMB { p.size[1] } else { p.size[2] }),
    };
    let n = (std::f32::consts::TAU * r / s.scale).round().max(3.0);
    (q.x.atan2(q.z) * (n / std::f32::consts::TAU), q.y * (1.0 / s.scale))
}

impl Stuff {
    /// Share of the second color, height in units of `bump`, and shade.
    #[inline(always)]
    fn pattern(&self, p: &Prim, q: V, n: V) -> (F, F, F) {
        let one = F::from(1.0);
        let s = 1.0 / self.scale.max(1e-4);
        match self.kind {
            stuff::KNIT => {
                let (u, y) = around(q, self, p);
                let f = u.fract() - 0.5;
                let side = f.abs();
                let y = y * 1.25 + side * 1.1;
                let g = y.fract() * 2.0 - 1.0;
                let yarn = (1.0 - ((side - 0.25) * 4.0).sq()).max(0.0).sqrt();
                let h = yarn * (1.0 - g * g * 0.45);
                let mix = if self.extra > 0.0 {
                    // Broad stripes, row by row.
                    (y.floor() * (1.0 / self.extra)).floor().mod2()
                } else {
                    F::from(0.0)
                };
                (mix, h, h * 0.55 + 0.5)
            }
            stuff::WOOD => {
                // Grain runs along x, y or z.
                let (l, a, b) = match self.extra as i32 {
                    0 => (q.x, q.y, q.z),
                    1 => (q.y, q.x, q.z),
                    _ => (q.z, q.x, q.y),
                };
                let w = noise(v(l * (1.5 * s), a * (6.0 * s), b * (6.0 * s)));
                let rings = ((a * 5.0 + b * 3.0) * s + w * 3.0).fract();
                let fine = noise(v(l * (9.0 * s), a * (160.0 * s), b * (160.0 * s)));
                let m = (rings * 0.55 + fine * 0.6 - 0.1).sat();
                (m, fine, one)
            }
            stuff::STRIPES => {
                let (x, y) = face(q, n);
                let (u, w) = (x * s, y * s);
                let wide = (u.wrap(1.0).abs() - 0.25).step(-0.01, 0.01);
                // Small flowers between the stripes.
                let (fu, fw) = ((u - 0.5).wrap(1.0), (w * 0.8 + (u - 0.5).round() * 0.5).wrap(1.0));
                let r = fu.fma(fu, fw * fw).sqrt();
                let petals = (fw.atan2(fu) * 5.0).cos() * 0.035 + 0.11;
                let flower = (r - petals).step(0.02, -0.02) * self.extra;
                ((wide * 0.8 + flower).sat(), wide * 0.3 + flower, one)
            }
            stuff::BRICK => {
                let (x, y) = face(q, n);
                let w = y * (s * 3.3);
                let row = w.floor();
                let u = x * s + row.mod2() * 0.5;
                let (fu, fw) = (u.fract(), w.fract());
                let edge = (fu.min(1.0 - fu) * 3.3).min(fw.min(1.0 - fw));
                let joint = edge.step(0.10, 0.05);
                let tint = hash(u.floor(), row, F::from(3.0));
                let rough = noise(q * (60.0 * s)) * 0.3;
                ((joint + (1.0 - joint) * tint * 0.10).sat(), (1.0 - joint) * (0.8 + tint * 0.2) + rough, tint * 0.45 + 0.72)
            }
            stuff::CHECK => {
                let (x, y) = if matches!(p.kind, kind::BOX | kind::PRISM) { face(q, n) } else { around(q, self, p) };
                let k = if matches!(p.kind, kind::BOX | kind::PRISM) { s } else { 1.0 };
                let (a, b) = ((x * k).wrap(1.0).abs(), (y * k).wrap(1.0).abs());
                let (a, b) = (a.step(0.24, 0.26), b.step(0.24, 0.26));
                let weave = ((x + y) * (k * 40.0)).fract();
                ((a + b) * 0.5, weave, one - (a * b) * self.extra)
            }
            stuff::SNOW => {
                let h = noise(q * s) * 0.6 + noise(q * (3.7 * s)) * 0.3 + noise(q * (17.0 * s)) * 0.1;
                (h, h, one)
            }
            stuff::PLANKS => {
                let (x, y) = face(q, n);
                let (x, y) = if self.extra > 0.5 { (y, x) } else { (x, y) };
                let w = y * s;
                let row = w.floor();
                let l = x * (s * 0.11) + hash(row, F::from(1.0), F::from(7.0));
                let (fl, fw) = (l.fract(), w.fract());
                let gap = (fw.min(1.0 - fw)).min(fl.min(1.0 - fl) * 9.0).step(0.035, 0.012);
                let tint = hash(row, l.floor(), F::from(5.0));
                let grain = noise(v(x * (2.2 * s), y * (26.0 * s), row * 7.0));
                ((grain * 0.55 + tint * 0.35).sat(), (1.0 - gap) + grain * 0.06, (1.0 - gap * 0.75) * (tint * 0.3 + 0.8))
            }
            stuff::FELT | stuff::PAPER => {
                let h = noise(q * s) * 0.55 + noise(q * (2.9 * s)) * 0.45;
                (h * self.extra, h, one)
            }
            stuff::TILES => {
                let (x, y) = face(q, n);
                let (u, w) = (x * s, y * s);
                let (i, j) = (u.floor(), w.floor());
                let (fu, fw) = (u.fract(), w.fract());
                let gap = fu.min(1.0 - fu).min(fw.min(1.0 - fw)).step(0.03, 0.015);
                ((i + j).mod2(), 1.0 - gap, (1.0 - gap * 0.5) * (hash(i, j, F::from(2.0)) * 0.16 + 0.9))
            }
            stuff::DOTS => {
                let (x, y) = if p.kind == kind::BOX { face(q, n) } else { around(q, self, p) };
                let k = if p.kind == kind::BOX { s } else { 1.0 };
                let w = y * k;
                let row = w.floor();
                let (a, b) = ((x * k + row.mod2() * 0.5).fract() - 0.5, w.fract() - 0.5);
                (a.fma(a, b * b).sqrt().step(0.25, 0.22), F::from(0.0), one)
            }
            stuff::STONE => {
                let h = noise(q * s) * 0.5 + noise(q * (4.1 * s)) * 0.3 + noise(q * (13.0 * s)) * 0.2;
                let speck = (noise(q * (31.0 * s)) - 0.72).step(0.0, 0.05);
                ((speck + (h - 0.5) * self.extra).sat(), h, one)
            }
            stuff::HAIR if p.kind == kind::WIRE => {
                // Combed along the strand, each one in its own way.
                let (x, y, l) = p.strand(q);
                let r = (p.rot[0] + p.rot[3]) * 97.0 + 40.0;
                let h = noise(v(x * 4.5, y * 4.5, l * (0.10 * s) + r)) * 0.75 + noise(v(x * 10.0, y * 10.0, l * (0.16 * s) - r)) * 0.45;
                (h * self.extra, h, h * 0.5 + 0.6)
            }
            stuff::HAIR => {
                let a = q.x.atan2(q.z);
                let h = noise(v(a * 9.0, q.y * (0.35 * s), F::from(1.0))) * 0.6
                    + noise(v(q.x * s, q.y * (0.25 * s), q.z * s)) * 0.6;
                (h * self.extra, h, h * 0.5 + 0.6)
            }
            _ => (F::from(0.0), F::from(0.0), one),
        }
    }

    #[inline(always)]
    fn dents(&self, q: V) -> F {
        noise(q * 38.0) * 0.65 + noise(q * 95.0) * 0.35
    }

    /// Color, gloss and glow at points given in the shape's coordinates.
    /// Also how the normal tilts, if `fine`.
    pub fn paint(&self, maps: &[Map], p: &Prim, q: V, n: V, fine: bool) -> (Paint, V) {
        let (mix, h, shade) = self.pattern(p, q, n);
        let mut base = V::from(self.a) + (V::from(self.b) - V::from(self.a)) * mix;
        base = base * shade;
        let mut glow = V::from(self.a) * self.glow;
        match self.kind {
            stuff::MAP | stuff::GLOWMAP => {
                let (x, y) = match p.kind {
                    kind::DRUM | kind::CONE | kind::LIMB if n.y.abs().sum() < 8.0 => (q.x.atan2(q.z) * p.size[0], q.y),
                    // Not mirrored when seen from behind.
                    _ => {
                        let (x, y) = face(q, n);
                        (x * n.z.sign(), y)
                    }
                };
                let c = look(maps.get(self.map.max(0) as usize), x - self.shift[0], y - self.shift[1], self.size);
                let rgb = v(c[0], c[1], c[2]);
                base = base + (rgb - base) * c[3];
                glow = if self.kind == stuff::GLOWMAP { rgb * self.glow } else { v(0.0, 0.0, 0.0) };
                if self.kind == stuff::GLOWMAP {
                    base = base * 0.1;
                }
            }
            stuff::SHADE => {
                // Lit from within, brightest in the middle.
                let t = (q.y * (1.0 / p.size[1].max(1e-3))).sq();
                glow = glow * (1.0 - t * self.extra).max(0.05);
            }
            stuff::FLAME => {
                let t = (q.y * (1.0 / p.size[2].max(1e-3))).sat();
                glow = (V::from(self.b) + (V::from(self.a) - V::from(self.b)) * t.step(0.0, 0.45)) * self.glow;
            }
            stuff::SNOW => {
                base = V::from(self.a) * (0.86 + 0.14 * h);
            }
            _ => {}
        }
        let mut tilt = v(0.0, 0.0, 0.0);
        if fine && (self.bump > 0.0 || self.clay > 0.0) {
            let e = if self.bump > 0.0 { (self.scale * 0.04).clamp(2e-4, 4e-3) } else { 1.5e-3 };
            let f = |x: f32, y: f32, z: f32| {
                let w = v(q.x + x, q.y + y, q.z + z);
                let mut a = F::from(0.0);
                if self.bump > 0.0 {
                    a += self.pattern(p, w, n).1 * self.bump;
                }
                if self.clay > 0.0 {
                    a += self.dents(w) * self.clay;
                }
                a
            };
            let o = f(0.0, 0.0, 0.0);
            tilt = v(f(e, 0.0, 0.0) - o, f(0.0, e, 0.0) - o, f(0.0, 0.0, e) - o) * (1.0 / e);
        }
        let paint = Paint {
            base,
            rough: F::from(self.rough),
            f0: F::from(self.f0),
            metal: F::from(self.metal),
            sheen: F::from(self.sheen),
            glow,
        };
        (paint, tilt)
    }
}

/// A picture, `size` meters large, its middle at the origin.
fn look(map: Option<&Map>, x: F, y: F, size: [f32; 2]) -> [F; 4] {
    let Some(m) = map else { return [F::from(0.5), F::from(0.5), F::from(0.5), F::from(1.0)] };
    let (xs, ys) = (x.store(), y.store());
    let mut out = [[0f32; 16]; 4];
    for i in 0..16 {
        let u = (xs[i] / size[0] + 0.5) * m.w as f32 - 0.5;
        let w = (0.5 - ys[i] / size[1]) * m.h as f32 - 0.5;
        if !(u > -1.0 && w > -1.0 && u < m.w as f32 && w < m.h as f32) {
            continue;
        }
        let (fu, fw) = (u.floor(), w.floor());
        let (a, b) = (u - fu, w - fw);
        let at = |i: f32, j: f32| {
            let i = i.clamp(0.0, (m.w - 1) as f32) as usize;
            let j = j.clamp(0.0, (m.h - 1) as f32) as usize;
            m.at[j * m.w + i]
        };
        let (p, q, r, s) = (at(fu, fw), at(fu + 1.0, fw), at(fu, fw + 1.0), at(fu + 1.0, fw + 1.0));
        for (k, o) in out.iter_mut().enumerate() {
            o[i] = (p[k] * (1.0 - a) + q[k] * a) * (1.0 - b) + (r[k] * (1.0 - a) + s[k] * a) * b;
        }
    }
    out.map(|o| F::load(&o))
}

trait Odd {
    fn mod2(self) -> F;
}
impl Odd for F {
    /// 0 for even, 1 for odd numbers.
    #[inline(always)]
    fn mod2(self) -> F {
        self - (self * 0.5).floor() * 2.0
    }
}

impl Paint {
    pub fn none() -> Paint {
        let o = F::from(0.0);
        let black = v(0.0, 0.0, 0.0);
        Paint { base: black, rough: F::from(1.0), f0: o, metal: o, sheen: o, glow: black }
    }

    #[inline(always)]
    pub fn put(&mut self, m: M, p: &Paint) {
        self.base = m.pick3(p.base, self.base);
        self.rough = m.pick(p.rough, self.rough);
        self.f0 = m.pick(p.f0, self.f0);
        self.metal = m.pick(p.metal, self.metal);
        self.sheen = m.pick(p.sheen, self.sheen);
        self.glow = m.pick3(p.glow, self.glow);
    }
}
