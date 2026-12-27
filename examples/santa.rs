//! A rabbi with a splendid white beard has a second job in December.
//! `cargo run --release --example santa 1|2 [out.mp4] [from] [to]` (seconds)
//!
//! Act 1 is at home (0 to 24 s), act 2 in the snow (24 to 45 s). They are
//! separate videos, since the scenery is meshed only once per video.
//!
//! Figures face +x, their left is +y.
mod shapes;

use shapes::*;
use std::f64::consts::{PI, TAU};
use xyzcadrs::raster::Style;
use xyzcadrs::video::Inside;
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

const FPS: f64 = 24.0;
/// Shot changes.
const DRESS: f64 = 6.0;
const MIRROR: f64 = 11.6;
const STREET: f64 = 24.0;
const MARKET: f64 = 30.0;
const CLOSE: f64 = 34.2;
const FINALE: f64 = 39.0;
const END: f64 = 45.0;

const FLOOR: u8 = 1;
const SKIN: u8 = 2;
const WHITE: u8 = 3;
const BLACK: u8 = 4;
const HAIR: u8 = 5;
const KIPPAH: u8 = 6;
const SILVER: u8 = 7;
const WALL: u8 = 8;
const DUSK: u8 = 9;
const WOOD: u8 = 10;
const VIOLET: u8 = 11;
const PAGE: u8 = 12;
const LEATHER: u8 = 13;
const CHEEK: u8 = 14;
const RED: u8 = 15;
const GREEN: u8 = 16;
const TROUSERS: u8 = 17;
const FUR: u8 = 18;
const GOLD: u8 = 19;
const SNOW: u8 = 20;
const GLOW: u8 = 21;
const SACK: u8 = 22;
const BRICK: u8 = 23;
const PLASTER: u8 = 24;
const BLUE: u8 = 25;
const LIP: u8 = 26;

fn colors() -> Vec<(u8, V)> {
    vec![
        (FLOOR, [0.66, 0.48, 0.33]),
        (SKIN, [0.97, 0.78, 0.66]),
        (WHITE, [0.97, 0.97, 0.98]),
        (BLACK, [0.09, 0.09, 0.10]),
        (HAIR, [0.95, 0.95, 0.96]),
        (KIPPAH, [0.13, 0.16, 0.30]),
        (SILVER, [0.80, 0.81, 0.86]),
        (WALL, [0.80, 0.72, 0.56]),
        (DUSK, [0.24, 0.32, 0.55]),
        (WOOD, [0.45, 0.28, 0.16]),
        (VIOLET, [0.36, 0.24, 0.55]),
        (PAGE, [0.98, 0.96, 0.89]),
        (LEATHER, [0.45, 0.16, 0.14]),
        (CHEEK, [0.96, 0.60, 0.54]),
        (RED, [0.80, 0.09, 0.10]),
        (GREEN, [0.10, 0.38, 0.22]),
        (TROUSERS, [0.17, 0.18, 0.22]),
        (FUR, [0.99, 0.98, 0.96]),
        (GOLD, [0.95, 0.74, 0.25]),
        (SNOW, [0.93, 0.95, 1.0]),
        (GLOW, [1.0, 0.88, 0.45]),
        (SACK, [0.62, 0.45, 0.27]),
        (BRICK, [0.62, 0.33, 0.26]),
        (PLASTER, [0.78, 0.68, 0.52]),
        (BLUE, [0.18, 0.42, 0.72]),
        (LIP, [0.80, 0.36, 0.34]),
    ]
}

// ------------------------------------------------------------------- acting
const HEAD: V = [0.1, 0.0, 12.95];
const LOCK: usize = 44;

#[derive(Clone, Copy)]
struct Pose {
    t: f64,
    at: V,
    heading: f64,
    nod: f64,
    turn: f64,
    /// Right and left arm.
    arms: [Arm; 2],
    /// Height of the coat and the hat above where they belong.
    coat: Option<f64>,
    hat: Option<f64>,
    /// Sidelocks in head coordinates.
    locks: [[V; LOCK]; 2],
    brow: f64,
    eyes: [f64; 2],
    mouth: f64,
    /// Laughing belly.
    belly: f64,
    /// Feet, relative to standing.
    feet: [V; 2],
    red_trousers: bool,
}

/// Springs back out from behind the ear at `t0`: 1 tucked, 0 hanging.
fn boing(t: f64, t0: f64) -> f64 {
    let s = (t - t0).max(0.0);
    (-9.0 * s).exp() * (17.0 * s).cos()
}

/// Sidelock from the temple: hanging in curls or tucked behind the ear.
fn sidelock(side: f64, tucked: f64, swing: f64, lean: f64) -> [V; LOCK] {
    let behind = [
        [0.45, 1.70, 0.40],
        [0.05, 1.96, 0.62],
        [-0.45, 1.86, 0.35],
        [-0.85, 1.50, -0.45],
        [-1.05, 1.15, -1.30],
        [-1.05, 0.95, -2.10],
    ];
    std::array::from_fn(|i| {
        let u = i as f64 / (LOCK - 1) as f64;
        let w = u * 5.0;
        let k = (w as usize).min(4);
        let back = mix(behind[k], behind[k + 1], w - k as f64);
        let long = 4.1 * (1.0 - 0.2 * tucked.min(0.0));
        let front = [
            // Hangs straight down also when he nods, in front of the shoulder.
            0.55 + (1.4 - 4.0 * lean) * u + 0.9 * swing * u * u,
            1.72 + 0.42 * (PI * u).sin() + 0.3 * swing * u,
            0.40 - long * u,
        ];
        // The root follows first, the tip last.
        let v = if tucked > 0.0 {
            ease(tucked * 1.5 - 0.5 * u, 0.0, 1.0)
        } else {
            tucked * 0.25
        };
        let c = mix(front, back, v);
        let r = (0.21 - 0.12 * v.max(0.0)) * ease(u, 0.0, 0.14);
        let a = TAU * 5.0 * u;
        [c[0] + r * a.cos(), side * (c[1] + 0.8 * r * a.sin()), c[2]]
    })
}

