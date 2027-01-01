//! Sixteen numbers at once.
//!
//! [`F`] behaves like an `f32` with sixteen values, so a field reads like the
//! usual formula and still computes 16 rays per call. It maps to AVX-512 where
//! the processor has it, otherwise to arrays that the compiler vectorises.

use std::ops::{Add, AddAssign, BitAnd, BitOr, Div, Mul, MulAssign, Neg, Not, Sub, SubAssign};

pub const LANES: usize = 16;

#[cfg(target_feature = "avx512f")]
#[allow(unused_unsafe)]
mod imp {
    use std::arch::x86_64::*;
    pub type Raw = __m512;
    pub type Bits = __mmask16;

    macro_rules! op {
        ($($name:ident($($a:ident: $t:ty),*) -> $r:ty = $e:expr;)*) => {
            $(#[inline(always)] pub fn $name($($a: $t),*) -> $r { unsafe { $e } })*
        };
    }
    op! {
        splat(a: f32) -> Raw = _mm512_set1_ps(a);
        load(a: &[f32; 16]) -> Raw = _mm512_loadu_ps(a.as_ptr());
        add(a: Raw, b: Raw) -> Raw = _mm512_add_ps(a, b);
        sub(a: Raw, b: Raw) -> Raw = _mm512_sub_ps(a, b);
        mul(a: Raw, b: Raw) -> Raw = _mm512_mul_ps(a, b);
        div(a: Raw, b: Raw) -> Raw = _mm512_div_ps(a, b);
        fma(a: Raw, b: Raw, c: Raw) -> Raw = _mm512_fmadd_ps(a, b, c);
        fnma(a: Raw, b: Raw, c: Raw) -> Raw = _mm512_fnmadd_ps(a, b, c);
        min(a: Raw, b: Raw) -> Raw = _mm512_min_ps(a, b);
        max(a: Raw, b: Raw) -> Raw = _mm512_max_ps(a, b);
        sqrt(a: Raw) -> Raw = _mm512_sqrt_ps(a);
        abs(a: Raw) -> Raw = _mm512_abs_ps(a);
        floor(a: Raw) -> Raw = _mm512_roundscale_ps::<0x09>(a);
        round(a: Raw) -> Raw = _mm512_roundscale_ps::<0x08>(a);
        lt(a: Raw, b: Raw) -> Bits = _mm512_cmp_ps_mask::<_CMP_LT_OQ>(a, b);
        le(a: Raw, b: Raw) -> Bits = _mm512_cmp_ps_mask::<_CMP_LE_OQ>(a, b);
        select(m: Bits, a: Raw, b: Raw) -> Raw = _mm512_mask_blend_ps(m, b, a);
        // a * 2^b
        scale2(a: Raw, b: Raw) -> Raw = _mm512_scalef_ps(a, b);
        exponent(a: Raw) -> Raw = _mm512_getexp_ps(a);
        mantissa(a: Raw) -> Raw = _mm512_getmant_ps::<_MM_MANT_NORM_1_2, _MM_MANT_SIGN_ZERO>(a);
    }
    #[inline(always)]
    pub fn rsqrt(a: Raw) -> Raw {
        unsafe {
            // One Newton step makes the estimate exact enough.
            let r = _mm512_rsqrt14_ps(a);
            let h = _mm512_mul_ps(_mm512_mul_ps(a, r), r);
            let k = _mm512_fnmadd_ps(h, _mm512_set1_ps(0.5), _mm512_set1_ps(1.5));
            _mm512_mul_ps(r, k)
        }
    }
    /// 1 / a, exact to one part in 16 000.
    #[inline(always)]
    pub fn inv(a: Raw) -> Raw {
        unsafe { _mm512_rcp14_ps(a) }
    }
    #[inline(always)]
    pub fn store(a: Raw) -> [f32; 16] {
        let mut out = [0.0; 16];
        unsafe { _mm512_storeu_ps(out.as_mut_ptr(), a) };
        out
    }
    #[inline(always)]
    pub fn sum(a: Raw) -> f32 {
        unsafe { _mm512_reduce_add_ps(a) }
    }
    #[inline(always)]
    pub fn top(a: Raw) -> f32 {
        unsafe { _mm512_reduce_max_ps(a) }
    }
    /// Pseudo random numbers 0..1 from whole numbers.
    #[inline(always)]
    pub fn hash(x: Raw, y: Raw, z: Raw) -> Raw {
        unsafe {
            let i = |v| _mm512_cvtps_epi32(v);
            let k = |v: u32| _mm512_set1_epi32(v as i32);
            let mut h = _mm512_add_epi32(
                _mm512_add_epi32(
                    _mm512_mullo_epi32(i(x), k(0x8da6_b343)),
                    _mm512_mullo_epi32(i(y), k(0xd816_3841)),
                ),
                _mm512_mullo_epi32(i(z), k(0xcb1a_b31f)),
            );
            h = _mm512_xor_si512(h, _mm512_srli_epi32::<15>(h));
            h = _mm512_mullo_epi32(h, k(0x2c1b_3c6d));
            h = _mm512_xor_si512(h, _mm512_srli_epi32::<12>(h));
            h = _mm512_mullo_epi32(h, k(0x297a_2d39));
            h = _mm512_xor_si512(h, _mm512_srli_epi32::<15>(h));
            let f = _mm512_cvtepi32_ps(_mm512_srli_epi32::<8>(h));
            _mm512_mul_ps(f, _mm512_set1_ps(1.0 / 16_777_216.0))
        }
    }
}

#[cfg(not(target_feature = "avx512f"))]
mod imp {
    #[derive(Clone, Copy)]
    #[repr(align(64))]
    pub struct Raw([f32; 16]);
    pub type Bits = u16;

