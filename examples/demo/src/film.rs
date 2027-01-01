//! From light to a picture: glow, tone curve, grain.

use rayon::prelude::*;

use crate::march::P3;

pub struct Film {
    pub w: usize,
    pub h: usize,
    /// Linear light.
    pub rgb: Vec<P3>,
    /// Radius in pixels over which the lens blurs here.
    pub blur: Vec<f32>,
    /// Share of color, 0 = black and white; empty = all in color.
    pub tone: Vec<f32>,
}

/// How a picture is developed.
#[derive(Clone, Copy, Debug)]
pub struct Develop {
    pub exposure: f32,
    /// Share of the light that the lens scatters.
    pub bloom: f32,
    /// Horizontal streaks of bright lights.
    pub streak: f32,
    pub vignette: f32,
    /// Color fringes towards the corners, in pixels at 1080 lines.
    pub fringe: f32,
    pub grain: f32,
    /// A flash light: first white, then too bright for a moment.
    pub flash: f32,
    /// 1 = black.
    pub fade: f32,
    pub saturation: f32,
}

impl Default for Develop {
    fn default() -> Self {
        Develop {
            exposure: 1.0,
            bloom: 0.06,
            streak: 0.0,
            vignette: 0.35,
            fringe: 1.0,
            grain: 0.012,
            flash: 0.0,
            fade: 0.0,
            saturation: 1.12,
        }
    }
}

type Plane = (usize, usize, Vec<P3>);

fn half(src: &Plane) -> Plane {
    let (w, h, a) = src;
    let (nw, nh) = (w.div_ceil(2).max(1), h.div_ceil(2).max(1));
    let at = |x: isize, y: isize| {
        a[y.clamp(0, *h as isize - 1) as usize * w + x.clamp(0, *w as isize - 1) as usize]
    };
    // Weights of a wide, soft filter: no shimmering of small lights.
    const K: [f32; 4] = [0.125, 0.375, 0.375, 0.125];
    let mut out = vec![[0.0; 3]; nw * nh];
    out.par_chunks_mut(nw).enumerate().for_each(|(y, line)| {
        for (x, o) in line.iter_mut().enumerate() {
            for (j, kj) in K.iter().enumerate() {
                for (i, ki) in K.iter().enumerate() {
                    let c = at(2 * x as isize + i as isize - 1, 2 * y as isize + j as isize - 1);
                    for k in 0..3 {
                        o[k] += c[k] * ki * kj;
                    }
                }
            }
        }
    });
    (nw, nh, out)
}

/// Value between the pixels, `x` and `y` in pixels of the plane.
#[inline(always)]
fn between(p: &Plane, x: f32, y: f32) -> P3 {
    let (w, h, a) = p;
    let (fx, fy) = (x.floor(), y.floor());
    let (u, v) = (x - fx, y - fy);
    let x0 = (fx.max(0.0) as usize).min(w - 1);
    let y0 = (fy.max(0.0) as usize).min(h - 1);
    let x1 = ((fx + 1.0).max(0.0) as usize).min(w - 1);
    let y1 = ((fy + 1.0).max(0.0) as usize).min(h - 1);
    let (a00, a10, a01, a11) = (a[y0 * w + x0], a[y0 * w + x1], a[y1 * w + x0], a[y1 * w + x1]);
    std::array::from_fn(|k| {
        (a00[k] * (1.0 - u) + a10[k] * u) * (1.0 - v) + (a01[k] * (1.0 - u) + a11[k] * u) * v
    })
}

