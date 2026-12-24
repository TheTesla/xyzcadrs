//! "Der Ball": a short animated film with people and animals.
//! `cargo run --release --example film [out.mp4] [from] [to]` (seconds)
//!
//! All poses are functions of time. They are computed once per frame and
//! shared by the fields, which blend simple shapes into characters.
use std::f64::consts::{PI, TAU};
use xyzcadrs::raster::Style;
use xyzcadrs::video::Inside;
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

type V = [f64; 3];

const LENGTH: f64 = 38.0;
const FPS: f64 = 24.0;
const THROW: f64 = 9.0;
const KICK: f64 = 21.5;
const CATCH: f64 = 25.2;
const PARTY: f64 = 28.0;

// ---------------------------------------------------------------- materials
const GRASS: u8 = 1;
const SKIN: u8 = 2;
const RED: u8 = 3;
const HAIR: u8 = 4;
const DARK: u8 = 5;
const WHITE: u8 = 6;
const BLUE: u8 = 7;
const STRAW: u8 = 8;
const FUR: u8 = 9;
const CREAM: u8 = 10;
const WOOL: u8 = 11;
const WOOD: u8 = 12;
const LEAF: u8 = 13;
const ORANGE: u8 = 14;
const ROOF: u8 = 15;
const YELLOW: u8 = 16;
const PINK: u8 = 17;
const GLASS: u8 = 18;
const SHIRT: u8 = 19;
const VIOLET: u8 = 20;

fn colors() -> Vec<(u8, V)> {
    vec![
        (GRASS, [0.50, 0.74, 0.32]),
        (SKIN, [0.98, 0.79, 0.65]),
        (RED, [0.88, 0.20, 0.22]),
        (HAIR, [0.45, 0.26, 0.13]),
        (DARK, [0.13, 0.11, 0.12]),
        (WHITE, [0.97, 0.97, 0.95]),
        (BLUE, [0.22, 0.40, 0.72]),
        (STRAW, [0.93, 0.80, 0.45]),
        (FUR, [0.68, 0.43, 0.22]),
        (CREAM, [0.95, 0.88, 0.74]),
        (WOOL, [0.96, 0.94, 0.89]),
        (WOOD, [0.55, 0.38, 0.24]),
        (LEAF, [0.27, 0.56, 0.25]),
        (ORANGE, [0.95, 0.58, 0.20]),
        (ROOF, [0.76, 0.33, 0.25]),
        (YELLOW, [0.99, 0.83, 0.22]),
        (PINK, [0.98, 0.60, 0.58]),
        (GLASS, [0.52, 0.75, 0.90]),
        (SHIRT, [0.80, 0.86, 0.55]),
        (VIOLET, [0.65, 0.45, 0.80]),
    ]
}

