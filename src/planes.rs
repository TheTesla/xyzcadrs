//! Merge coplanar polygons into large flat faces before export.
//!
//! Marching cubes covers a flat face with at least one polygon per raster
//! cube. This stage finds the planes and re-covers each with as few
//! triangles as its outline needs (the idea of the plane detection in
//! [stl2step](https://github.com/TheTesla/stl2step), applied to the mesh
//! instead of a finished STL):
//!
//! 1. vertices closer than the noise level are welded (cut points of several
//!    raster edges may coincide in one raster corner),
//! 2. neighbouring triangles are grown into regions whose vertices all lie
//!    within `tol` of one common plane,
//! 3. vertices inside a region, and vertices on a straight border between
//!    two regions, are removed one by one and the hole is re-triangulated.
//!
//! A border vertex is always removed from both adjacent regions at once, so
//! no T-junctions appear: a watertight mesh stays watertight. Vertices at
//! open borders or non-manifold spots are never touched, and no vertex is
//! ever moved or created.

use std::collections::{HashMap, VecDeque};

use crate::error::{Error, Result};
use crate::export::polygons_to_triangles;
use crate::math::{add, cross, dot, norm, scale, sub};
use crate::mesh::MeshResult;

/// Suggested plane tolerance in mm: far above the bisection noise of the cut
/// points, far below any printable detail.
pub const DEFAULT_MERGE_TOL: f64 = 1e-5;

/// Upper bound for the welding distance in mm (about the f32 resolution of
/// STL coordinates), so that a coarse `tol` never collapses real edges.
const MAX_WELD: f64 = 1e-5;

/// Vertex degree limits of successive removal passes. Handling low degrees
/// first keeps the re-triangulated holes small.
const DEGREE_PASSES: [usize; 3] = [12, 32, 256];

const NONE: u32 = u32::MAX;

/// Counters of one plane-merging run.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct MergeStats {
    /// Planes made of at least two triangles.
    pub planes: usize,
    /// Triangles of the mesh before merging.
    pub triangles_before: usize,
    /// Triangles of the mesh after merging.
    pub triangles_after: usize,
}

impl MeshResult {
    /// Merge coplanar polygons of every material group, see [`merge_planes`].
    ///
    /// Replaces `groups` and `polygons` with the reduced triangles and drops
    /// vertices that are no longer referenced. `summary` keeps describing
    /// the original meshing.
    pub fn merge_planes(&mut self, tol: f64) -> Result<MergeStats> {
        let mut total = MergeStats::default();
        for (_, polys) in &mut self.groups {
            let (merged, s) = merge_planes(&self.vertices, polys, tol)?;
            *polys = merged;
            total.planes += s.planes;
            total.triangles_before += s.triangles_before;
            total.triangles_after += s.triangles_after;
        }

        let mut new_id = vec![NONE; self.vertices.len()];
        let mut kept = Vec::new();
        for v in self.groups.iter_mut().flat_map(|(_, p)| p).flatten() {
            let id = &mut new_id[*v as usize];
            if *id == NONE {
                *id = kept.len() as u32;
                kept.push(self.vertices[*v as usize]);
            }
            *v = *id;
        }
        self.vertices = kept;
        self.polygons = self
            .groups
            .iter()
            .flat_map(|(_, p)| p.iter().cloned())
            .collect();
        Ok(total)
    }
}

/// Merge coplanar neighbouring polygons and return the reduced triangles
/// (indices into the unchanged `vertices`).
///
/// `tol` is the largest distance in mm between a vertex and the plane, or
/// the straight border, it is merged into; see [`DEFAULT_MERGE_TOL`].
pub fn merge_planes(
    vertices: &[[f64; 3]],
    polygons: &[Vec<u32>],
    tol: f64,
) -> Result<(Vec<Vec<u32>>, MergeStats)> {
    if !(tol > 0.0 && tol.is_finite()) {
        return Err(Error::InvalidTolerance(tol));
    }
    let input = polygons_to_triangles(polygons);
    let triangles_before = input.len();
    let mut mesh = Mesh::new(vertices, weld(vertices, input, tol.min(MAX_WELD)), tol);
    let planes = mesh.find_planes();
    mesh.remove_vertices();
    let merged: Vec<Vec<u32>> = mesh
        .tris
        .iter()
        .filter(|t| t[0] != NONE)
        .map(|t| t.to_vec())
        .collect();
    let stats = MergeStats {
        planes,
        triangles_before,
        triangles_after: merged.len(),
    };
    Ok((merged, stats))
}

