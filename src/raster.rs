//! Software rasterizer: turn a mesh into an image, given a camera and light
//! sources. Runs on the CPU without any graphics API, so it works headless
//! and many frames can be rendered in parallel.

use std::path::Path;

use crate::error::{Error, Result};
use crate::export::{gen_color, polygons_to_triangles};
use crate::math::{add, cross, dot, norm, scale, sub};
use crate::mesh::MeshResult;

/// Perspective camera: position and orientation in mm.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Camera {
    /// Position of the camera.
    pub position: [f64; 3],
    /// Point the camera looks at (centre of the image).
    pub target: [f64; 3],
    /// Direction that points up in the image. If it is parallel to the
    /// viewing direction, another axis is used instead.
    pub up: [f64; 3],
    /// Vertical field of view in degrees.
    pub fov: f64,
}

impl Camera {
    /// Camera at `position` looking at the point `target`, z axis up.
    pub fn look_at(position: [f64; 3], target: [f64; 3]) -> Self {
        Camera {
            position,
            target,
            up: [0.0, 0.0, 1.0],
            fov: 40.0,
        }
    }

    /// Camera at `position` looking along `direction`, z axis up.
    pub fn looking_along(position: [f64; 3], direction: [f64; 3]) -> Self {
        Self::look_at(position, add(position, direction))
    }

    /// Camera on a sphere around `target`. Azimuth 0 looks from +x, 90 from
    /// +y; elevation 90 looks from the top. Angles in degrees.
    pub fn orbit(target: [f64; 3], distance: f64, azimuth: f64, elevation: f64) -> Self {
        let (sa, ca) = azimuth.to_radians().sin_cos();
        let (se, ce) = elevation.to_radians().sin_cos();
        Self::look_at(add(target, scale([ce * ca, ce * sa, se], distance)), target)
    }

    /// Replace the up direction.
    pub fn with_up(mut self, up: [f64; 3]) -> Self {
        self.up = up;
        self
    }

    /// Replace the vertical field of view (degrees).
    pub fn with_fov(mut self, fov: f64) -> Self {
        self.fov = fov;
        self
    }

    /// Orthonormal basis `(right, up, forward)`.
    fn basis(&self) -> Result<[[f64; 3]; 3]> {
        let bad = |what: &str| Err(Error::InvalidVideo(format!("{what} ({self:?})")));
        if !(self.fov > 0.0 && self.fov < 180.0) {
            return bad("camera fov must be between 0 and 180 degrees");
        }
        let forward = sub(self.target, self.position);
        let len = norm(forward);
        if !(len > 0.0 && len.is_finite()) {
            return bad("camera position and target must be finite and different");
        }
        let forward = scale(forward, 1.0 / len);
        for up in [self.up, [0.0, 1.0, 0.0], [1.0, 0.0, 0.0]] {
            let up_len = norm(up);
            let right = cross(forward, up);
            let right_len = norm(right);
            if up_len.is_finite() && right_len > 1e-9 * up_len {
                let right = scale(right, 1.0 / right_len);
                return Ok([right, cross(right, forward), forward]);
            }
        }
        bad("camera up direction is invalid")
    }
}

/// Kind of a light source.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum LightKind {
    /// Uniform light from everywhere.
    Ambient,
    /// Parallel light travelling along this direction (like the sun).
    Directional([f64; 3]),
    /// Light radiating from this position; brightness does not decrease with
    /// the distance.
    Point([f64; 3]),
}

/// A light source.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Light {
    /// Kind and placement.
    pub kind: LightKind,
    /// Linear RGB brightness; `[1.0; 3]` lights a surface facing the light
    /// with exactly its material color.
    pub color: [f64; 3],
    /// Parts cast shadows in this light. Directional lights only.
    pub shadow: bool,
}

impl Light {
    /// White ambient light.
    pub fn ambient(intensity: f64) -> Self {
        Light {
            kind: LightKind::Ambient,
            color: [intensity; 3],
            shadow: false,
        }
    }

    /// White parallel light travelling along `direction`.
    pub fn directional(direction: [f64; 3], intensity: f64) -> Self {
        Light {
            kind: LightKind::Directional(direction),
            color: [intensity; 3],
            shadow: false,
        }
    }

    /// White light at `position`.
    pub fn point(position: [f64; 3], intensity: f64) -> Self {
        Light {
            kind: LightKind::Point(position),
            color: [intensity; 3],
            shadow: false,
        }
    }

