//! Things: each a handful of simple shapes melted together, with a field of
//! its own. Rays first look for the boxes they pass, then march only there.

use demo::march::P3;
use demo::simd::{v, F, M, V};

/// Shapes. Sizes are `a b c e`; all of them sit at the origin.
pub mod kind {
    /// radius a
    pub const BALL: u8 = 0;
    /// radii a b c
    pub const EGG: u8 = 1;
    /// half sizes a b c
    pub const BOX: u8 = 2;
    /// along y from 0 to c, radius a at the start and b at the end
    pub const LIMB: u8 = 3;
    /// around y, radius a, half height b
    pub const DRUM: u8 = 4;
    /// around y, radius a of the ring and b of the wire
    pub const RING: u8 = 5;
    /// part of a ring in the plane xy around +y: radii a b, half angle c
    pub const ARC: u8 = 6;
    /// around y, radius a below and c above, half height b
    pub const CONE: u8 = 7;
    /// a bent wire through three points (in place of the turn), radii a b
    pub const WIRE: u8 = 8;
    /// everything below y = 0; only to cut
    pub const HALF: u8 = 9;
    /// a prism along z with c corners, radius a, half length b
    pub const PRISM: u8 = 10;
}

pub const ADD: u8 = 0;
pub const CUT: u8 = 1;
pub const COMMON: u8 = 2;

#[derive(Clone, Copy)]
pub struct Prim {
    pub kind: u8,
    pub op: u8,
    pub turned: bool,
    /// The same shape again on the other side of x = 0.
    pub twin: bool,
    pub mat: u16,
    /// How softly it melts into the rest.
    pub k: f32,
    pub at: P3,
    pub rot: [f32; 9],
    pub size: [f32; 4],
    pub round: f32,
    /// Hollow, with walls this thick.
    pub shell: f32,
}

#[derive(Clone, Copy)]
pub struct Thing {
    pub first: u32,
    pub count: u32,
    /// Share of color it has of itself.
    pub tone: f32,
    /// Things of a group get their color together.
    pub group: u8,
    /// Seen by the camera; seen by all other light.
    pub seen: bool,
    pub casts: bool,
    pub at: P3,
    pub rot: [f32; 9],
    pub lo: P3,
    pub hi: P3,
}

#[derive(Clone, Copy)]
struct Node {
    lo: P3,
    hi: P3,
    /// Children are `left` and `left + 1`; a leaf has the thing instead.
    left: u32,
    thing: u32,
    axis: u8,
}

const LEAF: u32 = u32::MAX;

#[derive(Default)]
pub struct Tree {
    nodes: Vec<Node>,
}

#[inline(always)]
pub fn turn(r: &[f32; 9], p: V) -> V {
    v(
        p.x.fma(r[0], p.y.fma(r[1], p.z * r[2])),
        p.x.fma(r[3], p.y.fma(r[4], p.z * r[5])),
        p.x.fma(r[6], p.y.fma(r[7], p.z * r[8])),
    )
}

/// The way back.
#[inline(always)]
pub fn back(r: &[f32; 9], p: V) -> V {
    turn(&[r[0], r[3], r[6], r[1], r[4], r[7], r[2], r[5], r[8]], p)
}

#[inline(always)]
fn len2(x: F, y: F) -> F {
    (x.fma(x, y * y)).sqrt()
}

#[inline(always)]
fn len3(x: F, y: F, z: F) -> F {
    (x.fma(x, y.fma(y, z * z))).sqrt()
}

#[inline(always)]
pub fn dot(a: V, b: V) -> F {
    a.x.fma(b.x, a.y.fma(b.y, a.z * b.z))
}

impl Prim {
    /// Point in the coordinates of the shape.
    #[inline(always)]
    pub fn inside(&self, p: V) -> V {
        let x = if self.twin { p.x.abs() } else { p.x };
        let q = v(x - self.at[0], p.y - self.at[1], p.z - self.at[2]);
        if self.turned {
            turn(&self.rot, q)
        } else {
            q
        }
    }