/// Contract all triangle edges not longer than `dist` and drop the triangles
/// that collapse. Every directed edge keeps its counterpart.
fn weld(vertices: &[[f64; 3]], mut tris: Vec<[u32; 3]>, dist: f64) -> Vec<[u32; 3]> {
    fn root(parent: &mut [u32], mut v: u32) -> u32 {
        while parent[v as usize] != v {
            parent[v as usize] = parent[parent[v as usize] as usize];
            v = parent[v as usize];
        }
        v
    }
    let mut parent: Vec<u32> = (0..vertices.len() as u32).collect();
    for t in &tris {
        for k in 0..3 {
            let (a, b) = (t[k], t[(k + 1) % 3]);
            if norm(sub(vertices[a as usize], vertices[b as usize])) <= dist {
                let (ra, rb) = (root(&mut parent, a), root(&mut parent, b));
                parent[ra.max(rb) as usize] = ra.min(rb);
            }
        }
    }
    for t in &mut tris {
        *t = t.map(|v| root(&mut parent, v));
    }
    tris.retain(|t| t[0] != t[1] && t[1] != t[2] && t[2] != t[0]);
    tris
}

/// Plane `n * x = d` with unit normal `n`.
#[derive(Clone, Copy)]
struct Plane {
    n: [f64; 3],
    d: f64,
}

impl Plane {
    fn dist(&self, p: [f64; 3]) -> f64 {
        (dot(self.n, p) - self.d).abs()
    }

    /// Two axes `(u, v)` spanning the plane, with `u x v = n`.
    fn axes(&self) -> [[f64; 3]; 2] {
        let a = self.n.map(f64::abs);
        let helper = if a[0] <= a[1] && a[0] <= a[2] {
            [1.0, 0.0, 0.0]
        } else if a[1] <= a[2] {
            [0.0, 1.0, 0.0]
        } else {
            [0.0, 0.0, 1.0]
        };
        let u = cross(helper, self.n);
        let u = scale(u, 1.0 / norm(u));
        [u, cross(self.n, u)]
    }
}

struct Mesh<'a> {
    pos: &'a [[f64; 3]],
    tol: f64,
    /// Triangles; removed ones are marked with [`NONE`] in the first slot.
    tris: Vec<[u32; 3]>,
    /// Plane index of every triangle.
    region: Vec<u32>,
    planes: Vec<Plane>,
    /// Triangles around every vertex.
    star: Vec<Vec<u32>>,
}

impl<'a> Mesh<'a> {
    fn new(pos: &'a [[f64; 3]], tris: Vec<[u32; 3]>, tol: f64) -> Self {
        let mut star = vec![Vec::new(); pos.len()];
        for (i, t) in tris.iter().enumerate() {
            for &v in t {
                star[v as usize].push(i as u32);
            }
        }
        Mesh {
            pos,
            tol,
            region: vec![NONE; tris.len()],
            tris,
            planes: Vec::new(),
            star,
        }
    }

    fn p(&self, v: u32) -> [f64; 3] {
        self.pos[v as usize]
    }

    /// Area vector (twice the area, along the normal) of a triangle.
    fn area(&self, t: u32) -> [f64; 3] {
        let [a, b, c] = self.tris[t as usize].map(|v| self.p(v));
        cross(sub(b, a), sub(c, a))
    }

    /// Smallest height of a triangle given its area vector.
    fn height(&self, t: u32, area: [f64; 3]) -> f64 {
        let [a, b, c] = self.tris[t as usize].map(|v| self.p(v));
        let longest = norm(sub(b, a)).max(norm(sub(c, b))).max(norm(sub(a, c)));
        norm(area) / longest
    }

