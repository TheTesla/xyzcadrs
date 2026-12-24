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

// --------------------------------------------------------------------- body
/// Length of the upper and the lower arm.
pub const UPPER: f64 = 2.75;
pub const LOWER: f64 = 2.8;

/// Arm with a hand of four fingers and a thumb.
#[derive(Clone, Copy)]
pub struct Arm {
    pub shoulder: V,
    pub elbow: V,
    pub wrist: V,
    /// Along the fingers, out of the palm side, across the palm.
    pub axes: [V; 3],
    pub curl: f64,
    /// Curl of the index finger.
    pub index: f64,
    /// Side of the thumb: 1 = left hand, -1 = right hand.
    pub thumb: f64,
}

impl Arm {
    /// Two-bone arm reaching for `target`; the elbow bends towards `pole`.
    pub fn reach(shoulder: V, target: V, pole: V, palm: V, curl: f64) -> Self {
        let to = sub(target, shoulder);
        let dist = len(to).clamp(0.5, UPPER + LOWER - 0.02);
        let dir = unit(to);
        let along = (UPPER * UPPER - LOWER * LOWER + dist * dist) / (2.0 * dist);
        let side = (UPPER * UPPER - along * along).max(0.0).sqrt();
        let bend = mul(across(dir, pole), side);
        let elbow = add(add(shoulder, mul(dir, along)), bend);
        let wrist = add(shoulder, mul(dir, dist));
        let f = unit(sub(wrist, elbow));
        let n = across(f, palm);
        Arm {
            shoulder,
            elbow,
            wrist,
            axes: [f, n, cross(n, f)],
            curl,
            index: curl,
            thumb: 1.0,
        }
    }

    pub fn hand_point(&self, q: V) -> V {
        let [f, n, l] = self.axes;
        let p = add(mul(f, q[0]), add(mul(n, q[1]), mul(l, q[2])));
        add(self.wrist, p)
    }

    /// Root, middle joint and tip of finger 0..4 (2 = middle finger).
    pub fn finger(&self, i: usize) -> [V; 3] {
        let across = self.thumb * [0.33, 0.11, -0.11, -0.33][i];
        let long = [0.40, 0.47, 0.51, 0.43][i];
        let curl = if i == 0 { self.index } else { self.curl };
        let (a, b) = (0.7 * curl, 2.1 * curl);
        let root = [0.86, 0.02, across];
        let mid = add(root, [long * a.cos(), long * a.sin(), 0.12 * across]);
        let tip = add(mid, [long * b.cos(), long * b.sin(), 0.06 * across]);
        [root, mid, tip].map(|p| self.hand_point(p))
    }

    pub fn palm(&self, p: V) -> (f64, V) {
        let d = sub(p, self.wrist);
        let q = self.axes.map(|a| dot(a, d));
        (egg(q, [0.5, 0.0, 0.0], [0.62, 0.24, 0.5]), q)
    }

    pub fn put_hand(&self, s: &mut Blend, p: V, skin: u8) {
        s.put(self.palm(p).0, skin, 0.15);
        for i in 0..4 {
            let [a, b, c] = self.finger(i);
            s.put(limb(p, a, b, 0.14, 0.13), skin, 0.03);
            s.put(limb(p, b, c, 0.13, 0.11), skin, 0.03);
        }
        let thumb = [[0.3, 0.05, 0.4], [0.65, 0.2, 0.72], [0.98, 0.3, 0.7]];
        let [a, b, c] = thumb.map(|q| self.hand_point([q[0], q[1], self.thumb * q[2]]));
        s.put(limb(p, a, b, 0.18, 0.15), skin, 0.1);
        s.put(limb(p, b, c, 0.15, 0.12), skin, 0.05);
    }

    /// Point on the way from the biceps (0) over elbow (1) and wrist (2) to
    /// beyond the finger tips (3), and the direction towards the shoulder.
    pub fn along(&self, w: f64) -> (V, V) {
        let biceps = mix(self.shoulder, self.elbow, 0.56);
        let end = self.hand_point([2.6, 0.0, 0.0]);
        let points = [biceps, self.elbow, self.wrist, end];
        let i = (w.floor() as usize).min(2);
        let dir = |i: usize| unit(sub(points[i], points[i + 1]));
        let u = w - i as f64;
        // Turn smoothly at the joints.
        let axis = if u > 0.7 && i < 2 {
            mix(dir(i), dir(i + 1), 0.5 * (u - 0.7) / 0.3)
        } else if u < 0.3 && i > 0 {
            mix(dir(i - 1), dir(i), 0.5 + 0.5 * u / 0.3)
        } else {
            dir(i)
        };
        (mix(points[i], points[i + 1], u), unit(axis))
    }
}
