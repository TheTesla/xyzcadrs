//! Act 3: a mechanical movement. Every part is a formula, and every wheel has
//! as many teeth as it needs to mesh with the next one.

use crate::beat::{ease, glide, mix, out, pulse, ramp};
use crate::march::{mix3, mul, pixel, Cam, Lamp, Scene, Surf, P3};
use crate::simd::{turn, v, F, M, V};
use crate::stage::{film, softbox};

type P2 = [f32; 2];

/// Teeth, module and place of a wheel in its layer.
struct Wheel {
    at: P2,
    teeth: f32,
    module: f32,
    /// Lower and upper side.
    z: (f32, f32),
    arms: f32,
}

impl Wheel {
    const fn radius(&self) -> f32 {
        self.teeth * self.module / 2.0
    }
}

const fn wheel(at: P2, teeth: f32, module: f32, z: (f32, f32), arms: f32) -> Wheel {
    Wheel { at, teeth, module, z, arms }
}

// Centres follow from the teeth: distance = module * (wheel + pinion) / 2.
const CENTRE: Wheel = wheel([0.0, 0.0], 72.0, 0.095, (0.55, 0.80), 5.0);
const THIRD: Wheel = wheel([3.190_6, 2.234_1], 64.0, 0.082, (1.05, 1.28), 5.0);
const FOURTH: Wheel = wheel([3.975_9, -0.696_5], 60.0, 0.075, (0.55, 0.76), 5.0);
const BARREL: Wheel = wheel([-4.052_3, 3.400_3], 80.0, 0.115, (0.25, 1.15), 0.0);
const RATCHET: Wheel = wheel([-4.052_3, 3.400_3], 44.0, 0.115, (2.40, 2.70), 0.0);
const CROWN: Wheel = wheel([-0.804_7, 6.324_3], 32.0, 0.115, (2.40, 2.70), 0.0);
/// Pinions: 10 teeth on the third and fourth arbor, 8 on the escape arbor,
/// 12 on the centre arbor.
const PINIONS: [(P2, f32, f32, (f32, f32)); 4] = [
    (THIRD.at, 10.0, 0.095, (0.40, 1.0)),
    (FOURTH.at, 10.0, 0.082, (0.80, 1.45)),
    (ESCAPE, 8.0, 0.075, (0.40, 0.95)),
    (CENTRE.at, 12.0, 0.115, (0.20, 0.50)),
];
const ESCAPE: P2 = [2.513_3, -2.785_4];
const ESCAPE_Z: (f32, f32) = (1.12, 1.30);
const BALANCE: P2 = [-1.60, -5.20];
const PALLET: P2 = [1.003, -3.670];
const BRIDGE: (f32, f32) = (1.62, 2.34);

const PIVOTS: [P2; 6] = [CENTRE.at, THIRD.at, FOURTH.at, ESCAPE, BALANCE, [-6.9, 5.6]];
/// Place and direction of the slot.
const SCREWS: [(P2, f32); 9] = [
    ([8.35, 3.50], 0.4),
    ([8.75, -0.62], 1.3),
    ([8.35, -3.20], 2.2),
    ([-7.9, -1.1], 0.9),
    ([-1.9, 8.35], 2.7),
    ([-8.1, 3.9], 1.8),
    ([1.45, 4.35], 0.2),
    ([-6.35, -6.35], 2.5),
    ([-7.55, -4.75], 1.1),
];

#[inline(always)]
fn sink(d: F, half: f32, z: F, bevel: f32) -> F {
    // A flat shape given by its outline, with a bevelled edge.
    let h = z.abs() - half;
    d.max(h).max((d + h + bevel) * std::f32::consts::FRAC_1_SQRT_2)
}