impl Pose {
    fn new(t: f64) -> Self {
        let sides = [-1.0, 1.0];
        let walk = (STREET..MARKET).contains(&t);
        let phase = 4.2 * (t - STREET);
        let at = if walk {
            [
                0.0,
                -34.0 + 4.6 * (t - STREET),
                0.10 * (2.0 * phase).cos().abs(),
            ]
        } else if t >= MARKET {
            [0.0, -1.6, 0.0]
        } else {
            [0.0; 3]
        };

        // Sidelocks: left, right, the left one escapes, once more.
        let tuck = |a: f64| ease(t, a + 0.7, a + 1.5);
        let left = if t < 16.8 {
            tuck(12.2)
        } else if t < 18.0 {
            boing(t, 16.8)
        } else if t < 35.0 {
            tuck(17.6)
        } else {
            boing(t, 35.0)
        };
        let right = tuck(14.2);
        let swing = |t0: f64| {
            let s = (t - t0).max(0.0);
            if s > 0.0 {
                0.9 * (-2.2 * s).exp() * (9.0 * s).sin()
            } else {
                0.0
            }
        };
        let idle = 0.05 * (1.7 * t).sin();

        // Head: reads, looks up at the clock, checks each side in the mirror.
        let stuck = during(t, 8.4, 8.6, 9.5, 9.7);
        let nod = -0.30 * (1.0 - ease(t, 3.7, 4.1)) + 0.16 * during(t, 3.9, 4.3, 5.8, 6.0)
            - 0.10 * during(t, 31.0, 31.2, 33.4, 33.8) * (13.0 * t).sin().abs()
            - 0.16 * during(t, 33.6, 34.0, 38.4, 39.0);
        let turn = -0.42 * during(t, 12.0, 12.5, 13.8, 14.3)
            + 0.42 * during(t, 14.1, 14.6, 15.8, 16.2)
            - 0.34 * during(t, 16.95, 17.15, 18.9, 19.3)
            + 0.22 * during(t, 21.6, 21.9, 23.0, 23.4)
            + 0.30 * during(t, 32.9, 33.5, 36.0, 36.8)
            - 0.25 * during(t, 36.6, 37.0, 38.6, 39.0);

        // Pressed to the head by the coat.
        let squeeze = 0.35 * during(t, DRESS, DRESS + 0.01, 9.75, 10.05);
        let locks = [
            sidelock(-1.0, right, idle, nod + 0.5 * turn + squeeze),
            sidelock(
                1.0,
                left,
                idle + swing(16.8) + swing(35.0),
                nod - 0.5 * turn + squeeze,
            ),
        ];

        let coat = (t >= DRESS).then(|| {
            let slide = 8.2 - 3.9 * ease(t, 6.3, 8.4) - 4.3 * ease(t, 9.65, 10.05);
            slide + stuck * 0.35 * (15.0 * t).sin()
        });
        let hat = (t >= 19.4).then(|| 3.6 * (1.0 - ease(t, 19.9, 21.0)));

        let to_head = |h: V| add(HEAD, yaw(pitch(h, nod), turn));
        let laugh = during(t, 31.0, 31.2, 33.0, 33.4);
        let arms = [0, 1].map(|i| {
            let s = sides[i];
            let shoulder = [0.0, 1.75 * s, 10.0 + 0.06 * laugh * (26.0 * t).sin()];
            let rest = [0.9, 3.0 * s, 5.9];
            let mut target = rest;
            let mut pole = [-0.5, s, -0.4];
            let mut palm = [0.0, -s, 0.0];
            let mut curl = 0.35;
            let mut index = 0.35;
            if t < DRESS {
                // Holding the book.
                target = [2.0, 1.25 * s, 8.75];
                palm = [0.1, -0.7 * s, 0.7];
                pole = [-0.4, s, -0.7];
                curl = 0.3;
                index = 0.3;
            } else if t < MIRROR {
                let up = 1.0 - ease(t, 10.2, 11.1);
                let flail = stuck * (12.0 * t + 1.6 * s).sin();
                let high = [0.2 + 0.25 * flail, s * (1.85 + 0.2 * flail), 16.0];
                target = mix(rest, high, up);
                pole = mix([-0.5, s, -0.4], [-0.2, s, 0.0], up);
                curl *= 1.0 - 0.8 * up;
                index = curl;
            } else if t < STREET {
                target = [1.6, 3.0 * s, 7.2];
                pole = [-0.2, s, -0.7];
                let starts: &[f64] = if i == 1 { &[12.2, 17.6] } else { &[14.2] };
                for a in starts {
                    let hold = during(t, *a, a + 0.65, a + 1.55, a + 2.0);
                    let point = to_head(locks[i][16]);
                    let near = add(point, [0.75, 0.75 * s, -1.35]);
                    target = mix(target, near, hold);
                    curl += 0.35 * hold;
                }
                let hold = during(t, 19.2, 19.8, 21.1, 21.7);
                let brim = to_head([0.5, 2.0 * s, 0.9 + hat.unwrap_or(3.6)]);
                target = mix(target, add(brim, [0.2, 0.55 * s, -1.5]), hold);
                // Contented: strokes the beard.
                if i == 0 {
                    let u = during(t, 21.7, 22.2, 23.7, 24.2);
                    let z = 10.2 + 0.55 * (4.5 * t).sin();
                    target = mix(target, [2.9, -1.35, z - 0.4], u);
                    palm = mix(palm, [-0.7, 0.6, 0.0], u);
                }
                index = curl;
            } else if walk {
                if i == 0 {
                    target = [1.5, -1.9, 9.9];
                    pole = [0.3, -1.0, -0.8];
                    palm = [-0.4, 0.5, 0.3];
                    (curl, index) = (0.8, 0.8);
                } else {
                    target = [0.5 + 1.9 * phase.sin(), 2.9, 6.3 + 0.3 * phase.sin()];
                }
            } else {
                // Hands on the laughing belly.
                let belly = during(t, 30.6, 31.0, 33.4, 34.0);
                let z = 7.9 + 0.12 * laugh * (26.0 * t).sin();
                target = mix(target, [2.55, 1.75 * s, z], belly);
                palm = mix(palm, [-0.8, -0.5 * s, 0.1], belly);
                if i == 0 {
                    // "Psst!"
                    let u = during(t, 36.6, 37.1, 38.5, 39.2);
                    target = mix(target, [2.95, -0.75, 10.35], u);
                    palm = mix(palm, [-1.0, 0.3, 0.0], u);
                    pole = mix(pole, [0.0, -1.0, -1.0], u);
                    curl += 0.45 * u;
                    index -= 0.33 * u;
                } else {
                    let u = ease(t, 39.4, 40.1);
                    let wave = 0.7 * (8.0 * t).sin();
                    target = mix(target, [1.3, 3.7 + wave, 13.2], u);
                    palm = mix(palm, [1.0, 0.0, 0.1], u);
                    curl *= 1.0 - 0.8 * u;
                    index = curl;
                }
            }
            let mut arm = Arm::reach(shoulder, target, pole, palm, curl);
            arm.index = index;
            arm.thumb = s;
            arm
        });

        let blink = 1.0 - during(t % 3.3, 0.0, 0.05, 0.10, 0.16);
        // Winks with the left eye.
        let wink = 1.0 - during(t, 22.3, 22.42, 22.8, 22.95) - during(t, 37.6, 37.75, 38.2, 38.35);
        let happy = 1.0 - 0.75 * laugh;
        Pose {
            t,
            at,
            heading: if walk {
                PI / 2.0
            } else {
                0.25 * during(t, 33.0, 33.6, 35.6, 36.4)
            } + stuck * 0.13 * (13.0 * t).sin(),
            nod,
            turn,
            arms,
            coat,
            hat,
            locks,
            brow: 0.26 * during(t, 3.8, 3.95, 5.8, 6.0)
                + 0.24 * during(t, 16.85, 16.95, 17.8, 18.2)
                + 0.26 * during(t, 35.05, 35.15, 36.6, 37.0),
            eyes: [blink.min(happy), blink.min(happy).min(wink)],
            mouth: 0.75 * during(t, 3.9, 4.0, 5.6, 5.9)
                + 0.6 * during(t, 16.9, 17.0, 17.5, 17.9)
                + laugh * (0.65 + 0.35 * (13.0 * t).sin())
                + 0.7 * during(t, 35.1, 35.2, 36.2, 36.6)
                + 0.5 * ease(t, 39.6, 40.0),
            belly: laugh * 0.14 * (26.0 * t).sin(),
            feet: [0.0, PI].map(|p| {
                if walk {
                    let a = phase + p;
                    [1.15 * a.sin(), 0.0, 0.75 * a.cos().max(0.0)]
                } else {
                    [0.0; 3]
                }
            }),
            red_trousers: t >= DRESS,
        }
    }

