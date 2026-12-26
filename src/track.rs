//! Follow the surface of a time-dependent field with a mesh of constant
//! topology.
//!
//! Meshing every frame anew is robust, but no vertex of one frame belongs to
//! a vertex of the next. Physics engines, motion blur and textures need that
//! relation. [`track`] takes the mesh of the first moment and carries its
//! vertices along: first the part as a whole (moving, turning, stretching), then
//! each one along its normal onto the surface.
//! As the time is a continuous parameter, a step that loses the surface is
//! simply halved until the motion is small compared to the mesh.
//!
//! The surface may move and deform freely, but must not split, merge or open
//! a hole.

use rayon::prelude::*;

use crate::{Error, Result};

/// Field with the time as second parameter.
pub trait MovingField: Fn([f64; 3], f64) -> u8 + Sync {}
impl<T: Fn([f64; 3], f64) -> u8 + Sync> MovingField for T {}

/// Smallest part of a time step before the surface counts as lost.
const DEEPEST: u32 = 12;
/// Share of vertices that may miss the surface; they follow their neighbours.
const STRAYS: f64 = 0.005;

/// Share of the area that may leave the surface, e.g. at sharp edges.
const UNCOVERED: f64 = 0.02;

/// Repetitions of the fit of the motion as a whole.
const FITS: usize = 3;
/// Resistance of the part as a whole to deformation.
const STIFFNESS: f64 = 0.02;

type V = [f64; 3];

fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn cross(u: V, v: V) -> V {
    [
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    ]
}
fn along(a: V, d: V, s: f64) -> V {
    [a[0] + d[0] * s, a[1] + d[1] * s, a[2] + d[2] * s]
}

struct Tracker<'a> {
    field: &'a dyn MovingField,
    triangles: &'a [[u32; 3]],
    /// Neighbours of vertex `i`: `ring[first[i]..first[i + 1]]`.
    first: Vec<usize>,
    ring: Vec<u32>,
    reach: f64,
}