/// Outline of a wheel: teeth, rim and arms. `a` is the angle on the wheel.
#[inline(always)]
fn toothed(r: F, a: F, w: &Wheel, rim: f32) -> F {
    let (pitch, m) = (w.radius(), w.module);
    let u = a.wrap(F::TAU / w.teeth) * r;
    let half = (r - pitch) * -0.42 + m * 0.74;
    let tooth = ((u.abs() - half) * 0.92).max(r - (pitch + 0.95 * m));
    let body = r - (pitch - 1.15 * m);
    let solid = tooth.min(body);
    if rim <= 0.0 {
        return solid;
    }
    let inner = pitch - 1.15 * m - rim;
    let ring = solid.max(inner - r);
    let b = a.wrap(F::TAU / w.arms) * r;
    let arm = (b.abs() - (r * -0.03 + 0.19)).max(r - (inner + 0.05));
    ring.min(arm).min(r - 0.52)
}

#[inline(always)]
fn capsule(x: F, y: F, a: P2, b: P2, ra: f32, rb: f32) -> F {
    let (dx, dy) = (b[0] - a[0], b[1] - a[1]);
    let l2 = dx * dx + dy * dy;
    let (px, py) = (x - a[0], y - a[1]);
    let h = ((px * dx + py * dy) * (1.0 / l2)).sat();
    let (qx, qy) = (px - h * dx, py - h * dy);
    (qx * qx + qy * qy).sqrt() - (h * (rb - ra) + ra)
}

#[inline(always)]
fn flat_melt(a: F, b: F, k: f32) -> F {
    crate::shapes::melt(a, b, k)
}

/// Lifts of the layers in the exploded view.
#[derive(Clone, Copy, Default)]
struct Lift {
    centre: f32,
    third: f32,
    fourth: f32,
    escape: f32,
    pallet: f32,
    barrel: f32,
    bridge: f32,
    ratchet: f32,
    jewels: f32,
    screws: f32,
    balance: f32,
    cock: f32,
}

pub struct Watch {
    cam: Cam,
    lamps: Vec<Lamp>,
    far: f32,
    /// Angles of the wheels.
    centre: f32,
    third: f32,
    fourth: f32,
    escape: f32,
    pallet: (f32, f32),
    balance: f32,
    barrel: f32,
    lift: Lift,
    glow: f32,
    spread: bool,
}

/// Ticks since the beginning of the act: one per beat, then faster.
pub fn ticks(t: f64) -> f64 {
    let u = t - 96.0;
    if u < 16.0 {
        u
    } else if u < 24.0 {
        16.0 + 2.0 * (u - 16.0)
    } else {
        // Speeds up towards the drop.
        32.0 + 2.0 * (u - 24.0) + 0.5 * (u - 24.0).powi(2)
    }
}