    #[inline(always)]
    fn each(f: impl Fn(usize) -> f32) -> Raw {
        let mut out = [0.0; 16];
        for (i, o) in out.iter_mut().enumerate() {
            *o = f(i);
        }
        Raw(out)
    }
    #[inline(always)]
    fn bits(f: impl Fn(usize) -> bool) -> Bits {
        let mut out = 0;
        for i in 0..16 {
            out |= u16::from(f(i)) << i;
        }
        out
    }
    macro_rules! op {
        ($($name:ident($($a:ident: $t:ty),*) -> $r:ty = $e:expr;)*) => {
            $(#[inline(always)] pub fn $name($($a: $t),*) -> $r { $e })*
        };
    }
    op! {
        splat(a: f32) -> Raw = Raw([a; 16]);
        load(a: &[f32; 16]) -> Raw = Raw(*a);
        store(a: Raw) -> [f32; 16] = a.0;
        sum(a: Raw) -> f32 = a.0.iter().sum();
        top(a: Raw) -> f32 = a.0.iter().fold(f32::MIN, |m, x| m.max(*x));
        add(a: Raw, b: Raw) -> Raw = each(|i| a.0[i] + b.0[i]);
        sub(a: Raw, b: Raw) -> Raw = each(|i| a.0[i] - b.0[i]);
        mul(a: Raw, b: Raw) -> Raw = each(|i| a.0[i] * b.0[i]);
        div(a: Raw, b: Raw) -> Raw = each(|i| a.0[i] / b.0[i]);
        fma(a: Raw, b: Raw, c: Raw) -> Raw = each(|i| a.0[i].mul_add(b.0[i], c.0[i]));
        fnma(a: Raw, b: Raw, c: Raw) -> Raw = each(|i| (-a.0[i]).mul_add(b.0[i], c.0[i]));
        min(a: Raw, b: Raw) -> Raw = each(|i| if a.0[i] < b.0[i] { a.0[i] } else { b.0[i] });
        max(a: Raw, b: Raw) -> Raw = each(|i| if a.0[i] > b.0[i] { a.0[i] } else { b.0[i] });
        sqrt(a: Raw) -> Raw = each(|i| a.0[i].sqrt());
        rsqrt(a: Raw) -> Raw = each(|i| 1.0 / a.0[i].sqrt());
        inv(a: Raw) -> Raw = each(|i| 1.0 / a.0[i]);
        abs(a: Raw) -> Raw = each(|i| a.0[i].abs());
        floor(a: Raw) -> Raw = each(|i| a.0[i].floor());
        round(a: Raw) -> Raw = each(|i| a.0[i].round_ties_even());
        lt(a: Raw, b: Raw) -> Bits = bits(|i| a.0[i] < b.0[i]);
        le(a: Raw, b: Raw) -> Bits = bits(|i| a.0[i] <= b.0[i]);
        select(m: Bits, a: Raw, b: Raw) -> Raw = each(|i| if m >> i & 1 == 1 { a.0[i] } else { b.0[i] });
        scale2(a: Raw, b: Raw) -> Raw =
            each(|i| a.0[i] * f32::from_bits(((b.0[i].clamp(-126.0, 127.0) as i32 + 127) as u32) << 23));
        exponent(a: Raw) -> Raw = each(|i| ((a.0[i].to_bits() >> 23 & 255) as i32 - 127) as f32);
        mantissa(a: Raw) -> Raw = each(|i| f32::from_bits(a.0[i].to_bits() & 0x7f_ffff | 0x3f80_0000));
    }
    pub fn hash(x: Raw, y: Raw, z: Raw) -> Raw {
        each(|i| {
            let k = |v: f32| v.round_ties_even() as i32 as u32;
            let mut h = k(x.0[i])
                .wrapping_mul(0x8da6_b343)
                .wrapping_add(k(y.0[i]).wrapping_mul(0xd816_3841))
                .wrapping_add(k(z.0[i]).wrapping_mul(0xcb1a_b31f));
            h ^= h >> 15;
            h = h.wrapping_mul(0x2c1b_3c6d);
            h ^= h >> 12;
            h = h.wrapping_mul(0x297a_2d39);
            h ^= h >> 15;
            (h >> 8) as f32 / 16_777_216.0
        })
    }
}

/// Sixteen `f32`.
#[derive(Clone, Copy)]
#[repr(transparent)]
pub struct F(imp::Raw);

/// Sixteen yes or no.
#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(transparent)]
pub struct M(pub imp::Bits);

impl From<f32> for F {
    #[inline(always)]
    fn from(a: f32) -> F {
        F(imp::splat(a))
    }
}

macro_rules! binary {
    ($($op:ident $name:ident $f:ident;)*) => {$(
        impl $op for F {
            type Output = F;
            #[inline(always)]
            fn $name(self, b: F) -> F { F(imp::$f(self.0, b.0)) }
        }
        impl $op<f32> for F {
            type Output = F;
            #[inline(always)]
            fn $name(self, b: f32) -> F { F(imp::$f(self.0, imp::splat(b))) }
        }
        impl $op<F> for f32 {
            type Output = F;
            #[inline(always)]
            fn $name(self, b: F) -> F { F(imp::$f(imp::splat(self), b.0)) }
        }
    )*};
}
binary! { Add add add; Sub sub sub; Mul mul mul; Div div div; }

impl Neg for F {
    type Output = F;
    #[inline(always)]
    fn neg(self) -> F {
        0.0 - self
    }
}
impl AddAssign for F {
    #[inline(always)]
    fn add_assign(&mut self, b: F) {
        *self = *self + b;
    }
}
impl SubAssign for F {
    #[inline(always)]
    fn sub_assign(&mut self, b: F) {
        *self = *self - b;
    }
}
impl MulAssign<f32> for F {
    #[inline(always)]
    fn mul_assign(&mut self, b: f32) {
        *self = *self * b;
    }
}

impl F {
    pub const TAU: f32 = std::f32::consts::TAU;

