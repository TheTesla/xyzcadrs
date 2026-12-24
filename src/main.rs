//! Command line interface of xyzcadrs.

use std::time::Instant;

use clap::{Parser, Subcommand};
use xyzcadrs::export::write_obj;
use xyzcadrs::mesh::render;
use xyzcadrs::render::{check_merge_tol, merge_message, report};
use xyzcadrs::validate::{read_stl, stats};
use xyzcadrs::video::{default_lights, render_video, Frame, VideoOptions};

#[derive(Parser)]
#[command(
    name = "xyzcadrs",
    version,
    about = "Functional CAD: render f(x,y,z) material fields to 3D-printable STL/OBJ",
    long_about = "Rust port of xyzcad. Describe a part as a function from 3D coordinates to a \
                  material id (0 = air) and render it to a watertight STL or colored OBJ."
)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// List the built-in example fields.
    List,
    /// Render a built-in example field to STL or OBJ.
    Render {
        /// Name of the built-in example (see `list`).
        example: String,
        /// Raster resolution in mm (smaller = finer = slower).
        #[arg(short, long)]
        res: Option<f64>,
        /// Output file: `*.stl` (binary STL) or `*.obj` (colored OBJ + MTL).
        #[arg(short, long, default_value = "output.stl")]
        out: String,
        /// Merge coplanar polygons into few large triangles before export,
        /// optionally with a tolerance in mm (`--merge-planes=TOL`).
        #[arg(
            short,
            long,
            value_name = "TOL",
            num_args = 0..=1,
            require_equals = true,
            default_missing_value = "0.00001"
        )]
        merge_planes: Option<f64>,
    },
    /// Render an animated built-in example to a video, without mesh files.
    Video {
        /// Name of the animated example (see `list`).
        example: String,
        /// Output file: `*.mp4`, `*.mov`, `*.mkv`, `*.webm`, `*.gif` (need
        /// ffmpeg) or an image sequence such as `frame_%04d.png`.
        #[arg(short, long, default_value = "output.mp4")]
        out: String,
        /// Raster resolution in mm (smaller = finer = slower).
        #[arg(short, long)]
        res: Option<f64>,
        /// Frames per second.
        #[arg(long, default_value_t = 25.0)]
        fps: f64,
        /// Length in seconds.
        #[arg(short, long)]
        duration: Option<f64>,
        /// Image size in pixels.
        #[arg(short, long, value_name = "WxH", default_value = "1280x720", value_parser = parse_size)]
        size: (u32, u32),
        /// Antialiasing: N x N samples per pixel.
        #[arg(long, value_name = "N", default_value_t = 2)]
        samples: u32,
        /// Frames computed at the same time (0 = one per CPU thread).
        #[arg(short, long, default_value_t = 0)]
        parallel: usize,
    },
    /// Validate an STL file: watertightness, volume, bounding box.
    Validate {
        /// Path to the STL file (binary or ASCII).
        path: String,
        /// Decimal places used for vertex welding before the edge checks.
        #[arg(long, default_value_t = 5)]
        weld_decimals: u32,
    },
}

fn parse_size(s: &str) -> Result<(u32, u32), String> {
    s.split_once('x')
        .and_then(|(w, h)| Some((w.parse().ok()?, h.parse().ok()?)))
        .ok_or_else(|| "expected WIDTHxHEIGHT, e.g. 1280x720".to_string())
}