/// Tone curve after Troy Sobotka's AgX: bright colors turn white gently.
#[inline(always)]
fn agx(c: P3, saturation: f32) -> P3 {
    let m = [
        0.842_479_06 * c[0] + 0.078_433_6 * c[1] + 0.079_223_745 * c[2],
        0.042_328_24 * c[0] + 0.878_468_64 * c[1] + 0.079_166_13 * c[2],
        0.042_375_65 * c[0] + 0.078_433_6 * c[1] + 0.879_142_97 * c[2],
    ];
    let (low, high) = (-12.473_93f32, 4.026_069f32);
    let mut t = m.map(|x| {
        let x = ((x.max(1e-10).log2() - low) / (high - low)).clamp(0.0, 1.0);
        let (x2, x4) = (x * x, x * x * x * x);
        15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x
            - 0.002_32
    });
    // A little more contrast and color than the neutral look.
    t = t.map(|x| x.max(0.0).powf(1.22));
    let luma = 0.2126 * t[0] + 0.7152 * t[1] + 0.0722 * t[2];
    t = t.map(|x| luma + (x - luma) * saturation * 1.18);
    let o = [
        1.196_879 * t[0] - 0.098_020_88 * t[1] - 0.099_029_74 * t[2],
        -0.052_896_85 * t[0] + 1.151_903_2 * t[1] - 0.098_961_18 * t[2],
        -0.052_971_64 * t[0] - 0.098_043_45 * t[1] + 1.151_073_7 * t[2],
    ];
    o.map(|x| x.clamp(0.0, 1.0))
}

fn noise(mut h: u32) -> f32 {
    h ^= h >> 16;
    h = h.wrapping_mul(0x7feb_352d);
    h ^= h >> 15;
    h = h.wrapping_mul(0x846c_a68b);
    h ^= h >> 16;
    h as f32 / u32::MAX as f32
}

impl Film {
    pub fn new(w: usize, h: usize) -> Film {
        Film { w, h, rgb: vec![[0.0; 3]; w * h], blur: vec![0.0; w * h], tone: vec![] }
    }

    /// Smooth the grain that few lens samples leave in blurred places.
    pub fn settle(&mut self, samples: usize) {
        if self.blur.iter().all(|b| *b < 0.5) {
            return;
        }
        let (w, h) = (self.w, self.h);
        let k = 1.5 / (samples as f32).sqrt();
        let src = std::mem::take(&mut self.rgb);
        let blur = &self.blur;
        // Points of a disc, evenly spread.
        let disc: Vec<(f32, f32)> = (0..20)
            .map(|i| {
                let r = ((i as f32 + 0.5) / 20.0).sqrt();
                let a = i as f32 * 2.399_963;
                (r * a.cos(), r * a.sin())
            })
            .collect();
        let mut out = vec![[0.0; 3]; w * h];
        out.par_chunks_mut(w).enumerate().for_each(|(y, line)| {
            for (x, o) in line.iter_mut().enumerate() {
                let here = y * w + x;
                let r = (blur[here] * k).min(9.0);
                if r < 0.6 {
                    *o = src[here];
                    continue;
                }
                let (mut sum, mut weight) = (src[here], 1.0);
                for (dx, dy) in &disc {
                    let (qx, qy) = (x as f32 + dx * r, y as f32 + dy * r);
                    let (qx, qy) = (qx.round() as isize, qy.round() as isize);
                    if qx < 0 || qy < 0 || qx >= w as isize || qy >= h as isize {
                        continue;
                    }
                    let q = qy as usize * w + qx as usize;
                    // Sharp places keep their light to themselves.
                    let g = (blur[q] * k / r).min(1.0);
                    for c in 0..3 {
                        sum[c] += src[q][c] * g;
                    }
                    weight += g;
                }
                *o = sum.map(|c| c / weight);
            }
        });
        self.rgb = out;
    }