    #[inline(always)]
    pub fn field(&self, p: V) -> F {
        let d = self.solid(self.inside(p));
        if self.shell > 0.0 {
            d.abs() - self.shell
        } else {
            d
        }
    }

    /// The point of a bent wire that is nearest: how far along it is, from 0
    /// to 1, and the way from there to `p`.
    #[inline(always)]
    fn nearest(&self, p: V) -> (F, V) {
        // Five straight pieces tell where to look. Then Newton finds the spot
        // on the curve itself, or a thick wire would show its joints.
        const N: usize = 5;
        let q = &self.rot;
        let flat = if self.round > 0.0 { 0.0 } else { 1.0 };
        let p = v(p.x - q[0], p.y - q[1], (p.z - q[2]) * flat);
        let d: P3 = std::array::from_fn(|n| (q[3 + n] - q[n]) * if n == 2 { flat } else { 1.0 });
        let e: P3 = std::array::from_fn(|n| (q[n] - 2.0 * q[3 + n] + q[6 + n]) * if n == 2 { flat } else { 1.0 });
        let at = |t: f32| -> P3 { std::array::from_fn(|n| t * (2.0 * d[n] + t * e[n])) };
        let (mut best, mut t) = (F::from(1e9), F::from(0.0));
        let mut from = at(0.0);
        for i in 0..N {
            let to = at((i + 1) as f32 / N as f32);
            let s = [to[0] - from[0], to[1] - from[1], to[2] - from[2]];
            let l = 1.0 / (s[0] * s[0] + s[1] * s[1] + s[2] * s[2]).max(1e-12);
            let w = v(p.x - from[0], p.y - from[1], p.z - from[2]);
            let h = (w.x.fma(s[0] * l, w.y.fma(s[1] * l, w.z * (s[2] * l)))).sat();
            let w = v(w.x - h * s[0], w.y - h * s[1], w.z - h * s[2]);
            let far = dot(w, w);
            let here = far.lt(best);
            best = here.pick(far, best);
            t = here.pick((h + i as f32) * (1.0 / N as f32), t);
            from = to;
        }
        let off = |t: F| v(p.x - t * (t * e[0] + 2.0 * d[0]), p.y - t * (t * e[1] + 2.0 * d[1]), p.z - t * (t * e[2] + 2.0 * d[2]));
        let (first, start) = (t, off(t));
        let mut w = start;
        for _ in 0..2 {
            let g = v(t * e[0] + d[0], t * e[1] + d[1], t * e[2] + d[2]);
            let slope = dot(g, g) * 2.0 - w.x.fma(e[0], w.y.fma(e[1], w.z * e[2]));
            // Beyond the middle of the bend there is nothing to find.
            let step = slope.gt(1e-9).pick(dot(w, g) * slope.max(1e-9).inv(), 0.0);
            t = (t + step.max(-0.2).min(0.2)).sat();
            w = off(t);
        }
        // Never farther away than at the start, or rays would step too far.
        let good = dot(w, w).le(dot(start, start));
        (good.pick(t, first), good.pick3(w, start))
    }