impl Watch {
    pub fn at(t: f64) -> Watch {
        let n = ticks(t);
        let (whole, part) = (n.floor(), (n - n.floor()) as f32);
        // The escape wheel drops half a tooth further and rebounds a little.
        let s = (part / 0.13).min(1.0);
        let fall = ease(s) + 0.10 * (s * std::f32::consts::PI).sin() * (1.0 - s);
        let steps = whole as f32 + fall;
        let escape = -steps * F::TAU / 30.0;
        let side = if whole as i64 % 2 == 0 { 1.0 } else { -1.0 };
        let lean = 0.115 * side * (2.0 * ease((part / 0.10).min(1.0)) - 1.0);
        // The balance swings through the middle on every tick.
        let balance = 2.3 * (std::f64::consts::PI * n).sin() as f32;
        // In the exploded view the wheels run free.
        let free = (t.min(127.0) - 120.0).max(0.0) as f32;
        let whirl = free * free * 0.11;
        let fourth = -escape * 8.0 / 60.0 + whirl * 1.7;
        let third = escape * 8.0 / 60.0 * 10.0 / 64.0 - whirl;
        let centre = -third * 10.0 / 72.0 + whirl * 0.7;

        // ---- exploded view
        let back = ramp(t, 125.6, 127.0);
        let back = 1.0 - back * back * back;
        let up = |a: f64, h: f32| 0.85 * h * out(ramp(t, a, a + 3.0)) * back;
        let lift = if !(120.0..127.0).contains(&t) {
            Lift::default()
        } else {
            Lift {
                barrel: up(121.5, 1.3),
                centre: up(121.25, 2.3),
                fourth: up(121.25, 3.0),
                escape: up(121.0, 3.5),
                third: up(121.0, 4.1),
                pallet: up(121.0, 4.2),
                balance: up(120.75, 5.4),
                bridge: up(120.5, 7.0),
                cock: up(120.5, 8.6),
                ratchet: up(120.25, 8.9),
                jewels: up(120.25, 10.2),
                screws: up(120.0, 11.8),
            }
        };

        // ---- shots
        let b = [BALANCE[0], BALANCE[1], 2.0];
        let u = |a: f64, z: f64| ramp(t, a, z);
        let (cam, far) = if t < 104.0 {
            let k = u(96.0, 104.0);
            let a = -2.05 + 0.42 * k;
            let d = mix(6.6, 5.6, ease(k));
            let pos = [b[0] + d * a.cos(), b[1] + d * a.sin(), 2.0 + mix(3.0, 4.4, k)];
            let aim = [b[0] + 0.25, b[1] + 0.55, 1.55];
            (Cam::new(pos, aim, 33.0).lens(0.16, mix(7.0, 6.7, k)), 40.0)
        } else if t < 112.0 {
            let k = u(104.0, 112.0);
            let pos = mix3([4.6, -8.3, 5.0], [2.3, -8.5, 4.3], k);
            let aim = mix3([2.6, -2.6, 1.2], [1.15, -3.55, 1.25], ease(k));
            (Cam::new(pos, aim, 30.0).lens(0.13, 0.0), 40.0)
        } else if t < 120.0 {
            let k = u(112.0, 120.0);
            let a = -1.9 + 0.75 * k;
            let d = mix(10.0, 15.5, ease(k));
            let pos = [d * a.cos(), d * a.sin(), mix(11.0, 19.0, ease(k))];
            (Cam::new(pos, [0.0, -0.4 + 0.4 * k, 1.0], 38.0).lens(0.10, 0.0), 70.0)
        } else {
            let k = u(120.0, 127.0);
            let a = -1.15 + 1.5 * k + 1.3 * k * k * k;
            let rise = glide(t, 120.0, 122.8) * (1.0 - ease(ramp(t, 125.4, 127.2)));
            let d = mix(15.5, 33.0, rise);
            let pos = [d * a.cos(), d * a.sin(), mix(19.0, 12.0, rise)];
            let aim = [0.0, 0.0, mix(0.6, 4.9, rise)];
            (Cam::new(pos, aim, 38.0).lens(0.06, 0.0), 90.0)
        };
        let p = pulse(t, 1.0, 3.0);
        let rush = glide(t, 124.0, 128.0);
        let lamps = vec![
            Lamp::far([-0.35, 0.55, 0.95], [2.5, 2.35, 2.1], 0.06),
            Lamp::far([0.75, -0.45, 0.50], mul([0.55, 0.75, 1.1], 1.0 + 0.5 * rush), 0.05).no_shadow(),
        ];
        Watch {
            cam,
            lamps,
            far,
            centre,
            third,
            fourth,
            escape,
            pallet: lean.sin_cos(),
            balance,
            barrel: -centre * 12.0 / 80.0,
            lift,
            glow: 0.25 + 0.5 * p,
            spread: t >= 120.0,
        }
    }