// ------------------------------------------------------------------ vectors
fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn mul(a: V, s: f64) -> V {
    a.map(|c| c * s)
}
fn len(a: V) -> f64 {
    (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).sqrt()
}
fn mix(a: V, b: V, u: f64) -> V {
    add(a, mul(sub(b, a), u))
}
/// Rotate by `a` around the z axis (x towards y).
fn yaw([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [c * x - s * y, s * x + c * y, z]
}
/// Rotate by `a` around the y axis (x towards z).
fn pitch([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [c * x - s * z, y, s * x + c * z]
}
/// Rotate by `a` around the x axis (y towards z).
fn roll([x, y, z]: V, a: f64) -> V {
    let (s, c) = a.sin_cos();
    [x, c * y - s * z, s * y + c * z]
}
/// Smooth step from 0 at `a` to 1 at `b`.
fn ease(t: f64, a: f64, b: f64) -> f64 {
    let u = ((t - a) / (b - a)).clamp(0.0, 1.0);
    u * u * (3.0 - 2.0 * u)
}
/// Smooth bump: 1 between `b` and `c`.
fn during(t: f64, a: f64, b: f64, c: f64, d: f64) -> f64 {
    ease(t, a, b) * (1.0 - ease(t, c, d))
}

// ------------------------------------------------------------------- shapes
fn ball(p: V, c: V, r: f64) -> f64 {
    len(sub(p, c)) - r
}
/// Capsule whose radius changes from `ra` to `rb`.
fn limb(p: V, a: V, b: V, ra: f64, rb: f64) -> f64 {
    let (pa, ba) = (sub(p, a), sub(b, a));
    let dot = pa[0] * ba[0] + pa[1] * ba[1] + pa[2] * ba[2];
    let l2 = ba[0] * ba[0] + ba[1] * ba[1] + ba[2] * ba[2];
    let u = (dot / l2.max(1e-9)).clamp(0.0, 1.0);
    len(sub(pa, mul(ba, u))) - (ra + (rb - ra) * u)
}
fn egg(p: V, c: V, r: V) -> f64 {
    let d = sub(p, c);
    let k = len([d[0] / r[0], d[1] / r[1], d[2] / r[2]]);
    (k - 1.0) * r[0].min(r[1]).min(r[2])
}

/// Smooth union of colored shapes.
struct Blend {
    d: f64,
    m: u8,
}
impl Blend {
    fn new() -> Self {
        Blend { d: 1e9, m: 0 }
    }
    fn put(&mut self, d: f64, m: u8, k: f64) {
        let h = (k - (self.d - d).abs()).max(0.0) / k.max(1e-9);
        if d < self.d {
            self.m = m;
        }
        self.d = self.d.min(d) - h * h * k / 4.0;
    }
    fn material(&self) -> u8 {
        if self.d < 0.0 {
            self.m
        } else {
            0
        }
    }
}

/// Position and heading of an actor.
#[derive(Clone, Copy)]
struct Place {
    at: V,
    heading: f64,
    scale: f64,
}
impl Place {
    fn local(&self, p: V) -> V {
        mul(yaw(sub(p, self.at), -self.heading), 1.0 / self.scale)
    }
    fn world(&self, p: V) -> V {
        add(self.at, yaw(mul(p, self.scale), self.heading))
    }
}

// ------------------------------------------------------------------- people
#[derive(Clone, Copy)]
struct Arm {
    /// 0 = hanging, PI/2 = forward, PI = up.
    lift: f64,
    spread: f64,
    bend: f64,
}

#[derive(Clone, Copy)]
struct Human {
    place: Place,
    grandpa: bool,
    /// Hip, knee, foot for the left (+y) and right leg.
    legs: [[V; 3]; 2],
    /// Shoulder, elbow, hand.
    arms: [[V; 3]; 2],
    /// Height of the body above its standing height.
    bob: f64,
    look: [f64; 2], // yaw, pitch of the head
    hair: f64,
}

const HIP: f64 = 4.4;

impl Human {
    #[allow(clippy::too_many_arguments)]
    fn new(
        grandpa: bool,
        at: V,
        heading: f64,
        step: f64,
        swing: f64,
        arms: [Arm; 2],
        look: [f64; 2],
        hair: f64,
    ) -> Self {
        let mut legs = [[[0.0; 3]; 3]; 2];
        let mut arm_joints = legs;
        for (i, side) in [1.0, -1.0].into_iter().enumerate() {
            let phase = step + if i == 0 { 0.0 } else { PI };
            let hip = [0.0, side * 0.75, HIP];
            let thigh = swing * phase.sin();
            let shin = thigh - 1.6 * swing * phase.cos().max(0.0);
            let knee = add(hip, [2.0 * thigh.sin(), 0.0, -2.0 * thigh.cos()]);
            let foot = add(knee, [2.0 * shin.sin(), 0.0, -2.0 * shin.cos()]);
            legs[i] = [hip, knee, foot];
            let a = arms[i];
            let dir = |lift: f64| {
                [
                    lift.sin() * a.spread.cos(),
                    side * a.spread.sin(),
                    -lift.cos() * a.spread.cos(),
                ]
            };
            let shoulder = [0.0, side * if grandpa { 1.35 } else { 1.05 }, 7.7];
            let elbow = add(shoulder, mul(dir(a.lift), 1.75));
            arm_joints[i] = [shoulder, elbow, add(elbow, mul(dir(a.lift + a.bend), 1.75))];
        }
        // The lower foot stands on the ground.
        let bob = 0.4 - legs[0][2][2].min(legs[1][2][2]);
        Human {
            place: Place {
                at,
                heading,
                scale: if grandpa { 1.3 } else { 1.0 },
            },
            grandpa,
            legs,
            arms: arm_joints,
            bob,
            look,
            hair,
        }
    }

    fn hand(&self, i: usize) -> V {
        self.place.world(add(self.arms[i][2], [0.0, 0.0, self.bob]))
    }

    fn inside(&self) -> V {
        self.place.world([0.0, 0.0, 6.0 + self.bob])
    }

    fn field(&self, p: V) -> u8 {
        let q = sub(self.place.local(p), [0.0, 0.0, self.bob]);
        let mut s = Blend::new();
        let (upper, lower) = if self.grandpa {
            (SHIRT, BLUE)
        } else {
            (RED, SKIN)
        };
        for [hip, knee, foot] in self.legs {
            let r = if self.grandpa { 0.62 } else { 0.42 };
            s.put(limb(q, hip, knee, r + 0.1, r), lower, 0.2);
            s.put(limb(q, knee, foot, r, r - 0.05), lower, 0.2);
            s.put(
                egg(q, add(foot, [0.35, 0.0, 0.0]), [0.95, 0.55, 0.45]),
                DARK,
                0.1,
            );
        }
        if self.grandpa {
            s.put(
                limb(q, [0.0, 0.0, 4.6], [0.1, 0.0, 6.2], 1.45, 1.65),
                BLUE,
                0.4,
            );
            s.put(
                limb(q, [0.0, 0.0, 6.6], [0.0, 0.0, 7.6], 1.5, 1.1),
                SHIRT,
                0.4,
            );
            for y in [-0.7, 0.7] {
                s.put(limb(q, [1.55, y, 6.2], [0.95, y, 8.3], 0.2, 0.2), BLUE, 0.1);
            }
        } else {
            s.put(
                limb(q, [0.0, 0.0, 4.6], [0.0, 0.0, 7.7], 1.75, 0.9),
                RED,
                0.3,
            );
            s.put(egg(q, [0.0, 0.0, 6.35], [1.5, 1.5, 0.42]), YELLOW, 0.1);
        }
        for [shoulder, elbow, hand] in self.arms {
            s.put(limb(q, shoulder, elbow, 0.5, 0.42), upper, 0.3);
            s.put(limb(q, elbow, hand, 0.4, 0.34), SKIN, 0.15);
            s.put(ball(q, hand, 0.52), SKIN, 0.2);
        }
        s.put(
            limb(q, [0.0, 0.0, 8.0], [0.0, 0.0, 9.4], 0.5, 0.5),
            SKIN,
            0.3,
        );

        // Head, looking along +x before it is turned.
        let h = sub(q, [0.0, 0.0, 10.5]);
        let h = pitch(yaw(h, -self.look[0]), -self.look[1]);
        s.put(ball(h, [0.0; 3], 1.85), SKIN, 0.2);
        for y in [-1.0, 1.0] {
            s.put(
                egg(h, [1.62, 0.62 * y, 0.22], [0.26, 0.24, 0.36]),
                DARK,
                0.02,
            );
            s.put(ball(h, [1.86, 0.55 * y, 0.36], 0.12), WHITE, 0.02);
            s.put(ball(h, [1.3, 1.05 * y, -0.42], 0.36), PINK, 0.05);
            s.put(ball(h, [0.0, 1.85 * y, -0.1], 0.4), SKIN, 0.1);
        }
        s.put(
            ball(
                h,
                [1.95, 0.0, -0.15],
                if self.grandpa { 0.42 } else { 0.26 },
            ),
            SKIN,
            0.1,
        );
        if self.grandpa {
            s.put(egg(h, [1.0, 0.0, -1.35], [1.0, 1.25, 0.95]), WHITE, 0.2);
            s.put(
                limb(h, [1.8, -0.6, -0.62], [1.8, 0.6, -0.62], 0.26, 0.26),
                WHITE,
                0.2,
            );
            s.put(egg(h, [-0.45, 0.0, -0.1], [1.65, 1.95, 1.2]), WHITE, 0.1);
            for y in [-1.0, 1.0] {
                let (a, b) = ([1.62, 0.4 * y, 1.02], [1.5, 1.0 * y, 0.78]);
                s.put(limb(h, a, b, 0.15, 0.15), WHITE, 0.05);
            }
            s.put(egg(h, [-0.1, 0.0, 1.15], [3.1, 3.1, 0.32]), STRAW, 0.15);
            s.put(egg(h, [-0.1, 0.0, 1.3], [1.72, 1.72, 0.45]), RED, 0.02);
            s.put(egg(h, [-0.1, 0.0, 1.5], [1.6, 1.6, 1.35]), STRAW, 0.1);
        } else {
            for i in 0..6 {
                let a = |i: i32| {
                    let y = f64::from(i - 3) * 0.2;
                    [1.72 - 0.3 * y * y, y, -0.85 + 0.6 * y * y]
                };
                s.put(limb(h, a(i), a(i + 1), 0.12, 0.12), DARK, 0.02);
            }
            s.put(ball(h, [-0.42, 0.0, 0.42], 1.88), HAIR, 0.05);
            for y in [-1.0, 1.0] {
                let sway = 0.35 * self.hair * y;
                let tip = [-0.9 + sway, 3.0 * y, -1.3 - 0.4 * self.hair.abs()];
                s.put(ball(h, [-0.4, 1.95 * y, 0.35], 0.42), YELLOW, 0.05);
                s.put(limb(h, [-0.5, 2.3 * y, 0.2], tip, 0.55, 0.28), HAIR, 0.1);
            }
        }
        s.material()
    }
}

// ------------------------------------------------------------------ animals
#[derive(Clone, Copy)]
struct Dog {
    place: Place,
    step: f64,
    swing: f64,
    look: [f64; 3], // yaw, pitch, roll
    wag: f64,
    bark: f64,
}

impl Dog {
    fn inside(&self) -> V {
        self.place.world([0.0, 0.0, 3.4])
    }

    fn field(&self, p: V) -> u8 {
        // The body rocks while galloping.
        let q = sub(self.place.local(p), [0.0, 0.0, 3.4]);
        let q = pitch(q, -0.16 * self.swing * self.step.sin());
        let mut s = Blend::new();
        s.put(
            limb(q, [-1.7, 0.0, 0.0], [1.6, 0.0, 0.2], 1.1, 1.3),
            FUR,
            0.5,
        );
        s.put(egg(q, [1.9, 0.0, -0.2], [1.0, 0.95, 1.05]), CREAM, 0.3);
        for (i, (x, y)) in [(1.6, 0.7), (1.6, -0.7), (-1.8, 0.7), (-1.8, -0.7)]
            .into_iter()
            .enumerate()
        {
            let lag = [0.0, 0.5, PI, PI + 0.5][i];
            let a = self.swing * (self.step + lag).sin();
            let foot = [x + 2.9 * a.sin(), y, -0.2 - 2.75 * a.cos()];
            s.put(limb(q, [x, y, -0.2], foot, 0.62, 0.38), FUR, 0.3);
            s.put(
                egg(q, add(foot, [0.2, 0.0, 0.0]), [0.62, 0.48, 0.45]),
                CREAM,
                0.15,
            );
        }
        let tip = [-4.2, 1.5 * self.wag, 2.4];
        s.put(limb(q, [-2.6, 0.0, 0.5], tip, 0.42, 0.25), FUR, 0.3);
        s.put(
            limb(q, [1.9, 0.0, 0.6], [2.9, 0.0, 2.2], 0.95, 0.8),
            FUR,
            0.5,
        );
        s.put(
            limb(q, [2.45, -0.45, 1.25], [2.45, 0.45, 1.25], 0.82, 0.82),
            RED,
            0.05,
        );

        let h = sub(q, [3.1, 0.0, 2.8]);
        let h = roll(pitch(yaw(h, -self.look[0]), -self.look[1]), -self.look[2]);
        s.put(ball(h, [0.0; 3], 1.3), FUR, 0.3);
        s.put(
            limb(h, [0.9, 0.0, -0.25], [2.05, 0.0, -0.3], 0.72, 0.55),
            CREAM,
            0.2,
        );
        let jaw = -0.55 * self.bark;
        s.put(
            limb(h, [0.9, 0.0, -0.6], [1.8, 0.0, -0.7 + jaw], 0.4, 0.32),
            CREAM,
            0.1,
        );
        s.put(egg(h, [2.5, 0.0, -0.05], [0.33, 0.4, 0.3]), DARK, 0.03);
        for y in [-1.0, 1.0] {
            s.put(
                egg(h, [1.08, 0.5 * y, 0.42], [0.24, 0.23, 0.32]),
                DARK,
                0.02,
            );
            s.put(ball(h, [1.27, 0.44 * y, 0.54], 0.11), WHITE, 0.02);
            let ear = [-0.35, 1.75 * y, -0.75 - 0.1 * self.wag];
            s.put(limb(h, [-0.1, 0.95 * y, 0.75], ear, 0.42, 0.55), HAIR, 0.1);
        }
        s.material()
    }
}

#[derive(Clone, Copy)]
struct Sheep {
    place: Place,
    /// Head angle: -1 = grazing, 0 = looking ahead.
    nod: f64,
    turn: f64,
    open: f64,
    step: f64,
    swing: f64,
}

impl Sheep {
    fn inside(&self) -> V {
        self.place.world([0.0, 0.0, 5.2])
    }

    fn field(&self, p: V) -> u8 {
        let q = self.place.local(p);
        let mut s = Blend::new();
        for (i, (x, y)) in [(2.0, 1.2), (2.0, -1.2), (-2.0, 1.2), (-2.0, -1.2)]
            .into_iter()
            .enumerate()
        {
            let a = self.swing * (self.step + [0.0, PI, PI, 0.0][i]).sin();
            let foot = [x + 3.0 * a.sin(), y, 3.5 - 3.0 * a.cos()];
            s.put(limb(q, [x, y, 3.6], foot, 0.6, 0.48), DARK, 0.1);
        }
        let k = 2.1;
        let curls = 0.32 * (k * q[0]).sin() * (k * q[1] + 0.6).sin() * (k * q[2]).sin();
        s.put(egg(q, [0.0, 0.0, 5.2], [3.9, 2.8, 2.6]) + curls, WOOL, 0.2);
        s.put(ball(q, [-3.9, 0.0, 5.9], 0.8) + curls, WOOL, 0.3);

        // Neck and head turn around the front of the body.
        let h = yaw(sub(q, [2.9, 0.0, 6.2]), -self.turn);
        let angle = 0.45 + 1.35 * self.nod;
        let c = [2.1 * angle.cos(), 0.0, 2.1 * angle.sin()];
        s.put(limb(h, [0.0; 3], c, 1.3, 0.95) + 0.5 * curls, WOOL, 0.3);
        let f = pitch(sub(h, c), -0.75 * self.nod);
        s.put(
            limb(f, [0.2, 0.0, 0.2], [1.75, 0.0, -0.45], 1.0, 0.68),
            DARK,
            0.1,
        );
        let jaw = -0.95 - 0.5 * self.open;
        s.put(
            limb(f, [0.6, 0.0, -0.5], [1.7, 0.0, jaw], 0.5, 0.42),
            DARK,
            0.1,
        );
        s.put(egg(f, [2.38, 0.0, -0.42], [0.24, 0.42, 0.28]), PINK, 0.03);
        s.put(ball(f, [-0.15, 0.0, 1.05], 0.95) + curls, WOOL, 0.2);
        for y in [-1.0, 1.0] {
            s.put(ball(f, [1.0, 0.62 * y, 0.42], 0.42), WHITE, 0.03);
            s.put(ball(f, [1.32, 0.72 * y, 0.45], 0.2), DARK, 0.02);
            s.put(
                limb(f, [0.1, 0.8 * y, 0.4], [-0.1, 2.0 * y, 0.1], 0.38, 0.3),
                DARK,
                0.1,
            );
        }
        s.material()
    }
}

/// Cat sitting on the fence.
fn cat(p: V, at: V, look: [f64; 2], t: f64) -> u8 {
    let q = yaw(sub(p, at), PI / 2.0); // faces the camera (-y)
    let mut s = Blend::new();
    s.put(
        limb(q, [-0.1, 0.0, 1.1], [0.15, 0.0, 2.4], 1.15, 0.75),
        ORANGE,
        0.3,
    );
    s.put(egg(q, [0.65, 0.0, 1.8], [0.45, 0.5, 0.9]), WHITE, 0.2);
    for y in [-0.4, 0.4] {
        s.put(
            limb(q, [0.6, y, 1.6], [0.8, y, 0.2], 0.33, 0.3),
            ORANGE,
            0.2,
        );
    }
    let swing = 0.9 * (TAU * t / 2.6).sin();
    s.put(
        limb(q, [-0.9, 0.3, 0.6], [-1.4, 0.9, -1.0], 0.3, 0.27),
        ORANGE,
        0.2,
    );
    s.put(
        limb(q, [-1.4, 0.9, -1.0], [-1.3, 0.9 + swing, -2.6], 0.27, 0.22),
        ORANGE,
        0.1,
    );
    let h = pitch(yaw(sub(q, [0.35, 0.0, 3.6]), -look[0]), -look[1]);
    s.put(egg(h, [0.0; 3], [1.05, 1.2, 1.0]), ORANGE, 0.15);
    s.put(egg(h, [0.85, 0.0, -0.3], [0.38, 0.5, 0.32]), WHITE, 0.1);
    s.put(ball(h, [1.2, 0.0, -0.15], 0.13), PINK, 0.02);
    for y in [-1.0, 1.0] {
        s.put(
            limb(h, [0.0, 0.65 * y, 0.6], [0.0, 0.95 * y, 1.45], 0.42, 0.1),
            ORANGE,
            0.1,
        );
        s.put(egg(h, [0.88, 0.45 * y, 0.18], [0.2, 0.2, 0.27]), DARK, 0.02);
    }
    s.material()
}

fn bird(p: V, at: V, t: f64) -> u8 {
    let q = sub(p, at);
    let mut s = Blend::new();
    s.put(
        limb(q, [-1.4, 0.0, 0.0], [0.8, 0.0, 0.2], 0.35, 0.75),
        WHITE,
        0.2,
    );
    s.put(
        limb(q, [1.4, 0.0, 0.3], [2.2, 0.0, 0.15], 0.3, 0.1),
        ORANGE,
        0.1,
    );
    let flap = 0.75 * (TAU * 2.2 * t).sin();
    for y in [-1.0, 1.0] {
        let mid = [0.0, 2.0 * y * flap.cos(), 0.4 + 2.0 * flap.sin()];
        let tip = [-0.8, 4.2 * y * flap.cos(), 0.4 + 2.6 * flap.sin()];
        s.put(limb(q, [0.0, 0.0, 0.3], mid, 0.5, 0.42), WHITE, 0.2);
        s.put(limb(q, mid, tip, 0.42, 0.25), WHITE, 0.1);
    }
    s.material()
}

// ------------------------------------------------------------------ scenery
fn height(x: f64, y: f64) -> f64 {
    let back = ease(y, 40.0, 105.0);
    back * (17.0 + 6.0 * (x / 27.0 + 1.0).sin() + 3.0 * (x / 11.0).sin())
}

fn ground([x, y, z]: V) -> u8 {
    let h = height(x, y);
    let inside = (x / 190.0).powi(2) + (y / 130.0).powi(2) < 1.0;
    u8::from(inside && z < h && z > h - 4.0) * GRASS
}

const HOUSE: V = [-50.0, 36.0, 0.0];

fn house(p: V) -> u8 {
    let [x, y, z] = sub(p, HOUSE);
    let within = |cx: f64, w: f64, z0: f64, z1: f64, out: f64| {
        (x - cx).abs() < w && z > z0 && z < z1 && y < 0.0 && y > -9.0 - out
    };
    if z > 12.0 && (x - 7.0).abs() < 1.5 && (y - 3.0).abs() < 1.5 && z < 24.0 {
        return ROOF;
    }
    if z > 11.0 && x.abs() < 15.5 && y.abs() < 11.0 * (1.0 - (z - 11.0) / 11.0) {
        return ROOF;
    }
    if within(0.0, 2.3, 0.0, 7.5, 0.7) {
        return WOOD;
    }
    for cx in [-8.0, 8.0] {
        if within(cx, 2.0, 4.2, 8.0, 0.6) {
            return GLASS;
        }
        if within(cx, 2.6, 3.5, 8.7, 1.1) && !within(cx, 2.0, 4.2, 8.0, 9.0) {
            return WHITE;
        }
    }
    if x.abs() < 14.0 && y.abs() < 9.0 && z > -1.5 && z < 12.0 {
        CREAM
    } else {
        0
    }
}

/// x, y, size
const TREES: [V; 4] = [
    [40.0, 27.0, 1.0],
    [74.0, 55.0, 1.2],
    [-92.0, 58.0, 1.3],
    [14.0, 74.0, 0.9],
];

fn tree(p: V, [x, y, size]: V) -> u8 {
    let q = mul(sub(p, [x, y, height(x, y)]), 1.0 / size);
    let mut s = Blend::new();
    s.put(
        limb(q, [0.0, 0.0, -1.0], [0.3, 0.0, 11.0], 1.5, 1.0),
        WOOD,
        0.5,
    );
    let bumps = 0.5 * (0.9 * q[0]).sin() * (0.9 * q[1]).sin() * (0.9 * q[2]).sin();
    for (c, r) in [
        ([0.0, 0.0, 16.0], 6.0),
        ([-4.0, -1.0, 13.5], 4.3),
        ([4.2, 0.5, 13.8], 4.4),
        ([0.5, -2.5, 19.5], 4.2),
    ] {
        s.put(ball(q, c, r) + bumps, LEAF, 1.0);
    }
    s.material()
}

const FENCE: [f64; 2] = [-13.0, 33.0];
const FENCE_Y: f64 = 15.0;

fn fence([x, y, z]: V) -> u8 {
    let y = y - FENCE_Y;
    if !(FENCE[0]..=FENCE[1]).contains(&x) {
        return 0;
    }
    let post = (x - FENCE[0] - 0.5).rem_euclid(5.0);
    let rail = y.abs() < 0.3 && [2.2, 4.4].iter().any(|r| (z - r).abs() < 0.45);
    if rail || (post < 0.9 && (y + 0.1).abs() < 0.55 && z > -1.0 && z < 5.6) {
        WOOD
    } else {
        0
    }
}

const CLOUDS: [V; 3] = [
    [-60.0, 112.0, 58.0],
    [22.0, 118.0, 66.0],
    [88.0, 110.0, 55.0],
];

fn cloud(p: V, c: V, t: f64) -> u8 {
    let q = sub(p, add(c, [0.8 * t, 0.0, 0.0]));
    let mut s = Blend::new();
    for (c, r) in [
        ([0.0, 0.0, 0.0], 7.0),
        ([-9.0, 0.0, -1.5], 5.0),
        ([9.0, 0.0, -1.0], 5.5),
        ([4.0, 0.0, 4.0], 5.0),
    ] {
        s.put(ball(q, c, r), WHITE, 2.0);
    }
    s.material()
}

const FLOWERS: [([f64; 2], u8); 18] = [
    ([-30.0, -9.0], YELLOW),
    ([-24.5, -12.0], VIOLET),
    ([-16.0, -8.0], WHITE),
    ([-11.0, -13.0], PINK),
    ([-4.0, -8.5], YELLOW),
    ([2.0, -11.5], WHITE),
    ([8.0, -7.5], VIOLET),
    ([13.0, -10.0], YELLOW),
    ([19.0, -7.0], PINK),
    ([27.0, -9.0], WHITE),
    ([33.0, -6.5], YELLOW),
    ([-38.0, -6.0], PINK),
    ([-8.0, 9.0], VIOLET),
    ([3.0, 8.0], YELLOW),
    ([12.0, 10.5], WHITE),
    ([22.0, 9.0], VIOLET),
    ([-20.0, 11.0], PINK),
    ([-44.0, 14.0], YELLOW),
];

fn flower(p: V, ([x, y], color): ([f64; 2], u8), t: f64) -> u8 {
    let sway = 0.2 * (1.7 * t + x).sin();
    let q = sub(p, [x, y, 0.0]);
    let top = [sway, -0.2, 1.9];
    let mut s = Blend::new();
    s.put(limb(q, [0.0, 0.0, -0.6], top, 0.2, 0.17), LEAF, 0.05);
    for i in 0..5 {
        let (sn, c) = (TAU * f64::from(i) / 5.0).sin_cos();
        s.put(
            ball(q, add(top, [0.52 * c, -0.35 * sn, 0.52 * sn]), 0.38),
            color,
            0.05,
        );
    }
    let middle = if color == YELLOW { ORANGE } else { YELLOW };
    s.put(ball(q, add(top, [0.0, -0.28, 0.1]), 0.34), middle, 0.02);
    s.material()
}

// ------------------------------------------------------------------- acting
const REST: Arm = Arm {
    lift: 0.1,
    spread: 0.18,
    bend: 0.25,
};

fn blend_arm(a: Arm, b: Arm, u: f64) -> Arm {
    Arm {
        lift: a.lift + (b.lift - a.lift) * u,
        spread: a.spread + (b.spread - a.spread) * u,
        bend: a.bend + (b.bend - a.bend) * u,
    }
}

/// Beat of the final dance: height and phase of a hop.
fn hop(t: f64, period: f64, shift: f64) -> f64 {
    (PI * (t / period + shift)).sin().abs()
}

fn girl(t: f64) -> Human {
    if t >= PARTY {
        let h = hop(t, 0.5, 0.0);
        let wave = 0.35 * (TAU * t).sin();
        let up = |w: f64| Arm {
            lift: 2.7,
            spread: 0.45 + w,
            bend: 0.2,
        };
        let at = [-21.0, 0.0, 2.2 * h];
        let turn = -PI / 2.0 + 0.25 * (PI * t).sin();
        return Human::new(
            false,
            at,
            turn,
            t * 6.0,
            0.3 * h,
            [up(wave), up(-wave)],
            [0.0, 0.1],
            h,
        );
    }
    let walk = ease(t, -1.5, 6.2);
    let x = -62.0 + (-20.0 + 62.0) * walk;
    let moving = 1.0 - ease(t, 4.8, 6.0);
    let step = TAU * x / 7.0;
    // Right arm: carry, wind up, throw.
    let carry = Arm {
        lift: 0.9 + 0.1 * (step.sin() * moving),
        spread: 0.15,
        bend: 0.7,
    };
    let back = Arm {
        lift: 3.7,
        spread: 0.2,
        bend: 0.9,
    };
    let done = Arm {
        lift: 0.7,
        spread: 0.1,
        bend: 0.1,
    };
    let mut right = blend_arm(carry, back, ease(t, 7.6, 8.5));
    right = blend_arm(right, done, ease(t, 8.65, 9.4));
    right = blend_arm(right, REST, ease(t, 9.8, 10.6));
    let swing_left = Arm {
        lift: 0.1 - 0.5 * step.sin() * moving,
        ..REST
    };
    // Turns to grandpa, then jumps for joy.
    let turn = ease(t, 22.6, 23.6) * 2.65;
    let joy = ease(t, CATCH, CATCH + 0.3);
    let h = joy * hop(t - CATCH, 0.55, 0.0);
    let cheer = Arm {
        lift: 2.8,
        spread: 0.4,
        bend: 0.1,
    };
    let arms = [
        blend_arm(swing_left, cheer, joy),
        blend_arm(right, cheer, joy),
    ];
    let nod = 0.45 * during(t, 21.8, 22.4, 24.6, 25.4) - 0.2 * during(t, 6.0, 6.5, 7.4, 8.0);
    Human::new(
        false,
        [x, 0.0, 2.0 * h],
        turn,
        step,
        0.55 * moving + 0.25 * h,
        arms,
        [0.0, nod],
        0.6 * step.sin() * moving + h,
    )
}

fn grandpa(t: f64) -> Human {
    // Both hands around the ball in front of the chest.
    let hold = Arm {
        lift: 1.45 + 0.5 * (1.0 - ease(t, CATCH, CATCH + 0.6)),
        spread: -0.02,
        bend: 0.15,
    };
    if t >= PARTY {
        let h = hop(t, 1.0, 0.0);
        let sway = 0.2 * (PI * t).sin();
        let at = [-30.0 + 2.0 * sway, 1.5, 0.7 * h];
        let look = [0.0, 0.05];
        return Human::new(
            true,
            at,
            -PI / 2.0 + sway,
            t * 3.0,
            0.12,
            [hold, hold],
            look,
            0.0,
        );
    }
    // Waves with the left arm while the girl walks by.
    let waving = during(t, 0.8, 1.5, 5.6, 6.4);
    let wave = Arm {
        lift: 2.6,
        spread: 0.55 + 0.3 * (TAU * 1.3 * t).sin(),
        bend: 0.2,
    };
    let up = ease(t, 23.6, 24.7);
    let left = blend_arm(blend_arm(REST, wave, waving), hold, up);
    let right = blend_arm(REST, hold, up);
    let give = 0.5 * during(t, CATCH, CATCH + 0.12, CATCH + 0.15, CATCH + 0.5);
    let heading = -1.25 + 0.95 * ease(t, 6.0, 7.0);
    let look_up = 0.5 * during(t, 22.0, 22.8, 25.2, 26.0);
    let mut h = Human::new(
        true,
        [-35.0, 7.0, 0.0],
        heading,
        0.0,
        0.0,
        [left, right],
        [0.0, look_up],
        0.0,
    );
    h.bob -= give; // bends down a little when the ball arrives
    h
}

fn dog(t: f64) -> Dog {
    let wag = (TAU * 3.0 * t).sin();
    if t >= PARTY {
        let h = hop(t, 0.5, 0.5);
        return Dog {
            place: Place {
                at: [-13.5, -1.0, 1.5 * h],
                heading: -PI / 2.0 - 0.35,
                scale: 1.0,
            },
            step: t * 6.0,
            swing: 0.35 * h,
            look: [0.0, 0.15, 0.25 * (TAU * t).sin()],
            wag,
            bark: 0.6,
        };
    }
    // Walks along, waits for the throw, runs to the sheep and back.
    let along = -56.0 + (-10.0 + 56.0) * ease(t, -1.5, 6.4);
    let out = 24.0 * ease(t, 9.3, 12.9);
    let home = -26.0 * ease(t, 22.9, 26.4);
    let x = along + out + home;
    let y = -5.0 + 4.0 * ease(t, 5.0, 6.6);
    let turn = PI * (ease(t, 6.0, 6.8) + ease(t, 9.0, 9.5) + ease(t, 22.2, 22.9));
    let pace = |a: f64, b: f64| during(t, a, a + 0.4, b - 0.4, b);
    let run = pace(9.2, 12.9).max(pace(22.8, 26.4));
    let walk = 0.45 * (1.0 - ease(t, 5.2, 6.4));
    let excited = during(t, 6.9, 7.1, 8.9, 9.1) * hop(t, 0.4, 0.0);
    let bark = [14.9, 15.45]
        .iter()
        .map(|&b| during(t, b, b + 0.08, b + 0.16, b + 0.32))
        .sum::<f64>();
    let gallop = run * 1.1 * (TAU * x / 12.0).sin().abs();
    let tilt = 0.45 * during(t, 17.7, 18.1, 19.0, 19.4);
    let follow = 0.6 * during(t, 21.6, 21.9, 22.5, 23.0) + 0.3 * during(t, 6.6, 7.0, 9.0, 9.4);
    Dog {
        place: Place {
            at: [x, y, 1.1 * excited + 0.7 * bark + gallop],
            heading: turn,
            scale: 1.0,
        },
        step: TAU * x / if run > 0.0 { 12.0 } else { 7.5 },
        swing: walk + 0.95 * run,
        look: [0.0, follow + 0.35 * bark, tilt],
        wag: wag * (1.0 - 0.7 * run),
        bark,
    }
}

const SHEEP_X: f64 = 29.8;

fn sheep(t: f64) -> Sheep {
    if t >= PARTY {
        let h = hop(t, 0.5, 0.25);
        return Sheep {
            place: Place {
                at: [-5.5, 1.0, 1.3 * h],
                heading: -PI / 2.0 - 0.3,
                scale: 1.0,
            },
            nod: 0.0,
            turn: 0.3 * (PI * t).sin(),
            open: hop(t, 1.0, 0.0),
            step: t * 6.0,
            swing: 0.3 * h,
        };
    }
    let graze = 1.0 - ease(t, 13.5, 14.5);
    let back = 3.0 * ease(t, 19.7, 20.8);
    let charge = -4.4 * ease(t, 21.1, KICK + 0.12);
    let home = 1.4 * ease(t, 22.0, 23.0);
    let aim = during(t, 20.2, 21.0, KICK, KICK + 0.35);
    let toss = during(t, KICK, KICK + 0.25, KICK + 0.6, KICK + 1.2);
    let nibble = 0.08 * (TAU * 1.5 * t).sin() * graze;
    let x = SHEEP_X + back + charge + home;
    Sheep {
        place: Place {
            at: [x, 0.0, 0.0],
            heading: PI,
            scale: 1.0,
        },
        nod: -graze + nibble - 0.95 * aim + 0.3 * toss,
        // Looks into the camera for a moment before it acts.
        turn: 0.9 * during(t, 18.0, 18.4, 19.2, 19.7),
        open: during(t, 16.9, 17.1, 18.0, 18.2) * (0.75 + 0.25 * (TAU * 5.0 * t).sin()),
        step: TAU * x / 5.0,
        swing: 0.4 * during(t, 19.7, 19.9, 20.6, 20.8) + 0.6 * during(t, 21.1, 21.2, 21.5, 21.6),
    }
}

const BALL: f64 = 1.15;

fn ball_at(t: f64) -> V {
    let in_hand = |t: f64| {
        let g = girl(t);
        add(g.hand(1), [0.5, 0.0, 0.95])
    };
    let caught = |t: f64| {
        let g = grandpa(t);
        add(mix(g.hand(0), g.hand(1), 0.5), [0.0, 0.0, 0.25])
    };
    if t < THROW {
        return in_hand(t);
    }
    if t >= CATCH {
        return caught(t);
    }
    let rest = [21.6, -0.2, BALL];
    // Start, landing point, landing time, height of the arc.
    let mut from = (THROW, in_hand(THROW));
    for (at, time, arc) in [
        ([5.0, -1.0, BALL], 10.4, 5.5),
        ([14.0, -0.6, BALL], 11.5, 4.5),
        ([18.6, -0.4, BALL], 12.2, 1.5),
        (rest, 13.3, 0.0),
        (rest, KICK, 0.0),
        (caught(CATCH), CATCH, 27.0),
    ] {
        if t < time {
            let mut u = (t - from.0) / (time - from.0);
            let z = 4.0 * arc * u * (1.0 - u);
            if arc == 0.0 {
                u = u * (2.0 - u); // rolls out
            }
            return add(mix(from.1, at, u), [0.0, 0.0, z]);
        }
        from = (time, at);
    }
    rest
}

fn toy_ball(p: V, c: V) -> u8 {
    let q = pitch(sub(p, c), c[0] / BALL);
    if len(q) >= BALL {
        0
    } else if q[1].abs() > 0.95 || (q[2].atan2(q[0]) * 3.0 / PI).rem_euclid(2.0) < 1.0 {
        WHITE
    } else {
        RED
    }
}

// -------------------------------------------------------------------- scene
/// Everything that moves, computed once per frame.
#[derive(Clone, Copy)]
struct Pose {
    t: f64,
    girl: Human,
    grandpa: Human,
    dog: Dog,
    sheep: Sheep,
    ball: V,
    cat_look: [f64; 2],
}

const CAT: V = [3.0, FENCE_Y, 4.75];

impl Pose {
    fn new(t: f64) -> Self {
        let ball = ball_at(t);
        // The cat watches the ball.
        let d = sub(ball, add(CAT, [0.0, 0.0, 3.6]));
        let side = d[0].atan2(-d[1]).clamp(-1.1, 1.1);
        let up = (d[2] / d[0].hypot(d[1])).atan().clamp(-0.4, 0.6);
        Pose {
            t,
            girl: girl(t),
            grandpa: grandpa(t),
            dog: dog(t),
            sheep: sheep(t),
            ball,
            cat_look: [side, up],
        }
    }
}

fn bird_at(i: usize, t: f64) -> V {
    let t = if t >= PARTY { t - PARTY - 1.0 } else { t };
    let k = i as f64;
    [
        -58.0 + 10.0 * t - 7.0 * k,
        38.0 + 6.0 * (k - 1.0).abs(),
        33.0 + 2.5 * (k * 2.0).sin() + (t + k).sin(),
    ]
}

const FIRST_TREE: usize = 9;
const FIRST_CLOUD: usize = FIRST_TREE + TREES.len();
const FIRST_BIRD: usize = FIRST_CLOUD + CLOUDS.len();
const FIRST_FLOWER: usize = FIRST_BIRD + 3;
const PARTS: usize = FIRST_FLOWER + FLOWERS.len();

fn scene(p: V, part: usize, s: &Pose) -> u8 {
    match part {
        0 => ground(p),
        1 => house(p),
        2 => fence(p),
        3 => cat(p, CAT, s.cat_look, s.t),
        4 => s.girl.field(p),
        5 => s.grandpa.field(p),
        6 => s.dog.field(p),
        7 => s.sheep.field(p),
        8 => toy_ball(p, s.ball),
        i if i < FIRST_CLOUD => tree(p, TREES[i - FIRST_TREE]),
        i if i < FIRST_BIRD => cloud(p, CLOUDS[i - FIRST_CLOUD], s.t),
        i if i < FIRST_FLOWER => bird(p, bird_at(i - FIRST_BIRD, s.t), s.t),
        i => flower(p, FLOWERS[i - FIRST_FLOWER], s.t),
    }
}

/// A point inside each part, so that its surface need not be searched.
fn inside(part: usize, s: &Pose) -> V {
    match part {
        0 => [0.0, 0.0, -1.0],
        1 => add(HOUSE, [0.0, 0.0, 5.0]),
        2 => [FENCE[0] + 3.0, FENCE_Y, 2.2],
        3 => add(CAT, [0.0, 0.0, 1.5]),
        4 => s.girl.inside(),
        5 => s.grandpa.inside(),
        6 => s.dog.inside(),
        7 => s.sheep.inside(),
        8 => s.ball,
        i if i < FIRST_CLOUD => {
            let [x, y, _] = TREES[i - FIRST_TREE];
            [x, y, height(x, y) + 3.0]
        }
        i if i < FIRST_BIRD => add(CLOUDS[i - FIRST_CLOUD], [0.8 * s.t, 0.0, 0.0]),
        i if i < FIRST_FLOWER => bird_at(i - FIRST_BIRD, s.t),
        i => {
            let [x, y] = FLOWERS[i - FIRST_FLOWER].0;
            [x, y, 0.0]
        }
    }
}

fn resolutions() -> Vec<f64> {
    let mut res = vec![2.0, 0.3, 0.25, 0.13, 0.11, 0.13, 0.11, 0.1, 0.1];
    res.resize(FIRST_CLOUD, 0.5);
    res.resize(FIRST_BIRD, 1.0);
    res.resize(FIRST_FLOWER, 0.2);
    res.resize(PARTS, 0.12);
    res
}

// ---------------------------------------------------------- camera and light
fn camera(t: f64) -> Camera {
    let shot = |a: f64, b: f64, from: [V; 2], to: [V; 2], fov: f64| {
        let u = ease(t, a, b);
        Camera::look_at(mix(from[0], to[0], u), mix(from[1], to[1], u)).with_fov(fov)
    };
    let d = dog(t).place.at[0];
    let b = ball_at(t);
    match t {
        // The farm.
        t if t < 6.6 => shot(
            0.5,
            6.6,
            [[0.0, -92.0, 27.0], [-14.0, 10.0, 13.0]],
            [[-16.0, -52.0, 13.0], [-22.0, 4.0, 8.0]],
            40.0,
        ),
        // Girl and dog, the throw.
        t if t < 9.5 => shot(
            6.6,
            9.5,
            [[-9.0, -29.0, 8.5], [-15.5, 0.0, 6.5]],
            [[-6.0, -27.0, 8.0], [-13.5, 0.0, 6.5]],
            38.0,
        ),
        // Running along with the dog.
        t if t < 13.0 => {
            let x = d + 5.0;
            Camera::look_at([x + 5.0, -33.0, 9.0], [x, 0.0, 4.5]).with_fov(38.0)
        }
        // Dog and sheep.
        t if t < 16.6 => shot(
            13.0,
            16.6,
            [[17.0, -31.0, 7.5], [21.5, 0.0, 4.6]],
            [[19.0, -26.0, 6.5], [21.8, 0.0, 4.8]],
            38.0,
        ),
        // The sheep answers.
        t if t < 19.6 => shot(
            16.6,
            19.6,
            [[14.5, -13.0, 6.5], [26.0, 0.0, 6.2]],
            [[15.5, -11.0, 6.5], [26.0, 0.0, 6.4]],
            40.0,
        ),
        t if t < 21.95 => shot(
            19.6,
            21.9,
            [[17.0, -30.0, 6.5], [22.0, 0.0, 5.0]],
            [[14.0, -33.0, 7.0], [21.0, 0.0, 6.5]],
            38.0,
        ),
        // The ball flies.
        t if t < 24.3 => Camera::look_at([b[0] + 6.0, -46.0, 13.0], [b[0], 4.0, b[2] * 0.75 + 2.0])
            .with_fov(42.0),
        // The catch.
        t if t < PARTY => shot(
            24.3,
            PARTY,
            [[-20.0, -36.0, 10.0], [-28.0, 3.0, 10.5]],
            [[-22.0, -31.0, 9.0], [-27.0, 3.0, 9.0]],
            40.0,
        ),
        // Everybody dances.
        _ => shot(
            PARTY,
            LENGTH,
            [[-17.0, -34.0, 8.5], [-17.5, 0.0, 7.0]],
            [[-8.0, -88.0, 30.0], [-14.0, 10.0, 13.0]],
            40.0,
        ),
    }
}

fn lights(t: f64) -> Vec<Light> {
    let evening = if t >= PARTY {
        0.55 + 0.045 * (t - PARTY)
    } else {
        0.0
    };
    let sun = mix([0.5, 0.8, -1.0], [1.0, 0.75, -0.75], evening);
    vec![
        Light::ambient(0.36).with_color(mix([0.92, 1.0, 1.1], [1.0, 0.92, 0.98], evening)),
        Light::directional(sun, 0.85)
            .with_color(mix([1.0, 0.98, 0.92], [1.0, 0.76, 0.5], evening))
            .with_shadow(),
    ]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let out = args.next().unwrap_or_else(|| "film.mp4".into());
    let mut number = |default: f64| args.next().map_or(default, |s| s.parse().expect("seconds"));
    let (from, to) = (number(0.0), number(LENGTH));
    let fps = std::env::var("FILM_FPS").map_or(FPS, |s| s.parse().expect("FILM_FPS"));

    let frames = ((to - from) * fps).round() as usize;
    let times: Vec<f64> = (0..frames).map(|i| from + i as f64 / fps).collect();
    let poses: Vec<Pose> = times.iter().map(|&t| Pose::new(t)).collect();
    let hints = poses.clone();
    let options = VideoOptions {
        frames,
        fps,
        parts: PARTS,
        part_res: resolutions(),
        inside: Some(Inside::new(move |f| inside(f.part, &hints[f.index]))),
        style: Style {
            background: [0.62, 0.82, 0.96],
            colors: colors(),
            shadow_map: 4096,
            ..Style::default()
        },
        ..VideoOptions::default()
    };
    let field = |p: V, f: Frame| scene(p, f.part, &poses[f.index]);
    let camera = |f: Frame| camera(times[f.index]);
    let lights = |f: Frame| lights(times[f.index]);
    render_video(&field, &camera, &lights, &out, &options).unwrap();
}
