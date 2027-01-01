//! Draws the pictures that `film.py` describes.
//!
//!     eight still scene.bin out.png
//!     eight reel  scene.bin out.mkv --fps=24
//!
//! A scene file holds one picture after the other, each complete: camera,
//! light, materials and things. All numbers are 32 bit, little endian.

mod denoise;
mod draw;
mod paint;
mod things;

use std::io::{BufReader, Read, Write};

use demo::film::{write_png, Develop};
use draw::{cam, Lamp, Look, Scene, Tone};
use paint::{Map, Stuff};
use things::{Prim, Thing, Things};

fn arg(name: &str) -> Option<String> {
    let key = format!("--{name}=");
    std::env::args().find_map(|a| a.strip_prefix(&key).map(str::to_string))
}

const MAGIC: u32 = 0x3854_4845;

fn numbers(r: &mut impl Read, n: usize) -> Option<Vec<f32>> {
    let mut raw = vec![0u8; n * 4];
    r.read_exact(&mut raw).ok()?;
    Some(raw.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect())
}

fn three(a: &[f32]) -> [f32; 3] {
    [a[0], a[1], a[2]]
}

fn nine(a: &[f32]) -> [f32; 9] {
    std::array::from_fn(|i| a[i])
}

/// The next picture, and for how many frames it stands.
fn read(r: &mut impl Read) -> Option<(Scene, usize)> {
    let head: Vec<u32> = numbers(r, 8)?.iter().map(|x| x.to_bits()).collect();
    assert_eq!(head[0], MAGIC, "not a scene file");
    let [_, looks, things, prims, mats, lamps, tones, hold] = std::array::from_fn(|i| head[i] as usize);
    let l = numbers(r, looks)?;
    let t = numbers(r, things * 16)?;
    let p = numbers(r, prims * 24)?;
    let m = numbers(r, mats * 24)?;
    let a = numbers(r, lamps * 16)?;
    let o = numbers(r, tones * 8)?;
    let mut c = cam(three(&l[0..]), three(&l[3..]), l[6]);
    (c.half, c.focus, c.lens, c.fish) = (l[7], l[8], l[9], l[10] > 0.5);
    let look = Look {
        cam: c,
        sky: three(&l[11..]),
        zenith: three(&l[14..]),
        ambient: three(&l[17..]),
        haze: l[20],
        mist: three(&l[21..]),
        tone: l[24],
        samples: l[25] as usize,
        seed: l[26] as u32,
    };
    let develop = Develop {
        exposure: l[27],
        bloom: l[28],
        streak: l[29],
        vignette: l[30],
        fringe: l[31],
        grain: l[32],
        flash: l[33],
        fade: l[34],
        saturation: l[35],
    };
    let all = t
        .chunks_exact(16)
        .map(|a| Thing {
            first: a[0] as u32,
            count: a[1] as u32,
            tone: a[2],
            group: a[3].abs() as u8 / 4,
            seen: a[3] as u32 & 1 != 0,
            casts: a[3] as u32 & 2 != 0,
            at: three(&a[4..]),
            rot: nine(&a[7..]),
            lo: [0.0; 3],
            hi: [0.0; 3],
        })
        .collect();
    let same = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0];
    let prims = p
        .chunks_exact(24)
        .map(|a| Prim {
            kind: a[0] as u8,
            op: a[1] as u8,
            mat: a[2] as u16,
            k: a[3],
            at: three(&a[4..]),
            rot: nine(&a[7..]),
            turned: nine(&a[7..]) != same && a[0] as u8 != things::kind::WIRE,
            size: [a[16], a[17], a[18], a[19]],
            round: a[20],
            shell: a[21],
            twin: a[22] > 0.5,
        })
        .collect();
    let stuff = m
        .chunks_exact(24)
        .map(|a| Stuff {
            kind: a[0] as u8,
            a: three(&a[1..]),
            b: three(&a[4..]),
            rough: a[7],
            f0: a[8],
            metal: a[9],
            sheen: a[10],
            glow: a[11],
            scale: a[12],
            bump: a[13],
            map: a[14] as i32,
            size: [a[15], a[16]],
            shift: [a[17], a[18]],
            extra: a[19],
            clay: a[20],
            lamp: a[21] > 0.5,
        })
        .collect();
    let lamps = a
        .chunks_exact(16)
        .map(|a| Lamp {
            at: three(a),
            radius: a[3],
            rgb: three(&a[4..]),
            dir: three(&a[7..]),
            cone: [a[10], a[11]],
            shaft: a[12],
        })
        .collect();
    let tones = o
        .chunks_exact(8)
        .map(|a| Tone {
            plane: a[0] > 0.5,
            at: three(&a[1..]),
            radius: a[4],
            soft: a[5],
            group: a[6] as u8,
            share: a[7],
        })
        .collect();
    Some((Scene { look, develop, things: Things::new(all, prims), stuff, lamps, tones }, hold))
}