    /// Tint the light: multiplies its brightness per RGB channel.
    pub fn with_color(mut self, rgb: [f64; 3]) -> Self {
        for (c, f) in self.color.iter_mut().zip(rgb) {
            *c *= f;
        }
        self
    }

    /// Let the parts cast shadows. Only directional lights support this.
    pub fn with_shadow(mut self) -> Self {
        self.shadow = true;
        self
    }

    fn check(&self) -> Result<()> {
        if self.shadow && !matches!(self.kind, LightKind::Directional(_)) {
            return Err(Error::InvalidVideo(
                "only directional lights can cast shadows".into(),
            ));
        }
        let placed = match self.kind {
            LightKind::Ambient => true,
            LightKind::Directional(d) => norm(d) > 0.0 && norm(d).is_finite(),
            LightKind::Point(p) => norm(p).is_finite(),
        };
        if placed && self.color.iter().all(|c| c.is_finite() && *c >= 0.0) {
            Ok(())
        } else {
            Err(Error::InvalidVideo(format!("invalid light {self:?}")))
        }
    }
}

/// Appearance settings of the rasterizer.
#[derive(Debug, Clone, PartialEq)]
pub struct Style {
    /// Image width in pixels.
    pub width: u32,
    /// Image height in pixels.
    pub height: u32,
    /// Antialiasing: `samples` x `samples` samples per pixel.
    pub samples: u32,
    /// Background color, sRGB in `0..=1`.
    pub background: [f64; 3],
    /// Colors by material id (sRGB in `0..=1`) replacing the preview palette
    /// [`gen_color`].
    pub colors: Vec<(u8, [f64; 3])>,
    /// Faces meeting at less than this angle (degrees) are shaded smoothly,
    /// others keep a visible edge. `0` shows every triangle.
    pub crease_angle: f64,
    /// Edge length of the shadow maps in pixels. Each map spans the whole
    /// scene, larger scenes need more for sharp shadows.
    pub shadow_map: u32,
}

impl Default for Style {
    fn default() -> Self {
        Style {
            width: 1280,
            height: 720,
            samples: 2,
            background: [0.93, 0.94, 0.96],
            colors: Vec::new(),
            crease_angle: 30.0,
            shadow_map: 2048,
        }
    }
}

impl Style {
    /// Reject sizes and colors that cannot be rendered.
    pub fn check(&self) -> Result<()> {
        let bad = |msg: String| Err(Error::InvalidVideo(msg));
        let (w, h, s) = (self.width, self.height, self.samples);
        if w == 0 || h == 0 || w > 16384 || h > 16384 {
            return bad(format!("image size must be 1..=16384 pixels, got {w}x{h}"));
        }
        if !(1..=8).contains(&s) {
            return bad(format!("samples must be 1..=8, got {s}"));
        }
        if !(0.0..=180.0).contains(&self.crease_angle) {
            return bad(format!(
                "crease angle must be 0..=180 degrees, got {}",
                self.crease_angle
            ));
        }
        if !(16..=16384).contains(&self.shadow_map) {
            return bad(format!(
                "shadow map size must be 16..=16384, got {}",
                self.shadow_map
            ));
        }
        let colors = self.colors.iter().map(|(_, c)| c);
        for c in colors.chain([&self.background]) {
            if !c.iter().all(|v| (0.0..=1.0).contains(v)) {
                return bad(format!("color components must be 0..=1, got {c:?}"));
            }
        }
        Ok(())
    }
}

/// An 8-bit sRGB image, rows from top to bottom.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Image {
    /// Width in pixels.
    pub width: u32,
    /// Height in pixels.
    pub height: u32,
    /// `width * height * 3` bytes, RGB.
    pub rgb: Vec<u8>,
}

impl Image {
    /// Color of the pixel in column `x`, row `y`.
    pub fn pixel(&self, x: u32, y: u32) -> [u8; 3] {
        let i = (y as usize * self.width as usize + x as usize) * 3;
        [self.rgb[i], self.rgb[i + 1], self.rgb[i + 2]]
    }