    fn local(&self, p: V) -> V {
        yaw(sub(p, self.at), -self.heading)
    }
    fn world(&self, q: V) -> V {
        add(self.at, yaw(q, self.heading))
    }
    fn head_local(&self, q: V) -> V {
        pitch(yaw(sub(q, HEAD), -self.turn), -self.nod)
    }
    fn head_world(&self, h: V) -> V {
        add(HEAD, yaw(pitch(h, self.nod), self.turn))
    }
}

// ------------------------------------------------------------------ the man
fn body(p: V, s: &Pose) -> u8 {
    let mut b = Blend::new();
    let cloth = if s.red_trousers { RED } else { TROUSERS };
    for (y, foot) in [-0.85, 0.85].into_iter().zip(s.feet) {
        let ankle = add([0.0, y, 0.9], foot);
        let knee = [0.55 * foot[0] + 0.5 * foot[2], y, 3.1 + 0.3 * foot[2]];
        b.put(limb(p, [0.0, y, 5.4], knee, 0.95, 0.80), cloth, 0.2);
        b.put(limb(p, knee, ankle, 0.80, 0.62), cloth, 0.1);
        let shoe = pitch(sub(p, ankle), 0.45 * foot[2]);
        b.put(
            egg(shoe, [0.45, 0.0, -0.42], [1.25, 0.70, 0.58]),
            BLACK,
            0.05,
        );
        if s.red_trousers {
            b.put(
                limb(p, ankle, mix(ankle, knee, 0.55), 0.74, 0.88),
                BLACK,
                0.08,
            );
        }
    }
    b.put(egg(p, [0.0, 0.0, 6.2], [1.35, 1.65, 1.5]), cloth, 0.3);
    let chest = limb(p, [0.05, 0.0, 6.8], [0.0, 0.0, 9.3], 1.6, 1.5);
    b.put(chest, WHITE, 0.3);
    b.put(
        limb(p, [0.0, -1.5, 10.0], [0.0, 1.5, 10.0], 0.75, 0.75),
        WHITE,
        0.7,
    );
    // Black waistcoat, open at the front.
    let opening = p[0] > 0.0 && p[1].abs() < 0.10 + 0.24 * (p[2] - 7.0).max(0.0);
    if chest - 0.06 < 0.0 && !opening && p[2] < 9.9 && p[2] > 5.9 && b.d > -0.12 {
        b.d = b.d.min(chest - 0.06);
        b.m = TROUSERS;
    }
    b.put(
        limb(p, [0.0, 0.0, 10.4], [0.05, 0.0, 11.8], 0.65, 0.62),
        SKIN,
        0.2,
    );
    b.material()
}

fn head(p: V, s: &Pose) -> u8 {
    let h = s.head_local(p);
    if len(h) > 6.5 {
        return 0;
    }
    let mut b = Blend::new();
    b.put(ball(h, [0.0; 3], 1.7), SKIN, 0.1);
    b.put(ball(h, [1.76, 0.0, -0.10], 0.32), SKIN, 0.15);
    for (y, open) in [-1.0, 1.0].into_iter().zip(s.eyes) {
        let tall = (0.30 * open).max(0.05);
        b.put(
            egg(h, [1.52, 0.56 * y, 0.22], [0.22, 0.2, tall]),
            BLACK,
            0.02,
        );
        if open > 0.6 {
            b.put(ball(h, [1.72, 0.5 * y, 0.34], 0.09), WHITE, 0.01);
        }
        // Bushy brows.
        let (a, c) = (0.72 + s.brow, 0.66 + 0.7 * s.brow);
        let brow = limb(h, [1.60, 0.24 * y, a], [1.38, 0.95 * y, c], 0.15, 0.11);
        b.put(brow, HAIR, 0.03);
        b.put(ball(h, [1.30, 0.95 * y, -0.25], 0.34), CHEEK, 0.05);
        b.put(
            egg(h, [-0.05, 1.72 * y, 0.0], [0.36, 0.22, 0.48]),
            SKIN,
            0.05,
        );
        // Round spectacles.
        let r = h[1] - 0.60 * y;
        let x = h[0] - 1.80 + 0.35 * r * y;
        let ring = (r.hypot(h[2] - 0.18) - 0.43).hypot(x) - 0.05;
        b.put(ring, GOLD, 0.0);
        let temple = [[1.62, 1.02 * y, 0.25], [0.0, 1.80 * y, 0.35]];
        b.put(limb(h, temple[0], temple[1], 0.05, 0.05), GOLD, 0.0);
    }
    b.put(
        limb(h, [1.85, -0.17, 0.25], [1.85, 0.17, 0.25], 0.05, 0.05),
        GOLD,
        0.0,
    );
    b.put(ball(h, [-0.10, 0.0, 0.18], 1.72), HAIR, 0.03);
    // The beard: thick, long and wavy.
    let waves = 0.06 * (5.0 * h[1] + 1.5 * (1.6 * h[2]).sin()).sin() * (2.3 * h[2]).cos();
    let mut beard = egg(h, [0.62, 0.0, -1.05], [1.22, 1.55, 1.05]);
    let chin = limb(h, [0.85, 0.0, -1.5], [1.75, 0.0, -3.7], 1.38, 0.42);
    let k = 0.4;
    let m = (k - (beard - chin).abs()).max(0.0) / k;
    beard = beard.min(chin) - m * m * k / 4.0 + waves;
    b.put(beard, HAIR, 0.08);
    // Mouth, open when he speaks, below the moustache.
    let open = 0.11 + 0.20 * s.mouth;
    b.put(
        egg(
            h,
            [1.95, 0.0, -0.86 - 0.6 * open],
            [0.34, 0.32 + 0.5 * open, open],
        ),
        LIP,
        0.0,
    );
    for y in [-1.0, 1.0] {
        let curl = [
            [1.84, 0.12 * y, -0.46],
            [1.70, 0.72 * y, -0.66],
            [1.55, 1.10 * y, -0.50],
        ];
        b.put(limb(h, curl[0], curl[1], 0.21, 0.18), HAIR, 0.05);
        b.put(limb(h, curl[1], curl[2], 0.18, 0.07), HAIR, 0.05);
    }
    for (side, lock) in [-1.0, 1.0].into_iter().zip(&s.locks) {
        if h[1] * side > 0.3 {
            for (i, w) in lock.windows(2).enumerate() {
                let r = 0.165 - 0.0016 * i as f64;
                b.put(limb(h, w[0], w[1], r, r), HAIR, 0.02);
            }
        }
    }
    let cap = dot(h, unit([-0.36, 0.0, 0.93]));
    if cap > 1.18 {
        let m = if cap < 1.29 { SILVER } else { KIPPAH };
        b.put(ball(h, [-0.05, 0.0, 0.1], 1.86), m, 0.0);
    }
    b.material()
}

