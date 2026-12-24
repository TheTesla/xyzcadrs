//! A man puts on tefillin for the weekday morning prayer: first on the arm,
//! then on the head, finally around the middle finger (Ashkenazi custom).
//! `cargo run --release --example tefillin [out.mp4] [from] [to]` (seconds)
//!
//! He faces +x, his left is +y. The straps are wound by a helix whose length
//! is a function of time.
mod shapes;

use shapes::*;
use std::f64::consts::{PI, TAU};
use xyzcadrs::raster::Style;
use xyzcadrs::video::Inside;
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

const LENGTH: f64 = 38.0;
const FPS: f64 = 24.0;

const FLOOR: u8 = 1;
const SKIN: u8 = 2;
const SHIRT: u8 = 3;
const BLACK: u8 = 4;
const HAIR: u8 = 5;
const KIPPAH: u8 = 6;
const SILVER: u8 = 7;
const WALL: u8 = 8;
const SKY: u8 = 9;
const WOOD: u8 = 10;
const VELVET: u8 = 11;
const PAGE: u8 = 12;
const LEATHER: u8 = 13;
const CHEEK: u8 = 14;
const RED: u8 = 15;
const GREEN: u8 = 16;
const TROUSERS: u8 = 17;

fn colors() -> Vec<(u8, V)> {
    vec![
        (FLOOR, [0.72, 0.56, 0.40]),
        (SKIN, [0.96, 0.78, 0.65]),
        (SHIRT, [0.97, 0.97, 0.98]),
        (BLACK, [0.10, 0.10, 0.11]),
        (HAIR, [0.36, 0.22, 0.13]),
        (KIPPAH, [0.16, 0.24, 0.52]),
        (SILVER, [0.88, 0.88, 0.92]),
        (WALL, [0.93, 0.87, 0.76]),
        (SKY, [0.66, 0.85, 0.98]),
        (WOOD, [0.50, 0.33, 0.20]),
        (VELVET, [0.28, 0.20, 0.52]),
        (PAGE, [0.98, 0.96, 0.89]),
        (LEATHER, [0.48, 0.16, 0.14]),
        (CHEEK, [0.95, 0.65, 0.57]),
        (RED, [0.70, 0.26, 0.22]),
        (GREEN, [0.25, 0.45, 0.34]),
        (TROUSERS, [0.20, 0.21, 0.26]),
    ]
}

// --------------------------------------------------------------------- body
const UPPER: f64 = 2.75;
const LOWER: f64 = 2.8;
const HEAD: V = [0.1, 0.0, 12.95];

#[derive(Clone, Copy)]
struct Arm {
    shoulder: V,
    elbow: V,
    wrist: V,
    /// Along the fingers, out of the palm side, across the palm.
    axes: [V; 3],
    curl: f64,
}