    /// Write the image as PNG.
    pub fn write_png(&self, path: impl AsRef<Path>) -> Result<()> {
        let file = std::io::BufWriter::new(std::fs::File::create(path)?);
        let mut enc = png::Encoder::new(file, self.width, self.height);
        enc.set_color(png::ColorType::Rgb);
        enc.set_depth(png::BitDepth::Eight);
        enc.set_source_srgb(png::SrgbRenderingIntent::Perceptual);
        let io = |e: png::EncodingError| Error::Io(e.into());
        let mut w = enc.write_header().map_err(io)?;
        w.write_image_data(&self.rgb).map_err(io)?;
        w.finish().map_err(io)
    }
}

fn to_linear(c: f64) -> f64 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

fn to_srgb8(c: f64) -> u8 {
    let c = c.clamp(0.0, 1.0);
    let s = if c <= 0.0031308 {
        12.92 * c
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    };
    (s * 255.0).round() as u8
}

fn unit(v: [f64; 3]) -> [f64; 3] {
    let len = norm(v);
    if len > 0.0 {
        scale(v, 1.0 / len)
    } else {
        v
    }
}

/// Shading normals per triangle corner: the area-weighted mean of the
/// normals around the vertex, limited to faces within the crease angle.
fn corner_normals(
    vertex_count: usize,
    tris: &[[u32; 3]],
    face: &[[f64; 3]],
    crease_angle: f64,
) -> Vec<[[f32; 3]; 3]> {
    // Triangles around each vertex, as one flat list with start offsets.
    let mut start = vec![0u32; vertex_count + 1];
    for t in tris {
        for &v in t {
            start[v as usize + 1] += 1;
        }
    }
    for i in 0..vertex_count {
        start[i + 1] += start[i];
    }
    let mut fill = start.clone();
    let mut around = vec![0u32; tris.len() * 3];
    for (i, t) in tris.iter().enumerate() {
        for &v in t {
            around[fill[v as usize] as usize] = i as u32;
            fill[v as usize] += 1;
        }
    }
    let units: Vec<[f64; 3]> = face.iter().map(|&n| unit(n)).collect();
    let min_dot = crease_angle.to_radians().cos();
    tris.iter()
        .enumerate()
        .map(|(i, t)| {
            t.map(|v| {
                let mut sum = face[i];
                let range = start[v as usize] as usize..start[v as usize + 1] as usize;
                for &j in &around[range] {
                    let j = j as usize;
                    if j != i && dot(units[i], units[j]) > min_dot {
                        sum = add(sum, face[j]);
                    }
                }
                unit(sum).map(|c| c as f32)
            })
        })
        .collect()
}