fn arm(p: V, a: &Arm) -> u8 {
    let mut b = Blend::new();
    b.put(limb(p, a.shoulder, a.elbow, 0.80, 0.60), WHITE, 0.1);
    b.put(limb(p, a.elbow, a.wrist, 0.60, 0.42), WHITE, 0.1);
    a.put_hand(&mut b, p, SKIN);
    b.material()
}

/// Upright fur ring.
fn ring(p: V, z: f64, radius: f64, thick: f64) -> f64 {
    let fluff = 0.035 * (7.0 * p[1].atan2(p[0])).sin() * (6.0 * p[2]).cos();
    (p[0].hypot(p[1]) - radius).hypot(p[2] - z) - thick + fluff
}

/// The red coat around the arms `arms`; `bulge` is the height of something
/// stuck in it.
fn coat_shape(p: V, arms: &[Arm; 2], belly: f64, bulge: Option<f64>) -> Blend {
    let mut b = Blend::new();
    let fat = bulge.map_or(0.0, |z| 0.92 * (-((p[2] - z) / 3.1).powi(4)).exp());
    let trunk = limb(p, [0.0, 0.0, 6.4], [0.0, 0.0, 9.3], 2.0, 1.72);
    b.put(trunk - fat, RED, 0.0);
    let round = add([0.55, 0.0, 7.55], [0.5 * belly, 0.0, belly]);
    b.put(egg(p, round, [1.95, 2.1, 1.75]) - fat, RED, 0.5);
    // Skirt with soft folds.
    let flare = 2.0 + 0.16 * (6.4 - p[2]).max(0.0);
    let folds = 0.09 * (9.0 * p[1].atan2(p[0])).cos() * ease(6.4 - p[2], 0.0, 2.0);
    let skirt = (p[0].hypot(p[1]) - flare - folds)
        .max(4.1 - p[2])
        .max(p[2] - 6.6);
    b.put(skirt, RED, 0.3);
    b.put(
        limb(p, [0.0, -1.5, 9.9], [0.0, 1.5, 9.9], 0.98, 0.98),
        RED,
        0.6,
    );
    let shell = b.d;
    if p[0] > 0.0 && p[1].abs() < 0.34 && p[2] < 10.6 {
        b.put(shell - 0.13, FUR, 0.0);
    }
    if (6.45..7.05).contains(&p[2]) {
        b.put(shell - 0.17, BLACK, 0.0);
    }
    let buckle = [p[1].abs(), (p[2] - 6.75).abs()];
    if p[0] > 0.0 && buckle[0] < 0.62 && buckle[1] < 0.48 {
        let hole = buckle[0] < 0.36 && buckle[1] < 0.24;
        b.put(
            shell - if hole { 0.15 } else { 0.26 },
            if hole { BLACK } else { GOLD },
            0.0,
        );
    }
    b.put(ring(p, 4.15, 2.34, 0.36), FUR, 0.0);
    b.put(ring(p, 10.75, 0.95, 0.42), FUR, 0.0);
    let wide = if bulge.is_some() { 0.22 } else { 0.0 };
    for a in arms {
        b.put(
            limb(p, a.shoulder, a.elbow, 0.98 + wide, 0.80 + wide),
            RED,
            0.15,
        );
        b.put(
            limb(p, a.elbow, a.wrist, 0.80 + wide, 0.66 + wide),
            RED,
            0.1,
        );
        let cuff = mix(a.elbow, a.wrist, 0.93);
        let q = sub(p, cuff);
        let along = dot(q, a.axes[0]);
        let out = len(sub(q, mul(a.axes[0], along)));
        b.put((out - 0.55 - wide).max(0.0).hypot(along) - 0.33, FUR, 0.0);
    }
    b
}

fn coat(p: V, s: &Pose) -> u8 {
    let Some(up) = s.coat else { return 0 };
    let q = sub(p, [0.0, 0.0, up]);
    let bulge = (up > 0.3).then_some(HEAD[2] - 1.5 - up);
    coat_shape(q, &s.arms, s.belly, bulge).material()
}

/// Pointed hat in head coordinates, the tip hangs to his left.
fn hat_shape(h: V, wobble: f64) -> u8 {
    let mut b = Blend::new();
    let tilted = [h[0], h[1], h[2] - 0.14 * h[0]];
    let line = [
        ([-0.10, 0.0, 1.05], 1.66),
        ([-0.25, 0.10, 2.10], 1.20),
        ([-0.45, 0.60, 3.00], 0.72),
        ([-0.50, 1.40, 3.15], 0.45),
        ([-0.45, 2.15 + 0.2 * wobble, 2.60], 0.28),
        ([-0.40, 2.45 + 0.4 * wobble, 1.95], 0.20),
    ];
    for w in line.windows(2) {
        b.put(limb(h, w[0].0, w[1].0, w[0].1, w[1].1), RED, 0.35);
    }
    // Only the part above the brim.
    b.d = b.d.max(0.95 - tilted[2]);
    b.put(ring(tilted, 1.0, 1.60, 0.36), FUR, 0.0);
    let fluff = 0.04 * (9.0 * h[0]).sin() * (9.0 * h[2]).sin();
    b.put(ball(h, line[5].0, 0.48) + fluff, FUR, 0.0);
    b.material()
}

fn hat(p: V, s: &Pose) -> u8 {
    let Some(up) = s.hat else { return 0 };
    let wobble = (3.0 * s.t).sin() * 0.3 + 3.0 * s.belly;
    hat_shape(sub(s.head_local(p), [0.0, 0.0, up]), wobble)
}

fn book(p: V) -> u8 {
    let q = pitch(sub(p, [3.0, 0.0, 9.35]), -0.55);
    let l = roll([q[0], q[1].abs(), q[2]], -0.22);
    let y = l[1] - 0.95;
    let mut b = Blend::new();
    b.put(
        cuboid([l[0], y, l[2] + 0.1], [1.25, 1.0, 0.06], 0.02),
        LEATHER,
        0.0,
    );
    b.put(
        cuboid([l[0], y, l[2] - 0.03], [1.15, 0.9, 0.14], 0.02),
        PAGE,
        0.0,
    );
    b.material()
}