    #[inline(always)]
    pub fn load(a: &[f32; 16]) -> F {
        F(imp::load(a))
    }
    #[inline(always)]
    pub fn store(self) -> [f32; 16] {
        imp::store(self.0)
    }
    /// `self * b + c` in one step.
    #[inline(always)]
    pub fn fma(self, b: impl Into<F>, c: impl Into<F>) -> F {
        F(imp::fma(self.0, b.into().0, c.into().0))
    }
    #[inline(always)]
    pub fn min(self, b: impl Into<F>) -> F {
        F(imp::min(self.0, b.into().0))
    }
    #[inline(always)]
    pub fn max(self, b: impl Into<F>) -> F {
        F(imp::max(self.0, b.into().0))
    }
    #[inline(always)]
    pub fn clamp(self, a: f32, b: f32) -> F {
        self.max(a).min(b)
    }
    #[inline(always)]
    pub fn sat(self) -> F {
        self.clamp(0.0, 1.0)
    }
    #[inline(always)]
    pub fn abs(self) -> F {
        F(imp::abs(self.0))
    }
    #[inline(always)]
    pub fn sqrt(self) -> F {
        F(imp::sqrt(self.0))
    }
    /// `1 / sqrt(self)`.
    #[inline(always)]
    pub fn rsqrt(self) -> F {
        F(imp::rsqrt(self.0))
    }
    /// Roughly 1 / self, exact to one part in 16 000.
    #[inline(always)]
    pub fn inv(self) -> F {
        F(imp::inv(self.0))
    }
    #[inline(always)]
    pub fn floor(self) -> F {
        F(imp::floor(self.0))
    }
    #[inline(always)]
    pub fn round(self) -> F {
        F(imp::round(self.0))
    }
    #[inline(always)]
    pub fn fract(self) -> F {
        self - self.floor()
    }
    /// Distance to the nearest multiple of `b`, signed: `-b/2..b/2`.
    #[inline(always)]
    pub fn wrap(self, b: f32) -> F {
        self - (self * (1.0 / b)).round() * b
    }
    #[inline(always)]
    pub fn sq(self) -> F {
        self * self
    }
    #[inline(always)]
    pub fn lt(self, b: impl Into<F>) -> M {
        M(imp::lt(self.0, b.into().0))
    }
    #[inline(always)]
    pub fn le(self, b: impl Into<F>) -> M {
        M(imp::le(self.0, b.into().0))
    }
    #[inline(always)]
    pub fn gt(self, b: impl Into<F>) -> M {
        M(imp::lt(b.into().0, self.0))
    }
    /// -1 or 1.
    #[inline(always)]
    pub fn sign(self) -> F {
        self.lt(0.0).pick(-1.0, 1.0)
    }
    #[inline(always)]
    pub fn mix(self, b: impl Into<F>, t: impl Into<F>) -> F {
        (b.into() - self).fma(t, self)
    }
    /// 0 below `a`, 1 above `b`, smooth in between. Also for `a > b`.
    #[inline(always)]
    pub fn step(self, a: f32, b: f32) -> F {
        let t = ((self - a) * (1.0 / (b - a))).sat();
        t * t * (3.0 - t * 2.0)
    }
    #[inline(always)]
    pub fn sum(self) -> f32 {
        imp::sum(self.0)
    }
    /// The largest of the sixteen.
    #[inline(always)]
    pub fn top(self) -> f32 {
        imp::top(self.0)
    }