/// Render `mesh` as seen by `camera`. `None` renders the empty background.
pub fn rasterize(
    mesh: Option<&MeshResult>,
    camera: &Camera,
    lights: &[Light],
    style: &Style,
) -> Result<Image> {
    style.check()?;
    let basis = camera.basis()?;
    for light in lights {
        light.check()?;
    }
    let mut tris: Vec<[u32; 3]> = Vec::new();
    let mut albedo: Vec<([f64; 3], usize)> = Vec::new(); // color, end index
    if let Some(mesh) = mesh {
        for (m, polys) in &mesh.groups {
            tris.extend(polygons_to_triangles(polys));
            let custom = style.colors.iter().rev().find(|(id, _)| id == m);
            let color = custom.map_or_else(|| gen_color(*m), |&(_, c)| c);
            albedo.push((color.map(to_linear), tris.len()));
        }
    }
    let verts: &[[f64; 3]] = mesh.map_or(&[], |m| &m.vertices);

    let ss = style.samples as usize;
    let (w, h) = (style.width as usize * ss, style.height as usize * ss);
    let (cx, cy) = (w as f64 / 2.0, h as f64 / 2.0);
    let focal = cy / (camera.fov.to_radians() / 2.0).tan();

    // Visibility: nearest triangle per sample. 1/z is linear in the image.
    let view: Vec<[f64; 3]> = verts
        .iter()
        .map(|&v| {
            let d = sub(v, camera.position);
            basis.map(|axis| dot(axis, d))
        })
        .collect();
    let mut depth = vec![0f32; w * h];
    let mut nearest = vec![u32::MAX; w * h];
    for (i, t) in tris.iter().enumerate() {
        let corners = t.map(|v| view[v as usize]);
        let (poly, n) = clip_near(corners);
        for k in 2..n {
            let screen = [poly[0], poly[k - 1], poly[k]].map(|p| {
                [
                    cx + p[0] / p[2] * focal,
                    cy - p[1] / p[2] * focal,
                    1.0 / p[2],
                ]
            });
            fill_triangle(screen, w, h, |idx, inv_z| {
                if inv_z as f32 > depth[idx] {
                    depth[idx] = inv_z as f32;
                    nearest[idx] = i as u32;
                }
            });
        }
    }

    let face: Vec<[f64; 3]> = tris
        .iter()
        .map(|t| {
            let [a, b, c] = t.map(|v| verts[v as usize]);
            cross(sub(b, a), sub(c, a))
        })
        .collect();
    let normals = corner_normals(verts.len(), &tris, &face, style.crease_angle);
    let background = style.background.map(to_linear);
    let shadows: Vec<Option<ShadowMap>> = lights
        .iter()
        .map(|light| match light.kind {
            LightKind::Directional(d) if light.shadow && !tris.is_empty() => {
                Some(ShadowMap::new(verts, &tris, d, style.shadow_map as usize))
            }
            _ => None,
        })
        .collect();

    let shade = |idx: usize| -> [f64; 3] {
        let i = nearest[idx] as usize;
        if nearest[idx] == u32::MAX {
            return background;
        }
        let (x, y) = ((idx % w) as f64 + 0.5, (idx / w) as f64 + 0.5);
        let ray = add(
            basis[2],
            add(
                scale(basis[0], (x - cx) / focal),
                scale(basis[1], (cy - y) / focal),
            ),
        );
        let [a, b, c] = tris[i].map(|v| verts[v as usize]);
        let bary = intersect(camera.position, ray, a, b, c);
        let blend = |p: [[f64; 3]; 3]| {
            add(
                add(scale(p[0], bary[0]), scale(p[1], bary[1])),
                scale(p[2], bary[2]),
            )
        };
        let pos = blend([a, b, c]);
        let to_eye = unit(scale(ray, -1.0));
        let mut n = unit(blend(normals[i].map(|n| n.map(f64::from))));
        // Two-sided: surfaces seen from the inside are lit as well.
        if dot(face[i], ray) > 0.0 {
            n = scale(n, -1.0);
        }
        let color = albedo[albedo.partition_point(|&(_, end)| end <= i)].0;
        let mut out = [0.0; 3];
        for (light, shadow) in lights.iter().zip(&shadows) {
            let (mut diffuse, mut specular) = match light.kind {
                LightKind::Ambient => (1.0, 0.0),
                LightKind::Directional(d) => reflect(n, to_eye, unit(scale(d, -1.0))),
                LightKind::Point(p) => reflect(n, to_eye, unit(sub(p, pos))),
            };
            if let (Some(map), true) = (shadow, diffuse > 0.0) {
                let lit = map.lit(pos, n);
                diffuse *= lit;
                specular *= lit;
            }
            for k in 0..3 {
                out[k] += light.color[k] * (color[k] * diffuse + specular);
            }
        }
        out.map(|c| c.min(1.0))
    };

    let mut rgb = Vec::with_capacity(style.width as usize * style.height as usize * 3);
    for py in 0..style.height as usize {
        for px in 0..style.width as usize {
            let mut sum = [0.0; 3];
            for sy in 0..ss {
                for sx in 0..ss {
                    sum = add(sum, shade((py * ss + sy) * w + px * ss + sx));
                }
            }
            rgb.extend(sum.map(|c| to_srgb8(c / (ss * ss) as f64)));
        }
    }
    Ok(Image {
        width: style.width,
        height: style.height,
        rgb,
    })
}

/// Depth image of the scene as seen by a directional light.
struct ShadowMap {
    /// Right, up and direction towards the light.
    axes: [[f64; 3]; 3],
    low: [f64; 2],
    texel: f64,
    size: usize,
    /// Height towards the light of the topmost surface per texel.
    top: Vec<f32>,
}