impl Arm {
    /// Two-bone arm reaching for `target`; the elbow bends towards `pole`.
    fn reach(shoulder: V, target: V, pole: V, palm: V, curl: f64) -> Self {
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
        }
    }

    fn hand_point(&self, q: V) -> V {
        let [f, n, l] = self.axes;
        let p = add(mul(f, q[0]), add(mul(n, q[1]), mul(l, q[2])));
        add(self.wrist, p)
    }

    /// Root, middle joint and tip of finger 0..4 (2 = middle finger).
    fn finger(&self, i: usize) -> [V; 3] {
        let across = [0.33, 0.11, -0.11, -0.33][i];
        let long = [0.40, 0.47, 0.51, 0.43][i];
        let a = 0.7 * self.curl;
        let b = 2.1 * self.curl;
        let root = [0.86, 0.02, across];
        let mid = add(root, [long * a.cos(), long * a.sin(), 0.12 * across]);
        let tip = add(mid, [long * b.cos(), long * b.sin(), 0.06 * across]);
        [root, mid, tip].map(|p| self.hand_point(p))
    }

    fn palm(&self, p: V) -> (f64, V) {
        let d = sub(p, self.wrist);
        let q = self.axes.map(|a| dot(a, d));
        (egg(q, [0.5, 0.0, 0.0], [0.62, 0.24, 0.5]), q)
    }

    fn put_hand(&self, s: &mut Blend, p: V) {
        s.put(self.palm(p).0, SKIN, 0.15);
        for i in 0..4 {
            let [a, b, c] = self.finger(i);
            s.put(limb(p, a, b, 0.14, 0.13), SKIN, 0.03);
            s.put(limb(p, b, c, 0.13, 0.11), SKIN, 0.03);
        }
        let thumb = [[0.3, 0.05, 0.4], [0.65, 0.2, 0.72], [0.98, 0.3, 0.7]];
        let [a, b, c] = thumb.map(|q| self.hand_point(q));
        s.put(limb(p, a, b, 0.18, 0.15), SKIN, 0.1);
        s.put(limb(p, b, c, 0.15, 0.12), SKIN, 0.05);
    }

    /// Point on the way from the biceps (0) over elbow (1) and wrist (2) to
    /// beyond the finger tips (3), and the direction towards the shoulder.
    fn along(&self, w: f64) -> (V, V) {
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

/// The straps start on the side of the limb that the camera does not see, so
/// that every turn shows as exactly one band.
const AWAY: V = [-0.6, 0.1, -0.8];

/// Strap wound around the limb from `a` to `b`: distance to the band. `turns`
/// is the length wound so far, `pitch` the advance per turn. Returns whether
/// `p` belongs to the band lying on a surface of radius `ra`..`rb`.
#[allow(clippy::too_many_arguments)]
fn wound(
    p: V,
    a: V,
    b: V,
    radii: [f64; 2],
    start: f64,
    pitch: f64,
    width: f64,
    turns: f64,
) -> bool {
    let axis = unit(sub(b, a));
    let (u, v) = (across(axis, AWAY), sub(p, a));
    let w = cross(axis, u);
    let z = dot(v, axis);
    let (x, y) = (dot(v, u), dot(v, w));
    let r = radii[0] + (radii[1] - radii[0]) * z / len(sub(b, a));
    let rho = x.hypot(y);
    if rho < r - 0.05 || rho > r + 0.075 {
        return false;
    }
    let phase = (y.atan2(x) / TAU).rem_euclid(1.0);
    let k = ((z - start) / pitch - phase).round();
    let turn = k + phase;
    (0.0..=turns).contains(&turn) && (z - start - pitch * turn).abs() < width
}

/// End point of the strap in [`wound`].
fn wound_end(a: V, b: V, radii: [f64; 2], start: f64, pitch: f64, turns: f64) -> V {
    let axis = unit(sub(b, a));
    let u = across(axis, AWAY);
    let w = cross(axis, u);
    let z = start + pitch * turns;
    let r = radii[0] + (radii[1] - radii[0]) * z / len(sub(b, a));
    let (s, c) = (TAU * turns).sin_cos();
    add(add(a, mul(axis, z)), mul(add(mul(u, c), mul(w, s)), r))
}

const FOREARM: [f64; 2] = [0.5, 0.31];
const ARM_START: f64 = 0.42;
const ARM_PITCH: f64 = 0.3;
const FINGER: [f64; 2] = [0.14, 0.13];
const FINGER_START: f64 = 0.1;
const FINGER_PITCH: f64 = 0.13;
const STRAP: f64 = 0.07;

// -------------------------------------------------------------------- story
const BOX_ON_TABLE: V = [2.6, -3.3, 6.95];
const HEAD_BOX_ON_TABLE: V = [2.2, -4.7, 6.95];
const BOOK_ON_TABLE: V = [0.9, -5.6, 6.75];
/// Seat of the head tefillin: above the hairline, between the eyes.
const SEAT: V = [0.70, 0.0, 0.714];

#[derive(Clone, Copy)]
struct Pose {
    t: f64,
    sway: f64,
    nod: f64,
    left: Arm,
    right: Arm,
    /// Arm tefillin: centre of the loop, its axis, direction of the box.
    ring: [V; 3],
    ring_radius: f64,
    hang: f64,
    arm_turns: f64,
    palm: f64,
    finger_turns: f64,
    /// Free part of the arm strap: from, to, and length left in the hand.
    free: Option<(V, V, f64)>,
    /// 0 = carried, 1 = held above the head, 2 = worn.
    head_state: f64,
    head_box: V,
    book: V,
    open: f64,
}

/// Head coordinates (centre of the head, turned) to body coordinates.
fn from_head(q: V, nod: f64) -> V {
    add(HEAD, pitch(q, nod))
}

impl Pose {
    fn new(t: f64) -> Self {
        let nod = -0.30 * during(t, 3.0, 4.0, 19.3, 20.4)
            - 0.12 * during(t, 8.2, 8.6, 9.4, 9.8)
            - 0.22 * during(t, 24.4, 25.3, 28.2, 29.0)
            - 0.25 * ease(t, 30.4, 31.4);
        let reading = ease(t, 31.4, 32.4);
        let sway = reading * (0.045 * (PI * 1.1 * t).sin() + 0.03);

        // Left arm: relaxed, offered for winding, helping at the head, the
        // hand held up for the finger, holding the book.
        let offered = [3.75, 1.0, 8.9];
        let left_target = keys(
            t,
            &[
                (2.6, [0.9, 2.9, 5.0]),
                (3.9, offered),
                (20.9, offered),
                (22.2, [-0.3, 2.75, 13.3]),
                (23.9, [-0.5, 2.65, 12.7]),
                (25.0, [3.6, 1.1, 9.7]),
                (29.6, [3.6, 1.1, 9.7]),
                (30.8, [2.9, 1.15, 8.75]),
            ],
        );
        let curl = 0.12
            + 0.35 * during(t, 18.0, 19.5, 24.2, 25.0)
            + 0.45 * ease(t, 30.0, 30.9)
            + 0.15 * (1.0 - ease(t, 2.6, 3.9));
        let left = Arm::reach(
            [0.0, 1.75, 10.1],
            left_target,
            [-0.15, 1.0, -0.75],
            mix(
                [-0.5, -0.4, 1.0],
                [0.75, 0.35, 0.9],
                during(t, 24.2, 25.2, 28.5, 30.0),
            ),
            curl,
        );

        // The loop is slipped over the hand and moved up to the biceps.
        let w = 3.0 - 3.0 * ease(t, 6.2, 8.3);
        let (on_arm, axis) = left.along(w);
        let heart = across(axis, [0.75, -0.8, 0.35]);
        let carry = ease(t, 4.6, 6.2);
        let lift = [0.0, 0.0, 1.6 * (PI * carry).sin()];
        let table_axis = [0.0, 1.0, 0.0];
        let ring_axis = unit(mix(table_axis, axis, carry));
        let up = across(ring_axis, mix([0.0, 0.0, 1.0], heart, carry));
        let tight = ease(t, 9.7, 10.3);
        let ring_radius = 0.42 + 0.38 * carry - 0.24 * tight;
        let on_table = sub(BOX_ON_TABLE, [0.0, 0.0, 0.42]);
        let ring = [add(mix(on_table, on_arm, carry), lift), ring_axis, up];
        let box_at = add(ring[0], mul(up, ring_radius + 0.3));

        // Winding: seven turns on the forearm, two bands on the palm, three
        // turns on the middle finger.
        let arm_turns = 7.0 * ((t - 10.8) / 6.6).clamp(0.0, 1.0);
        let palm = 2.0 * ease(t, 17.5, 19.3);
        let finger_turns = 3.0 * ((t - 25.5) / 2.5).clamp(0.0, 1.0);
        let [root, mid, _] = left.finger(2);
        let circle = |turns: f64, center: V, r: f64| {
            let (s, c) = (TAU * turns).sin_cos();
            add(center, [0.5 * r * s, -0.6 * r * s, r * c])
        };
        let elbow_end = wound_end(left.elbow, left.wrist, FOREARM, ARM_START, ARM_PITCH, 0.0);
        let arm_end = wound_end(
            left.elbow, left.wrist, FOREARM, ARM_START, ARM_PITCH, arm_turns,
        );
        let finger_end = wound_end(root, mid, FINGER, FINGER_START, FINGER_PITCH, finger_turns);
        let palm_end = left.hand_point([0.55, -0.24, 0.0]);
        let winding_hand = if t < 17.45 {
            circle(arm_turns, add(arm_end, [1.0, -1.1, 0.1]), 0.75)
        } else {
            circle(palm, add(palm_end, [0.9, -1.2, 0.3]), 0.75)
        };
        let finger_hand = circle(finger_turns, add(finger_end, [0.6, -1.25, 0.0]), 0.45);

        // Head tefillin.
        let head_state = ease(t, 21.0, 22.5) + ease(t, 22.7, 24.0);
        let seat = mul(SEAT, 1.93);
        let worn = from_head(seat, nod);
        let above = add(worn, [0.3, 0.0, 1.2]);
        let head_box = keys(
            t,
            &[
                (20.7, HEAD_BOX_ON_TABLE),
                (22.5, above),
                (22.7, above),
                (24.0, worn),
            ],
        );
        let head_box = if t > 24.0 { worn } else { head_box };

        let book = keys(t, &[(29.7, BOOK_ON_TABLE), (30.8, [3.5, 0.0, 9.0])]);
        let open = ease(t, 30.7, 31.4);

        // Right hand: what it does one after the other.
        let grip = |p: V| add(p, [-0.35, -0.75, 0.45]);
        let rest = [0.9, -2.9, 5.0];
        let mut hand = rest;
        for (a, b, to) in [
            (3.2, 4.3, grip(BOX_ON_TABLE)),
            (4.5, 4.6, grip(box_at)),
            (8.5, 9.4, [2.2, -0.5, 9.9]),
            (9.6, 10.6, winding_hand),
            (19.3, 20.4, grip(HEAD_BOX_ON_TABLE)),
            (20.6, 20.7, grip(head_box)),
            (24.0, 25.3, finger_hand),
            (28.3, 29.4, add(BOOK_ON_TABLE, [0.0, 0.2, 0.7])),
            (29.6, 30.8, [2.9, -1.15, 8.75]),
        ] {
            hand = mix(hand, to, ease(t, a, b));
        }
        // Around the body, not through it.
        hand[0] += 0.9 * (during(t, 3.2, 3.7, 3.8, 4.3) + during(t, 19.3, 19.8, 19.9, 20.4));
        let right = Arm::reach(
            [0.0, -1.75, 10.1],
            hand,
            [-0.2, -1.0, -0.7],
            [0.2, 1.0, 0.1],
            0.55,
        );
        let hold = right.hand_point([0.95, 0.25, 0.0]);

        let free = if !(9.6..=28.15).contains(&t) {
            None
        } else if t < 17.45 {
            let from = if arm_turns > 0.0 { arm_end } else { elbow_end };
            Some((from, hold, 2.6 - 0.18 * arm_turns))
        } else if t < 19.4 {
            Some((palm_end, hold, 1.2 - 0.5 * palm))
        } else if t < 25.3 {
            None
        } else {
            Some((finger_end, hold, 0.05 + 0.2 * (3.0 - finger_turns)))
        };
        Pose {
            t,
            sway,
            nod,
            left,
            right,
            ring,
            ring_radius,
            hang: 2.8 * (1.0 - ease(t, 9.2, 9.6)),
            arm_turns,
            palm,
            finger_turns,
            free,
            head_state,
            head_box,
            book,
            open,
        }
    }

    fn body(&self, p: V) -> V {
        pitch(p, self.sway) // sways around the feet, forward is down
    }

    fn world(&self, p: V) -> V {
        pitch(p, -self.sway)
    }
}

// ------------------------------------------------------------------- fields
fn man(p: V, s: &Pose) -> u8 {
    let mut b = Blend::new();
    for y in [-0.85, 0.85] {
        b.put(
            limb(p, [0.0, y, 5.4], [0.0, y, 0.7], 0.95, 0.68),
            TROUSERS,
            0.2,
        );
        b.put(egg(p, [0.45, y, 0.4], [1.25, 0.68, 0.55]), BLACK, 0.05);
    }
    b.put(egg(p, [0.0, 0.0, 6.2], [1.35, 1.65, 1.5]), TROUSERS, 0.3);
    // White shirt, black waistcoat open at the front.
    let chest = limb(p, [0.05, 0.0, 6.8], [0.0, 0.0, 9.3], 1.55, 1.5);
    b.put(chest, SHIRT, 0.3);
    b.put(
        limb(p, [0.0, -1.5, 10.0], [0.0, 1.5, 10.0], 0.75, 0.75),
        SHIRT,
        0.7,
    );
    let opening = p[0] > 0.0 && p[1].abs() < 0.10 + 0.24 * (p[2] - 7.0).max(0.0);
    if chest - 0.05 < 0.0 && !opening && p[2] < 9.9 && p[2] > 5.9 && b.d > -0.12 {
        b.d = b.d.min(chest - 0.05);
        b.m = TROUSERS;
    }
    if p[2] < 7.3 && !opening && b.m == SHIRT {
        b.m = TROUSERS;
    }
    if opening && p[0] > 1.2 {
        for z in [7.6, 8.4, 9.2, 10.0] {
            b.put(ball(p, [1.52, 0.0, z], 0.11), SILVER, 0.01);
        }
    }
    b.put(
        limb(p, [0.0, 0.0, 10.4], [0.05, 0.0, 11.8], 0.65, 0.62),
        SKIN,
        0.2,
    );
    b.put(
        limb(p, [0.15, -0.35, 10.85], [0.15, 0.35, 10.85], 0.62, 0.62),
        SHIRT,
        0.1,
    );
    // Upper sleeves; the arms are parts of their own.
    for (arm, end) in [(s.left, 0.16), (s.right, 0.2)] {
        b.put(
            limb(
                p,
                arm.shoulder,
                mix(arm.shoulder, arm.elbow, end),
                0.82,
                0.8,
            ),
            SHIRT,
            0.3,
        );
    }

    // Head.
    let h = pitch(sub(p, HEAD), -s.nod);
    b.put(ball(h, [0.0; 3], 1.7), SKIN, 0.1);
    b.put(ball(h, [1.72, 0.0, -0.12], 0.27), SKIN, 0.15);
    let blink = if (s.t % 3.7) < 0.14 { 0.06 } else { 0.3 };
    for y in [-1.0, 1.0] {
        b.put(
            egg(h, [1.52, 0.56 * y, 0.2], [0.22, 0.2, blink]),
            BLACK,
            0.02,
        );
        if blink > 0.1 {
            b.put(ball(h, [1.72, 0.5 * y, 0.32], 0.09), SHIRT, 0.01);
        }
        b.put(
            limb(h, [1.55, 0.32 * y, 0.74], [1.42, 0.82 * y, 0.68], 0.1, 0.09),
            HAIR,
            0.03,
        );
        b.put(ball(h, [1.28, 0.92 * y, -0.25], 0.32), CHEEK, 0.05);
        b.put(
            egg(h, [-0.05, 1.7 * y, -0.05], [0.33, 0.2, 0.42]),
            SKIN,
            0.05,
        );
    }
    // Hair, short full beard, moustache, smile.
    b.put(ball(h, [-0.093, 0.0, 0.177], 1.715), HAIR, 0.03);
    b.put(egg(h, [0.62, 0.0, -1.0], [1.14, 1.34, 1.02]), HAIR, 0.1);
    b.put(
        limb(h, [1.66, -0.42, -0.62], [1.72, 0.0, -0.46], 0.13, 0.17),
        HAIR,
        0.05,
    );
    b.put(
        limb(h, [1.66, 0.42, -0.62], [1.72, 0.0, -0.46], 0.13, 0.17),
        HAIR,
        0.05,
    );
    for y in [-0.32, 0.32] {
        b.put(
            limb(h, [1.71, y, -0.71], [1.77, 0.0, -0.77], 0.045, 0.075),
            CHEEK,
            0.01,
        );
    }
    // Sidelocks: curls in front of the ears.
    for y in [-1.0, 1.0] {
        let z = h[2].clamp(-2.3, 0.35);
        let turn = TAU * 2.6 * (0.35 - z) / 2.65;
        let r = 0.15 * ease(0.35 - z, 0.0, 0.6);
        let c = [
            0.42 + r * turn.cos(),
            y * (1.72 + 0.06 * (0.35 - z) + r * turn.sin()),
            z,
        ];
        b.put(0.75 * ball(h, c, 0.16), HAIR, 0.03);
    }
    // Kippah on the crown with a light rim.
    let cap = dot(h, unit([-0.36, 0.0, 0.93]));
    if cap > 1.22 {
        b.put(
            ball(h, [-0.05, 0.0, 0.1], 1.86),
            if cap < 1.32 { SILVER } else { KIPPAH },
            0.0,
        );
    }
    b.material()
}

fn left_arm(p: V, s: &Pose) -> u8 {
    let a = &s.left;
    let mut b = Blend::new();
    b.put(limb(p, a.shoulder, a.elbow, 0.62, 0.5), SKIN, 0.1);
    b.put(limb(p, a.elbow, a.wrist, FOREARM[0], FOREARM[1]), SKIN, 0.1);
    a.put_hand(&mut b, p);
    // Rolled up sleeve.
    let roll = mix(a.shoulder, a.elbow, 0.2);
    let hem = mix(a.shoulder, a.elbow, 0.27);
    b.put(limb(p, a.shoulder, roll, 0.8, 0.78), SHIRT, 0.05);
    b.put(limb(p, roll, hem, 0.8, 0.8), SHIRT, 0.02);

    let strap = |b: &mut Blend, on: bool| {
        if on && b.d > -0.1 {
            b.d = b.d.min(-0.01);
            b.m = BLACK;
        }
    };
    if s.t > 9.6 {
        // From the box along the inside of the arm to the first turn.
        let from = add(s.ring[0], mul(s.ring[2], 0.55));
        let bow = add(a.elbow, mul(s.ring[2], 0.5));
        let first = wound_end(a.elbow, a.wrist, FOREARM, ARM_START, ARM_PITCH, 0.0);
        b.put(limb(p, from, bow, STRAP, STRAP), BLACK, 0.0);
        b.put(limb(p, bow, first, STRAP, STRAP), BLACK, 0.0);
        let on = wound(
            p,
            a.elbow,
            a.wrist,
            FOREARM,
            ARM_START,
            ARM_PITCH,
            0.085,
            s.arm_turns,
        );
        strap(&mut b, on && s.arm_turns > 0.0);
    }
    if s.palm > 0.0 {
        let (d, q) = a.palm(p);
        let angle = (q[2].atan2(-q[1]) / TAU).rem_euclid(1.0);
        for (i, slant) in [0.35, -0.35].into_iter().enumerate() {
            let shown = angle < s.palm - i as f64;
            strap(
                &mut b,
                shown && d < 0.06 && (q[0] - 0.5 - slant * q[2]).abs() < 0.075,
            );
        }
        // From the wrist to the palm.
        let end = wound_end(a.elbow, a.wrist, FOREARM, ARM_START, ARM_PITCH, 7.0);
        let to = a.hand_point([0.5, -0.24, 0.0]);
        b.put(limb(p, end, to, 0.055, 0.055), BLACK, 0.0);
    }
    if s.finger_turns > 0.0 {
        let [root, mid, _] = a.finger(2);
        let on = wound(
            p,
            root,
            mid,
            FINGER,
            FINGER_START,
            FINGER_PITCH,
            0.045,
            s.finger_turns,
        );
        strap(&mut b, on);
        let first = wound_end(root, mid, FINGER, FINGER_START, FINGER_PITCH, 0.0);
        let palm = a.hand_point([0.55, -0.24, 0.0]);
        b.put(limb(p, palm, first, 0.05, 0.05), BLACK, 0.0);
    }
    if let Some((from, hold, rest)) = s.free {
        let r = if s.t > 25.0 { 0.045 } else { STRAP };
        b.put(limb(p, from, hold, r, r), BLACK, 0.0);
        b.put(limb(p, hold, sub(hold, [0.0, 0.0, rest]), r, r), BLACK, 0.0);
    }
    b.material()
}

fn right_arm(p: V, s: &Pose) -> u8 {
    let a = &s.right;
    let mut b = Blend::new();
    a.put_hand(&mut b, p);
    b.put(limb(p, a.shoulder, a.elbow, 0.8, 0.62), SHIRT, 0.1);
    let cuff = mix(a.elbow, a.wrist, 0.93);
    b.put(limb(p, a.elbow, cuff, 0.62, 0.45), SHIRT, 0.1);
    b.material()
}

/// Leather box on its base; `q` in its own axes, z away from the skin.
fn tefillin_box(q: V, size: f64) -> f64 {
    let q = mul(q, 1.0 / size);
    let base = cuboid(sub(q, [0.0, 0.0, 0.07]), [0.56, 0.5, 0.08], 0.03);
    let cube = cuboid(sub(q, [0.04, 0.0, 0.5]), [0.4, 0.4, 0.42], 0.04);
    base.min(cube) * size
}

fn arm_tefillin(p: V, s: &Pose) -> u8 {
    let [center, axis, up] = s.ring;
    let side = cross(up, axis);
    let d = sub(p, center);
    let q = [dot(d, axis), dot(d, side), dot(d, up)];
    // Loop: a band around the arm.
    let rho = q[1].hypot(q[2]) - s.ring_radius;
    let band = [(q[0].abs() - 0.1).max(0.0), rho.abs()];
    let mut dist = band[0].hypot(band[1]) - 0.06;
    dist = dist.min(tefillin_box(sub(q, [0.0, 0.0, s.ring_radius - 0.05]), 0.82));
    if s.hang > 0.1 {
        // The rest of the strap hangs down, on the table it lies in front.
        let from = add(center, mul(side, -s.ring_radius));
        let drop = [0.25, 0.0, -s.hang.min((from[2] - 6.6).max(0.05))];
        dist = dist.min(limb(p, from, add(from, drop), STRAP, STRAP));
    }
    u8::from(dist < 0.0) * BLACK
}

/// Head strap and its two ends as polylines in head coordinates.
fn head_strap(s: &Pose) -> ([V; 25], [[V; 6]; 2]) {
    let carried = 1.0 - s.head_state.min(1.0);
    let worn = (s.head_state - 1.0).max(0.0);
    let lift = pitch(sub(s.head_box, from_head(mul(SEAT, 1.93), s.nod)), -s.nod);
    let ring = std::array::from_fn(|i| {
        let a = TAU * i as f64 / 24.0;
        let (sn, c) = a.sin_cos();
        // Around the head: hairline in front, nape at the back.
        let on = unit([c, sn, 0.276 + 0.532 * c]);
        let on = add(mul(on, 1.95), lift);
        // Carried: a small loop below the box.
        let front = add(mul(SEAT, 1.93), lift);
        let loose = add(front, [-0.45 * (1.0 - c), 0.5 * sn, -0.12 * (1.0 - c)]);
        mix(on, loose, carried)
    });
    let ends = [-1.0, 1.0].map(|y| {
        let nape: V = ring[12];
        // Worn: over the shoulders and down the front.
        let body = [
            [-0.75, 0.75 * y, 11.05],
            [0.15, 1.0 * y, 10.95],
            [1.45, 0.95 * y, 9.9],
            [1.85, 0.9 * y, 8.3],
            [1.85, 0.9 * y, 6.3],
        ]
        .map(|p| pitch(sub(p, HEAD), -s.nod));
        std::array::from_fn(|i| {
            if i == 0 {
                return nape;
            }
            let k = i as f64;
            let hanging = add(
                nape,
                [-0.12 * k, 0.3 * y, -0.42 * k * (1.0 - 0.8 * carried)],
            );
            mix(hanging, body[i - 1], worn)
        })
    });
    (ring, ends)
}

fn head_tefillin(p: V, s: &Pose, (ring, ends): &([V; 25], [[V; 6]; 2])) -> u8 {
    let h = pitch(sub(p, HEAD), -s.nod);
    let mut d = f64::MAX;
    for w in ring.windows(2) {
        d = d.min(limb(h, w[0], w[1], 0.095, 0.095));
    }
    d = d.min(ball(h, ring[12], 0.24)); // the knot
    for end in ends {
        for w in end.windows(2) {
            d = d.min(limb(h, w[0], w[1], 0.085, 0.085));
        }
    }
    // The box stands upright on the table and leans with the head later.
    let worn = s.head_state.min(1.0);
    let q = sub(h, pitch(sub(s.head_box, HEAD), -s.nod));
    let out = unit(mix(pitch([0.0, 0.0, 1.0], -s.nod), SEAT, worn));
    let side = [0.0, 1.0, 0.0];
    let q = [dot(q, cross(side, out)), q[1], dot(q, out)];
    u8::from(d.min(tefillin_box(add(q, [0.0, 0.0, 0.1]), 0.85)) < 0.0) * BLACK
}

fn book(p: V, s: &Pose) -> u8 {
    // Closed and flat on the table, open and tilted in the hands.
    let q = pitch(
        sub(p, s.book),
        -0.95 * ease(s.open, -1.0, 0.0) * s.open.max(0.0),
    );
    let half = 0.42 + 0.0 * s.open;
    let a = 1.45 * (1.0 - s.open) + 0.12;
    let m = [q[0], q[1].abs(), q[2]];
    let mut b = Blend::new();
    // Each side turns around the spine (x axis).
    let l = roll(m, -a);
    let y = l[1] - 0.62;
    b.put(
        cuboid([l[0], y, l[2] + 0.1], [0.92, 0.66, 0.05], 0.02),
        LEATHER,
        0.0,
    );
    b.put(
        cuboid([l[0], y, l[2] - 0.02], [0.84, 0.58, 0.12], 0.02),
        PAGE,
        0.0,
    );
    b.put(
        limb(q, [-0.88, 0.0, -0.08], [0.88, 0.0, -0.08], 0.1, 0.1),
        LEATHER,
        0.0,
    );
    // Lines of text.
    let line = (l[0] / 0.17).rem_euclid(1.0) < 0.4 && l[0].abs() < 0.68;
    if b.m == PAGE && l[2] > 0.06 && line && (y.abs() < half) {
        b.m = TROUSERS;
    }
    b.material()
}

const TABLE: f64 = 6.5;

fn room([x, y, z]: V) -> u8 {
    if z < 0.0 {
        let inside = z > -0.8 && x > -8.0 && x < 16.0 && y.abs() < 20.0;
        return u8::from(inside) * FLOOR;
    }
    // Wall with a window.
    if x < -7.0 && x > -8.0 && y.abs() < 20.0 && z < 24.0 {
        let (wy, wz) = ((y - 6.6).abs(), (z - 13.2).abs());
        let bar = wy < 0.14 || (z - 14.4).abs() < 0.14;
        return match (wy, wz) {
            _ if wy < 2.8 && wz < 3.6 && !bar => u8::from(x < -7.5) * SKY,
            _ if wy < 3.2 && wz < 4.0 => SHIRT,
            _ if z < 0.8 => WOOD,
            _ => WALL,
        };
    }
    0
}

fn shelf([x, y, z]: V) -> u8 {
    let (y, z) = (y + 7.5, z - 10.0);
    if !(-7.05..-5.4).contains(&x) || y.abs() > 4.2 || !(0.0..8.0).contains(&z) {
        return 0;
    }
    let level = z.rem_euclid(3.85);
    if y.abs() > 3.95 || level < 0.28 || x < -6.9 {
        return WOOD;
    }
    // Books of different height and color.
    let i = (y / 0.62).floor();
    let height = 2.35 + 0.45 * (i * 2.3 + (z / 3.85).floor()).sin();
    let gap = (y / 0.62).rem_euclid(1.0);
    if level < height && gap > 0.06 && x < -5.75 {
        let gold = (level - 1.7).abs() < 0.1;
        return match (i + 20.0 + 2.0 * (z / 3.85).floor()) as i64 % 4 {
            _ if gold => PAGE,
            0 => LEATHER,
            1 => VELVET,
            2 => GREEN,
            _ => RED,
        };
    }
    0
}

fn table(p: V) -> u8 {
    let q = sub(p, [1.7, -5.6, 0.0]);
    let mut d = cuboid(sub(q, [0.0, 0.0, TABLE - 0.2]), [2.2, 3.1, 0.2], 0.06);
    for (x, y) in [(-1.8, -2.7), (1.8, -2.7), (-1.8, 2.7), (1.8, 2.7)] {
        let leg = sub(q, [x, y, TABLE / 2.0 - 0.1]);
        d = d.min(cuboid(leg, [0.22, 0.22, TABLE / 2.0], 0.05));
    }
    u8::from(d < 0.0) * WOOD
}

/// Velvet bag for the tefillin with a silver star of David.
fn bag(p: V) -> u8 {
    let q = pitch(sub(p, [1.9, -7.4, TABLE + 0.9]), 0.45);
    let d = cuboid(q, [0.28, 1.0, 1.0], 0.25);
    if d >= 0.0 {
        return 0;
    }
    let edge = |up: f64| {
        (0..3)
            .map(|i| {
                let (s, c) = (TAU * f64::from(i) / 3.0).sin_cos();
                up * (c * q[2] + s * q[1])
            })
            .fold(f64::MIN, f64::max)
    };
    let star = [1.0, -1.0].iter().any(|&u| (edge(u) - 0.27).abs() < 0.045);
    if q[0] > 0.1 && star {
        SILVER
    } else {
        VELVET
    }
}

// -------------------------------------------------------------------- scene
const PARTS: usize = 10;
const RES: [f64; PARTS] = [
    0.35, 0.09, 0.12, 0.05, 0.05, 0.026, 0.05, 0.035, 0.04, 0.035,
];

fn scene(p: V, part: usize, s: &Pose, strap: &([V; 25], [[V; 6]; 2])) -> u8 {
    match part {
        0 => room(p),
        1 => shelf(p),
        2 => table(p),
        3 => bag(p),
        4 => man(s.body(p), s),
        5 => left_arm(s.body(p), s),
        6 => right_arm(s.body(p), s),
        7 => arm_tefillin(s.body(p), s),
        8 => head_tefillin(s.body(p), s, strap),
        _ => book(s.body(p), s),
    }
}

fn inside(part: usize, s: &Pose) -> V {
    let arm = |a: &Arm| s.world(mix(a.shoulder, a.elbow, 0.5));
    match part {
        0 => [0.0, 0.0, -0.4],
        1 => [-6.95, -7.5, 12.0],
        2 => [1.7, -5.6, TABLE - 0.2],
        3 => [1.9, -7.4, TABLE + 0.9],
        4 => s.world([0.0, 0.0, 8.0]),
        5 => arm(&s.left),
        6 => arm(&s.right),
        7 => s.world(add(s.ring[0], mul(s.ring[2], s.ring_radius + 0.25))),
        8 => s.world(s.head_box),
        _ => s.world(s.book),
    }
}

fn camera(t: f64, s: &Pose) -> Camera {
    let shot = |a: f64, b: f64, from: [V; 2], to: [V; 2], fov: f64| {
        let u = ease(t, a, b);
        Camera::look_at(mix(from[0], to[0], u), mix(from[1], to[1], u)).with_fov(fov)
    };
    let hand = s.left.hand_point([0.9, 0.0, 0.0]);
    match t {
        t if t < 6.0 => shot(
            0.0,
            6.0,
            [[27.0, 7.0, 13.0], [0.0, -0.5, 8.4]],
            [[17.0, 4.0, 12.0], [1.0, -0.7, 9.2]],
            36.0,
        ),
        t if t < 10.6 => shot(
            6.0,
            10.6,
            [[15.5, 2.5, 13.0], [1.6, 0.9, 10.7]],
            [[14.5, 3.5, 13.2], [1.0, 0.8, 11.0]],
            36.0,
        ),
        t if t < 19.4 => shot(
            10.6,
            19.4,
            [[12.5, 2.5, 13.5], [2.3, 1.3, 9.2]],
            [[10.8, 5.0, 13.0], [2.9, 1.2, 9.0]],
            30.0,
        ),
        t if t < 24.9 => shot(
            19.4,
            24.9,
            [[18.0, 5.0, 12.8], [0.8, -0.6, 11.4]],
            [[12.5, 4.5, 14.0], [0.2, 0.0, 12.5]],
            36.0,
        ),
        t if t < 28.4 => {
            let u = ease(t, 24.9, 28.4);
            let from = add(hand, mix([4.6, 1.8, 4.8], [3.8, 1.8, 4.2], u));
            Camera::look_at(from, add(hand, [0.0, -0.2, 0.0])).with_fov(32.0)
        }
        _ => shot(
            28.4,
            LENGTH,
            [[15.0, 5.0, 13.0], [0.8, -0.6, 10.0]],
            [[24.0, 6.5, 13.0], [0.0, -0.3, 8.9]],
            36.0,
        ),
    }
}

fn lights() -> Vec<Light> {
    vec![
        Light::ambient(0.40).with_color([0.96, 0.98, 1.06]),
        Light::directional([-0.75, -0.55, -0.8], 0.75)
            .with_color([1.0, 0.95, 0.86])
            .with_shadow(),
    ]
}

fn main() {
    let mut args = std::env::args().skip(1);
    let out = args.next().unwrap_or_else(|| "tefillin.mp4".into());
    let mut number = |default: f64| args.next().map_or(default, |s| s.parse().expect("seconds"));
    let (from, to) = (number(0.0), number(LENGTH));
    let fps = std::env::var("FILM_FPS").map_or(FPS, |s| s.parse().expect("FILM_FPS"));

    let frames = ((to - from) * fps).round() as usize;
    let times: Vec<f64> = (0..frames).map(|i| from + i as f64 / fps).collect();
    let poses: Vec<Pose> = times.iter().map(|&t| Pose::new(t)).collect();
    let straps: Vec<_> = poses.iter().map(head_strap).collect();
    let hints = poses.clone();
    let options = VideoOptions {
        frames,
        fps,
        parts: PARTS,
        part_res: RES.to_vec(),
        inside: Some(Inside::new(move |f| inside(f.part, &hints[f.index]))),
        style: Style {
            background: [0.85, 0.80, 0.72],
            colors: colors(),
            shadow_map: 4096,
            ..Style::default()
        },
        ..VideoOptions::default()
    };
    let field = |p: V, f: Frame| scene(p, f.part, &poses[f.index], &straps[f.index]);
    let camera = |f: Frame| camera(times[f.index], &poses[f.index]);
    render_video(&field, &camera, &|_| lights(), &out, &options).unwrap();
}