// ------------------------------------------------------------------ at home
fn room([x, y, z]: V) -> u8 {
    if z < 0.0 {
        let inside = z > -0.8 && x > -8.0 && x < 16.0 && y.abs() < 22.0;
        let gap = (y / 1.6).rem_euclid(1.0) < 0.03;
        return u8::from(inside && !(gap && z > -0.08)) * FLOOR;
    }
    if !(-8.0..-6.4).contains(&x) || y.abs() > 22.0 || z > 26.0 {
        return 0;
    }
    // Clock: five to five.
    let c = [y - 0.2, z - 18.1];
    let r = c[0].hypot(c[1]);
    if r < 1.35 && x < -6.6 {
        let hand = |turn: f64, long: f64| {
            let (s, k) = (TAU * turn).sin_cos();
            let along = c[0] * s + c[1] * k;
            along > -0.15 && along < long && (c[0] * k - c[1] * s).abs() < 0.07
        };
        let tick = (r - 1.0).abs() < 0.08 && {
            let a = c[0].atan2(c[1]) / TAU * 12.0;
            (a - a.round()).abs() < 0.14
        };
        return match r {
            _ if r > 1.18 => WOOD,
            _ if x > -6.72 && !(hand(4.92 / 12.0, 0.6) || hand(55.0 / 60.0, 0.95) || tick) => 0,
            _ if x > -6.72 => BLACK,
            _ => PAGE,
        };
    }
    if x < -7.0 {
        let (wy, wz) = ((y - 8.2).abs(), (z - 13.2).abs());
        let bar = wy < 0.14 || (z - 14.4).abs() < 0.14;
        // A candle-lit house across the street and stars.
        return match () {
            _ if wy < 2.8 && wz < 3.6 && !bar => u8::from(x < -7.5) * DUSK,
            _ if wy < 3.2 && wz < 4.0 => WHITE,
            _ if z < 0.8 => WOOD,
            _ => WALL,
        };
    }
    0
}

fn shelf([x, y, z]: V) -> u8 {
    let (y, z) = (y + 8.6, z - 6.2);
    if !(-7.05..-5.2).contains(&x) || y.abs() > 5.2 || !(0.0..11.9).contains(&z) {
        return 0;
    }
    let level = z.rem_euclid(3.85);
    if y.abs() > 4.95 || level < 0.28 || x < -6.9 {
        return WOOD;
    }
    let row = (z / 3.85).floor();
    let i = (y / 0.62).floor();
    let height = 2.35 + 0.45 * (i * 2.3 + row).sin();
    let gap = (y / 0.62).rem_euclid(1.0);
    if level < height && gap > 0.06 && x < -5.6 {
        return match (i + 20.0 + 2.0 * row) as i64 % 5 {
            _ if (level - 1.7).abs() < 0.1 => GOLD,
            0 => LEATHER,
            1 => VIOLET,
            2 => GREEN,
            3 => KIPPAH,
            _ => BRICK,
        };
    }
    0
}

const STAND: V = [-3.2, 6.2, 0.0];

/// Coat stand; until he gets dressed the costume waits there.
fn stand(p: V, s: &Pose, arms: &[Arm; 2]) -> u8 {
    let q = sub(p, STAND);
    let mut b = Blend::new();
    b.put(
        limb(q, [0.0, 0.0, 0.2], [0.0, 0.0, 13.6], 0.22, 0.2),
        WOOD,
        0.0,
    );
    b.put(ball(q, [0.0, 0.0, 13.7], 0.38), WOOD, 0.0);
    for a in [0.0, TAU / 3.0, 2.0 * TAU / 3.0] {
        let (sn, c) = a.sin_cos();
        b.put(
            limb(q, [0.0, 0.0, 1.3], [1.7 * c, 1.7 * sn, 0.2], 0.18, 0.2),
            WOOD,
            0.05,
        );
        let tip = [1.0 * c, 1.0 * sn, 13.0];
        b.put(limb(q, [0.0, 0.0, 12.2], tip, 0.14, 0.17), WOOD, 0.05);
    }
    if s.t < DRESS {
        let c = coat_shape(sub(q, [0.0, 0.0, 1.0]), arms, 0.0, None);
        if c.d < b.d {
            b = c;
        }
        let h = sub(q, [0.0, 0.0, 12.6]);
        if hat_shape(h, 0.0) != 0 {
            return hat_shape(h, 0.0);
        }
    }
    b.material()
}

/// Frame of the mirror through which the camera looks.
fn mirror(p: V, s: &Pose) -> u8 {
    if !(MIRROR..STREET).contains(&s.t) {
        return 0;
    }
    let q = sub(p, MIRROR_AT);
    let (y, z) = (q[1].abs() - 1.98, q[2].abs() - 1.08);
    let edge = y.max(0.0).hypot(z.max(0.0)) + y.max(z).min(0.0);
    let bead = 0.02 * (14.0 * q[1]).cos() * (14.0 * q[2]).cos();
    let d = (edge - 0.13).hypot(q[0]) - 0.15 + bead;
    u8::from(d < 0.0) * GOLD
}
const MIRROR_AT: V = [9.0, 0.0, 13.0];

// ---------------------------------------------------------------- in the snow
fn hill(x: f64, y: f64) -> f64 {
    let path = ease(x.abs(), 1.8, 4.5);
    0.16 * path * (1.2 + (0.7 * x + 0.3 * y).sin() + (0.9 * y - 0.4 * x).cos())
}

/// Snowy ground and a row of houses.
fn street([x, y, z]: V) -> u8 {
    if y.abs() > 62.0 || !(-24.0..22.0).contains(&x) || z < -1.0 {
        return 0;
    }
    if z < hill(x, y) {
        return SNOW;
    }
    let i = (y / 11.0).floor();
    let v = y - (i + 0.5) * 11.0;
    let pick = (i * 7.0 + 40.0) as i64;
    let front = -13.0 - 0.8 * (1.7 * i).sin();
    let tall = 12.0 + 2.2 * (2.1 * i).sin();
    let half = 5.0;
    if x > front + 0.7 || x < -23.0 || v.abs() > 5.5 {
        return 0;
    }
    // Gable towards the street, thick snow on the roof.
    let roof = tall + 1.15 * (half - v.abs());
    if z > roof - 0.3 {
        let icicle = 0.35 * (4.0 * v).sin().abs();
        return u8::from(z < roof + 0.75 && z > roof - icicle) * SNOW;
    }
    if v.abs() > half || x > front + 0.15 {
        // Window sills with snow.
        let sill = (v.abs() - 2.4).abs() < 1.2 && (z.rem_euclid(5.2) - 2.6).abs() < 0.16;
        return u8::from(sill && z < tall && x > front && x < front + 0.5) * SNOW;
    }
    let depth = front - x;
    let w = [(v.abs() - 2.4).abs(), (z.rem_euclid(5.2) - 3.9).abs()];
    if z < tall && w[0] < 1.1 && w[1] < 1.15 {
        let bar = w[0] < 0.09 || w[1] < 0.09;
        return if bar || w[0] > 0.95 || w[1] > 1.0 {
            WHITE
        } else {
            u8::from(depth > 0.1) * GLOW
        };
    }
    if v.abs() < 1.0 && z < 4.4 {
        return u8::from(depth > 0.1) * if pick % 2 == 0 { GREEN } else { WOOD };
    }
    match pick.rem_euclid(3) {
        0 => PLASTER,
        1 => BRICK,
        _ => SACK,
    }
}