impl ShadowMap {
    fn new(verts: &[[f64; 3]], tris: &[[u32; 3]], direction: [f64; 3], size: usize) -> Self {
        let to_light = unit(scale(direction, -1.0));
        let helper = if to_light[2].abs() < 0.9 {
            [0.0, 0.0, 1.0]
        } else {
            [1.0, 0.0, 0.0]
        };
        let right = unit(cross(helper, to_light));
        let axes = [right, cross(to_light, right), to_light];
        let seen: Vec<[f64; 3]> = verts.iter().map(|&v| axes.map(|a| dot(a, v))).collect();
        let fold =
            |k: usize, start: f64, f: fn(f64, f64) -> f64| seen.iter().map(|v| v[k]).fold(start, f);
        let low = [0, 1].map(|k| fold(k, f64::INFINITY, f64::min));
        let high = [0, 1].map(|k| fold(k, f64::NEG_INFINITY, f64::max));
        let span = (high[0] - low[0]).max(high[1] - low[1]).max(1e-9);
        let texel = span / size as f64;
        let mut top = vec![f32::NEG_INFINITY; size * size];
        for t in tris {
            let corners = t.map(|v| {
                let [x, y, z] = seen[v as usize];
                [(x - low[0]) / texel, (y - low[1]) / texel, z]
            });
            fill_triangle(corners, size, size, |idx, z| {
                top[idx] = top[idx].max(z as f32);
            });
        }
        ShadowMap {
            axes,
            low,
            texel,
            size,
            top,
        }
    }

    /// Lit fraction (soft edge over a few texels) of a surface point.
    fn lit(&self, pos: [f64; 3], normal: [f64; 3]) -> f64 {
        // Lift the point off its surface, so that it does not shade itself.
        let p = add(pos, scale(normal, 2.0 * self.texel));
        let [x, y, z] = self.axes.map(|a| dot(a, p));
        let (u, v) = (
            (x - self.low[0]) / self.texel,
            (y - self.low[1]) / self.texel,
        );
        let z = (z + self.texel) as f32;
        let (fu, fv) = ((u - 0.5).floor(), (v - 0.5).floor());
        let (du, dv) = (u - 0.5 - fu, v - 0.5 - fv);
        // 3 x 3 box filter with bilinear weights: 4 x 4 texels.
        let weights = |d: f64| [1.0 - d, 1.0, 1.0, d];
        let mut sum = 0.0;
        for (j, wv) in weights(dv).into_iter().enumerate() {
            for (i, wu) in weights(du).into_iter().enumerate() {
                let (tx, ty) = (fu as i64 - 1 + i as i64, fv as i64 - 1 + j as i64);
                let inside = 0..self.size as i64;
                let free = !inside.contains(&tx)
                    || !inside.contains(&ty)
                    || self.top[ty as usize * self.size + tx as usize] <= z;
                if free {
                    sum += wu * wv;
                }
            }
        }
        sum / 9.0
    }
}

/// Diffuse and specular (Blinn-Phong) reflection factors.
fn reflect(n: [f64; 3], to_eye: [f64; 3], to_light: [f64; 3]) -> (f64, f64) {
    let diffuse = dot(n, to_light);
    if diffuse <= 0.0 {
        return (0.0, 0.0);
    }
    let half = unit(add(to_eye, to_light));
    (diffuse, 0.15 * dot(n, half).max(0.0).powi(40))
}

/// Cut a triangle in view space at the near plane; returns the remaining
/// polygon (up to 4 corners) and its corner count.
fn clip_near(t: [[f64; 3]; 3]) -> ([[f64; 3]; 4], usize) {
    const NEAR: f64 = 1e-3; // mm
    let mut out = [[0.0; 3]; 4];
    let mut n = 0;
    for i in 0..3 {
        let (a, b) = (t[i], t[(i + 1) % 3]);
        if a[2] >= NEAR {
            out[n] = a;
            n += 1;
        }
        if (a[2] >= NEAR) != (b[2] >= NEAR) {
            let u = (NEAR - a[2]) / (b[2] - a[2]);
            out[n] = add(a, scale(sub(b, a), u));
            out[n][2] = NEAR;
            n += 1;
        }
    }
    (out, n)
}

/// Call `plot(sample index, 1/z)` for every sample centre inside the screen
/// triangle (corners: x, y, 1/z).
fn fill_triangle(t: [[f64; 3]; 3], w: usize, h: usize, mut plot: impl FnMut(usize, f64)) {
    let [a, b, c] = t;
    let area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    if area == 0.0 || !area.is_finite() {
        return;
    }
    // Range of sample centres (i + 0.5) within the bounding box.
    let range = |k: usize, size: usize| {
        let lo = a[k].min(b[k]).min(c[k]);
        let hi = a[k].max(b[k]).max(c[k]);
        let from = (lo - 0.5).ceil().clamp(0.0, size as f64) as usize;
        let to = ((hi - 0.5).floor() + 1.0).clamp(0.0, size as f64) as usize;
        from..to
    };
    let xs = range(0, w);
    for y in range(1, h) {
        let py = y as f64 + 0.5;
        for x in xs.clone() {
            let px = x as f64 + 0.5;
            let wb = ((px - a[0]) * (c[1] - a[1]) - (py - a[1]) * (c[0] - a[0])) / area;
            let wc = ((b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])) / area;
            let wa = 1.0 - wb - wc;
            // Tolerance: no gaps between neighbouring triangles.
            if wa >= -1e-9 && wb >= -1e-9 && wc >= -1e-9 {
                plot(y * w + x, wa * a[2] + wb * b[2] + wc * c[2]);
            }
        }
    }
}