    /// For lines that follow a bent wire: where a point is around it (on a
    /// circle of radius 1) and along it, in meters.
    #[inline(always)]
    pub fn strand(&self, p: V) -> (F, F, F) {
        let q = &self.rot;
        let (t, w) = self.nearest(p);
        let d: P3 = std::array::from_fn(|n| q[3 + n] - q[n]);
        let e: P3 = std::array::from_fn(|n| q[6 + n] - q[3 + n]);
        // The curve lies in a plane: what stands on it does not twist.
        let mut up = [d[1] * e[2] - d[2] * e[1], d[2] * e[0] - d[0] * e[2], d[0] * e[1] - d[1] * e[0]];
        if up.iter().map(|x| x * x).sum::<f32>() < 1e-14 {
            up = if d[1].abs() > d[0].abs() { [0.0, -d[2], d[1]] } else { [-d[2], 0.0, d[0]] };
        }
        let l = 1.0 / up.iter().map(|x| x * x).sum::<f32>().sqrt().max(1e-12);
        let y = w.x.fma(up[0] * l, w.y.fma(up[1] * l, w.z * (up[2] * l)));
        let rest = v(w.x - y * (up[0] * l), w.y - y * (up[1] * l), w.z - y * (up[2] * l));
        let g = v(t * (e[0] - d[0]) + d[0], t * (e[1] - d[1]) + d[1], t * (e[2] - d[2]) + d[2]);
        // Towards the middle of the bend or away from it?
        let side = v(g.y * up[2] - g.z * up[1], g.z * up[0] - g.x * up[2], g.x * up[1] - g.y * up[0]);
        let x = dot(rest, side).lt(0.0).pick(-1.0, 1.0) * dot(rest, rest).sqrt();
        let r = len2(x, y).max(1e-6).inv();
        let long = [q[6] - q[0], q[7] - q[1], q[8] - q[2]].iter().map(|x| x * x).sum::<f32>().sqrt();
        (x * r, y * r, t * long)
    }

    #[inline(always)]
    fn solid(&self, p: V) -> F {
        let [a, b, c, _] = self.size;
        let r = self.round;
        match self.kind {
            kind::BALL => len3(p.x, p.y, p.z) - a,
            kind::EGG => {
                let (x, y, z) = (p.x * (1.0 / a), p.y * (1.0 / b), p.z * (1.0 / c));
                let k0 = len3(x, y, z);
                let k1 = len3(x * (1.0 / a), y * (1.0 / b), z * (1.0 / c));
                (k0 * (k0 - 1.0) * k1.max(1e-4).inv()).max(-a.min(b).min(c)) - r
            }
            kind::BOX => {
                let (x, y, z) = (p.x.abs() - (a - r), p.y.abs() - (b - r), p.z.abs() - (c - r));
                len3(x.max(0.0), y.max(0.0), z.max(0.0)) + x.max(y).max(z).min(0.0) - r
            }
            kind::LIMB => {
                let k = (a - b) / c;
                let m = (1.0 - k * k).max(1e-4).sqrt();
                let q = len2(p.x, p.z);
                let s = p.y.fma(m, q * -k);
                let low = len2(q, p.y) - a;
                let high = len2(q, p.y - c) - b;
                let side = q.fma(m, p.y * k) - a;
                s.lt(0.0).pick(low, s.gt(m * c).pick(high, side))
            }
            kind::DRUM => {
                let (x, y) = (len2(p.x, p.z) - (a - r), p.y.abs() - (b - r));
                x.max(y).min(0.0) + len2(x.max(0.0), y.max(0.0)) - r
            }
            kind::RING => len2(len2(p.x, p.z) - a, p.y) - b,
            kind::ARC => {
                let x = p.x.abs();
                let (s, co) = c.sin_cos();
                let along = (x * co).gt(p.y * s).pick(x.fma(s, p.y * co), len2(x, p.y));
                (dot(p, p) + a * a - along * (2.0 * a)).max(0.0).sqrt() - b
            }
            kind::CONE => {
                let (low, high, h) = (a - r, c - r, b - r);
                let q = len2(p.x, p.z);
                let (kx, ky) = (high - low, 2.0 * h);
                let ax = q - q.min(p.y.lt(0.0).pick(low, high));
                let ay = p.y.abs() - h;
                let t = (((high - q) * kx + (h - p.y) * ky) * (1.0 / (kx * kx + ky * ky))).sat();
                let (bx, by) = (q - high + t * kx, p.y - h + t * ky);
                let s = (bx.lt(0.0) & ay.lt(0.0)).pick(-1.0, 1.0);
                s * (ax.fma(ax, ay * ay)).min(bx.fma(bx, by * by)).sqrt() - r
            }
            kind::WIRE => {
                // With `round` it goes straight through along z, like a line
                // drawn by a knife.
                let (t, w) = self.nearest(p);
                let d = len3(w.x, w.y, w.z) - t * (b - a) - a;
                if r > 0.0 {
                    let q = &self.rot;
                    d.max((p.z - (q[2] + q[5] + q[8]) / 3.0).abs() - r)
                } else {
                    d
                }
            }
            kind::HALF => p.y,
            _ => {
                let n = c.max(3.0);
                let sector = std::f32::consts::TAU / n;
                let angle = p.x.atan2(p.y).wrap(sector);
                let (s, co) = angle.sin_cos();
                let q = len2(p.x, p.y);
                let (x, y) = (q * co - a * (sector * 0.5).cos(), (q * s).abs() - a * (sector * 0.5).sin());
                let flat = len2(x.max(0.0), y.max(0.0)) + x.min(0.0);
                let z = p.z.abs() - b;
                flat.max(z).min(0.0) + len2(flat.max(0.0), z.max(0.0)) - r
            }
        }
    }

