//! Shapes as distance fields. Each one is a formula; nothing is stored.

use crate::simd::{F, M, V};

#[inline(always)]
pub fn cube(p: V, half: [f32; 3], round: f32) -> F {
    let q = p.abs();
    let (x, y, z) = (q.x - (half[0] - round), q.y - (half[1] - round), q.z - (half[2] - round));
    let inside = x.max(y).max(z).min(0.0);
    let (x, y, z) = (x.max(0.0), y.max(0.0), z.max(0.0));
    (x * x + y * y + z * z).sqrt() + inside - round
}

/// Cylinder along z.
#[inline(always)]
pub fn disc(r: F, z: F, radius: f32, half: f32, round: f32) -> F {
    let (x, y) = (r - (radius - round), z.abs() - (half - round));
    let inside = x.max(y).min(0.0);
    let (x, y) = (x.max(0.0), y.max(0.0));
    (x * x + y * y).sqrt() + inside - round
}

/// The smaller one, with a fillet of about the size `k`.
#[inline(always)]
pub fn melt(a: F, b: F, k: f32) -> F {
    let h = (k - (a - b).abs()).max(0.0) * (1.0 / k);
    a.min(b) - h * h * (k * 0.25)
}

/// `sin x cos y + sin y cos z + sin z cos x`, zero on the gyroid surface.
#[inline(always)]
pub fn gyroid(p: V) -> F {
    let (sx, cx) = p.x.sin_cos();
    let (sy, cy) = p.y.sin_cos();
    let (sz, cz) = p.z.sin_cos();
    sx.fma(cy, sy.fma(cz, sz * cx))
}

/// Drill the holes of a Menger sponge into the solid `d` (the cube -1..1, or
/// all space: the holes repeat). `holes[i]` is the progress of level `i`,
/// 0 = no hole, 1 = a third of the width. Holes smaller than `tiny` are left
/// out, they would only flicker. Also returns the level that cut the surface
/// here, 0 = none.
#[inline(always)]
pub fn sponge(p: V, mut d: F, holes: &[f32], tiny: F) -> (F, F) {
    let mut level = F::from(0.0);
    let mut s = 1.0;
    for (i, h) in holes.iter().enumerate() {
        if *h <= 0.0 {
            break;
        }
        // |a| = 1 in the middle of a hole, 0 at the edge of a cell.
        let a = V {
            x: (p.x * s).wrap(2.0).abs(),
            y: (p.y * s).wrap(2.0).abs(),
            z: (p.z * s).wrap(2.0).abs(),
        };
        // Here 0 is the middle.
        let ab = a.x.max(a.y);
        let bc = a.y.max(a.z);
        let ca = a.z.max(a.x);
        let seen = (0.667 / s - tiny) / tiny;
        let c = (seen.sat() * (h / 3.0) - 0.004 - ab.min(bc).min(ca)) * (1.0 / s);
        level = c.gt(d).pick((i + 1) as f32, level);
        d = d.max(c);
        s *= 3.0;
    }
    (d, level)
}

/// The same for both: where `m` is set the first one.
#[inline(always)]
pub fn choose(m: M, a: F, b: F) -> F {
    m.pick(a, b)
}
