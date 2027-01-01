//! Triangles, for what has been simulated elsewhere. A tree of boxes leads
//! 16 rays at a time to the triangles they may hit.

use crate::march::{add, cross, mul, sub, unit, P3};
use crate::simd::{v, F, M, V};

#[derive(Clone, Copy)]
struct Tri {
    a: P3,
    ab: P3,
    ac: P3,
    /// Normals of the corners; the last two relative to the first.
    n: [P3; 3],
    tag: f32,
}

#[derive(Clone, Copy)]
struct Node {
    low: P3,
    high: P3,
    /// First triangle of a leaf, else the right child; the left one follows
    /// its parent.
    next: u32,
    /// Number of triangles, 0 = not a leaf.
    count: u16,
    axis: u16,
}

#[derive(Default)]
pub struct Mesh {
    tris: Vec<Tri>,
    nodes: Vec<Node>,
}

/// Where rays meet a mesh.
#[derive(Clone, Copy)]
pub struct Hit {
    pub way: F,
    pub on: M,
    /// Not normalized.
    pub normal: V,
    pub tag: F,
}

impl Hit {
    pub fn none(far: F) -> Hit {
        Hit { way: far, on: M::NONE, normal: v(0.0, 0.0, 1.0), tag: 0.0.into() }
    }
}

/// Normals of the vertices: the mean of the faces around them.
pub fn normals(points: &[P3], faces: &[[u32; 3]]) -> Vec<P3> {
    let mut sum = vec![[0.0; 3]; points.len()];
    for f in faces {
        let [a, b, c] = f.map(|i| points[i as usize]);
        let n = cross(sub(b, a), sub(c, a));
        for i in f {
            sum[*i as usize] = add(sum[*i as usize], n);
        }
    }
    sum.into_iter().map(unit).collect()
}

const LEAF: usize = 4;

impl Mesh {
    /// `tag` names the faces, e.g. the color of each.
    pub fn new(points: &[P3], normals: &[P3], faces: &[[u32; 3]], tag: impl Fn(usize) -> f32) -> Mesh {
        let tris: Vec<Tri> = faces
            .iter()
            .enumerate()
            .map(|(i, f)| {
                let [a, b, c] = f.map(|i| points[i as usize]);
                let [na, nb, nc] = f.map(|i| normals[i as usize]);
                Tri { a, ab: sub(b, a), ac: sub(c, a), n: [na, sub(nb, na), sub(nc, na)], tag: tag(i) }
            })
            .collect();
        let mut items: Vec<(P3, P3, P3, u32)> = tris
            .iter()
            .enumerate()
            .map(|(i, t)| {
                let (b, c) = (add(t.a, t.ab), add(t.a, t.ac));
                let low: P3 = std::array::from_fn(|k| t.a[k].min(b[k]).min(c[k]));
                let high: P3 = std::array::from_fn(|k| t.a[k].max(b[k]).max(c[k]));
                (low, high, mul(add(low, high), 0.5), i as u32)
            })
            .collect();
        let mut mesh = Mesh { tris: Vec::with_capacity(tris.len()), nodes: Vec::with_capacity(tris.len()) };
        if !items.is_empty() {
            mesh.grow(&mut items, &tris);
        }
        mesh
    }

    fn grow(&mut self, items: &mut [(P3, P3, P3, u32)], tris: &[Tri]) {
        let (mut low, mut high) = ([f32::MAX; 3], [f32::MIN; 3]);
        let (mut cl, mut ch) = (low, high);
        for (a, b, c, _) in items.iter() {
            for k in 0..3 {
                low[k] = low[k].min(a[k]);
                high[k] = high[k].max(b[k]);
                cl[k] = cl[k].min(c[k]);
                ch[k] = ch[k].max(c[k]);
            }
        }
        let size = sub(ch, cl);
        let axis = if size[0] >= size[1].max(size[2]) { 0 } else if size[1] >= size[2] { 1 } else { 2 };
        let at = self.nodes.len();
        if items.len() <= LEAF || size[axis] <= 0.0 {
            let first = self.tris.len() as u32;
            self.tris.extend(items.iter().map(|i| tris[i.3 as usize]));
            self.nodes.push(Node { low, high, next: first, count: items.len() as u16, axis: axis as u16 });
            return;
        }
        self.nodes.push(Node { low, high, next: 0, count: 0, axis: axis as u16 });
        // Cut where the boxes get small: the best of 12 places.
        const BINS: usize = 12;
        let scale = BINS as f32 / size[axis];
        let bin = |c: &P3| (((c[axis] - cl[axis]) * scale) as usize).min(BINS - 1);
        let mut boxes = [([f32::MAX; 3], [f32::MIN; 3], 0usize); BINS];
        for (a, b, c, _) in items.iter() {
            let s = &mut boxes[bin(c)];
            for k in 0..3 {
                s.0[k] = s.0[k].min(a[k]);
                s.1[k] = s.1[k].max(b[k]);
            }
            s.2 += 1;
        }
        let sweep = |range: &mut dyn Iterator<Item = usize>| {
            let (mut l, mut h, mut n) = ([f32::MAX; 3], [f32::MIN; 3], 0);
            let mut cost = [0.0f32; BINS];
            for i in range {
                for k in 0..3 {
                    l[k] = l[k].min(boxes[i].0[k]);
                    h[k] = h[k].max(boxes[i].1[k]);
                }
                n += boxes[i].2;
                let d = sub(h, l);
                cost[i] = if n == 0 { 0.0 } else { (d[0] * d[1] + d[1] * d[2] + d[2] * d[0]) * n as f32 };
            }
            cost
        };
        let (left, right) = (sweep(&mut (0..BINS)), sweep(&mut (0..BINS).rev()));
        let best = (0..BINS - 1).min_by(|a, b| (left[*a] + right[a + 1]).total_cmp(&(left[*b] + right[b + 1]))).unwrap();
        let mut cut = 0;
        for i in 0..items.len() {
            if bin(&items[i].2) <= best {
                items.swap(i, cut);
                cut += 1;
            }
        }
        if cut == 0 || cut == items.len() {
            cut = items.len() / 2;
            items.select_nth_unstable_by(cut, |a, b| a.2[axis].total_cmp(&b.2[axis]));
        }
        let (l, r) = items.split_at_mut(cut);
        self.grow(l, tris);
        self.nodes[at].next = self.nodes.len() as u32;
        self.grow(r, tris);
    }