    /// Distance and, with `ID`, what is there.
    #[inline(always)]
    fn parts<const ID: bool>(&self, p: V, limit: F) -> (F, F) {
        let mut best = limit;
        let mut id = F::from(0.0);
        macro_rules! put {
            ($d:expr, $k:expr) => {{
                let d = $d;
                if ID {
                    id = d.lt(best).pick($k as f32, id);
                }
                best = best.min(d);
            }};
        }
        let l = &self.lift;
        // Squares of distances: most parts need no root.
        let flat = |c: P2| {
            let (x, y) = (p.x - c[0], p.y - c[1]);
            (x, y, x * x + y * y)
        };
        /// Only compute a part where a ray is close to its surroundings, a
        /// cylinder; `$r` is the distance from its axis.
        macro_rules! near {
            ($r2:expr => $r:ident, $radius:expr, $z:expr, $half:expr, $body:block) => {
                let reach = best + $radius;
                let close = $r2.lt(reach * reach) & reach.gt(0.0) & ($z.abs() - $half).lt(best);
                if close.any() {
                    let $r = $r2.sqrt();
                    $body
                }
            };
        }

        // ---- plate and ring of the case
        let (_, _, r2) = flat([0.0, 0.0]);
        let r = r2.sqrt();
        let z = p.z + 0.5;
        put!(sink(r - 10.0, 0.5, z, 0.08), 1);
        let ring = sink((r - 10.85).abs() - 0.75, 1.55, p.z - 0.35, 0.28);
        put!(ring, 2);

        // ---- barrel
        let zb = p.z - l.barrel;
        let (x, y, rb) = flat(BARREL.at);
        near!(rb => rb, 4.9, zb - 0.7, 0.6, {
            let a = y.atan2(x) - self.barrel;
            let gear = toothed(rb, a, &BARREL, 0.0);
            put!(sink(gear, 0.11, zb - 0.38, 0.03), 3);
            put!(sink(rb - 4.05, 0.36, zb - 0.78, 0.08), 3);
        });

        // ---- train
        for (w, angle, lift) in [
            (&CENTRE, self.centre, l.centre),
            (&THIRD, self.third, l.third),
            (&FOURTH, self.fourth, l.fourth),
        ] {
            let (x, y, r) = flat(w.at);
            let z = p.z - lift - 0.5 * (w.z.0 + w.z.1);
            near!(r => r, w.radius() + 0.15, z, 0.35, {
                let a = y.atan2(x) - angle;
                put!(sink(toothed(r, a, w, 0.30), 0.5 * (w.z.1 - w.z.0), z, 0.03), 3);
            });
        }
        for (i, (at, teeth, module, zs)) in PINIONS.iter().enumerate() {
            let (x, y, r) = flat(*at);
            let (lift, angle) = [
                (l.third, self.third),
                (l.fourth, self.fourth),
                (l.escape, self.escape),
                (l.centre, self.centre),
            ][i];
            let z = p.z - lift - 0.5 * (zs.0 + zs.1);
            let radius = teeth * module * 0.5;
            near!(r => r, radius + 0.15, z, 1.9, {
                let a = y.atan2(x) - angle + std::f32::consts::PI / teeth;
                let u = a.wrap(F::TAU / teeth) * r;
                let leaf = ((u.abs() - (module * 0.62 - (r - radius) * 0.30)) * 0.9).max(r - (radius + module * 0.9));
                let d = leaf.min(r - (radius - module * 1.1));
                put!(sink(d, 0.5 * (zs.1 - zs.0), z, 0.02), 4);
                // The arbor reaches from plate to bridge.
                put!(sink(r - 0.13, 1.15, p.z - lift - 1.0, 0.03), 4);
            });
        }

        // ---- escapement
        let (x, y, r) = flat(ESCAPE);
        let z = p.z - l.escape - 0.5 * (ESCAPE_Z.0 + ESCAPE_Z.1);
        near!(r => r, 1.75, z, 0.3, {
            let angle = y.atan2(x) - self.escape;
            let a = angle + (r - 1.0) * 0.34;
            let u = a.wrap(F::TAU / 15.0) * r;
            let foot = (r - 1.12).max(0.0);
            let tooth = ((u.abs() - (0.135 - foot * 0.17)) * 0.85).max(r - 1.52).max(1.0 - r);
            // The club at the tip of the tooth.
            let club = ((u - 0.05).abs() - 0.105).max((r - 1.45).abs() - 0.075);
            let b = angle.wrap(F::TAU / 4.0) * r;
            let arm = (b.abs() - 0.085).max(r - 1.05);
            let ring = (r - 1.02).abs() - 0.11;
            let d = tooth.min(club).min(arm).min(ring).min(r - 0.26);
            put!(sink(d, 0.09, z, 0.02), 4);
        });
        let (x, y, _r2) = flat(PALLET);
        let z = p.z - l.pallet - 1.21;
        near!(_r2 => _r, 2.9, z, 0.3, {
            // Turned so that the lever points at the balance.
            const LEVER: (f32, f32) = (-0.506_9, -0.862_0); // sin, cos of the direction
            let (x, y) = turn(x, y, LEVER);
            let (x, y) = turn(x, y, self.pallet);
            // Lever with fork at +x, arms with stones at -x.
            let lever = capsule(x, y, [0.0, 0.0], [2.05, 0.0], 0.15, 0.085);
            let horn = capsule(x, y.abs(), [2.0, 0.06], [2.42, 0.21], 0.06, 0.045);
            let arms = capsule(x, y.abs(), [-0.05, 0.0], [-0.62, 1.05], 0.16, 0.13);
            let d = flat_melt(flat_melt(lever, arms, 0.22), horn, 0.06).min((x * x + y * y).sqrt() - 0.28);
            put!(sink(d, 0.075, z, 0.02), 4);
            let (sx, sy) = turn(x + 0.72, y.abs() - 1.10, (-0.62, 0.784_6));
            let stone = (sx.abs() - 0.26).max(sy.abs() - 0.085);
            put!(sink(stone, 0.11, z, 0.015), 5);
        });

        // ---- balance with its spring
        let (x, y, r) = flat(BALANCE);
        let zb = p.z - l.balance - 1.95;
        near!(r => r, 3.75, zb, 0.75, {
            let a = y.atan2(x);
            let w = a - self.balance;
            let rim = ((r - 3.20).abs() - 0.15).max(zb.abs() - 0.20);
            let arm = (w.wrap(F::TAU / 3.0) * r).abs() - 0.13 + r * 0.012;
            let arm = arm.max(r - 3.2).max(zb.abs() - 0.075);
            let hub = sink(r - 0.40, 0.17, zb, 0.04);
            // Screws that set the rate, on the outside of the rim.
            let (sx, cx) = w.wrap(F::TAU / 12.0).sin_cos();
            let (bx, by) = (r * cx - 3.44, r * sx);
            let knob = ((by * by + zb * zb).sqrt() - 0.115).max(bx.abs() - 0.13);
            put!(rim.max((r - 3.20).abs() + zb.abs() - 0.30).min(arm).min(hub), 8);
            put!(knob, 7);
            // The spring: a spiral whose inner end turns with the balance
            // while the outer one stays, so its coils breathe.
            let zs = zb - 0.42;
            let (inner, outer, step) = (0.62f32, 2.05f32, 0.155f32);
            let u = (r - inner) * (1.0 / (outer - inner));
            let turn_ = a - (1.0 - u.sat()) * self.balance;
            let coil = (r - inner - turn_ * (step / F::TAU)).wrap(step).abs() - 0.021;
            let spring = coil.max(inner - 0.1 - r).max(r - outer).max(zs.abs() - 0.10);
            put!(spring * 0.8, 9);
            put!(sink(r - 0.60, 0.11, zs, 0.03).max(0.13 - r), 4);
            put!(sink(r - 0.11, 1.0, zb + 0.1, 0.03), 4);
        });

        // ---- bridges
        let zc = p.z - l.bridge - 0.5 * (BRIDGE.0 + BRIDGE.1);
        let half = 0.5 * (BRIDGE.1 - BRIDGE.0);
        if (zc.abs() - half).lt(best).any() {
            let (x, y) = (p.x, p.y);
            let rim = r0(x, y) - 9.55;
            // The large one covers barrel and winding wheels.
            let side = x * 0.573_6 - y * 0.819_2 + 0.85;
            let along = x * 0.237_4 - y * 0.971_6 + 2.66;
            let side = flat_melt(side, along, 0.7);
            let nose = (x * x + y * y).sqrt() - 0.95;
            let big = smooth_max(rim, side, 0.5);
            let big = flat_melt(big, nose, 0.9);
            put!(sink(big, half, zc, 0.13), 6);
            // Three fingers hold the train.
            let f1 = capsule(x, y, [9.0, 3.65], THIRD.at, 1.05, 0.72);
            let f2 = capsule(x, y, [9.2, -0.64], FOURTH.at, 0.95, 0.68);
            let f3 = capsule(x, y, [9.0, -3.25], ESCAPE, 0.85, 0.56);
            let root = (r0(x, y) - 9.0).abs() - 0.52;
            let root = root.max((y - 0.2).abs() - 3.7).max(-x);
            let fingers = flat_melt(flat_melt(f1, f2, 0.3), flat_melt(f3, root, 0.9), 0.9);
            let fingers = smooth_max(fingers, rim, 0.2);
            put!(sink(fingers, half, zc, 0.13), 6);
        }
        let zk = p.z - l.cock - 3.05;
        // The foot reaches from the plate to the top.
        if ((zk + 1.225).abs() - 1.55).lt(best).any() {
            let (x, y) = (p.x, p.y);
            let arm = capsule(x, y, [-7.3, -5.75], BALANCE, 1.35, 0.72);
            let foot = capsule(x, y, [-6.35, -6.35], [-7.55, -4.75], 0.95, 0.95);
            let cock = smooth_max(flat_melt(arm, foot, 0.8), r0(x, y) - 9.55, 0.2);
            put!(sink(cock, 0.30, zk, 0.13), 6);
            let base = smooth_max(foot, r0(x, y) - 9.55, 0.2);
            put!(sink(base, 1.25, zk + 1.5, 0.05), 6);
        }

        // ---- winding wheels on the bridge
        for (w, angle) in [(&RATCHET, 0.0), (&CROWN, 0.098)] {
            let (x, y, r) = flat(w.at);
            let z = p.z - l.ratchet - 0.5 * (w.z.0 + w.z.1);
            near!(r => r, w.radius() + 0.15, z, 0.45, {
                let a = y.atan2(x) - angle;
                let d = toothed(r, a, w, 0.0);
                put!(sink(d.max(0.55 - r), 0.15, z, 0.05), 10);
                let slot = ((x * 0.8 + y * 0.6).abs() - 0.10).max(0.17 - z);
                put!(sink(r - 0.92, 0.10, z - 0.20, 0.05).max(-slot), 11);
            });
        }

        // ---- jewels: the nearest pivot counts
        if ((p.z - l.jewels - 2.85).abs() - 0.75).lt(best).any() {
            let mut rj = F::from(1e4);
            let mut zj = F::from(0.0);
            for (i, c) in PIVOTS.iter().enumerate() {
                let (_, _, r) = flat(*c);
                let top = if i == 4 { 3.36 } else { BRIDGE.1 };
                zj = r.lt(rj).pick(top, zj);
                rj = rj.min(r);
            }
            let z = p.z - zj - l.jewels;
            near!(rj => rj, 0.62, z, 0.2, {
                let set = sink((rj - 0.47).abs() - 0.085, 0.075, z, 0.03);
                put!(set, 7);
                // A ring of ruby with a hollow for the oil.
                let bowl = (rj * rj + (z - 0.62).sq()).sqrt() - 0.60;
                put!(sink((rj - 0.235).abs() - 0.155, 0.06, z, 0.02).max(-bowl), 5);
                put!(sink(rj - 0.085, 0.09, z, 0.03), 4);
            });
        }
        // ---- blued screws
        let long = if self.spread { 0.9 } else { 0.12 };
        if ((p.z - l.screws - 2.45).abs() - 0.91 - long).lt(best).any() {
            let mut rs = F::from(1e4);
            let (mut u, mut zs) = (F::from(0.0), F::from(0.0));
            for (i, (c, a)) in SCREWS.iter().enumerate() {
                let (x, y, r) = flat(*c);
                let here = r.lt(rs);
                let (s, k) = a.sin_cos();
                u = here.pick(x * k + y * s, u);
                zs = here.pick(if i >= 7 { 3.36 } else { BRIDGE.1 }, zs);
                rs = rs.min(r);
            }
            let z = p.z - zs - l.screws;
            near!(rs => rs, 0.6, z + 0.4, 0.4 + long, {
                let slot = (u.abs() - 0.075).max(0.0 - z);
                let head = sink(rs - 0.50, 0.11, z, 0.05);
                put!(head.max(-slot), 11);
                if self.spread {
                    // Thread below the head.
                    let w = (z * 42.0).sin() * 0.018;
                    put!(sink(rs - 0.24 + w, 0.55, z + 0.62, 0.05) * 0.8, 4);
                }
            });
        }
        (best, id)
    }
}