/// Pictures on walls and screens, all in one file.
fn maps(path: &str) -> Vec<Map> {
    let Ok(raw) = std::fs::read(path) else { return vec![] };
    let word = |i: usize| u32::from_le_bytes([raw[i], raw[i + 1], raw[i + 2], raw[i + 3]]) as usize;
    let linear = |b: u8| {
        let x = f32::from(b) / 255.0;
        if x < 0.04045 { x / 12.92 } else { ((x + 0.055) / 1.055).powf(2.4) }
    };
    let table: Vec<f32> = (0..=255).map(linear).collect();
    let mut out = vec![];
    let mut at = 4;
    for _ in 0..word(0) {
        let (w, h) = (word(at), word(at + 4));
        at += 8;
        let px = raw[at..at + w * h * 4].chunks_exact(4);
        let px = px.map(|p| [table[p[0] as usize], table[p[1] as usize], table[p[2] as usize], f32::from(p[3]) / 255.0]);
        out.push(Map { w, h, at: px.collect() });
        at += w * h * 4;
    }
    out
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).filter(|a| !a.starts_with("--")).collect();
    let (w, h) = arg("size")
        .and_then(|s| s.split_once('x').map(|(a, b)| (a.parse().unwrap(), b.parse().unwrap())))
        .unwrap_or((960, 540));
    let quality = arg("denoise").map_or(6, |s| s.parse().unwrap());
    let maps = maps(&arg("maps").unwrap_or_else(|| args[1].replace(".bin", ".maps")));
    let mut from = BufReader::new(std::fs::File::open(&args[1]).expect("cannot open the scene"));
    match args[0].as_str() {
        "still" => {
            let mut i = 0;
            while let Some((mut s, _)) = read(&mut from) {
                if let Some(n) = arg("spp") {
                    s.look.samples = n.parse().unwrap();
                }
                let t0 = std::time::Instant::now();
                let film = s.draw(&maps, w, h, 0);
                let t1 = t0.elapsed().as_secs_f32();
                let film = if quality > 0 { s.draw(&maps, w, h, quality) } else { film };
                let t2 = t0.elapsed().as_secs_f32();
                let path = if i == 0 { args[2].clone() } else { args[2].replace(".png", &format!("-{i}.png")) };
                write_png(&path, w, h, &film.develop(&s.develop, i));
                println!("{} things, {} shapes: light {t1:.2} s, smoothing {:.2} s", s.things.all.len(), s.things.prims.len(), t2 - 2.0 * t1);
                i += 1;
            }
        }
        "reel" => {
            let fps = arg("fps").unwrap_or_else(|| "24".into());
            let now = format!("{}.part", args[2]);
            let mut child = std::process::Command::new("ffmpeg")
                .args(["-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", &format!("{w}x{h}")])
                .args(["-r", &fps, "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12"])
                .args(["-pix_fmt", "yuv444p", "-colorspace", "bt709", "-color_primaries", "bt709"])
                .args(["-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709", "-f", "matroska", &now])
                .stdin(std::process::Stdio::piped())
                .spawn()
                .expect("cannot start ffmpeg");
            let mut to = child.stdin.take().unwrap();
            let (mut n, mut drawn) = (0u32, 0);
            let t0 = std::time::Instant::now();
            while let Some((mut s, hold)) = read(&mut from) {
                if let Some(n) = arg("spp") {
                    s.look.samples = n.parse().unwrap();
                }
                let film = s.draw(&maps, w, h, quality);
                drawn += 1;
                for _ in 0..hold.max(1) {
                    to.write_all(&film.develop(&s.develop, n)).expect("ffmpeg has stopped");
                    n += 1;
                }
            }
            drop(to);
            assert!(child.wait().unwrap().success(), "ffmpeg failed");
            std::fs::rename(&now, &args[2]).expect("cannot rename the film");
            let s = t0.elapsed().as_secs_f32();
            println!("{}: {n} frames, {drawn} pictures, {:.2} s each", args[2], s / drawn.max(1) as f32);
        }
        other => panic!("unknown command {other}"),
    }
}