    /// Follow rays that are `on` up to `hit.way`.
    #[inline(always)]
    pub fn cast(&self, o: V, d: V, near: f32, on: M, hit: &mut Hit) {
        if self.nodes.is_empty() {
            return;
        }
        let inv = v(1.0 / d.x, 1.0 / d.y, 1.0 / d.z);
        let sign = [d.x.store()[7] < 0.0, d.y.store()[7] < 0.0, d.z.store()[7] < 0.0];
        let mut stack = [0u32; 64];
        let mut top = 1;
        while top > 0 {
            top -= 1;
            let at = stack[top] as usize;
            let n = &self.nodes[at];
            let (x0, x1) = ((F::from(n.low[0]) - o.x) * inv.x, (F::from(n.high[0]) - o.x) * inv.x);
            let (y0, y1) = ((F::from(n.low[1]) - o.y) * inv.y, (F::from(n.high[1]) - o.y) * inv.y);
            let (z0, z1) = ((F::from(n.low[2]) - o.z) * inv.z, (F::from(n.high[2]) - o.z) * inv.z);
            let a = x0.min(x1).max(y0.min(y1)).max(z0.min(z1)).max(near);
            let b = x0.max(x1).min(y0.max(y1)).min(z0.max(z1)).min(hit.way);
            if !(on & a.le(b)).any() {
                continue;
            }
            if n.count == 0 {
                let (l, r) = (at as u32 + 1, n.next);
                let (first, second) = if sign[n.axis as usize] { (r, l) } else { (l, r) };
                stack[top] = second;
                stack[top + 1] = first;
                top += 2;
                continue;
            }
            for t in &self.tris[n.next as usize..n.next as usize + n.count as usize] {
                let (ab, ac) = (V::from(t.ab), V::from(t.ac));
                let p = d.cross(ac);
                let det = ab.dot(p);
                let k = 1.0 / det;
                let s = o - V::from(t.a);
                let u = s.dot(p) * k;
                let q = s.cross(ab);
                let w = d.dot(q) * k;
                let way = ac.dot(q) * k;
                let inside = on
                    & (u + 1e-5).gt(0.0)
                    & (w + 1e-5).gt(0.0)
                    & (u + w).lt(1.0 + 1e-5)
                    & way.gt(near)
                    & way.lt(hit.way);
                if inside.any() {
                    hit.way = inside.pick(way, hit.way);
                    hit.on = hit.on | inside;
                    let normal = V::from(t.n[0]) + V::from(t.n[1]) * u + V::from(t.n[2]) * w;
                    hit.normal = inside.pick3(normal, hit.normal);
                    hit.tag = inside.pick(t.tag, hit.tag);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A ball of triangles must be hit where the formula says.
    #[test]
    fn rays_find_the_ball() {
        let n = 90;
        let mut points = vec![];
        let mut faces = vec![];
        for i in 0..=n {
            for j in 0..2 * n {
                let (a, b) = (i as f32 / n as f32 * 3.14159265, j as f32 / n as f32 * 3.14159265);
                points.push([a.sin() * b.cos(), a.sin() * b.sin(), a.cos()]);
                if i < n {
                    let at = |i: usize, j: usize| (i * 2 * n + j % (2 * n)) as u32;
                    faces.push([at(i, j), at(i + 1, j), at(i + 1, j + 1)]);
                    faces.push([at(i, j), at(i + 1, j + 1), at(i, j + 1)]);
                }
            }
        }
        let mesh = Mesh::new(&points, &points, &faces, |i| (i % 7) as f32);
        for k in 0..200 {
            let h = crate::simd::hash(F::load(&std::array::from_fn(|i| i as f32)), (k as f32).into(), 0.5.into());
            let g = crate::simd::hash(F::load(&std::array::from_fn(|i| i as f32)), (k as f32).into(), 7.5.into());
            let o = v(h * 2.6 - 1.3, g * 2.6 - 1.3, 3.0);
            let d = v(g * 0.2 - 0.1, h * 0.2 - 0.1, -1.0).unit();
            let mut hit = Hit::none(100.0.into());
            mesh.cast(o, d, 0.0, M::ALL, &mut hit);
            let b = o.dot(d);
            let c = o.dot(o) - 1.0;
            let root = (b * b - c).store();
            let (way, b, on) = (hit.way.store(), b.store(), hit.on.pick(1.0, 0.0).store());
            for i in 0..16 {
                if root[i] > 0.02 {
                    assert!(on[i] > 0.0 && (way[i] - (-b[i] - root[i].sqrt())).abs() < 0.01);
                } else if root[i] < -0.001 {
                    assert!(on[i] == 0.0);
                }
            }
        }
    }
}
