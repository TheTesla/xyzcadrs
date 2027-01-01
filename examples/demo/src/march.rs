//! Pictures of distance fields, without a mesh in between.
//!
//! Every ray asks the field how far the nearest surface is and may go that
//! far at once. A field has no memory, so each sample of a pixel gets its own
//! point in time, which is motion blur for free.

use std::sync::atomic::{AtomicUsize, Ordering};

use rayon::prelude::*;

use crate::film::Film;
use crate::mesh::Hit;
use crate::simd::{v, F, M, V};

pub type P3 = [f32; 3];

pub fn sub(a: P3, b: P3) -> P3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
pub fn add(a: P3, b: P3) -> P3 {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
pub fn mul(a: P3, k: f32) -> P3 {
    [a[0] * k, a[1] * k, a[2] * k]
}
pub fn dot(a: P3, b: P3) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
pub fn cross(a: P3, b: P3) -> P3 {
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}
pub fn norm(a: P3) -> f32 {
    dot(a, a).sqrt()
}
pub fn unit(a: P3) -> P3 {
    mul(a, 1.0 / norm(a).max(1e-20))
}
pub fn mix3(a: P3, b: P3, t: f32) -> P3 {
    add(mul(a, 1.0 - t), mul(b, t))
}

/// Position and orientation, all lengths in units of the scene.
#[derive(Clone, Copy, Debug)]
pub struct Cam {
    pub pos: P3,
    pub at: P3,
    /// Direction that points up in the picture.
    pub up: P3,
    /// Turn around the viewing direction, radians.
    pub roll: f32,
    /// Vertical field of view, degrees.
    pub fov: f32,
    /// Radius of the aperture; 0 = everything is sharp.
    pub lens: f32,
    /// Distance that is sharp; 0 = the distance of `at`.
    pub focus: f32,
}

impl Cam {
    pub fn new(pos: P3, at: P3, fov: f32) -> Cam {
        Cam { pos, at, up: [0.0, 0.0, 1.0], roll: 0.0, fov, lens: 0.0, focus: 0.0 }
    }
    pub fn lens(mut self, radius: f32, focus: f32) -> Cam {
        self.lens = radius;
        self.focus = focus;
        self
    }
    pub fn roll(mut self, angle: f32) -> Cam {
        self.roll = angle;
        self
    }
}

/// Height of the picture in pixels, for details that depend on it.
pub static LINES: AtomicUsize = AtomicUsize::new(1080);

/// Size of a pixel at the distance 1.
pub fn pixel(fov: f32) -> f32 {
    2.0 * (fov.to_radians() / 2.0).tan() / LINES.load(Ordering::Relaxed) as f32
}

struct Rig {
    pos: P3,
    right: P3,
    up: P3,
    ahead: P3,
    /// Size of a pixel at distance 1.
    pixel: f32,
    lens: f32,
    focus: f32,
}

impl Rig {
    fn new(c: &Cam) -> Rig {
        let ahead = unit(sub(c.at, c.pos));
        let right = unit(cross(ahead, c.up));
        let up = cross(right, ahead);
        let (s, k) = c.roll.sin_cos();
        Rig {
            pos: c.pos,
            right: add(mul(right, k), mul(up, s)),
            up: sub(mul(up, k), mul(right, s)),
            ahead,
            pixel: pixel(c.fov),
            lens: c.lens,
            focus: if c.focus > 0.0 { c.focus } else { norm(sub(c.at, c.pos)) },
        }
    }
    /// Rays through points of the image plane, given in pixels from its
    /// centre, and points of the lens. `k` is the moment between this camera
    /// and the `next` one, so a moving camera blurs without steps.
    #[inline(always)]
    fn rays(&self, next: &Rig, k: F, x: F, y: F, lens: (F, F)) -> (V, V) {
        let between = |a: P3, b: P3| V::from(a) + V::from(sub(b, a)) * k;
        let (right, up) = (between(self.right, next.right), between(self.up, next.up));
        let pixel = F::from(self.pixel).mix(next.pixel, k);
        let d = between(self.ahead, next.ahead) + right * (x * pixel) + up * (y * pixel);
        let pos = between(self.pos, next.pos);
        if self.lens <= 0.0 {
            return (pos, d.unit());
        }
        let shift = right * (lens.0 * self.lens) + up * (lens.1 * self.lens);
        (pos + shift, (d * self.focus - shift).unit())
    }
}

/// What the surface is made of at a point.
#[derive(Clone, Copy)]
pub struct Surf {
    pub color: V,
    /// 0 = plastic or paint, 1 = metal.
    pub metal: F,
    /// 0 = mirror, 1 = matt.
    pub rough: F,
    /// Light of its own.
    pub glow: V,
    /// The normal may be changed to add fine grooves.
    pub normal: V,
    /// Less than 1 takes light out of the reflections.
    pub mirror: F,
}

impl Surf {
    #[inline(always)]
    pub fn new(normal: V, color: impl Into<V>, metal: impl Into<F>, rough: impl Into<F>) -> Surf {
        Surf {
            color: color.into(),
            metal: metal.into(),
            rough: rough.into(),
            glow: v(0.0, 0.0, 0.0),
            normal,
            mirror: 1.0.into(),
        }
    }
    /// `self` where `m` is set, else `other`.
    #[inline(always)]
    pub fn or(self, m: M, other: Surf) -> Surf {
        Surf {
            color: m.pick3(self.color, other.color),
            metal: m.pick(self.metal, other.metal),
            rough: m.pick(self.rough, other.rough),
            glow: m.pick3(self.glow, other.glow),
            normal: m.pick3(self.normal, other.normal),
            mirror: m.pick(self.mirror, other.mirror),
        }
    }
}

/// A lamp, far away or at a place.
#[derive(Clone, Copy, Debug)]
pub struct Lamp {
    pub color: P3,
    /// Direction towards the lamp or its position.
    pub place: P3,
    pub near: bool,
    /// Radius relative to the distance: soft shadows and wide highlights.
    pub size: f32,
    pub shadow: bool,
    /// Radius of the lamp itself, which casts no shadow.
    pub bulb: f32,
}

impl Lamp {
    pub fn far(towards: P3, color: P3, size: f32) -> Lamp {
        Lamp { color, place: unit(towards), near: false, size, shadow: true, bulb: 0.0 }
    }
    /// Brightness as given at the distance 1.
    pub fn at(place: P3, color: P3, size: f32) -> Lamp {
        Lamp { color, place, near: true, size, shadow: true, bulb: 0.0 }
    }
    pub fn no_shadow(mut self) -> Lamp {
        self.shadow = false;
        self
    }
    pub fn bulb(mut self, radius: f32) -> Lamp {
        self.bulb = radius;
        self
    }
}

/// A scene at one point in time.
pub trait Scene: Sync + Send {
    /// Rays end here.
    const FAR: f32 = 40.0;
    const STEPS: usize = 110;
    /// Share of the distance a ray may go; below 1 for fields that are only
    /// roughly a distance.
    const PACE: f32 = 1.0;
    /// Mirrors reflect the scene and not only the sky.
    const MIRRORS: bool = true;
    /// There are triangles too.
    const TRIS: bool = false;

    fn cam(&self) -> Cam;
    /// Look from somewhere else.
    fn seen(&mut self, cam: Cam);
    /// Distance to the nearest surface, negative inside.
    fn dist(&self, p: V) -> F;
    fn surf(&self, p: V, n: V, view: V) -> Surf;
    /// The same where nothing further away than `limit` is of interest: the
    /// answer may be `limit` then, and a scene of many parts has less to do.
    fn within(&self, p: V, _limit: F) -> F {
        self.dist(p)
    }
    /// The same with everything that darkens corners.
    fn bulk(&self, p: V, limit: F) -> F {
        self.within(p, limit)
    }
    /// Only what casts soft shadows.
    fn veil(&self, p: V, limit: F) -> F {
        self.bulk(p, limit)
    }
    /// Follow the rays to the field: the way, and whether they hit it. At the
    /// start something is not further than `limit`. A scene may know a
    /// shortcut.
    fn trek(&self, o: V, d: V, near: f32, far: F, limit: F, pixel: f32, steps: usize) -> (F, M)
    where
        Self: Sized,
    {
        march(self, o, d, near.into(), far, limit, pixel, steps)
    }
    /// Let the rays hit triangles. `moment` is the time of each ray, 0..1
    /// from the beginning to the end of what this state stands for.
    fn cast(&self, _o: V, _d: V, _near: f32, _on: M, _moment: F, _hit: &mut Hit) {}
    /// What the triangles are made of.
    fn skin(&self, _p: V, n: V, _view: V, _tag: F) -> Surf {
        Surf::new(n, [0.5; 3], 0.0, 0.5)
    }
    /// Light from a direction, blurred as a surface of this roughness does.
    fn sky(&self, d: V, rough: F) -> V;
    /// What is to be seen behind everything.
    fn backdrop(&self, d: V) -> V {
        self.sky(d, 0.0.into())
    }
    fn lamps(&self) -> &[Lamp] {
        &[]
    }
    /// Height of a level floor.
    fn floor(&self) -> Option<f32> {
        None
    }
    /// Light that is scattered towards the eye on the way to `far`. The ray
    /// has already come the way `before`.
    fn haze(&self, _o: V, _d: V, _far: F, _before: F) -> V {
        v(0.0, 0.0, 0.0)
    }
    /// Share of the light that gets through the air, and its own color.
    fn air(&self, _far: F) -> (F, V) {
        (1.0.into(), v(0.0, 0.0, 0.0))
    }
    /// Reach of the darkening in corners.
    fn nook(&self) -> f32 {
        0.25
    }
}

/// Follow the rays; returns the way and whether they hit something.
#[inline(always)]
fn march<S: Scene>(s: &S, o: V, d: V, near: F, far: F, limit: F, pixel: f32, steps: usize) -> (F, M) {
    let mut t = near;
    let mut hit = M::NONE;
    let mut on = t.lt(far);
    // Larger steps than allowed, undone if the spheres do not touch.
    let mut boost = F::from(1.35);
    let (mut last, mut step) = (F::from(0.0), F::from(0.0));
    // From one step to the next the distance cannot grow more than the way.
    let mut limit = on.pick(limit, 0.0);
    for _ in 0..steps {
        let near = s.within(o + d * t, limit);
        let r = near * S::PACE;
        let wrong = on & boost.gt(1.0) & (r.abs() + last).lt(step);
        let here = on & !wrong & r.lt(t * (0.4 * pixel) + 2e-5);
        hit = hit | here;
        on = on & !here;
        let back = last - step;
        let next = r * boost;
        let way = wrong.pick(back, next);
        t += on.pick(way, 0.0);
        limit = (near.abs() + way.abs()) * 1.05 + 1e-3;
        step = wrong.pick(0.0, next);
        last = wrong.pick(0.0, r);
        boost = wrong.pick(1.0, boost);
        on = on & t.lt(far);
        if !on.any() {
            break;
        }
    }
    (t.min(far), hit)
}

#[inline(always)]
fn normal<S: Scene>(s: &S, p: V, h: F) -> V {
    let k = |x: f32, y: f32, z: f32| {
        let e = v(x, y, z);
        e * s.within(p + e * h, h * 3.0 + 0.02)
    };
    (k(1.0, -1.0, -1.0) + k(-1.0, -1.0, 1.0) + k(-1.0, 1.0, -1.0) + k(1.0, 1.0, 1.0)).unit()
}

/// How open the surroundings are: 0 = corner, 1 = free.
#[inline(always)]
fn open<S: Scene>(s: &S, p: V, n: V, taps: usize) -> F {
    let reach = s.nook();
    let mut dark = F::from(0.0);
    let mut weight = 1.0;
    for i in 1..=taps {
        let h = reach * (i as f32 / taps as f32).powf(1.6);
        let q = p + n * h;
        let mut r = s.bulk(q, h.into());
        if let Some(z) = s.floor() {
            r = r.min(q.z - z);
        }
        dark += (h - r).max(0.0) * (weight / h);
        weight *= 0.72;
    }
    (1.0 - dark * (1.35 / taps as f32)).clamp(0.0, 1.0).sq().max(0.02)
}

/// Share of a lamp that is visible, with soft edges.
#[inline(always)]
fn shadow<S: Scene>(s: &S, p: V, d: V, far: F, size: f32, steps: usize) -> F {
    let mut t = F::from(0.012);
    let mut lit = F::from(1.0);
    let k = 1.0 / size.max(1e-3);
    let mut limit = F::from(0.05);
    for _ in 0..steps {
        let near = s.veil(p + d * t, limit);
        let r = near * S::PACE;
        lit = lit.min(r * k / t + 0.15);
        let way = r.clamp(0.008, 0.9);
        t += way;
        limit = (near.abs() + way) * 1.05 + 1e-3;
        if !(t.lt(far) & lit.gt(0.0)).any() {
            break;
        }
    }
    let x = lit.sat();
    x * x * (3.0 - x * 2.0)
}

const MATT: P3 = [0.0, 0.0, 0.0];

/// Direct light of all lamps.
#[inline(always)]
fn lamps<S: Scene>(s: &S, p: V, n: V, to_eye: V, m: &Surf, f0: V, steps: usize) -> V {
    let mut sum = V::from(MATT);
    let nv = n.dot(to_eye).clamp(1e-3, 1.0);
    for l in s.lamps() {
        let (dir, far, power) = if l.near {
            let to = V::from(l.place) - p;
            let r2 = to.dot(to).max(1e-4);
            let inv = r2.rsqrt();
            (to * inv, r2 * inv - l.bulb, inv * inv)
        } else {
            (l.place.into(), F::from(S::FAR), F::from(1.0))
        };
        let nl = n.dot(dir);
        let lit = nl.gt(0.0);
        if !lit.any() {
            continue;
        }
        let nl = nl.sat();
        let seen = if l.shadow && steps > 0 {
            shadow(s, p + n * 0.004, dir, lit.pick(far, 0.0), l.size, steps)
        } else {
            F::from(1.0)
        };
        // Highlight (GGX), widened by the size of the lamp.
        let half = (dir + to_eye).unit();
        let nh = n.dot(half).sat();
        let a = m.rough.sq().max(0.002) + 0.35 * l.size;
        let a2 = a * a;
        let tail = nh * nh * (a2 - 1.0) + 1.0;
        let gloss = a2 / (tail * tail * std::f32::consts::PI);
        let k = a * 0.5;
        let vis = 0.25 / ((nl * (1.0 - k) + k) * (nv * (1.0 - k) + k));
        let fresnel = (1.0 - dir.dot(half).sat()).sq().sq() * (1.0 - dir.dot(half).sat());
        let spec = f0 + (v(1.0, 1.0, 1.0) - f0) * fresnel;
        let out = m.color * (1.0 - m.metal) * std::f32::consts::FRAC_1_PI + spec * (gloss * vis);
        sum += out * V::from(l.color) * (nl * seen * power);
    }
    sum
}

/// Share of the surroundings that a surface mirrors.
#[inline(always)]
fn mirror_share(f0: V, rough: F, nv: F) -> V {
    let r = v(1.0 - rough, 0.0425 - rough * 0.0275, 1.04 - rough * 0.572);
    let w = rough * 0.022 - 0.04;
    let a = (r.x * r.x).min((nv * -9.28).exp2()) * r.x + r.y;
    f0 * (a * -1.04 + r.z) + V::from([1.0; 3]) * (a * 1.04 + w).max(0.0)
}

/// What rays meet first: the field, triangles or the floor.
struct Meet {
    t: F,
    hit: M,
    tri: M,
    normal: V,
    tag: F,
}

#[inline(always)]
#[allow(clippy::too_many_arguments)]
fn meet<S: Scene>(s: &S, o: V, d: V, moment: F, near: f32, far: F, limit: F, pixel: f32, steps: usize) -> Meet {
    let mut h = Hit::none(far);
    if S::TRIS {
        s.cast(o, d, near, M::ALL, moment, &mut h);
    }
    let (mut t, mut hit) = s.trek(o, d, near, h.way, limit, pixel, steps);
    let mut tri = h.on & !hit;
    t = tri.pick(h.way, t);
    if let Some(z) = s.floor() {
        let down = (F::from(z) - o.z) / d.z;
        let first = down.gt(0.0) & down.lt(t);
        t = first.pick(down, t);
        hit = hit | first;
        tri = tri & !first;
    }
    Meet { t, hit: hit | tri, tri, normal: h.normal, tag: h.tag }
}

/// What is there, `h` is the size of the smallest visible detail.
#[inline(always)]
fn stuff<S: Scene>(s: &S, m: &Meet, p: V, d: V, h: F) -> Surf {
    let up = v(0.0, 0.0, 1.0);
    let field = m.hit & !m.tri;
    let mut out = Surf::new(up, [0.0; 3], 0.0, 1.0);
    if field.any() {
        let mut n = normal(s, p, h);
        if let Some(z) = s.floor() {
            n = p.z.lt(z + 1e-3).pick3(up, n);
        }
        out = s.surf(p, n, d);
    }
    if S::TRIS && m.tri.any() {
        let n = m.tri.pick3(m.normal, up).unit();
        let n = n.dot(d).gt(0.0).pick3(-n, n);
        out = s.skin(p, n, d, m.tag).or(m.tri, out);
    }
    out
}

/// Light along the rays and how far they go.
#[inline(always)]
fn trace<S: Scene>(s: &S, o: V, d: V, moment: F, pixel: f32) -> (V, F) {
    let m = meet(s, o, d, moment, 0.01, S::FAR.into(), 1e6.into(), pixel, S::STEPS);
    let mut color = s.backdrop(d);
    if m.hit.any() {
        let lit = surface(s, o, d, moment, &m, pixel);
        color = m.hit.pick3(lit, color);
    }
    let (clear, own) = s.air(m.t);
    color = color * clear + own * (1.0 - clear);
    (color + s.haze(o, d, m.t, 0.0.into()), m.t)
}

#[inline(always)]
fn surface<S: Scene>(s: &S, o: V, d: V, moment: F, at: &Meet, pixel: f32) -> V {
    let p = o + d * at.t;
    let h = (at.t * (pixel * 0.7)).max(1e-4);
    let m = stuff(s, at, p, d, h);
    let n = m.normal;
    let to_eye = -d;
    let nv = n.dot(to_eye).clamp(1e-3, 1.0);
    let f0 = V::from([0.04; 3]) * (1.0 - m.metal) + m.color * m.metal;
    let free = open(s, p, n, 5);
    let mut out = m.glow + lamps(s, p, n, to_eye, &m, f0, 26);
    out += m.color * (1.0 - m.metal) * s.sky(n, 1.0.into()) * free;

    let share = mirror_share(f0, m.rough, nv) * m.mirror;
    let r = d.mirror(n);
    let mut seen = s.sky(r, m.rough);
    let worth = at.hit & (share.max_part() * (1.0 - m.rough)).gt(0.06);
    if S::MIRRORS && worth.any() {
        let from = p + n * (h * 3.0 + 1e-3);
        let far = worth.pick(S::FAR * 0.6, 0.0);
        let to = meet(s, from, r, moment, 0.004, far, h * 3.0 + 0.02, pixel * 3.0, 56);
        let hit = worth & to.hit;
        if hit.any() {
            let q = from + r * to.t;
            let m2 = stuff(s, &to, q, r, (to.t * (pixel * 3.0)).max(6e-4));
            let back = -r;
            let nv2 = m2.normal.dot(back).clamp(1e-3, 1.0);
            let g0 = V::from([0.04; 3]) * (1.0 - m2.metal) + m2.color * m2.metal;
            let free2 = open(s, q, m2.normal, 2);
            let mut far_side = m2.glow + lamps(s, q, m2.normal, back, &m2, g0, 0) * free2;
            far_side += m2.color * (1.0 - m2.metal) * s.sky(m2.normal, 1.0.into()) * free2;
            far_side += s.sky(r.mirror(m2.normal), m2.rough.max(0.15))
                * mirror_share(g0, m2.rough, nv2)
                * free2;
            let (clear, own) = s.air(to.t);
            far_side = far_side * clear + own * (1.0 - clear);
            seen = hit.pick3(far_side, seen);
        }
        seen += worth.pick3(s.haze(from, r, to.t, at.t), V::from(MATT));
        // Blurred mirrors see less of what is close by.
        let dull = m.rough.step(0.05, 0.6);
        seen = seen * (1.0 - dull * (1.0 - free));
    } else {
        seen = seen * free;
    }
    out + seen * share
}

#[derive(Clone, Copy, Debug)]
pub struct Quality {
    pub width: usize,
    pub height: usize,
    /// Samples per pixel at most; calm places get by with a quarter.
    pub samples: usize,
    /// Places are calm if the error of their brightness is below this.
    pub error: f32,
}

fn halton(mut i: usize, base: usize) -> f32 {
    let (mut f, mut r) = (1.0, 0.0);
    while i > 0 {
        f /= base as f32;
        r += f * (i % base) as f32;
        i /= base;
    }
    r
}

/// Draw a picture. `states` are the scene at the points in time the samples
/// take turns with, `cams` the cameras before, between and after them.
pub fn draw<S: Scene>(states: &[S], cams: &[Cam], q: Quality, seed: u32) -> Film {
    let (w, h) = (q.width, q.height);
    let (bw, bh) = (w.div_ceil(4), h.div_ceil(4));
    assert_eq!(cams.len(), states.len() + 1);
    let rigs: Vec<Rig> = cams.iter().map(Rig::new).collect();
    let n = q.samples.max(1);
    let few = (n / 4).max(4).min(n);
    let col: [f32; 16] = std::array::from_fn(|i| (i % 4) as f32);
    let row: [f32; 16] = std::array::from_fn(|i| (i / 4) as f32);
    let lines: Vec<Vec<([f32; 3], f32)>> = (0..bh)
        .into_par_iter()
        .map(|by| {
            let mut line = vec![([0f32; 3], 0f32); bw * 4 * 4];
            for bx in 0..bw {
                let px = F::load(&col) + (bx * 4) as f32;
                let py = F::load(&row) + (by * 4) as f32;
                let spin = crate::simd::hash(px, py, (seed as f32).into());
                // Neighbouring samples are far apart in time, and every block
                // looks at other moments, or fast things would be seen n times.
                let late = crate::simd::hash((bx as f32).into(), (by as f32).into(), (seed as f32 + 0.5).into()).store()[0];
                let mut sum = V::from(MATT);
                let mut blur = F::from(0.0);
                let (mut mean, mut square) = (F::from(0.0), F::from(0.0));
                let mut done = 0;
                for i in 0..n {
                    let k = ((halton(i, 2) + late).fract() * states.len() as f32) as usize % states.len();
                    let rig = &rigs[k];
                    let x = px + halton(i + 1, 2) - 0.5 * w as f32;
                    let y = 0.5 * h as f32 - py - halton(i + 1, 3);
                    let lens = if rig.lens > 0.0 {
                        let r = ((i as f32 + 0.5) / n as f32).sqrt();
                        let (s, c) = ((spin + i as f32 * 0.618_034) * F::TAU).sin_cos();
                        (s * r, c * r)
                    } else {
                        (0.0.into(), 0.0.into())
                    };
                    let moment = (spin + i as f32 * 0.754_877_7).fract();
                    let (o, d) = rig.rays(&rigs[k + 1], moment, x, y, lens);
                    let (c, t) = trace(&states[k], o, d, moment, rig.pixel);
                    // Single sparks would flicker.
                    let peak = c.max_part().max(1e-6);
                    let c = c * (peak.min(40.0) / peak);
                    sum += c;
                    // Roughly as bright as it will look.
                    let tone = c.max_part().max(0.0);
                    let tone = tone / (tone + 0.6);
                    mean += tone.sqrt();
                    square += tone;
                    if rig.lens > 0.0 {
                        let out = (1.0 - rig.focus / t.max(1e-3)).abs();
                        blur += out * (rig.lens / (rig.focus * rig.pixel));
                    }
                    done = i + 1;
                    if done >= few && done % 4 == 0 && done < n {
                        let k = 1.0 / done as f32;
                        let spread = square * k - (mean * k).sq();
                        if !spread.gt(q.error * q.error * done as f32).any() {
                            break;
                        }
                    }
                }
                let k = 1.0 / done as f32;
                let c = sum * k;
                let (r, g, b) = (c.x.store(), c.y.store(), c.z.store());
                let blur = (blur * k).store();
                for i in 0..16 {
                    let fine = |x: f32| if x.is_finite() { x.max(0.0) } else { 0.0 };
                    line[(i / 4) * bw * 4 + bx * 4 + i % 4] =
                        ([fine(r[i]), fine(g[i]), fine(b[i])], blur[i]);
                }
            }
            line
        })
        .collect();
    let mut film = Film::new(w, h);
    for y in 0..h {
        let line = &lines[y / 4];
        for x in 0..w {
            let (c, b) = line[(y % 4) * bw * 4 + x];
            film.rgb[y * w + x] = c;
            film.blur[y * w + x] = b;
        }
    }
    film
}

/// Distance to use [`Scene::dist`] outside of pictures, e.g. for a mesh.
pub fn dist_at<S: Scene>(s: &S, p: P3) -> f32 {
    s.dist(p.into()).store()[0]
}