/// Barycentric coordinates of the point where the ray meets the triangle,
/// clamped to the triangle.
fn intersect(o: [f64; 3], d: [f64; 3], a: [f64; 3], b: [f64; 3], c: [f64; 3]) -> [f64; 3] {
    let (e1, e2) = (sub(b, a), sub(c, a));
    let p = cross(d, e2);
    let det = dot(e1, p);
    if det == 0.0 {
        return [1.0 / 3.0; 3];
    }
    let s = sub(o, a);
    let u = (dot(s, p) / det).clamp(0.0, 1.0);
    let v = (dot(d, cross(s, e1)) / det).clamp(0.0, 1.0 - u);
    [1.0 - u - v, u, v]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mesh::render_fixed_lattice;

    fn ball(c: [f64; 3], r: f64) -> MeshResult {
        let f = move |p: [f64; 3]| {
            let d = sub(p, c);
            u8::from(dot(d, d) < r * r)
        };
        render_fixed_lattice(&f, 0.5, -100.0, 100.0, 0, None).unwrap()
    }

    fn style() -> Style {
        Style {
            width: 101,
            height: 101,
            background: [0.0, 0.0, 1.0],
            ..Style::default()
        }
    }

    const BLUE: [u8; 3] = [0, 0, 255];

    #[test]
    fn projection_has_the_right_size_and_orientation() {
        // From +x: +y is right, +z is up in the image.
        let cam = Camera::orbit([0.0; 3], 100.0, 0.0, 0.0);
        let lights = [Light::ambient(1.0)];
        // One sample per pixel, so that no partly covered pixels are counted.
        let single = Style {
            samples: 1,
            ..style()
        };
        let img = rasterize(Some(&ball([0.0; 3], 10.0)), &cam, &lights, &single).unwrap();
        let covered = img.rgb.chunks(3).filter(|p| p[0] > 95).count() as f64;
        // Silhouette radius of a sphere at distance D: f * r / sqrt(D² - r²).
        let r = 50.5 / 20f64.to_radians().tan() * 10.0 / 9900f64.sqrt();
        let expected = std::f64::consts::PI * r * r;
        assert!(
            (covered / expected - 1.0).abs() < 0.03,
            "{covered} {expected}"
        );

        let img = rasterize(Some(&ball([0.0, 20.0, 20.0], 5.0)), &cam, &lights, &style()).unwrap();
        assert_ne!(img.pixel(78, 22), BLUE);
        for (x, y) in [(22, 22), (22, 78), (78, 78)] {
            assert_eq!(img.pixel(x, y), BLUE);
        }
    }

    #[test]
    fn ambient_light_reproduces_the_material_color() {
        let cam = Camera::orbit([0.0; 3], 100.0, 30.0, 20.0);
        let mut style = style();
        style.colors = vec![(1, [1.0, 0.5, 0.0])];
        let img = rasterize(
            Some(&ball([0.0; 3], 10.0)),
            &cam,
            &[Light::ambient(1.0)],
            &style,
        );
        assert_eq!(img.unwrap().pixel(50, 50), [255, 128, 0]);
    }

    #[test]
    fn lights_come_from_the_right_side() {
        let mesh = ball([0.0; 3], 10.0);
        let cam = Camera::orbit([0.0; 3], 100.0, 0.0, 0.0);
        for light in [
            Light::directional([0.0, -1.0, 0.0], 1.0), // travels towards -y
            Light::point([0.0, 100.0, 0.0], 1.0),
        ] {
            let img = rasterize(Some(&mesh), &cam, &[light], &style()).unwrap();
            assert!(img.pixel(61, 50)[0] > 150, "{light:?}");
            assert_eq!(img.pixel(39, 50), [0, 0, 0], "{light:?}");
        }
    }

    #[test]
    fn nearer_surface_hides_the_farther_one() {
        let mut mesh = ball([0.0; 3], 5.0);
        let near = ball([20.0, 0.0, 0.0], 5.0);
        let shift = mesh.vertices.len() as u32;
        mesh.vertices.extend(near.vertices);
        let polys = near.polygons.iter();
        let polys = polys.map(|p| p.iter().map(|v| v + shift).collect());
        mesh.groups.insert(0, (2, polys.collect()));
        let mut style = style();
        style.colors = vec![(1, [1.0, 0.0, 0.0]), (2, [0.0, 1.0, 0.0])];
        for (azimuth, color) in [(0.0, [0, 255, 0]), (180.0, [255, 0, 0])] {
            let cam = Camera::orbit([10.0, 0.0, 0.0], 100.0, azimuth, 0.0);
            let img = rasterize(Some(&mesh), &cam, &[Light::ambient(1.0)], &style).unwrap();
            assert_eq!(img.pixel(50, 50), color);
        }
    }

    #[test]
    fn camera_inside_the_part_sees_only_walls() {
        let cam = Camera::looking_along([0.0; 3], [1.0, 0.2, 0.1]).with_fov(120.0);
        let lights = [Light::point([0.0; 3], 1.0)];
        let img = rasterize(Some(&ball([0.0; 3], 10.0)), &cam, &lights, &style()).unwrap();
        assert!(img.rgb.chunks(3).all(|p| p[0] > 100));
    }

    #[test]
    fn view_from_the_top_works_with_the_default_up_direction() {
        let cam = Camera::look_at([0.0, 0.0, 50.0], [0.0; 3]);
        let img = rasterize(Some(&ball([0.0; 3], 5.0)), &cam, &[], &style()).unwrap();
        assert_eq!(img.pixel(50, 50), [0, 0, 0]);
    }

    #[test]
    fn shadows_fall_away_from_the_light() {
        // A ball above a floor, seen from the top; light travels to +x.
        let f = |p: [f64; 3]| {
            let floor = p[2] < 0.0 && p.iter().all(|c| c.abs() < 20.0);
            u8::from(floor)
        };
        let mut mesh = render_fixed_lattice(&f, 0.5, -100.0, 100.0, 0, None).unwrap();
        let above = ball([0.0, 0.0, 10.0], 3.0);
        let shift = mesh.vertices.len() as u32;
        mesh.vertices.extend(above.vertices);
        let polys = above.polygons.iter();
        let polys = polys.map(|p| p.iter().map(|v| v + shift).collect());
        mesh.groups.push((1, polys.collect()));
        let cam = Camera::look_at([0.0, 0.0, 100.0], [0.0; 3]); // image up = +y
        let light = Light::directional([1.0, 0.0, -1.0], 1.0);
        let draw = |light| rasterize(Some(&mesh), &cam, &[light], &style()).unwrap();
        let (plain, shaded) = (draw(light), draw(light.with_shadow()));
        // 10 mm to the right: floor point under the shadow; 72 mm = 101 px.
        assert!(plain.pixel(64, 50)[0] > 100);
        assert_eq!(shaded.pixel(64, 50), [0, 0, 0]);
        // Everything that is not shaded looks the same (no self shadowing).
        for (x, y) in [(36, 50), (50, 50), (47, 48), (60, 70), (30, 30)] {
            assert_eq!(plain.pixel(x, y), shaded.pixel(x, y), "{x} {y}");
        }
        assert!(rasterize(None, &cam, &[Light::ambient(1.0).with_shadow()], &style()).is_err());
    }

    #[test]
    fn invalid_setups_are_rejected() {
        let ok = Camera::orbit([0.0; 3], 10.0, 0.0, 0.0);
        let cams = [
            Camera::look_at([1.0; 3], [1.0; 3]),
            Camera::look_at([f64::NAN; 3], [1.0; 3]),
            ok.with_fov(180.0),
            ok.with_up([f64::NAN; 3]).with_fov(f64::NAN),
        ];
        for cam in cams {
            assert!(rasterize(None, &cam, &[], &style()).is_err(), "{cam:?}");
        }
        for light in [Light::directional([0.0; 3], 1.0), Light::ambient(-1.0)] {
            assert!(rasterize(None, &ok, &[light], &style()).is_err());
        }
    }
}