impl Tracker<'_> {
    fn normals(&self, points: &[V]) -> Vec<V> {
        let mut n = vec![[0.0; 3]; points.len()];
        for t in self.triangles {
            let [a, b, c] = t.map(|i| points[i as usize]);
            let face = cross(sub(b, a), sub(c, a));
            for i in t {
                n[*i as usize] = along(n[*i as usize], face, 1.0);
            }
        }
        for v in &mut n {
            let l = dot(*v, *v).sqrt();
            *v = v.map(|c| if l > 0.0 { c / l } else { 0.0 });
        }
        n
    }

    /// Surface point on the way from `p` to `p + way`, seen from a point
    /// that is inside (`here`) or outside.
    fn cross(&self, p: V, way: V, here: bool, t: f64) -> Option<V> {
        const STEPS: usize = 8;
        let changed = |s: f64| ((self.field)(along(p, way, s), t) > 0) != here;
        let hit = (1..=STEPS).find(|&i| changed(i as f64 / STEPS as f64))?;
        let mut lo = (hit - 1) as f64 / STEPS as f64;
        let mut hi = hit as f64 / STEPS as f64;
        for _ in 0..24 {
            let mid = 0.5 * (lo + hi);
            if changed(mid) {
                hi = mid;
            } else {
                lo = mid;
            }
        }
        Some(along(p, way, 0.5 * (lo + hi)))
    }

    /// Nearest surface point in any direction. For sharp edges, where the
    /// normal of the mesh may miss the part.
    fn around(&self, p: V, here: bool, t: f64) -> Option<V> {
        let far = 0.35 * self.reach;
        let distance = |q: &V| {
            let d = sub(*q, p);
            dot(d, d)
        };
        (0..27)
            .filter(|&i| i != 13)
            .filter_map(|i| {
                let d = [i % 3, i / 3 % 3, i / 9].map(|c| f64::from(c) - 1.0);
                let l = far / dot(d, d).sqrt();
                self.cross(p, d.map(|c| c * l), here, t)
            })
            .min_by(|a, b| distance(a).total_cmp(&distance(b)))
    }

    /// Slide all vertices onto the surface at time `t`; `None` if too many
    /// do not find it nearby.
    fn project(&self, points: &[V], t: f64) -> Option<Vec<V>> {
        let normals = self.normals(points);
        let found: Vec<Option<V>> = points
            .par_iter()
            .zip(&normals)
            .map(|(&p, &n)| {
                // From inside outwards, from outside inwards: never towards
                // the opposite side of a thin part.
                let here = (self.field)(p, t) > 0;
                let way = if here { self.reach } else { -self.reach };
                self.cross(p, n.map(|c| c * way), here, t)
                    .or_else(|| self.around(p, here, t))
            })
            .collect();
        let lost = found.iter().filter(|p| p.is_none()).count();
        if lost as f64 > STRAYS * points.len() as f64 {
            return None;
        }
        let near = |i: usize| found[i].unwrap_or(points[i]);
        Some(
            (0..points.len())
                .map(|i| found[i].unwrap_or_else(|| self.centre(i, &near)))
                .collect(),
        )
    }

    /// Mean of the neighbours of vertex `i`.
    fn centre(&self, i: usize, at: &dyn Fn(usize) -> V) -> V {
        let ring = &self.ring[self.first[i]..self.first[i + 1]];
        if ring.is_empty() {
            return at(i);
        }
        let sum = ring
            .iter()
            .fold([0.0; 3], |s, &j| along(s, at(j as usize), 1.0));
        sum.map(|c| c / ring.len() as f64)
    }

    /// `points` moved, turned and stretched as a whole, as close as possible
    /// to the planes through `goal`.
    fn carry(&self, points: &[V], goal: &[V]) -> Vec<V> {
        const N: usize = 12;
        let count = points.len() as f64;
        let sum = points.iter().fold([0.0; 3], |s, &p| along(s, p, 1.0));
        let centre = sum.map(|c| c / count);
        let spread = points.iter().map(|&p| dot(sub(p, centre), sub(p, centre)));
        let size = (spread.sum::<f64>() / count).sqrt().max(f64::MIN_POSITIVE);
        // Point `[1, x, y, z]`, the coordinates in units of `size`.
        let place = |p: V| {
            let d = sub(p, centre);
            [1.0, d[0] / size, d[1] / size, d[2] / size]
        };
        // Least squares for the affine displacement, 4 values per axis.
        let mut m = [[0.0; N + 1]; N];
        for ((&p, &q), &n) in points.iter().zip(goal).zip(&self.normals(points)) {
            let at = place(p);
            let mut row = [0.0; N + 1];
            for (i, value) in row[..N].iter_mut().enumerate() {
                *value = n[i / 4] * at[i % 4];
            }
            row[N] = dot(sub(q, p), n);
            for (i, line) in m.iter_mut().enumerate() {
                for (value, r) in line.iter_mut().zip(row) {
                    *value += row[i] * r;
                }
            }
        }
        // Motions the surface does not show, like the spin of a ball, stay 0.
        for (i, line) in m.iter_mut().enumerate() {
            line[i] += 1e-3 * count;
        }
        // In doubt turned rather than sheared or stretched.
        for i in (0..N).filter(|i| i % 4 > 0) {
            let mirrored = 4 * (i % 4 - 1) + i / 4 + 1;
            m[i][i] += STIFFNESS * count;
            m[i][mirrored] += STIFFNESS * count;
        }
        for i in 0..N {
            let pivot = m[i];
            for (k, line) in m.iter_mut().enumerate() {
                if k != i {
                    let factor = line[i] / pivot[i];
                    line.iter_mut()
                        .zip(pivot)
                        .for_each(|(a, b)| *a -= factor * b);
                }
            }
        }
        let shift = |p: V| {
            let at = place(p);
            let part = |axis: usize| {
                (0..4)
                    .map(|c| {
                        let i = 4 * axis + c;
                        m[i][N] / m[i][i] * at[c]
                    })
                    .sum::<f64>()
            };
            [part(0), part(1), part(2)]
        };
        points.iter().map(|&p| along(p, shift(p), 1.0)).collect()
    }

    /// Let neighbours move alike within the surface: `from` are the places
    /// before the step. Keeps the pattern of the mesh.
    fn relax(&self, from: &[V], points: &[V]) -> Vec<V> {
        let normals = self.normals(points);
        let step: Vec<V> = points.iter().zip(from).map(|(&p, &q)| sub(p, q)).collect();
        let mut smooth = step.clone();
        for _ in 0..4 {
            smooth = (0..points.len())
                .into_par_iter()
                .map(|i| {
                    along(
                        smooth[i].map(|c| 0.5 * c),
                        self.centre(i, &|j| smooth[j]),
                        0.5,
                    )
                })
                .collect();
        }
        (0..points.len())
            .into_par_iter()
            .map(|i| {
                let d = sub(smooth[i], step[i]);
                along(along(points[i], d, 1.0), normals[i], -dot(d, normals[i]))
            })
            .collect()
    }

    /// Whether the triangles, not only their corners, lie on the surface. A
    /// new hole pushes the vertices aside, but triangles still span it.
    fn covers(&self, points: &[V], t: f64) -> bool {
        let (lost, all) = self
            .triangles
            .par_iter()
            .map(|c| {
                let [a, b, c] = c.map(|i| points[i as usize]);
                let n = cross(sub(b, a), sub(c, a));
                let area = dot(n, n).sqrt();
                let middle = along(along(a, b, 1.0), c, 1.0).map(|x| x / 3.0);
                let here = (self.field)(middle, t) > 0;
                let way = if here { self.reach } else { -self.reach } / area;
                let on = area == 0.0 || self.cross(middle, n.map(|x| x * way), here, t).is_some();
                (if on { 0.0 } else { area }, area)
            })
            .reduce(|| (0.0, 0.0), |x, y| (x.0 + y.0, x.1 + y.1));
        lost <= UNCOVERED * all
    }

    fn step(&self, points: &[V], from: f64, to: f64, depth: u32) -> Result<Vec<V>> {
        if let Some(moved) = self.project(points, to) {
            // Normals only show the motion across the surface. Moving the
            // whole part along first keeps the mesh from sliding off it.
            let (mut carried, mut moved) = (points.to_vec(), moved);
            for _ in 0..FITS {
                let next = self.carry(&carried, &moved);
                let Some(there) = self.project(&next, to) else {
                    break;
                };
                (carried, moved) = (next, there);
            }
            let even = self.relax(&carried, &moved);
            return Ok(self.project(&even, to).unwrap_or(moved));
        }
        let half = 0.5 * (from + to);
        if depth == DEEPEST || half == from || half == to {
            return Err(Error::LostSurface(to));
        }
        let points = self.step(points, from, half, depth + 1)?;
        self.step(&points, half, to, depth + 1)
    }
}