    /// Triangles containing the directed edge `a -> b`.
    fn with_edge(&self, a: u32, b: u32) -> impl Iterator<Item = u32> + '_ {
        self.star[a as usize].iter().copied().filter(move |&t| {
            let t = self.tris[t as usize];
            (0..3).any(|k| t[k] == a && t[(k + 1) % 3] == b)
        })
    }

    /// The triangle on the other side of `a -> b`, if the edge is manifold.
    fn across(&self, a: u32, b: u32) -> Option<u32> {
        let mut other = self.with_edge(b, a);
        let t = other.next()?;
        (other.next().is_none() && self.with_edge(a, b).count() == 1).then_some(t)
    }

    /// Assign every triangle to a plane; returns the number of planes with
    /// at least two triangles.
    fn find_planes(&mut self) -> usize {
        // Large triangles define their plane most precisely: seed with them.
        let mut seeds: Vec<(f64, u32)> = (0..self.tris.len() as u32)
            .map(|t| (norm(self.area(t)), t))
            .collect();
        seeds.sort_by(|a, b| b.0.total_cmp(&a.0).then(a.1.cmp(&b.1)));
        let mut merged = 0;
        for (area, seed) in seeds {
            if self.region[seed as usize] == NONE {
                merged += usize::from(self.grow(seed, area) > 1);
            }
        }
        merged
    }

    /// Grow a new region from `seed`; returns its number of triangles.
    fn grow(&mut self, seed: u32, seed_area: f64) -> usize {
        let id = self.planes.len() as u32;
        self.region[seed as usize] = id;
        let mut members = vec![seed];
        let mut sum = self.area(seed);
        if seed_area <= 0.0 {
            // Collinear triangle without a plane of its own; the zero normal
            // keeps its vertices from being merged into this region.
            self.planes.push(Plane {
                n: [0.0; 3],
                d: 0.0,
            });
            return 1;
        }
        let mut plane = self.fit(&members, sum);
        let mut next_fit = 8;
        let mut i = 0;
        // Neighbours that missed the plane; retried once it is refined.
        let mut rejected: Vec<u32> = Vec::new();
        loop {
            while i < members.len() {
                let t = self.tris[members[i] as usize];
                i += 1;
                for k in 0..3 {
                    let Some(nb) = self.across(t[k], t[(k + 1) % 3]) else {
                        continue;
                    };
                    if self.region[nb as usize] != NONE {
                        continue;
                    }
                    if self.fits(nb, &plane) {
                        self.region[nb as usize] = id;
                        sum = add(sum, self.area(nb));
                        members.push(nb);
                    } else {
                        rejected.push(nb);
                    }
                }
                if members.len() >= next_fit {
                    next_fit = members.len() * 2;
                    plane = self.refine(&members, sum, plane);
                }
            }
            plane = self.refine(&members, sum, plane);
            let before = members.len();
            for nb in std::mem::take(&mut rejected) {
                if self.region[nb as usize] == NONE {
                    if self.fits(nb, &plane) {
                        self.region[nb as usize] = id;
                        sum = add(sum, self.area(nb));
                        members.push(nb);
                    } else {
                        rejected.push(nb);
                    }
                }
            }
            if members.len() == before {
                break;
            }
        }
        self.planes.push(plane);
        members.len()
    }

    /// Whether a triangle lies in the plane and faces the same way. The
    /// direction of slivers is noise and therefore ignored.
    fn fits(&self, t: u32, plane: &Plane) -> bool {
        if self.tris[t as usize]
            .iter()
            .any(|&v| plane.dist(self.p(v)) > self.tol)
        {
            return false;
        }
        let area = self.area(t);
        dot(area, plane.n) > 0.5 * norm(area) || self.height(t, area) <= self.tol
    }

    /// Plane through the members, normal from their summed area vectors.
    fn fit(&self, members: &[u32], sum: [f64; 3]) -> Plane {
        let n = scale(sum, 1.0 / norm(sum));
        let (mut lo, mut hi) = (f64::INFINITY, f64::NEG_INFINITY);
        for &t in members {
            for v in self.tris[t as usize] {
                let d = dot(n, self.p(v));
                lo = lo.min(d);
                hi = hi.max(d);
            }
        }
        Plane {
            n,
            d: 0.5 * (lo + hi),
        }
    }

    /// Re-fit the plane, but keep the old one if a member would leave it.
    fn refine(&self, members: &[u32], sum: [f64; 3], old: Plane) -> Plane {
        let new = self.fit(members, sum);
        let ok = members.iter().all(|&t| {
            self.tris[t as usize]
                .iter()
                .all(|&v| new.dist(self.p(v)) <= self.tol)
        });
        if ok {
            new
        } else {
            old
        }
    }

    /// Remove all vertices the planes and their straight borders don't need.
    fn remove_vertices(&mut self) {
        // Vertices already removed from a border edge `(min, max)`; checked
        // again on every extension so that errors cannot accumulate.
        let mut on_border: HashMap<(u32, u32), Vec<u32>> = HashMap::new();
        for limit in DEGREE_PASSES {
            let mut queue: VecDeque<u32> = (0..self.pos.len() as u32).collect();
            let mut queued = vec![true; self.pos.len()];
            while let Some(v) = queue.pop_front() {
                queued[v as usize] = false;
                let degree = self.star[v as usize].len();
                if degree < 3 || degree > limit {
                    continue;
                }
                let Some(ring) = self.ring(v) else { continue };
                if self.remove_vertex(v, &ring, &mut on_border) {
                    for (w, _) in ring {
                        if !std::mem::replace(&mut queued[w as usize], true) {
                            queue.push_back(w);
                        }
                    }
                }
            }
        }
    }

    /// Neighbours of `v` in cyclic order, each with the region of the
    /// triangle between it and the next one. `None` unless the triangles
    /// form exactly one closed fan.
    fn ring(&self, v: u32) -> Option<Vec<(u32, u32)>> {
        // (from, to, region) of the edge opposite to v.
        let mut open: Vec<(u32, u32, u32)> = self.star[v as usize]
            .iter()
            .map(|&t| {
                let tri = self.tris[t as usize];
                let k = tri.iter().position(|&w| w == v).unwrap();
                (tri[(k + 1) % 3], tri[(k + 2) % 3], self.region[t as usize])
            })
            .collect();
        let start = open[0].0;
        let mut at = start;
        let mut ring: Vec<(u32, u32)> = Vec::with_capacity(open.len());
        while !open.is_empty() {
            let i = open.iter().position(|e| e.0 == at)?;
            let (from, to, region) = open.swap_remove(i);
            if ring.iter().any(|&(w, _)| w == from) {
                return None;
            }
            ring.push((from, region));
            at = to;
        }
        (at == start).then_some(ring)
    }

    fn remove_vertex(
        &mut self,
        v: u32,
        ring: &[(u32, u32)],
        on_border: &mut HashMap<(u32, u32), Vec<u32>>,
    ) -> bool {
        let n = ring.len();
        // Ring positions where a new region starts.
        let cuts: Vec<usize> = (0..n)
            .filter(|&i| ring[i].1 != ring[(i + n - 1) % n].1)
            .collect();
        let key = |a: u32, b: u32| (a.min(b), a.max(b));
        let mut border = None;
        let mut new_tris: Vec<([u32; 3], u32)> = Vec::with_capacity(n);
        match cuts[..] {
            [] => {
                let loop_: Vec<u32> = ring.iter().map(|r| r.0).collect();
                if !self.triangulate(&loop_, ring[0].1, &mut new_tris) {
                    return false;
                }
            }
            [i, j] => {
                let (a, b) = (ring[i].0, ring[j].0);
                let mut removed = vec![v];
                for w in [a, b] {
                    removed.extend(on_border.get(&key(v, w)).into_iter().flatten());
                }
                if removed
                    .iter()
                    .any(|&r| segment_dist(self.p(r), self.p(a), self.p(b)) > self.tol)
                {
                    return false;
                }
                for (from, to) in [(i, j), (j, i + n)] {
                    let side: Vec<u32> = (from..=to).map(|k| ring[k % n].0).collect();
                    if !self.triangulate(&side, ring[from].1, &mut new_tris) {
                        return false;
                    }
                }
                border = Some((a, b, removed));
            }
            _ => return false, // corner of three or more planes
        }

        // A new edge must not exist elsewhere in the mesh already.
        for (i, (t, _)) in new_tris.iter().enumerate() {
            for k in 0..3 {
                let (a, b) = (t[k], t[(k + 1) % 3]);
                let taken = self
                    .with_edge(a, b)
                    .any(|t| !self.tris[t as usize].contains(&v));
                let twice = new_tris[..i]
                    .iter()
                    .any(|(s, _)| (0..3).any(|m| s[m] == a && s[(m + 1) % 3] == b));
                if taken || twice {
                    return false;
                }
            }
        }

        for t in std::mem::take(&mut self.star[v as usize]) {
            for w in self.tris[t as usize] {
                self.star[w as usize].retain(|&s| s != t);
            }
            self.tris[t as usize][0] = NONE;
        }
        for (t, region) in new_tris {
            let id = self.tris.len() as u32;
            self.tris.push(t);
            self.region.push(region);
            for w in t {
                self.star[w as usize].push(id);
            }
        }
        if let Some((a, b, removed)) = border {
            on_border.remove(&key(v, a));
            on_border.remove(&key(v, b));
            on_border.insert(key(a, b), removed);
        }
        true
    }

    /// Ear-clip the closed loop within the plane of `region`, best-shaped
    /// ear first. Fails instead of producing flipped or needle triangles.
    fn triangulate(&self, loop_: &[u32], region: u32, out: &mut Vec<([u32; 3], u32)>) -> bool {
        let plane = &self.planes[region as usize];
        if plane.n == [0.0; 3] {
            return false;
        }
        let [u, v] = plane.axes();
        let origin = self.p(loop_[0]);
        let mut rest: Vec<(u32, [f64; 2])> = loop_
            .iter()
            .map(|&w| {
                let d = sub(self.p(w), origin);
                (w, [dot(u, d), dot(v, d)])
            })
            .collect();
        while rest.len() >= 3 {
            let n = rest.len();
            let mut best: Option<(f64, usize)> = None;
            for i in 0..n {
                let [a, b, c] = [(i + n - 1) % n, i, (i + 1) % n];
                let quality = ear_quality(rest[a].1, rest[b].1, rest[c].1, self.tol);
                if quality <= best.map_or(0.0, |b| b.0) {
                    continue;
                }
                let blocked = (0..n).any(|k| {
                    k != a && k != b && k != c && {
                        let p = rest[k].1;
                        orient(rest[a].1, rest[b].1, p) >= 0.0
                            && orient(rest[b].1, rest[c].1, p) >= 0.0
                            && orient(rest[c].1, rest[a].1, p) >= 0.0
                    }
                });
                if !blocked {
                    best = Some((quality, i));
                }
            }
            let Some((_, i)) = best else { return false };
            let t = [rest[(i + n - 1) % n].0, rest[i].0, rest[(i + 1) % n].0];
            out.push((t, region));
            rest.remove(i);
        }
        true
    }
}