    /// Box around the shape in the coordinates of the thing.
    fn reach(&self) -> (P3, P3) {
        let [a, b, c, _] = self.size;
        let (r, w) = (self.round, self.shell);
        let (mid, half) = match self.kind {
            kind::BALL => ([0.0; 3], [a; 3]),
            kind::EGG => ([0.0; 3], [a + r, b + r, c + r]),
            kind::BOX => ([0.0; 3], [a, b, c]),
            kind::LIMB => {
                let m = a.max(b);
                ([0.0, c * 0.5, 0.0], [m, c * 0.5 + m, m])
            }
            kind::DRUM => ([0.0; 3], [a, b, a]),
            kind::RING => ([0.0; 3], [a + b, b, a + b]),
            kind::ARC => ([0.0; 3], [a + b, a + b, b]),
            kind::CONE => ([0.0; 3], [a.max(c), b, a.max(c)]),
            kind::WIRE => {
                let q = &self.rot;
                let m = a.max(b);
                let mut lo: P3 = std::array::from_fn(|n| q[n].min(q[3 + n]).min(q[6 + n]) - m + self.at[n]);
                let mut hi: P3 = std::array::from_fn(|n| q[n].max(q[3 + n]).max(q[6 + n]) + m + self.at[n]);
                if r > 0.0 {
                    // The line of a knife goes as deep as this.
                    let z = (q[2] + q[5] + q[8]) / 3.0 + self.at[2];
                    (lo[2], hi[2]) = (z - r, z + r);
                }
                return self.both(lo, hi);
            }
            kind::HALF => return ([-1e6; 3], [1e6; 3]),
            _ => ([0.0; 3], [a + r, a + r, b + r]),
        };
        let half = half.map(|h| h + w);
        let (mut lo, mut hi) = ([0.0; 3], [0.0; 3]);
        for n in 0..3 {
            let (mut m, mut h) = (0.0, 0.0);
            for j in 0..3 {
                let r = if self.turned { self.rot[j * 3 + n] } else { f32::from(u8::from(n == j)) };
                m += r * mid[j];
                h += r.abs() * half[j];
            }
            (lo[n], hi[n]) = (self.at[n] + m - h, self.at[n] + m + h);
        }
        self.both(lo, hi)
    }

    fn both(&self, mut lo: P3, mut hi: P3) -> (P3, P3) {
        if self.twin {
            let far = lo[0].abs().max(hi[0].abs());
            (lo[0], hi[0]) = (-far, far);
        }
        (lo, hi)
    }
}

/// How shapes are put together.
#[inline(always)]
fn join(d: F, e: F, op: u8, k: f32) -> F {
    let (d, e) = match op {
        ADD => (d, e),
        CUT => (-d, e),
        _ => (-d, -e),
    };
    let m = if k > 0.0 {
        let h = (k - (d - e).abs()).max(0.0);
        d.min(e) - h * h * (0.25 / k)
    } else {
        d.min(e)
    };
    if op == ADD {
        m
    } else {
        -m
    }
}

