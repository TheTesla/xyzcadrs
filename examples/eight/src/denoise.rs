//! Intel's Open Image Denoise, if the library is there.

use std::ffi::{c_char, c_int, c_void, CString};
use std::sync::OnceLock;

type Ptr = *mut c_void;

extern "C" {
    fn dlopen(name: *const c_char, flags: c_int) -> Ptr;
    fn dlsym(lib: Ptr, name: *const c_char) -> Ptr;
}

struct Api {
    device: usize,
    new_filter: unsafe extern "C" fn(Ptr, *const c_char) -> Ptr,
    set_image: unsafe extern "C" fn(Ptr, *const c_char, Ptr, c_int, usize, usize, usize, usize, usize),
    set_bool: unsafe extern "C" fn(Ptr, *const c_char, bool),
    set_int: unsafe extern "C" fn(Ptr, *const c_char, c_int),
    commit: unsafe extern "C" fn(Ptr),
    execute: unsafe extern "C" fn(Ptr),
    release: unsafe extern "C" fn(Ptr),
    error: unsafe extern "C" fn(Ptr, *mut *const c_char) -> c_int,
}
unsafe impl Sync for Api {}
unsafe impl Send for Api {}

static API: OnceLock<Option<Api>> = OnceLock::new();

fn api() -> Option<&'static Api> {
    API.get_or_init(|| unsafe {
        let path = std::env::var("OIDN").unwrap_or_else(|_| "libOpenImageDenoise.so".into());
        let lib = dlopen(CString::new(path).unwrap().as_ptr(), 2);
        if lib.is_null() {
            eprintln!("no denoiser: set OIDN to the path of libOpenImageDenoise.so");
            return None;
        }
        macro_rules! get {
            ($name:literal) => {{
                let p = dlsym(lib, concat!($name, "\0").as_ptr().cast());
                assert!(!p.is_null(), concat!("the denoiser lacks ", $name));
                std::mem::transmute(p)
            }};
        }
        let new_device: unsafe extern "C" fn(c_int) -> Ptr = get!("oidnNewDevice");
        let commit_device: unsafe extern "C" fn(Ptr) = get!("oidnCommitDevice");
        let device = new_device(1);
        commit_device(device);
        Some(Api {
            device: device as usize,
            new_filter: get!("oidnNewFilter"),
            set_image: get!("oidnSetSharedFilterImage"),
            set_bool: get!("oidnSetFilterBool"),
            set_int: get!("oidnSetFilterInt"),
            commit: get!("oidnCommitFilter"),
            execute: get!("oidnExecuteFilter"),
            release: get!("oidnReleaseFilter"),
            error: get!("oidnGetDeviceError"),
        })
    })
    .as_ref()
}

/// Smooth `color`, guided by the plain colors and directions of the surfaces.
pub fn denoise(w: usize, h: usize, color: &mut Vec<[f32; 3]>, albedo: &[[f32; 3]], normal: &[[f32; 3]], quality: i32) {
    let Some(a) = api() else { return };
    let mut out = vec![[0f32; 3]; w * h];
    unsafe {
        let f = (a.new_filter)(a.device as Ptr, c"RT".as_ptr());
        let image = |name: &std::ffi::CStr, p: *const [f32; 3]| (a.set_image)(f, name.as_ptr(), p as Ptr, 3, w, h, 0, 0, 0);
        image(c"color", color.as_ptr());
        image(c"albedo", albedo.as_ptr());
        image(c"normal", normal.as_ptr());
        image(c"output", out.as_mut_ptr());
        (a.set_bool)(f, c"hdr".as_ptr(), true);
        (a.set_int)(f, c"quality".as_ptr(), quality);
        (a.commit)(f);
        (a.execute)(f);
        (a.release)(f);
        let mut text: *const c_char = std::ptr::null();
        if (a.error)(a.device as Ptr, &mut text) != 0 {
            panic!("denoiser: {}", std::ffi::CStr::from_ptr(text).to_string_lossy());
        }
    }
    *color = out;
}