    #[inline(always)]
    pub fn sin_cos(self) -> (F, F) {
        let q = (self * std::f32::consts::FRAC_2_PI).round();
        let r = F(imp::fnma(q.0, imp::splat(1.570_796_4), self.0));
        let r = F(imp::fnma(q.0, imp::splat(-4.371_139e-8), r.0));
        let s = r * r;
        let sin = s
            .fma(-1.951_529_6e-4, 8.332_161e-3)
            .fma(s, -1.666_665_5e-1)
            .fma(s * r, r);
        let cos = s
            .fma(2.443_315_7e-5, -1.388_731_6e-3)
            .fma(s, 4.166_664_6e-2)
            .fma(s, -0.5)
            .fma(s, 1.0);
        // The quarter of the circle decides which one is which.
        let j = q - (q * 0.25).floor() * 4.0;
        let odd = (j - 2.0).abs().gt(0.5) & j.gt(0.5);
        let (a, b) = (odd.pick(cos, sin), odd.pick(sin, cos));
        let low = j.gt(1.5);
        let left = j.gt(0.5) & j.lt(2.5);
        (low.pick(-a, a), left.pick(-b, b))
    }
    #[inline(always)]
    pub fn sin(self) -> F {
        self.sin_cos().0
    }
    #[inline(always)]
    pub fn cos(self) -> F {
        self.sin_cos().1
    }
    /// Angle of the point `(x, self)`.
    #[inline(always)]
    pub fn atan2(self, x: F) -> F {
        let (ax, ay) = (x.abs(), self.abs());
        let a = ax.min(ay) / ax.max(ay).max(1e-30);
        let s = a * a;
        let r = s
            .fma(0.002_866_225_7, -0.016_165_737)
            .fma(s, 0.042_909_614)
            .fma(s, -0.075_289_64)
            .fma(s, 0.106_562_64)
            .fma(s, -0.142_088_99)
            .fma(s, 0.199_935_51)
            .fma(s, -0.333_331_45)
            .fma(s, 1.0)
            * a;
        let r = ay.gt(ax).pick(std::f32::consts::FRAC_PI_2 - r, r);
        let r = x.lt(0.0).pick(std::f32::consts::PI - r, r);
        self.lt(0.0).pick(-r, r)
    }
    #[inline(always)]
    pub fn exp2(self) -> F {
        let i = self.floor();
        let f = self - i;
        let p = f
            .fma(1.877_576_7e-3, 8.989_34e-3)
            .fma(f, 5.582_632e-2)
            .fma(f, 2.401_536e-1)
            .fma(f, 6.931_531e-1)
            .fma(f, 9.999_999_4e-1);
        F(imp::scale2(p.0, i.0))
    }
    #[inline(always)]
    pub fn exp(self) -> F {
        (self * std::f32::consts::LOG2_E).exp2()
    }
    #[inline(always)]
    pub fn log2(self) -> F {
        let a = self.max(1e-37);
        let (e, m) = (F(imp::exponent(a.0)), F(imp::mantissa(a.0)));
        let p = m
            .fma(-3.443_600_6e-2, 3.182_133_7e-1)
            .fma(m, -1.231_530_3)
            .fma(m, 2.598_845_2)
            .fma(m, -3.324_199)
            .fma(m, 3.115_789_9);
        p.fma(m - 1.0, e)
    }
    /// For positive numbers.
    #[inline(always)]
    pub fn pow(self, e: impl Into<F>) -> F {
        (self.log2() * e.into()).exp2()
    }
}

/// Pseudo random numbers 0..1 from whole numbers.
#[inline(always)]
pub fn hash(x: F, y: F, z: F) -> F {
    F(imp::hash(x.0, y.0, z.0))
}

impl M {
    pub const ALL: M = M(0xffff);
    pub const NONE: M = M(0);