#[inline(always)]
fn r0(x: F, y: F) -> F {
    (x * x + y * y).sqrt()
}
#[inline(always)]
fn smooth_max(a: F, b: F, k: f32) -> F {
    -crate::shapes::melt(-a, -b, k)
}

impl Scene for Watch {
    const FAR: f32 = 90.0;
    const STEPS: usize = 130;
    const PACE: f32 = 0.9;

    fn cam(&self) -> Cam {
        self.cam
    }
    fn seen(&mut self, cam: Cam) {
        self.cam = cam;
    }

    #[inline(always)]
    fn dist(&self, p: V) -> F {
        self.parts::<false>(p, 1e3.into()).0
    }
    #[inline(always)]
    fn within(&self, p: V, limit: F) -> F {
        self.parts::<false>(p, limit).0
    }

    #[inline(always)]
    fn surf(&self, p: V, n: V, view: V) -> Surf {
        let (_, id) = self.parts::<true>(p, 0.1.into());
        let is = |k: f32| (id - k).abs().lt(0.5);
        let nv = (-n.dot(view)).sat();
        let mut s = Surf::new(n, [0.62, 0.63, 0.66], 1.0, 0.24);
        let flat = n.z.gt(0.95);
        let mut set = |m: M, color: P3, rough: f32| {
            s.color = m.pick3(color.into(), s.color);
            s.rough = m.pick(rough, s.rough);
        };
        set(is(1.0), [0.50, 0.49, 0.48], 0.30);
        set(is(2.0), [0.60, 0.61, 0.64], 0.12);
        set(is(3.0), [1.0, 0.70, 0.33], 0.20);
        set(is(4.0), [0.66, 0.68, 0.72], 0.14);
        set(is(6.0), [0.70, 0.70, 0.71], 0.20);
        set(is(7.0), [1.0, 0.72, 0.34], 0.10);
        set(is(8.0), [1.0, 0.66, 0.36], 0.16);
        set(is(9.0), [0.10, 0.20, 0.85], 0.12);
        set(is(10.0), [0.68, 0.69, 0.72], 0.18);
        set(is(11.0), [0.05, 0.12, 0.75], 0.10);
        // Ruby: clear, glows a little from within.
        let ruby = is(5.0);
        if ruby.any() {
            s.color = ruby.pick3(v(0.55, 0.004, 0.03), s.color);
            s.metal = ruby.pick(0.0, s.metal);
            s.rough = ruby.pick(0.05, s.rough);
            let deep = nv.sq() * 0.6 + 0.25;
            s.glow = ruby.pick3(v(1.0, 0.01, 0.06) * (deep * self.glow), s.glow);
        }
        // Blued steel changes its color with the angle.
        let blue = is(11.0) | is(9.0);
        if blue.any() {
            let c = film(nv * 0.28 + 0.52) * 0.25 + v(0.02, 0.10, 0.62);
            s.color = blue.pick3(c, s.color);
        }

        // ---- finish of the surfaces
        let mut nn = n;
        let foot = (p - V::from(self.cam.pos)).len() * pixel(self.cam.fov);
        let fade = |wave: f32| (1.0 - foot * (2.5 / wave)).sat();
        let top = is(6.0) & flat;
        if top.any() {
            // Geneva stripes.
            let u = p.x * 0.866 + p.y * 0.5;
            let f = (u * (1.0 / 0.92)).fract() - 0.5;
            let hair = (u * 61.0 + (p.x * 0.5 - p.y * 0.866) * 1.3).sin() * 0.020 * fade(0.10);
            let k = f * 0.30 + hair;
            nn = top.pick3(v(n.x + k * 0.866, n.y + k * 0.5, n.z), nn);
        }
        let base = is(1.0) & flat;
        if base.any() {
            // Perlage: small circles brushed next to each other.
            let (cx, cy) = (p.x.wrap(0.62), (p.y + (p.x * (1.0 / 0.62)).round() * 0.31).wrap(0.62));
            let r = r0(cx, cy).max(1e-3);
            let k = (r * 75.0).sin() * 0.055 * fade(0.084) + (r - 0.2) * 0.45;
            nn = base.pick3(v(n.x + cx / r * k, n.y + cy / r * k, n.z), nn);
        }
        let sun = (is(3.0) | is(10.0)) & flat;
        if sun.any() {
            // Wheels are brushed in circles around their own axis.
            let mut r = F::from(99.0);
            let (mut dx, mut dy) = (F::from(0.0), F::from(0.0));
            for c in [CENTRE.at, THIRD.at, FOURTH.at, BARREL.at, CROWN.at] {
                let (x, y) = (p.x - c[0], p.y - c[1]);
                let q = r0(x, y).max(1e-3);
                let here = q.lt(r);
                dx = here.pick(x / q, dx);
                dy = here.pick(y / q, dy);
                r = r.min(q);
            }
            let k = (r * 70.0).sin() * 0.06 * fade(0.09);
            nn = sun.pick3(v(n.x + dx * k, n.y + dy * k, n.z), nn);
        }
        s.normal = nn.unit();
        s
    }

