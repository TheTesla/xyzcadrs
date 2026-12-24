//! Render an animated field to a video: field, camera and lights are
//! stateless functions of time.
//! `cargo run --release --example video` (needs ffmpeg)
use xyzcadrs::{render_video, Camera, Frame, Light, VideoOptions};

fn main() {
    // A box that morphs into a sphere and back within 4 seconds.
    let field = |p: [f64; 3], frame: Frame| {
        let swing = 0.5 - 0.5 * (std::f64::consts::PI * frame.time / 2.0).cos();
        let n = 2.0 + 14.0 * swing;
        let sum: f64 = p.iter().map(|c| (c / 10.0).abs().powf(n)).sum();
        u8::from(sum < 1.0)
    };
    // The camera orbits the part: 45 degrees per second, 25 degrees up.
    let camera = |frame: Frame| Camera::orbit([0.0; 3], 55.0, 45.0 * frame.time, 25.0);
    // Fixed sun plus a red light that moves up and down.
    let lights = |frame: Frame| {
        let z = 40.0 * (std::f64::consts::PI * frame.time).sin();
        vec![
            Light::ambient(0.15),
            Light::directional([-1.0, -0.4, -1.2], 0.7),
            Light::point([0.0, 50.0, z], 0.6).with_color([1.0, 0.3, 0.2]),
        ]
    };
    let options = VideoOptions {
        frames: 100,
        fps: 25.0,
        res: 0.4,
        ..VideoOptions::default()
    };
    render_video(&field, &camera, &lights, "morph.mp4", &options).unwrap();
}