/// Twice the signed area of a 2D triangle (positive = counter-clockwise).
fn orient(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

/// Shape quality of a triangle (height / longest edge), 0 if it is flipped
/// or not higher than `min_height`.
fn ear_quality(a: [f64; 2], b: [f64; 2], c: [f64; 2], min_height: f64) -> f64 {
    let len = |p: [f64; 2], q: [f64; 2]| (q[0] - p[0]).hypot(q[1] - p[1]);
    let longest = len(a, b).max(len(b, c)).max(len(c, a));
    let height = orient(a, b, c) / longest;
    if height > min_height {
        height / longest
    } else {
        0.0
    }
}

/// Distance of `p` to the segment `a`-`b`.
fn segment_dist(p: [f64; 3], a: [f64; 3], b: [f64; 3]) -> f64 {
    let ab = sub(b, a);
    let s = (dot(sub(p, a), ab) / dot(ab, ab)).clamp(0.0, 1.0);
    norm(sub(p, add(a, scale(ab, s))))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// `n` x `n` unit squares in the plane z = 0 without a back side.
    fn sheet(n: u32) -> (Vec<[f64; 3]>, Vec<Vec<u32>>) {
        let w = n + 1;
        let verts = (0..w * w)
            .map(|i| [(i % w) as f64, (i / w) as f64, 0.0])
            .collect();
        let polys = (0..n * n)
            .map(|i| {
                let a = i / n * w + i % n;
                vec![a, a + 1, a + w + 1, a + w]
            })
            .collect();
        (verts, polys)
    }

    #[test]
    fn interior_goes_and_open_border_stays() {
        let (verts, polys) = sheet(8);
        let (merged, s) = merge_planes(&verts, &polys, 1e-5).unwrap();
        assert_eq!((s.planes, s.triangles_before), (1, 128));
        // 32 border vertices -> 30 triangles.
        assert_eq!((merged.len(), s.triangles_after), (30, 30));
        let area: f64 = merged
            .iter()
            .map(|t| {
                let [a, b, c] = [0, 1, 2].map(|k| verts[t[k] as usize]);
                0.5 * cross(sub(b, a), sub(c, a))[2]
            })
            .sum();
        assert!((area - 64.0).abs() < 1e-9);
    }

    #[test]
    fn bump_above_tolerance_is_kept() {
        let (mut verts, polys) = sheet(8);
        verts[40][2] = 1e-3;
        let (merged, _) = merge_planes(&verts, &polys, 1e-5).unwrap();
        assert!(merged.iter().flatten().any(|&v| v == 40));
        let (merged, _) = merge_planes(&verts, &polys, 1e-2).unwrap();
        assert!(!merged.iter().flatten().any(|&v| v == 40));
    }

    #[test]
    fn rejects_invalid_tolerance() {
        let (verts, polys) = sheet(1);
        for tol in [0.0, -1.0, f64::NAN, f64::INFINITY] {
            assert!(merge_planes(&verts, &polys, tol).is_err());
        }
    }
}