    #[inline(always)]
    fn sky(&self, d: V, rough: F) -> V {
        let top = softbox(d, [0.0, 0.342, 0.939_7], [1.0, 0.0, 0.0], (0.85, 0.55), rough) * 2.3;
        let left = softbox(d, [-0.90, -0.10, 0.424], [0.110_4, -0.993_9, 0.0], (0.55, 0.35), rough) * 1.9;
        let right = softbox(d, [0.80, -0.42, 0.428], [0.464_9, 0.885_4, 0.0], (0.35, 0.20), rough) * 2.6;
        let front = softbox(d, [-0.1, -0.86, 0.50], [0.993_3, -0.115_5, 0.0], (0.7, 0.12), rough) * 1.4;
        let up = d.z * 0.5 + 0.5;
        v(1.0, 0.96, 0.90) * top
            + v(0.60, 0.76, 1.0) * left
            + v(1.0, 0.74, 0.50) * right
            + v(1.0, 0.95, 0.90) * front
            + v(0.55, 0.62, 0.78) * (up * up * 0.10 + 0.020)
            // What comes back from the gold below.
            + v(1.0, 0.74, 0.42) * ((1.0 - up).sq().sq() * 0.07)
    }

    #[inline(always)]
    fn backdrop(&self, d: V) -> V {
        let k = (1.0 - (d.z + 0.25).abs() * 1.3).sat();
        v(0.004, 0.006, 0.011) + v(0.010, 0.014, 0.026) * (k * k)
    }