/// Carry the closed mesh `points`, `triangles` (normals outwards) along with
/// the surface of `field`. The mesh belongs to the first of `times`. `frame`
/// receives the vertices at each of them; returning `false` stops.
///
/// Edges should be of similar length: marching cubes meshes with their
/// slivers are better remeshed before.
pub fn track(
    field: &dyn MovingField,
    points: &[V],
    triangles: &[[u32; 3]],
    times: &[f64],
    frame: &mut dyn FnMut(usize, &[V]) -> bool,
) -> Result<()> {
    let n = points.len();
    if triangles.iter().flatten().any(|&i| i as usize >= n) {
        return Err(Error::InvalidMesh(
            "a triangle uses a missing vertex".into(),
        ));
    }
    let mut edges: Vec<[u32; 2]> = triangles
        .iter()
        .flat_map(|&[a, b, c]| [[a, b], [b, a], [b, c], [c, b], [c, a], [a, c]])
        .collect();
    edges.par_sort_unstable();
    edges.dedup();
    if edges.is_empty() {
        return Err(Error::InvalidMesh("no triangles".into()));
    }
    let long = |e: &[u32; 2]| {
        let d = sub(points[e[0] as usize], points[e[1] as usize]);
        dot(d, d).sqrt()
    };
    let mut first = vec![0; n + 1];
    for e in &edges {
        first[e[0] as usize + 1] += 1;
    }
    for i in 0..n {
        first[i + 1] += first[i];
    }
    let tracker = Tracker {
        field,
        triangles,
        first,
        ring: edges.iter().map(|e| e[1]).collect(),
        reach: 0.8 * edges.iter().map(long).sum::<f64>() / edges.len() as f64,
    };
    let mut now = points.to_vec();
    let mut before = times.first().copied().unwrap_or(0.0);
    for (i, &t) in times.iter().enumerate() {
        now = tracker.step(&now, before, t, 0)?;
        if !tracker.covers(&now, t) {
            return Err(Error::LostSurface(t));
        }
        before = t;
        if !frame(i, &now) {
            return Err(Error::Cancelled);
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::export::polygons_to_triangles;

    fn start(f: &dyn MovingField, res: f64) -> (Vec<V>, Vec<[u32; 3]>) {
        let m = crate::render_mesh(&|p: V| f(p, 0.0), res).unwrap();
        (m.vertices, polygons_to_triangles(&m.polygons))
    }

    #[test]
    fn fast_and_growing_ball() {
        // Moves several radii per frame.
        let centre = |t: f64| [30.0 * t, 4.0 * (3.0 * t).sin(), 0.0];
        let radius = |t: f64| 5.0 + 2.0 * t;
        let f = |p: V, t: f64| {
            let d = sub(p, centre(t));
            u8::from(dot(d, d) < radius(t) * radius(t))
        };
        let (points, triangles) = start(&f, 0.8);
        let times = [0.0, 0.5, 1.0, 1.5];
        let mut frames = 0;
        track(&f, &points, &triangles, &times, &mut |i, v| {
            frames += 1;
            assert_eq!(v.len(), points.len());
            let off = v.iter().map(|&p| {
                let d = sub(p, centre(times[i]));
                (dot(d, d).sqrt() - radius(times[i])).abs()
            });
            let bad = off.filter(|&e| e > 1e-3).count();
            assert!(bad <= v.len() / 200, "{bad} vertices off");
            true
        })
        .unwrap();
        assert_eq!(frames, 4);
    }

    #[test]
    fn thin_plate_keeps_its_sides() {
        let f = |p: V, t: f64| {
            let z = p[2] - 20.0 * t;
            u8::from(p[0].hypot(p[1]) < 8.0 && (-1.0..1.0).contains(&z))
        };
        let (points, triangles) = start(&f, 0.6);
        let volume = |v: &[V]| -> f64 {
            triangles
                .iter()
                .map(|t| {
                    let [a, b, c] = t.map(|i| v[i as usize]);
                    dot(
                        a,
                        [
                            b[1] * c[2] - b[2] * c[1],
                            b[2] * c[0] - b[0] * c[2],
                            b[0] * c[1] - b[1] * c[0],
                        ],
                    ) / 6.0
                })
                .sum()
        };
        let before = volume(&points);
        assert!(before > 0.0);
        track(&f, &points, &triangles, &[0.0, 1.0], &mut |_, v| {
            let now = volume(v);
            assert!((now / before - 1.0).abs() < 0.08, "{before} {now}");
            true
        })
        .unwrap();
    }

    #[test]
    fn turning_box_keeps_its_corners() {
        // A quarter turn with a step sideways; the faces stay flat and even.
        let f = |p: V, t: f64| {
            let (s, c) = (1.5 * t).sin_cos();
            let x = p[0] - 9.0 * t;
            let (u, v) = (c * x + s * p[1], c * p[1] - s * x);
            u8::from(u.abs() < 6.0 && v.abs() < 3.0 && p[2].abs() < 2.0)
        };
        let (points, triangles) = start(&f, 0.7);
        let times: Vec<f64> = (0..=10).map(|i| f64::from(i) / 10.0).collect();
        let mut last = Vec::new();
        track(&f, &points, &triangles, &times, &mut |_, v| {
            last = v.to_vec();
            true
        })
        .unwrap();
        // The same corner of the mesh is at the same place of the part.
        let (s, c) = 1.5f64.sin_cos();
        let far = points.iter().zip(&last).filter(|(p, q)| {
            let x = q[0] - 9.0;
            let back = [c * x + s * q[1], c * q[1] - s * x, q[2]];
            let d = sub(back, **p);
            dot(d, d).sqrt() > 1.0
        });
        let far = far.count();
        assert!(far * 50 < points.len(), "{far} of {}", points.len());
    }

    #[test]
    fn new_hole_is_an_error() {
        let f = |p: V, t: f64| {
            let r = p[0].hypot(p[1]);
            u8::from(r < 5.0 && p[2].abs() < 1.0 && (t < 0.5 || r > 4.0 * (t - 0.5)))
        };
        let (points, triangles) = start(&f, 0.5);
        let times: Vec<f64> = (0..25).map(|i| f64::from(i) / 24.0).collect();
        let r = track(&f, &points, &triangles, &times, &mut |_, _| true);
        assert!(matches!(r, Err(Error::LostSurface(t)) if t > 0.5), "{r:?}");
    }

    #[test]
    fn vanishing_surface_is_an_error() {
        let f = |p: V, t: f64| u8::from(dot(p, p) < 25.0 && t < 0.5);
        let (points, triangles) = start(&f, 1.0);
        let r = track(&f, &points, &triangles, &[0.0, 1.0], &mut |_, _| true);
        assert!(matches!(r, Err(Error::LostSurface(_))));
        let r = track(&f, &points, &[[0, 1, 9_999_999]], &[0.0], &mut |_, _| true);
        assert!(matches!(r, Err(Error::InvalidMesh(_))));
    }
}