fn main() {
    let cli = Cli::parse();
    match cli.command {
        Command::List => {
            println!("built-in examples:");
            for name in xyzcadrs::examples::NAMES {
                let (desc, _, res) = xyzcadrs::examples::lookup(name).unwrap();
                println!("  {name:>14}  res {res:<5} {desc}");
            }
            println!("animated examples (`xyzcadrs video`):");
            for name in xyzcadrs::examples::VIDEO_NAMES {
                let e = xyzcadrs::examples::lookup_video(name).unwrap();
                println!("  {name:>14}  res {:<5} {}", e.res, e.description);
            }
        }
        Command::Render {
            example,
            res,
            out,
            merge_planes,
        } => {
            if let Err(e) = check_merge_tol(merge_planes) {
                eprintln!("{e}");
                std::process::exit(2);
            }
            let Some((desc, field, default_res)) = xyzcadrs::examples::lookup(&example) else {
                eprintln!("unknown example '{example}' (see `xyzcadrs list`)");
                std::process::exit(2);
            };
            let res = res.unwrap_or(default_res);
            println!("rendering {example}: {desc}, res {res} mm");
            let t0 = Instant::now();
            match render(&field, res, -1000.0, 1000.0, 50_000_000) {
                Ok(mut mesh) => {
                    if let Some(tol) = merge_planes {
                        match mesh.merge_planes(tol) {
                            Ok(s) => println!(
                                "[{:9.4}] {}",
                                t0.elapsed().as_secs_f64(),
                                merge_message(&s)
                            ),
                            Err(e) => {
                                eprintln!("merging planes failed: {e}");
                                std::process::exit(1);
                            }
                        }
                    }
                    let result = if out.to_ascii_lowercase().ends_with(".obj") {
                        let base = out.trim_end_matches(".obj").trim_end_matches(".OBJ");
                        write_obj(base, &mesh.vertices, &mesh.groups).map(|n| (out.clone(), n))
                    } else {
                        xyzcadrs::export::write_stl(&out, &mesh.vertices, &mesh.polygons)
                            .map(|n| (out.clone(), n))
                    };
                    match result {
                        Ok((path, triangles_written)) => {
                            println!("[{:9.4}] wrote {path}", t0.elapsed().as_secs_f64());
                            report(&mesh.summary, triangles_written);
                            println!("[{:9.4}] Done.", t0.elapsed().as_secs_f64());
                        }
                        Err(e) => {
                            eprintln!("export failed: {e}");
                            std::process::exit(1);
                        }
                    }
                }
                Err(e) => {
                    eprintln!("render failed: {e}");
                    std::process::exit(1);
                }
            }
        }
        Command::Video {
            example,
            out,
            res,
            fps,
            duration,
            size,
            samples,
            parallel,
        } => {
            let Some(e) = xyzcadrs::examples::lookup_video(&example) else {
                eprintln!("unknown animated example '{example}' (see `xyzcadrs list`)");
                std::process::exit(2);
            };
            let mut options = VideoOptions {
                frames: (duration.unwrap_or(e.duration) * fps).round() as usize,
                fps,
                res: res.unwrap_or(e.res),
                min_val: -e.extent,
                max_val: e.extent,
                parallel,
                ..VideoOptions::default()
            };
            (options.style.width, options.style.height) = size;
            options.style.samples = samples;
            println!(
                "rendering {example}: {}, res {} mm, {} frames",
                e.description, options.res, options.frames
            );
            let lights = |f: Frame| default_lights(&(e.camera)(f));
            if let Err(err) = render_video(&*e.field, &*e.camera, &lights, &out, &options) {
                eprintln!("video failed: {err}");
                std::process::exit(1);
            }
        }
        Command::Validate {
            path,
            weld_decimals,
        } => match read_stl(&path) {
            Ok(tris) => {
                let s = stats(&tris, weld_decimals);
                println!("file                 {}", path);
                println!("triangles            {}", s.triangles);
                println!("vertices (welded)    {}", s.vertices);
                println!("degenerate triangles {}", s.degenerate_triangles);
                println!("watertight           {}", s.watertight);
                println!("volume       {:>12.3} mm3", s.volume);
                println!("bbox x       {:>9.3} .. {:.3}", s.bbox[0][0], s.bbox[1][0]);
                println!("bbox y       {:>9.3} .. {:.3}", s.bbox[0][1], s.bbox[1][1]);
                println!("bbox z       {:>9.3} .. {:.3}", s.bbox[0][2], s.bbox[1][2]);
            }
            Err(e) => {
                eprintln!("validation failed: {e}");
                std::process::exit(1);
            }
        },
    }
}
