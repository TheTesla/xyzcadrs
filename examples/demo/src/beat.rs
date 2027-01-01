//! Time is counted in beats; music and pictures share the numbers below.

pub const BPM: f64 = 128.0;
/// Length of the film: 44 bars and the last ring.
pub const BEATS: f64 = 176.0;

pub fn beat(seconds: f64) -> f64 {
    seconds * BPM / 60.0
}
pub fn seconds(beat: f64) -> f64 {
    beat * 60.0 / BPM
}

/// 0 before `a`, 1 after `b`.
pub fn ramp(t: f64, a: f64, b: f64) -> f32 {
    (((t - a) / (b - a)).clamp(0.0, 1.0)) as f32
}
pub fn ease(x: f32) -> f32 {
    x * x * (3.0 - 2.0 * x)
}
/// Starts and ends gently.
pub fn glide(t: f64, a: f64, b: f64) -> f32 {
    ease(ramp(t, a, b))
}
/// Fast at first, then slower and slower.
pub fn out(x: f32) -> f32 {
    1.0 - (1.0 - x).powi(4)
}
/// Jumps past the goal and swings back.
pub fn spring(t: f64, start: f64, length: f64) -> f32 {
    let x = ((t - start) / length) as f32;
    if x <= 0.0 {
        return 0.0;
    }
    1.0 - (-5.5 * x).exp() * (9.5 * x).cos()
}
/// 1 on the beat, fading until the next one.
pub fn pulse(t: f64, every: f64, fall: f32) -> f32 {
    (-(t / every).rem_euclid(1.0) as f32 * fall).exp()
}
/// 1 at `start`, then fading; 0 before.
pub fn hit(t: f64, start: f64, fall: f32) -> f32 {
    if t < start {
        0.0
    } else {
        (-(t - start) as f32 * fall).exp()
    }
}
pub fn mix(a: f32, b: f32, t: f32) -> f32 {
    a + (b - a) * t
}