/// Boxes that rays pass: where they enter and where they leave.
#[inline(always)]
fn slab(lo: &P3, hi: &P3, o: V, inv: V) -> (F, F) {
    let (ax, bx) = ((lo[0] - o.x) * inv.x, (hi[0] - o.x) * inv.x);
    let (ay, by) = ((lo[1] - o.y) * inv.y, (hi[1] - o.y) * inv.y);
    let (az, bz) = ((lo[2] - o.z) * inv.z, (hi[2] - o.z) * inv.z);
    let near = ax.min(bx).max(ay.min(by)).max(az.min(bz));
    let far = ax.max(bx).min(ay.max(by)).min(az.max(bz));
    (near.max(0.0), far)
}

#[inline(always)]
fn inverse(d: V) -> V {
    // A rough one will do: it is wrong by a millimeter in fifteen meters.
    let f = |a: F| a.abs().lt(1e-7).pick(1e-7, a).inv();
    v(f(d.x), f(d.y), f(d.z))
}

impl Tree {
    fn grow(things: &[Thing], keep: impl Fn(&Thing) -> bool) -> Tree {
        let mut items: Vec<(u32, P3, P3)> = vec![];
        for (i, t) in things.iter().enumerate().filter(|(_, t)| keep(t) && t.count > 0) {
            let (mut lo, mut hi) = ([0.0; 3], [0.0; 3]);
            for n in 0..3 {
                let (mut m, mut h) = (0.0, 0.0);
                for j in 0..3 {
                    m += t.rot[j * 3 + n] * (t.lo[j] + t.hi[j]) * 0.5;
                    h += t.rot[j * 3 + n].abs() * (t.hi[j] - t.lo[j]) * 0.5;
                }
                (lo[n], hi[n]) = (t.at[n] + m - h, t.at[n] + m + h);
            }
            items.push((i as u32, lo, hi));
        }
        let mut tree = Tree::default();
        if !items.is_empty() {
            tree.nodes.push(Node { lo: [0.0; 3], hi: [0.0; 3], left: 0, thing: LEAF, axis: 0 });
            tree.fill(0, &mut items);
        }
        tree
    }

    fn fill(&mut self, at: usize, items: &mut [(u32, P3, P3)]) {
        let lo: P3 = std::array::from_fn(|n| items.iter().map(|i| i.1[n]).fold(f32::MAX, f32::min));
        let hi: P3 = std::array::from_fn(|n| items.iter().map(|i| i.2[n]).fold(f32::MIN, f32::max));
        if items.len() == 1 {
            self.nodes[at] = Node { lo, hi, left: 0, thing: items[0].0, axis: 0 };
            return;
        }
        // Split where the two boxes together get the least surface.
        let area = |lo: &P3, hi: &P3| {
            let s = [hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]];
            s[0] * s[1] + s[1] * s[2] + s[2] * s[0]
        };
        let n = items.len();
        let mut best = (f32::MAX, 0, n / 2);
        for axis in 0..3 {
            items.sort_by(|a, b| (a.1[axis] + a.2[axis]).total_cmp(&(b.1[axis] + b.2[axis])));
            let mut right = vec![0.0; n];
            let (mut l, mut h) = ([f32::MAX; 3], [f32::MIN; 3]);
            for i in (1..n).rev() {
                for k in 0..3 {
                    l[k] = l[k].min(items[i].1[k]);
                    h[k] = h[k].max(items[i].2[k]);
                }
                right[i] = area(&l, &h) * (n - i) as f32;
            }
            (l, h) = ([f32::MAX; 3], [f32::MIN; 3]);
            for i in 1..n {
                for k in 0..3 {
                    l[k] = l[k].min(items[i - 1].1[k]);
                    h[k] = h[k].max(items[i - 1].2[k]);
                }
                let cost = area(&l, &h) * i as f32 + right[i];
                if cost < best.0 {
                    best = (cost, axis, i);
                }
            }
        }
        let axis = best.1;
        items.sort_by(|a, b| (a.1[axis] + a.2[axis]).total_cmp(&(b.1[axis] + b.2[axis])));
        let left = self.nodes.len();
        self.nodes.extend([Node { lo, hi, left: 0, thing: LEAF, axis: 0 }; 2]);
        self.nodes[at] = Node { lo, hi, left: left as u32, thing: LEAF, axis: axis as u8 };
        let (a, b) = items.split_at_mut(best.2);
        self.fill(left, a);
        self.fill(left + 1, b);
    }
}