const TREE: V = [-6.0, 7.2, 0.0];

/// Christmas tree with snow, baubles, lights and a star.
fn tree(p: V) -> u8 {
    let q = sub(p, TREE);
    let r = q[0].hypot(q[1]);
    if r > 6.5 || q[2] > 21.0 || q[2] < -0.5 {
        return 0;
    }
    if q[2] < 2.4 && r < 0.6 {
        return WOOD;
    }
    // Star on top.
    let s = [q[1], q[2] - 18.9];
    let a = s[0].atan2(s[1]);
    let edge = 0.62 + 0.42 * (5.0 * a).cos();
    if s[0].hypot(s[1]) < edge && q[0].abs() < 0.24 {
        return GOLD;
    }
    let mut b = Blend::new();
    let angle = q[1].atan2(q[0]);
    for k in 0..5_i32 {
        let f = f64::from(k);
        let (z0, high, wide) = (1.7 + 3.0 * f, 5.0, 5.3 - 0.95 * f);
        let u = ((q[2] - z0) / high).clamp(0.0, 1.0);
        let jag = 1.0 + 0.10 * (11.0 * angle + 2.0 * f).sin();
        let d = (r - wide * jag * (1.0 - u)) * 0.62;
        let d = d.max(z0 + 0.25 * (r / wide) * (11.0 * angle).cos() - q[2]);
        b.put(
            d,
            if u < 0.14 && r > 0.72 * wide {
                SNOW
            } else {
                GREEN
            },
            0.0,
        );
        // Baubles and candles along the edge of each tier.
        let n = 11.0 - 1.4 * f;
        let n = n.round();
        let i = (angle / TAU * n - 0.5 * f).round();
        let (sn, c) = (TAU * (i + 0.5 * f) / n).sin_cos();
        let at = [0.80 * wide * c, 0.80 * wide * sn, z0 + 0.95];
        let m = [RED, GLOW, GOLD, BLUE][(i as i32 + k).rem_euclid(4) as usize];
        b.put(ball(q, at, if m == GLOW { 0.30 } else { 0.42 }), m, 0.0);
    }
    b.material()
}

const LAMP: V = [-4.6, -7.2, 0.0];

fn lamp(p: V) -> u8 {
    let q = sub(p, LAMP);
    if q[0].hypot(q[1]) > 2.0 {
        return 0;
    }
    let mut b = Blend::new();
    b.put(
        limb(q, [0.0, 0.0, -0.3], [0.0, 0.0, 11.0], 0.32, 0.18),
        BLACK,
        0.0,
    );
    b.put(
        limb(q, [0.0, 0.0, 0.0], [0.0, 0.0, 0.9], 0.6, 0.4),
        BLACK,
        0.1,
    );
    b.put(ball(q, [0.0, 0.0, 12.0], 0.95), GLOW, 0.0);
    b.put(egg(q, [0.0, 0.0, 12.85], [1.0, 1.0, 0.42]), SNOW, 0.0);
    // Bow and garland.
    let turn = [0.34 * (3.0 * q[2]).cos(), 0.34 * (3.0 * q[2]).sin(), q[2]];
    if (3.0..10.5).contains(&q[2]) {
        b.put(0.7 * ball(q, turn, 0.17), GREEN, 0.0);
    }
    for y in [-1.0, 1.0] {
        b.put(egg(q, [0.35, 0.5 * y, 10.4], [0.25, 0.5, 0.34]), RED, 0.05);
    }
    b.material()
}

/// Presents next to the tree, touching each other.
fn presents(p: V) -> u8 {
    let boxes: [(V, V, u8, u8); 4] = [
        ([-1.4, 6.2, 1.0], [1.1, 1.3, 1.05], BLUE, GOLD),
        ([-1.2, 8.7, 0.8], [1.0, 1.25, 0.85], RED, WHITE),
        ([-1.4, 6.7, 2.7], [0.8, 0.8, 0.7], VIOLET, GOLD),
        ([-0.6, 11.0, 1.2], [1.2, 1.1, 1.25], GREEN, RED),
    ];
    let mut b = Blend::new();
    for (c, half, paper, band) in boxes {
        let q = sub(p, c);
        let d = cuboid(q, half, 0.06);
        let on = q[1].abs() < 0.17 || (q[0].abs() < 0.17 && q[2] > 0.0);
        b.put(
            if on { d - 0.05 } else { d },
            if on { band } else { paper },
            0.0,
        );
        for y in [-1.0, 1.0] {
            let bow = egg(q, [0.0, 0.32 * y, half[2] + 0.18], [0.16, 0.36, 0.24]);
            b.put(bow, band, 0.03);
        }
    }
    b.material()
}

fn sack(p: V, s: &Pose) -> u8 {
    let mut b = Blend::new();
    let lump = |q: V| 0.10 * (2.6 * q[0]).sin() * (2.3 * q[1]).cos() * (2.1 * q[2]).sin();
    if s.t < MARKET {
        // Over the right shoulder, held with the hand.
        let q = s.local(p);
        let hand = s.arms[0].hand_point([0.9, 0.25, 0.0]);
        let sway = 0.15 * (4.2 * (s.t - STREET)).sin();
        let c = [-2.9, -1.3 + sway, 8.0];
        b.put(egg(q, c, [1.6, 1.9, 2.3]) + lump(q), SACK, 0.0);
        b.put(
            limb(q, add(c, [0.3, 0.0, 1.5]), [-0.3, -1.75, 11.15], 1.0, 0.42),
            SACK,
            0.6,
        );
        b.put(limb(q, [-0.3, -1.75, 11.15], hand, 0.42, 0.24), SACK, 0.1);
    } else {
        let q = sub(p, [-0.6, -5.7, 0.0]);
        b.put(
            egg(q, [0.0, 0.0, 1.9], [1.8, 1.9, 2.1]) + lump(q),
            SACK,
            0.0,
        );
        b.put(
            limb(q, [0.0, 0.0, 2.9], [0.2, 0.2, 4.1], 1.2, 0.75),
            SACK,
            0.5,
        );
        b.put(ring(sub(q, [0.2, 0.2, 0.0]), 3.9, 0.72, 0.16), GOLD, 0.0);
        b.put(
            cuboid(sub(q, [0.3, 0.6, 4.7]), [0.45, 0.45, 0.6], 0.05),
            BLUE,
            0.0,
        );
        b.put(ball(q, [0.2, -0.4, 4.9], 0.55), RED, 0.0);
    }
    b.material()
}