    pub fn develop(&self, d: &Develop, seed: u32) -> Vec<u8> {
        let (w, h) = (self.w, self.h);
        let base: Plane = (w, h, self.rgb.clone());
        let scale = h as f32 / 1080.0;
        // Each level is half as large, so its light spreads twice as far.
        let mut levels = vec![half(&base)];
        while levels.len() < 7 && levels[levels.len() - 1].1 > 8 {
            levels.push(half(&levels[levels.len() - 1]));
        }
        let streak = (d.streak > 0.0).then(|| {
            let src = &levels[2.min(levels.len() - 1)];
            let (sw, sh, a) = src;
            let mut out = vec![[0f32; 3]; sw * sh];
            out.par_chunks_mut(*sw).enumerate().for_each(|(y, line)| {
                let row = &a[y * sw..(y + 1) * sw];
                let bright = |c: P3| {
                    let l = c[0].max(c[1]).max(c[2]);
                    let k = ((l - 1.2) / (l + 0.5)).max(0.0);
                    c.map(|x| x * k)
                };
                let fall = 1.0 - 0.035 / scale.max(0.2);
                for back in [false, true] {
                    let mut run = [0f32; 3];
                    for i in 0..*sw {
                        let x = if back { sw - 1 - i } else { i };
                        let c = bright(row[x]);
                        for k in 0..3 {
                            run[k] = run[k] * fall + c[k] * (1.0 - fall);
                            line[x][k] += run[k] * 0.5;
                        }
                    }
                }
            });
            (*sw, *sh, out)
        });
        let n = levels.len() as f32;
        let mut out = vec![0u8; w * h * 3];
        let (cx, cy) = (w as f32 / 2.0, h as f32 / 2.0);
        let far = cx * cx + cy * cy;
        out.par_chunks_mut(w * 3).enumerate().for_each(|(y, line)| {
            for x in 0..w {
                let (dx, dy) = (x as f32 - cx, y as f32 - cy);
                let r2 = (dx * dx + dy * dy) / far;
                let mut c = base.2[y * w + x];
                if d.fringe > 0.0 {
                    let k = d.fringe * scale * r2 / far.sqrt();
                    let (fx, fy) = (x as f32, y as f32);
                    c[0] = between(&base, fx + dx * k, fy + dy * k)[0];
                    c[2] = between(&base, fx - dx * k, fy - dy * k)[2];
                }
                let mut soft = [0f32; 3];
                for (i, level) in levels.iter().enumerate() {
                    let s = 0.5f32.powi(i as i32 + 1);
                    let b = between(level, (x as f32 + 0.5) * s - 0.5, (y as f32 + 0.5) * s - 0.5);
                    for k in 0..3 {
                        soft[k] += b[k] / n;
                    }
                }
                for k in 0..3 {
                    c[k] = c[k] * (1.0 - d.bloom) + soft[k] * d.bloom;
                }
                if let Some(s) = &streak {
                    let f = s.0 as f32 / w as f32;
                    let b = between(s, (x as f32 + 0.5) * f - 0.5, (y as f32 + 0.5) * f - 0.5);
                    let tint = [0.55, 0.75, 1.0];
                    for k in 0..3 {
                        c[k] += b[k] * d.streak * tint[k];
                    }
                }
                let dim = (1.0 - d.vignette * r2).max(0.0).powi(2) * d.exposure * (1.0 + 9.0 * d.flash * d.flash);
                let veil = 9.0 * d.flash.powi(6);
                let mut t = agx(c.map(|v| v * dim + veil), d.saturation);
                if let Some(k) = self.tone.get(y * w + x) {
                    // Old film: hard contrast and no color.
                    let l = (0.30 * t[0] + 0.59 * t[1] + 0.11 * t[2]).clamp(0.0, 1.0);
                    let l = l + 0.55 * l * (1.0 - l) * (2.0 * l - 0.85);
                    t = t.map(|x| l + (x - l) * k);
                }
                let id = (y * w + x) as u32;
                for k in 0..3 {
                    let g = noise(id.wrapping_mul(3).wrapping_add(k as u32 * 77 + seed * 7919));
                    let g2 = noise(id.wrapping_add(seed.wrapping_mul(0x9e37_79b9)));
                    let mut v = t[k] * (1.0 - d.fade);
                    // Grain is strongest in the middle tones.
                    v += (g2 - 0.5) * d.grain * (4.0 * v * (1.0 - v)).sqrt().max(0.15);
                    v = v * 255.0 + (g - 0.5);
                    line[x * 3 + k] = v.round().clamp(0.0, 255.0) as u8;
                }
            }
        });
        out
    }
}

pub fn write_png(path: &str, w: usize, h: usize, rgb: &[u8]) {
    let file = std::io::BufWriter::new(std::fs::File::create(path).expect("cannot write the image"));
    let mut e = png::Encoder::new(file, w as u32, h as u32);
    e.set_color(png::ColorType::Rgb);
    e.set_depth(png::BitDepth::Eight);
    e.write_header().and_then(|mut w| w.write_image_data(rgb)).expect("cannot write the image");
}