/// All things of a picture.
#[derive(Default)]
pub struct Things {
    pub all: Vec<Thing>,
    pub prims: Vec<Prim>,
    /// Where each shape can matter, with what it melts into.
    reach: Vec<(P3, P3)>,
    eye: Tree,
    light: Tree,
}

/// The shapes of a thing that matter to sixteen rays or points.
pub struct Some16 {
    which: [u16; Some16::MOST],
    n: usize,
}

impl Some16 {
    const MOST: usize = 256;

    fn all(t: &Thing) -> Some16 {
        assert!(t.count as usize <= Self::MOST, "a thing of more than {} shapes", Self::MOST);
        Some16 { which: std::array::from_fn(|i| i as u16), n: t.count as usize }
    }

    #[inline(always)]
    fn none() -> Some16 {
        Some16 { which: [0; Self::MOST], n: 0 }
    }

    #[inline(always)]
    fn push(&mut self, i: usize) {
        self.which[self.n] = i as u16;
        self.n += 1;
    }

    #[inline(always)]
    fn iter(&self) -> impl Iterator<Item = usize> + '_ {
        self.which[..self.n].iter().map(|i| *i as usize)
    }
}

impl Things {
    pub fn new(mut all: Vec<Thing>, prims: Vec<Prim>) -> Things {
        for t in &mut all {
            let (mut lo, mut hi) = ([f32::MAX; 3], [f32::MIN; 3]);
            for p in &prims[t.first as usize..(t.first + t.count) as usize] {
                let (l, h) = p.reach();
                for n in 0..3 {
                    match p.op {
                        // Melted shapes bulge a little between each other.
                        ADD => {
                            lo[n] = lo[n].min(l[n] - 0.25 * p.k);
                            hi[n] = hi[n].max(h[n] + 0.25 * p.k);
                        }
                        COMMON => {
                            lo[n] = lo[n].max(l[n]);
                            hi[n] = hi[n].min(h[n]);
                        }
                        _ => {}
                    }
                }
            }
            (t.lo, t.hi) = (lo.map(|a| a - 1e-4), hi.map(|a| a + 1e-4));
        }
        all.iter_mut().filter(|t| (0..3).any(|n| t.lo[n] > t.hi[n])).for_each(|t| t.count = 0);
        let mut reach = vec![([0.0; 3], [0.0; 3]); prims.len()];
        for t in &all {
            let own = t.first as usize..(t.first + t.count) as usize;
            let most = prims[own.clone()].iter().fold(0f32, |m, p| m.max(p.k)) + 2e-3;
            for i in own {
                let (lo, hi) = prims[i].reach();
                // What is common to both has a say everywhere.
                reach[i] = if prims[i].op == COMMON { ([-1e6; 3], [1e6; 3]) } else { (lo.map(|a| a - most), hi.map(|a| a + most)) };
            }
        }
        let eye = Tree::grow(&all, |t| t.seen);
        let light = Tree::grow(&all, |t| t.casts);
        Things { all, prims, reach, eye, light }
    }

    #[inline(always)]
    pub fn of(&self, t: &Thing) -> &[Prim] {
        &self.prims[t.first as usize..(t.first + t.count) as usize]
    }