/// Two children: place, size, coat, hat.
const CHILDREN: [(V, f64, u8, u8); 2] = [
    ([2.6, 3.0, 0.0], 1.0, BLUE, GOLD),
    ([3.4, 5.3, 0.0], 0.86, VIOLET, GREEN),
];

fn child_frame(i: usize, t: f64) -> (V, f64) {
    let (at, size, ..) = CHILDREN[i];
    let k = i as f64;
    let joy = during(t, 31.2, 31.5, 33.2, 33.6) + ease(t, 35.4, 35.8);
    let hop = 0.55 * joy.min(1.0) * (6.5 * t + 1.9 * k).sin().max(0.0);
    (add(at, [0.0, 0.0, hop]), size)
}

fn child(p: V, i: usize, t: f64) -> u8 {
    if t < MARKET {
        return 0;
    }
    let (at, size) = child_frame(i, t);
    let (_, _, cloth, cap) = CHILDREN[i];
    // Towards the man, turned a little to the camera; at the end to us.
    let away = [-at[0] + 0.3, -1.6 - at[1], 0.0];
    let to_man = away[1].atan2(away[0]) + 0.75;
    let q = mul(
        yaw(sub(p, at), -to_man * (1.0 - 0.85 * ease(t, 39.2, 40.0))),
        1.0 / size,
    );
    if len(sub(q, [0.0, 0.0, 3.5])) > 6.0 {
        return 0;
    }
    let mut b = Blend::new();
    for y in [-0.42, 0.42] {
        b.put(
            limb(q, [0.0, y, 2.0], [0.0, y, 0.5], 0.42, 0.36),
            TROUSERS,
            0.05,
        );
        b.put(egg(q, [0.2, y, 0.32], [0.68, 0.40, 0.36]), LEATHER, 0.04);
    }
    b.put(
        limb(q, [0.0, 0.0, 2.25], [0.0, 0.0, 3.7], 1.05, 0.74),
        cloth,
        0.1,
    );
    b.put(ring(q, 4.15, 0.62, 0.30), RED, 0.0);
    b.put(
        limb(q, [0.75, 0.3, 4.0], [1.12, 0.42, 2.7], 0.22, 0.24),
        RED,
        0.05,
    );
    let joy = during(t, 31.2, 31.6, 33.2, 33.8) + ease(t, 35.3, 35.7);
    // The first one points at the lock.
    let point = if i == 0 {
        during(t, 34.4, 34.8, 35.2, 35.5)
    } else {
        0.0
    };
    for y in [-1.0, 1.0] {
        let wave = 0.3 * (9.0 * t + y).sin();
        let down = [0.35, 1.25 * y, 2.4];
        let up = [0.5, 1.9 * y + wave, 6.3];
        let mut hand = mix(down, up, joy.min(1.0));
        if y < 0.0 {
            hand = mix(hand, [1.9, -0.6, 4.6], point);
        }
        let elbow = add(mix([0.0, 0.7 * y, 3.6], hand, 0.5), [-0.15, 0.3 * y, -0.15]);
        b.put(limb(q, [0.0, 0.7 * y, 3.6], elbow, 0.36, 0.33), cloth, 0.08);
        b.put(limb(q, elbow, hand, 0.33, 0.29), cloth, 0.05);
        b.put(ball(q, hand, 0.34), cap, 0.02);
    }
    // Looks up to him.
    let h = pitch(
        sub(q, [0.05, 0.0, 5.35]),
        -0.18 * (1.0 - ease(t, 39.2, 40.0)),
    );
    b.put(ball(h, [0.0; 3], 1.18), SKIN, 0.05);
    b.put(ball(h, [1.18, 0.0, -0.08], 0.17), SKIN, 0.08);
    for y in [-1.0, 1.0] {
        let shut = (t + 0.9 * i as f64) % 2.9 < 0.13;
        let eye = [0.15, 0.14, if shut { 0.04 } else { 0.22 }];
        b.put(egg(h, [1.05, 0.40 * y, 0.16], eye), BLACK, 0.01);
        b.put(ball(h, [1.19, 0.36 * y, 0.25], 0.06), WHITE, 0.0);
        b.put(ball(h, [0.88, 0.66 * y, -0.20], 0.24), CHEEK, 0.04);
        b.put(
            egg(h, [0.05, 1.10 * y, -0.35], [0.45, 0.28, 0.75]),
            LEATHER,
            0.05,
        );
    }
    let laugh = 0.10 + 0.13 * joy.min(1.0);
    b.put(egg(h, [1.08, 0.0, -0.46], [0.14, 0.30, laugh]), LIP, 0.0);
    // Bobble hat.
    let top = ball(h, [-0.08, 0.0, 0.12], 1.27).max(0.42 - h[2] - 0.12 * h[0]);
    b.put(top, cap, 0.0);
    b.put(
        ring([h[0] + 0.08, h[1], h[2] - 0.1 * h[0]], 0.52, 1.14, 0.20),
        FUR,
        0.0,
    );
    b.put(ball(h, [-0.1, 0.0, 1.62], 0.38), FUR, 0.0);
    b.material()
}

const FLAKES: usize = 110;

/// Falling snow around the place the camera looks at.
fn flake(i: usize, s: &Pose) -> V {
    let r = |k: f64| ((i as f64 + 1.0) * k).fract();
    let center = if s.t < MARKET { s.at[1] + 2.0 } else { 1.0 };
    // Not right in front of the lens.
    let depth = if (CLOSE..FINALE).contains(&s.t) {
        14.0
    } else {
        24.0
    };
    let fall = 1.7 + 0.9 * r(0.755);
    let y = 34.0 * r(0.618) + 0.5 * (0.9 * s.t + 9.0 * r(0.327)).sin() - center;
    [
        -9.0 + depth * r(0.414),
        center - 17.0 + y.rem_euclid(34.0),
        0.3 + (21.0 * r(0.732) - fall * s.t).rem_euclid(21.0),
    ]
}

// ------------------------------------------------------------------- scenes
/// Parts of both acts, then those of act 1 or act 2.
const MAN: usize = 6;

fn scene(p: V, part: usize, s: &Pose, rest: &[Arm; 2]) -> u8 {
    if part < MAN {
        let q = s.local(p);
        return match part {
            0 => body(q, s),
            1 => head(q, s),
            2 | 3 => arm(q, &s.arms[part - 2]),
            4 => coat(q, s),
            _ => hat(q, s),
        };
    }
    match (s.t < STREET, part - MAN) {
        (true, 0) => room(p),
        (true, 1) => shelf(p),
        (true, 2) => stand(p, s, rest),
        (true, 3) if s.t < DRESS => book(p),
        (true, 3) => 0,
        (true, _) => mirror(p, s),
        (false, 0) => street(p),
        (false, 1) => tree(p),
        (false, 2) => lamp(p),
        (false, 3) => presents(p),
        (false, 4) => sack(p, s),
        (false, i @ 5..=6) => child(p, i - 5, s.t),
        (false, i) => u8::from(ball(p, flake(i - 7, s), 0.085) < 0.0) * SNOW,
    }
}