    fn lamps(&self) -> &[Lamp] {
        &self.lamps
    }

    fn nook(&self) -> f32 {
        0.55
    }

    #[inline(always)]
    fn air(&self, far: F) -> (F, V) {
        ((far * (-0.35 / self.far)).exp(), v(0.004, 0.006, 0.011))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Wheels that drive each other must touch at their pitch circles.
    #[test]
    fn the_train_meshes() {
        let far = |a: P2, b: P2| ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2)).sqrt();
        for (w, p) in [(&CENTRE, 0), (&THIRD, 1), (&FOURTH, 2)] {
            let (at, teeth, module, z) = PINIONS[p];
            assert_eq!(w.module, module);
            let want = module * (w.teeth + teeth) / 2.0;
            assert!((far(w.at, at) - want).abs() < 2e-3, "pinion {p}: {} instead of {want}", far(w.at, at));
            assert!(z.0 < w.z.0 && z.1 > w.z.1, "pinion {p} is not at the height of its wheel");
        }
        let want = BARREL.module * (BARREL.teeth + PINIONS[3].1) / 2.0;
        assert!((far(BARREL.at, CENTRE.at) - want).abs() < 2e-3);
        let want = RATCHET.radius() + CROWN.radius();
        assert!((far(RATCHET.at, CROWN.at) - want).abs() < 2e-3);
    }
}