    /// Distance to some shapes of a thing, in its own coordinates.
    #[inline(always)]
    fn field(&self, t: &Thing, some: &Some16, p: V) -> F {
        let shapes = self.of(t);
        let mut d = F::from(1e9);
        for i in some.iter() {
            let s = &shapes[i];
            d = join(d, s.field(p), s.op, s.k);
        }
        d
    }

    /// The shapes near some points, given in the coordinates of the thing.
    pub fn around(&self, t: &Thing, p: V, margin: f32, live: M) -> Some16 {
        if t.count < 3 {
            return Some16::all(t);
        }
        let hi = [p.x, p.y, p.z].map(|c| live.pick(c, -1e6).top() + margin);
        let lo = [p.x, p.y, p.z].map(|c| -live.pick(-c, -1e6).top() - margin);
        let (mut some, mut solid) = (Some16::none(), false);
        for (i, r) in self.reach[t.first as usize..(t.first + t.count) as usize].iter().enumerate() {
            if (0..3).all(|n| r.0[n] <= hi[n] && lo[n] <= r.1[n]) {
                some.push(i);
                solid |= self.of(t)[i].op == ADD;
            }
        }
        if solid { some } else { Some16::all(t) }
    }

    /// Which shape of the thing is at the surface here.
    pub fn which(&self, t: &Thing, some: &Some16, p: V) -> F {
        let shapes = self.of(t);
        let (mut d, mut id) = (F::from(1e9), F::from(0.0));
        for i in some.iter() {
            let s = &shapes[i];
            let e = s.field(p);
            let (e, take) = match s.op {
                ADD => (e, e.lt(d)),
                CUT => (-e, (-e).gt(d - 1e-4)),
                _ => (e, e.gt(d - 1e-4)),
            };
            d = take.pick(e, d);
            id = take.pick(i as f32, id);
        }
        id
    }

    /// Go along the rays until they are at the thing. Shapes that no ray comes
    /// near are left out, and so is the way outside of their boxes.
    #[inline(always)]
    fn march(&self, t: &Thing, o: V, d: V, inv: V, near: F, far: F, tight: F, slack: f32, steps: usize, live: M) -> (F, M) {
        let (mut s, mut far, mut open, mut hit) = (near, far, live, M::NONE);
        let some = if t.count < 2 {
            Some16::all(t)
        } else {
            let mut some = Some16::none();
            let (mut from, mut to) = (F::from(1e9), F::from(-1.0));
            let own = t.first as usize..(t.first + t.count) as usize;
            for (i, r) in self.reach[own.clone()].iter().enumerate() {
                let (a, b) = slab(&r.0, &r.1, o, inv);
                let pass = live & a.le(b) & a.lt(far) & near.le(b);
                if pass.any() {
                    some.push(i);
                    if self.prims[own.start + i].op == ADD {
                        from = pass.pick(from.min(a), from);
                        to = pass.pick(to.max(b), to);
                    }
                }
            }
            s = near.max(from);
            far = far.min(to);
            open = open & s.lt(far);
            if !open.any() {
                return (s, hit);
            }
            some
        };
        let mut last = F::from(1e9);
        for _ in 0..steps {
            let e = self.field(t, &some, v(d.x.fma(s, o.x), d.y.fma(s, o.y), d.z.fma(s, o.z)));
            last = open.pick(e, last);
            let there = open & e.lt(s.fma(slack, tight));
            hit = hit | there;
            open = open & !there;
            s = open.pick(s + e * 0.96, s);
            open = open & s.lt(far);
            if !open.any() {
                return (s, hit);
            }
        }
        // Rays that graze a surface for long count as having reached it.
        (s, hit | (open & last.lt(s.fma(slack, tight) * 6.0)))
    }

