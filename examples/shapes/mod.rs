//! Vectors, blended shapes and timing helpers shared by the film examples.
#![allow(dead_code)]

pub type V = [f64; 3];

// ------------------------------------------------------------------ vectors
pub fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
pub fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
pub fn mul(a: V, s: f64) -> V {
    a.map(|c| c * s)
}
pub fn len(a: V) -> f64 {
    (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).sqrt()
}
pub fn mix(a: V, b: V, u: f64) -> V {
    add(a, mul(sub(b, a), u))
}
/// Rotate by `a` around the z axis (x towards y).
pub fn yaw([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [c * x - s * y, s * x + c * y, z]
}
/// Rotate by `a` around the y axis (x towards z).
pub fn pitch([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [c * x - s * z, y, s * x + c * z]
}
/// Rotate by `a` around the x axis (y towards z).
pub fn roll([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [x, c * y - s * z, s * y + c * z]
}
/// Smooth step from 0 at `a` to 1 at `b`.
pub fn ease(t: f64, a: f64, b: f64) -> f64 {
    let u = ((t - a) / (b - a)).clamp(0.0, 1.0);
    u * u * (3.0 - 2.0 * u)
}
/// Smooth bump: 1 between `b` and `c`.
pub fn during(t: f64, a: f64, b: f64, c: f64, d: f64) -> f64 {
    ease(t, a, b) * (1.0 - ease(t, c, d))
}

// ------------------------------------------------------------------- shapes
pub fn ball(p: V, c: V, r: f64) -> f64 {
    len(sub(p, c)) - r
}
/// Capsule whose radius changes from `ra` to `rb`.
pub fn limb(p: V, a: V, b: V, ra: f64, rb: f64) -> f64 {
    let (pa, ba) = (sub(p, a), sub(b, a));
    let dot = pa[0] * ba[0] + pa[1] * ba[1] + pa[2] * ba[2];
    let l2 = ba[0] * ba[0] + ba[1] * ba[1] + ba[2] * ba[2];
    let u = (dot / l2.max(1e-9)).clamp(0.0, 1.0);
    len(sub(pa, mul(ba, u))) - (ra + (rb - ra) * u)
}
pub fn egg(p: V, c: V, r: V) -> f64 {
    let d = sub(p, c);
    let k = len([d[0] / r[0], d[1] / r[1], d[2] / r[2]]);
    (k - 1.0) * r[0].min(r[1]).min(r[2])
}

/// Smooth union of colored shapes.
pub struct Blend {
    pub d: f64,
    pub m: u8,
}
impl Blend {
    pub fn new() -> Self {
        Blend { d: 1e9, m: 0 }
    }
    pub fn put(&mut self, d: f64, m: u8, k: f64) {
        let h = (k - (self.d - d).abs()).max(0.0) / k.max(1e-9);
        if d < self.d {
            self.m = m;
        }
        self.d = self.d.min(d) - h * h * k / 4.0;
    }
    pub fn material(&self) -> u8 {
        if self.d < 0.0 {
            self.m
        } else {
            0
        }
    }
}

pub fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
pub fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
pub fn unit(a: V) -> V {
    mul(a, 1.0 / len(a).max(1e-9))
}
/// Unit vector perpendicular to `axis`, as close to `towards` as possible.
pub fn across(axis: V, towards: V) -> V {
    unit(sub(towards, mul(axis, dot(axis, towards))))
}
/// Smooth path through `(time, value)` key frames, resting at each.
pub fn keys(t: f64, path: &[(f64, V)]) -> V {
    let mut at = path[0].1;
    for w in path.windows(2) {
        if t > w[0].0 {
            at = mix(at, w[1].1, ease(t, w[0].0, w[1].0));
        }
    }
    at
}
/// Box with rounded edges, given in its own axes.
pub fn cuboid(q: V, half: V, r: f64) -> f64 {
    let d = [0, 1, 2].map(|i| q[i].abs() - half[i] + r);
    len(d.map(|c| c.max(0.0))) + d[0].max(d[1]).max(d[2]).min(0.0) - r
}