fn inside(part: usize, s: &Pose) -> V {
    if part < MAN {
        return s.world(match part {
            0 => [0.0, 0.0, 6.5],
            1 => HEAD,
            2 | 3 => mix(s.arms[part - 2].shoulder, s.arms[part - 2].elbow, 0.5),
            4 => [0.0, 0.0, 7.0 + s.coat.unwrap_or(0.0)],
            _ => s.head_world([-0.2, 0.0, 1.7 + s.hat.unwrap_or(0.0)]),
        });
    }
    match (s.t < STREET, part - MAN) {
        (true, 0) => [0.0, 0.0, -0.4],
        (true, 1) => [-7.0, -8.6, 9.0],
        (true, 2) => add(STAND, [0.0, 0.0, 3.0]),
        (true, 3) => [3.0, 0.9, 9.4],
        (true, _) => add(MIRROR_AT, [0.0, 0.0, 1.21]),
        (false, 0) => [0.0, 0.0, -0.5],
        (false, 1) => add(TREE, [0.0, 0.0, 1.0]),
        (false, 2) => add(LAMP, [0.0, 0.0, 5.0]),
        (false, 3) => [-1.4, 6.2, 1.0],
        (false, 4) if s.t < MARKET => s.world([-2.9, -1.3, 8.0]),
        (false, 4) => [-0.6, -5.7, 1.9],
        (false, i @ 5..=6) => {
            let (at, size) = child_frame(i - 5, s.t);
            add(at, [0.0, 0.0, 2.8 * size])
        }
        (false, i) => flake(i - 7, s),
    }
}

fn camera(t: f64, s: &Pose) -> Camera {
    let shot = |a: f64, b: f64, from: [V; 2], to: [V; 2], fov: f64| {
        let u = ease(t, a, b);
        Camera::look_at(mix(from[0], to[0], u), mix(from[1], to[1], u)).with_fov(fov)
    };
    match t {
        t if t < DRESS => shot(
            0.0,
            4.6,
            [[30.0, 3.0, 13.5], [0.0, 0.6, 10.2]],
            [[20.0, 1.5, 13.6], [0.0, 0.8, 12.9]],
            36.0,
        ),
        t if t < MIRROR => shot(
            9.4,
            MIRROR,
            [[27.0, -2.5, 11.0], [0.0, 0.8, 10.4]],
            [[25.0, -1.5, 11.5], [0.0, 0.5, 9.9]],
            40.0,
        ),
        t if t < STREET => Camera::look_at([13.4, 0.0, 13.0], [0.0, 0.0, 13.0]).with_fov(33.0),
        t if t < MARKET => {
            let y = s.at[1];
            Camera::look_at([24.0, y + 5.0, 9.0], [0.0, y + 1.6, 8.9]).with_fov(40.0)
        }
        t if t < CLOSE => shot(
            MARKET,
            CLOSE,
            [[28.0, 0.5, 9.5], [0.0, 1.2, 8.9]],
            [[25.5, 0.5, 9.5], [0.0, 1.0, 8.9]],
            38.0,
        ),
        t if t < FINALE => shot(
            CLOSE,
            FINALE,
            [[14.5, 1.0, 13.0], [0.0, -0.9, 12.4]],
            [[13.0, 0.4, 13.0], [0.0, -1.1, 12.5]],
            36.0,
        ),
        _ => shot(
            FINALE,
            END - 1.0,
            [[23.0, 0.5, 9.5], [0.0, 1.0, 8.6]],
            [[31.0, 1.5, 10.5], [0.0, 1.4, 9.6]],
            40.0,
        ),
    }
}

fn lights(t: f64) -> Vec<Light> {
    if t < STREET {
        return vec![
            Light::ambient(0.42).with_color([1.0, 0.94, 0.86]),
            Light::directional([-0.8, 0.5, -0.75], 0.72)
                .with_color([1.0, 0.90, 0.74])
                .with_shadow(),
        ];
    }
    vec![
        Light::ambient(0.50).with_color([0.74, 0.86, 1.20]),
        Light::directional([-0.75, 0.45, -0.8], 0.50)
            .with_color([1.0, 0.92, 0.84])
            .with_shadow(),
        Light::point(add(LAMP, [2.4, 1.2, 12.0]), 0.20).with_color([1.0, 0.75, 0.35]),
    ]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let first = args.next().as_deref() != Some("2");
    let out = args.next();
    let out = out.unwrap_or_else(|| if first { "santa_1.mp4" } else { "santa_2.mp4" }.into());
    let mut number = |default: f64| args.next().map_or(default, |s| s.parse().expect("seconds"));
    let (from, to) = if first { (0.0, STREET) } else { (STREET, END) };
    let (from, to) = (number(from), number(to));
    let fps = std::env::var("FILM_FPS").map_or(FPS, |s| s.parse().expect("FILM_FPS"));

    let frames = ((to - from) * fps).round() as usize;
    let times: Vec<f64> = (0..frames).map(|i| from + i as f64 / fps).collect();
    let poses: Vec<Pose> = times.iter().map(|&t| Pose::new(t)).collect();
    let hints = poses.clone();
    // Arms hanging down, for the coat on the stand.
    let rest = Pose::new(MIRROR - 0.01).arms;
    let mut res = vec![0.09, 0.065, 0.065, 0.065, 0.085, 0.085];
    let (more, still): (&[f64], &[usize]) = if first {
        (&[0.12, 0.1, 0.12, 0.06, 0.05], &[0, 1])
    } else {
        (&[0.2, 0.13, 0.1, 0.09, 0.1, 0.07, 0.07], &[0, 1, 2, 3])
    };
    res.extend(more);
    if !first {
        res.resize(res.len() + FLAKES, 0.06);
    }
    let options = VideoOptions {
        frames,
        fps,
        parts: res.len(),
        part_res: res,
        inside: Some(Inside::new(move |f| inside(f.part, &hints[f.index]))),
        still: still.iter().map(|i| MAN + i).collect(),
        eval_limit: 2_000,
        style: Style {
            background: if first {
                [0.80, 0.72, 0.56]
            } else {
                [0.42, 0.45, 0.66]
            },
            sky: (!first).then_some([0.09, 0.12, 0.30]),
            colors: colors(),
            gloss: vec![
                (BLACK, 0.5),
                (GOLD, 0.7),
                (BLUE, 0.3),
                (HAIR, 0.0),
                (FUR, 0.0),
                (SNOW, 0.05),
                (SACK, 0.0),
                (WALL, 0.0),
                (PLASTER, 0.0),
                (BRICK, 0.0),
            ],
            occlusion: 0.9,
            shadow_map: 4096,
            ..Style::default()
        },
        ..VideoOptions::default()
    };
    let field = |p: V, f: Frame| scene(p, f.part, &poses[f.index], &rest);
    let camera = |f: Frame| camera(times[f.index], &poses[f.index]);
    let lights = |f: Frame| lights(times[f.index]);
    render_video(&field, &camera, &lights, &out, &options).unwrap();
}