    /// Nearest thing on each ray: how far, and its number (-1 = nothing).
    /// `slack` is the width of a ray per length.
    pub fn nearest(&self, eye: bool, o: V, d: V, far: F, tight: f32, slack: f32, steps: usize, live: M) -> (F, F) {
        let tree = if eye { &self.eye } else { &self.light };
        let (mut best, mut id) = (far, F::from(-1.0));
        if tree.nodes.is_empty() {
            return (best, id);
        }
        let inv = inverse(d);
        let ahead = [d.x.sum() >= 0.0, d.y.sum() >= 0.0, d.z.sum() >= 0.0];
        let (mut stack, mut n) = ([0u32; 64], 1);
        let tight = F::from(tight);
        while n > 0 {
            n -= 1;
            let node = &tree.nodes[stack[n] as usize];
            let (a, b) = slab(&node.lo, &node.hi, o, inv);
            let pass = live & a.le(b) & a.lt(best);
            if !pass.any() {
                continue;
            }
            if node.thing == LEAF {
                // Look at the nearer one first.
                let swap = u32::from(ahead[node.axis as usize]);
                stack[n] = node.left + swap;
                stack[n + 1] = node.left + 1 - swap;
                n += 2;
                continue;
            }
            let t = &self.all[node.thing as usize];
            let lo = turn(&t.rot, v(o.x - t.at[0], o.y - t.at[1], o.z - t.at[2]));
            let ld = turn(&t.rot, d);
            let li = inverse(ld);
            let (a, b) = slab(&t.lo, &t.hi, lo, li);
            let b = b.min(best);
            let pass = pass & a.lt(b);
            if !pass.any() {
                continue;
            }
            let (s, hit) = self.march(t, lo, ld, li, a, b, tight, slack, steps, pass);
            let hit = hit & s.lt(best);
            best = hit.pick(s, best);
            id = hit.pick(node.thing as f32, id);
        }
        (best, id)
    }

    /// Rays that reach `far` without meeting anything.
    pub fn free(&self, o: V, d: V, far: F, steps: usize, live: M) -> M {
        let tree = &self.light;
        let mut live = live;
        if tree.nodes.is_empty() {
            return live;
        }
        let inv = inverse(d);
        let (mut stack, mut n) = ([0u32; 64], 1);
        let tight = F::from(4e-4);
        while n > 0 {
            n -= 1;
            let node = &tree.nodes[stack[n] as usize];
            let (a, b) = slab(&node.lo, &node.hi, o, inv);
            let pass = live & a.le(b) & a.lt(far);
            if !pass.any() {
                continue;
            }
            if node.thing == LEAF {
                stack[n] = node.left;
                stack[n + 1] = node.left + 1;
                n += 2;
                continue;
            }
            let t = &self.all[node.thing as usize];
            let lo = turn(&t.rot, v(o.x - t.at[0], o.y - t.at[1], o.z - t.at[2]));
            let ld = turn(&t.rot, d);
            let li = inverse(ld);
            let (a, b) = slab(&t.lo, &t.hi, lo, li);
            let b = b.min(far);
            let pass = pass & a.lt(b);
            if !pass.any() {
                continue;
            }
            let (_, hit) = self.march(t, lo, ld, li, a, b, tight, 5e-4, steps, pass);
            live = live & !hit;
            if !live.any() {
                return live;
            }
        }
        live
    }

    /// Which way the surface of a thing faces at `q`, in world coordinates.
    #[inline(always)]
    pub fn normal(&self, t: &Thing, some: &Some16, q: V, h: F) -> V {
        let f = |x: f32, y: f32, z: f32| self.field(t, some, v(q.x + h * x, q.y + h * y, q.z + h * z));
        let (a, b, c, e) = (f(1.0, -1.0, -1.0), f(-1.0, -1.0, 1.0), f(-1.0, 1.0, -1.0), f(1.0, 1.0, 1.0));
        let n = v(a - b - c + e, c + e - a - b, b + e - a - c);
        let n = n * dot(n, n).max(1e-20).rsqrt();
        back(&t.rot, n)
    }
}