    #[inline(always)]
    pub fn any(self) -> bool {
        self.0 != 0
    }
    #[inline(always)]
    pub fn pick(self, yes: impl Into<F>, no: impl Into<F>) -> F {
        F(imp::select(self.0, yes.into().0, no.into().0))
    }
    #[inline(always)]
    pub fn pick3(self, yes: V, no: V) -> V {
        v(self.pick(yes.x, no.x), self.pick(yes.y, no.y), self.pick(yes.z, no.z))
    }
}
impl BitAnd for M {
    type Output = M;
    #[inline(always)]
    fn bitand(self, b: M) -> M {
        M(self.0 & b.0)
    }
}
impl BitOr for M {
    type Output = M;
    #[inline(always)]
    fn bitor(self, b: M) -> M {
        M(self.0 | b.0)
    }
}
impl Not for M {
    type Output = M;
    #[inline(always)]
    fn not(self) -> M {
        M(!self.0)
    }
}

/// Sixteen points, directions or colors.
#[derive(Clone, Copy)]
pub struct V {
    pub x: F,
    pub y: F,
    pub z: F,
}

#[inline(always)]
pub fn v(x: impl Into<F>, y: impl Into<F>, z: impl Into<F>) -> V {
    V { x: x.into(), y: y.into(), z: z.into() }
}

impl From<[f32; 3]> for V {
    #[inline(always)]
    fn from(a: [f32; 3]) -> V {
        v(a[0], a[1], a[2])
    }
}
impl Add for V {
    type Output = V;
    #[inline(always)]
    fn add(self, b: V) -> V {
        V { x: self.x + b.x, y: self.y + b.y, z: self.z + b.z }
    }
}
impl Sub for V {
    type Output = V;
    #[inline(always)]
    fn sub(self, b: V) -> V {
        V { x: self.x - b.x, y: self.y - b.y, z: self.z - b.z }
    }
}
impl Mul for V {
    type Output = V;
    #[inline(always)]
    fn mul(self, b: V) -> V {
        V { x: self.x * b.x, y: self.y * b.y, z: self.z * b.z }
    }
}
impl Mul<F> for V {
    type Output = V;
    #[inline(always)]
    fn mul(self, b: F) -> V {
        V { x: self.x * b, y: self.y * b, z: self.z * b }
    }
}
impl Mul<f32> for V {
    type Output = V;
    #[inline(always)]
    fn mul(self, b: f32) -> V {
        self * F::from(b)
    }
}
impl Neg for V {
    type Output = V;
    #[inline(always)]
    fn neg(self) -> V {
        V { x: -self.x, y: -self.y, z: -self.z }
    }
}
impl AddAssign for V {
    #[inline(always)]
    fn add_assign(&mut self, b: V) {
        *self = *self + b;
    }
}

impl V {
    #[inline(always)]
    pub fn dot(self, b: V) -> F {
        self.x.fma(b.x, self.y.fma(b.y, self.z * b.z))
    }
    #[inline(always)]
    pub fn len(self) -> F {
        self.dot(self).sqrt()
    }
    #[inline(always)]
    pub fn unit(self) -> V {
        self * self.dot(self).max(1e-30).rsqrt()
    }
    #[inline(always)]
    pub fn cross(self, b: V) -> V {
        V {
            x: self.y * b.z - self.z * b.y,
            y: self.z * b.x - self.x * b.z,
            z: self.x * b.y - self.y * b.x,
        }
    }
    #[inline(always)]
    pub fn abs(self) -> V {
        V { x: self.x.abs(), y: self.y.abs(), z: self.z.abs() }
    }
    #[inline(always)]
    pub fn mix(self, b: V, t: impl Into<F>) -> V {
        let t = t.into();
        V { x: self.x.mix(b.x, t), y: self.y.mix(b.y, t), z: self.z.mix(b.z, t) }
    }
    #[inline(always)]
    pub fn max_part(self) -> F {
        self.x.max(self.y).max(self.z)
    }
    /// Mirrored at a surface with the normal `n`.
    #[inline(always)]
    pub fn mirror(self, n: V) -> V {
        self - n * (self.dot(n) * 2.0)
    }
}

/// Turn the plane `(x, y)` by an angle given as `(sin, cos)`.
#[inline(always)]
pub fn turn(x: F, y: F, (s, c): (f32, f32)) -> (F, F) {
    (x * c + y * s, y * c - x * s)
}

/// The same with sixteen angles.
#[inline(always)]
pub fn turn16(x: F, y: F, (s, c): (F, F)) -> (F, F) {
    (x * c + y * s, y * c - x * s)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn same(name: &str, got: F, want: impl Fn(usize) -> f32, tol: f32) {
        for (i, g) in got.store().iter().enumerate() {
            let w = want(i);
            assert!((g - w).abs() <= tol * (1.0 + w.abs()), "{name}[{i}]: {g} instead of {w}");
        }
    }

    #[test]
    fn functions_match_the_scalar_ones() {
        let a: [f32; 16] = std::array::from_fn(|i| (i as f32 - 7.3) * 1.37);
        let b: [f32; 16] = std::array::from_fn(|i| ((i * 7 % 16) as f32 - 8.2) * 0.91);
        let (x, y) = (F::load(&a), F::load(&b));
        same("sin", x.sin(), |i| a[i].sin(), 2e-6);
        same("cos", x.cos(), |i| a[i].cos(), 2e-6);
        same("atan2", y.atan2(x), |i| b[i].atan2(a[i]), 2e-6);
        same("exp", x.exp(), |i| a[i].exp(), 2e-5);
        same("log2", x.abs().log2(), |i| a[i].abs().log2(), 2e-4);
        same("pow", x.abs().pow(2.2), |i| a[i].abs().powf(2.2), 5e-4);
        same("floor", x.floor(), |i| a[i].floor(), 0.0);
        same("rsqrt", x.abs().rsqrt(), |i| 1.0 / a[i].abs().sqrt(), 1e-5);
        same("wrap", x.wrap(3.0), |i| a[i] - (a[i] / 3.0).round() * 3.0, 1e-5);
        same("mix", x.mix(y, 0.25), |i| a[i] * 0.75 + b[i] * 0.25, 1e-5);
        same("pick", x.lt(y).pick(x, y), |i| a[i].min(b[i]), 0.0);
        let h = hash(x.round(), y.round(), F::from(3.0)).store();
        assert!(h.iter().all(|h| (0.0..1.0).contains(h)));
        assert!(h.iter().any(|a| (a - h[0]).abs() > 0.1));
    }

    #[test]
    fn large_angles_stay_exact() {
        let a: [f32; 16] = std::array::from_fn(|i| i as f32 * 41.7 - 300.0);
        same("sin", F::load(&a).sin(), |i| (f64::from(a[i])).sin() as f32, 5e-5);
    }
}
