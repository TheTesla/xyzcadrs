//! The balloons that `letters.py` has inflated.

use std::sync::OnceLock;

use crate::march::{mix3, P3};
use crate::mesh::{normals, Mesh};

pub struct Foil {
    faces: Vec<[u32; 3]>,
    /// Vertices of every frame; the lowest one is at z = 0.
    frames: Vec<Vec<P3>>,
    /// The balloon when it has come to rest.
    pub rest: Mesh,
    pub width: f32,
    pub height: f32,
    /// Lines along the middle of the strokes, for soft shadows.
    pub bones: Vec<[f32; 4]>,
}

/// Radius of the strokes of a full balloon.
pub const THICK: f32 = 0.125;
/// Half the width of a stroke of the empty one.
const FLAT: f32 = 0.21;
/// Frames per second of the simulation.
pub const RATE: f32 = 60.0;

fn bounds(points: &[P3]) -> (P3, P3) {
    points.iter().fold(([f32::MAX; 3], [f32::MIN; 3]), |(a, b), p| {
        (std::array::from_fn(|k| a[k].min(p[k])), std::array::from_fn(|k| b[k].max(p[k])))
    })
}

impl Foil {
    fn read(path: &std::path::Path) -> Foil {
        let data = std::fs::read(path)
            .unwrap_or_else(|e| panic!("{}: {e}; run letters.py first", path.display()));
        let word = |i: usize| -> [u8; 4] { data[4 * i..4 * i + 4].try_into().unwrap() };
        let (int, real) = (|i| u32::from_le_bytes(word(i)), |i| f32::from_le_bytes(word(i)));
        assert_eq!(&word(0), b"FOIL");
        let (nv, nf, nt) = (int(1) as usize, int(2) as usize, int(3) as usize);
        let faces: Vec<[u32; 3]> = (0..nf).map(|i| std::array::from_fn(|k| int(4 + 3 * i + k))).collect();
        let start = 4 + 3 * nf;
        let mut frames: Vec<Vec<P3>> = (0..nt)
            .map(|f| (0..nv).map(|i| std::array::from_fn(|k| real(start + 3 * (f * nv + i) + k))).collect())
            .collect();
        let (low, high) = bounds(&frames[nt - 1]);
        let (flat_low, flat_high) = bounds(&frames[0]);
        let middle = 0.5 * (low[0] + high[0]);
        let end = start + 3 * nt * nv;
        let bones = (0..int(end) as usize)
            .map(|i| {
                // The strokes shrink as they get round.
                std::array::from_fn(|k| {
                    let axis = if k % 2 == 0 { 0 } else { 2 };
                    let x = real(end + 1 + 4 * i + k);
                    let (a, b) = (flat_low[axis] + FLAT, flat_high[axis] - FLAT);
                    let (c, d) = (low[axis] + THICK, high[axis] - THICK);
                    c + (x - a) / (b - a) * (d - c) - [middle, 0.0, low[2]][axis]
                })
            })
            .collect();
        for f in &mut frames {
            let floor = bounds(f).0[2];
            f.iter_mut().for_each(|p| *p = [p[0] - middle, p[1], p[2] - floor]);
        }
        let last = &frames[nt - 1];
        let rest = Mesh::new(last, &normals(last, &faces), &faces, |_| 0.0);
        Foil { rest, width: high[0] - low[0], height: high[2] - low[2], bones, faces, frames }
    }

    /// The balloon `time` seconds after the air has been let in.
    pub fn at(&self, time: f32) -> Option<Mesh> {
        let f = time.max(0.0) * RATE;
        let i = f as usize;
        if i + 1 >= self.frames.len() {
            return None;
        }
        let (a, b, k) = (&self.frames[i], &self.frames[i + 1], f - i as f32);
        let now: Vec<P3> = a.iter().zip(b).map(|(a, b)| mix3(*a, *b, k)).collect();
        Some(Mesh::new(&now, &normals(&now, &self.faces), &self.faces, |_| 0.0))
    }
}

/// The letters of the word, read once.
pub fn word() -> &'static [Foil] {
    static WORD: OnceLock<Vec<Foil>> = OnceLock::new();
    WORD.get_or_init(|| {
        let folder = std::env::var("LETTERS").unwrap_or_else(|_| "letters".into());
        let folder = std::path::Path::new(&folder);
        "xyzcadrs".chars().map(|c| Foil::read(&folder.join(format!("{c}.foil")))).collect()
    })
}
