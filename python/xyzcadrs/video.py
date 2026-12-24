"""Video rendering: animate a time-dependent field without mesh files.

Three stateless functions of the time ``t`` describe the scene: the field,
the camera and the light sources::

    from numba import njit
    from xyzcadrs import Camera, Light, render_video

    @njit
    def field(p, t):                 # like a normal field, plus the time
        x, y, z = p[:3]
        r = 5.0 + t
        return 1 if x*x + y*y + z*z < r*r else 0

    def camera(t):
        return Camera.orbit((0, 0, 0), 50, azimuth=36*t, elevation=25)

    def lights(t):
        return [Light.ambient(0.2), Light.directional((-1, -0.5, -1), 0.8)]

    render_video(field, "ball.mp4", 0.3, camera, lights, duration=4, fps=25)

``t`` is the time in seconds or, with ``time_unit="frames"``, the frame
number. Frames are independent of each other and computed in parallel. That
needs an ``@njit`` field to pay off; plain Python callables work but are slow.
"""

import math
from dataclasses import dataclass

from . import _native

__all__ = ["render_video", "render_frame", "Camera", "Light", "default_lights"]


def _vec3(v):
    x, y, z = v
    return (float(x), float(y), float(z))


@dataclass(frozen=True)
class Camera:
    """Perspective camera at ``position`` looking at the point ``target``
    (mm). ``up`` points up in the image, ``fov`` is the vertical field of
    view in degrees."""

    position: tuple
    target: tuple = (0.0, 0.0, 0.0)
    up: tuple = (0.0, 0.0, 1.0)
    fov: float = 40.0

    @classmethod
    def looking_along(cls, position, direction, **kwargs):
        """Camera given by its viewing direction instead of a target."""
        target = tuple(p + d for p, d in zip(_vec3(position), _vec3(direction)))
        return cls(position, target, **kwargs)

    @classmethod
    def orbit(cls, target, distance, azimuth=0.0, elevation=0.0, **kwargs):
        """Camera on a sphere around ``target``. Azimuth 0 looks from +x, 90
        from +y; elevation 90 looks from the top (degrees)."""
        a, e = math.radians(azimuth), math.radians(elevation)
        offset = (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))
        position = tuple(c + distance * o for c, o in zip(_vec3(target), offset))
        return cls(position, target, **kwargs)

    def _native(self):
        return (_vec3(self.position), _vec3(self.target), _vec3(self.up), float(self.fov))


@dataclass(frozen=True)
class Light:
    """A light source; use :meth:`ambient`, :meth:`directional` or
    :meth:`point`. ``intensity`` 1 lights a surface facing the light with its
    material color, ``color`` tints the light (RGB). Directional lights cast
    shadows with ``shadow=True``."""

    kind: str
    placement: tuple = (0.0, 0.0, 0.0)
    intensity: float = 1.0
    color: tuple = (1.0, 1.0, 1.0)
    shadow: bool = False

    @classmethod
    def ambient(cls, intensity=1.0, color=(1.0, 1.0, 1.0)):
        """Uniform light from everywhere."""
        return cls("ambient", (0.0, 0.0, 0.0), intensity, color)

    @classmethod
    def directional(cls, direction, intensity=1.0, color=(1.0, 1.0, 1.0), shadow=False):
        """Parallel light travelling along ``direction``, like the sun."""
        return cls("directional", direction, intensity, color, shadow)

    @classmethod
    def point(cls, position, intensity=1.0, color=(1.0, 1.0, 1.0)):
        """Light radiating from ``position``, without distance falloff."""
        return cls("point", position, intensity, color)

    def _native(self):
        color = tuple(self.intensity * c for c in _vec3(self.color))
        return (self.kind, _vec3(self.placement), color, self.shadow)


def default_lights(camera):
    """The lights used when no light function is given: ambient light, a sun
    and a light at the camera."""
    return [
        Light.ambient(0.18),
        Light.directional((-0.5, 0.35, -1.0), 0.55),
        Light.point(camera.position, 0.45),
    ]


class _NumbaTimeField:
    """Machine-code wrapper ``uint8 f(x, y, z, t)`` around an njit field."""

    def __init__(self, dispatcher, params):
        import numba

        user = dispatcher
        frozen_params = params

        def trampoline(x, y, z, t):
            return min(max(int(user((x, y, z, frozen_params), t)), 0), 255)

        signature = "uint8(float64, float64, float64, float64)"
        self.cfunc = numba.cfunc(signature)(trampoline)
        self.address = self.cfunc.address


def _adapt(field, params):
    """Return a field object the native module understands."""
    if hasattr(field, "address"):
        return field
    try:
        from numba.core.dispatcher import Dispatcher
    except ImportError:
        pass
    else:
        if isinstance(field, Dispatcher):
            return _NumbaTimeField(field, params)
    if params:
        return lambda p, t: field((*p[:3], params), t)
    return field


def _adapt_parts(field, params, res):
    """Native fields and resolutions, one per part."""
    parts = field if isinstance(field, (list, tuple)) else [field]
    if isinstance(res, (list, tuple)):
        if len(res) != len(parts):
            raise ValueError(f"{len(parts)} parts, but {len(res)} resolutions")
    else:
        res = [res] * len(parts)
    return [_adapt(part, tuple(params)) for part in parts], list(res)


def _scene(camera, lights, t):
    cam = camera(t)
    lamps = default_lights(cam) if lights is None else lights(t)
    return cam._native(), [lamp._native() for lamp in lamps]


def _options(fps, size, samples, background, colors, crease_angle, shadow_map,
                       sky, gloss, occlusion, still,
             min_val, max_val, eval_limit, parallel=0, ffmpeg=None):
    width, height = size
    return {
        "fps": fps,
        "width": width,
        "height": height,
        "samples": samples,
        "background": _vec3(background),
        "colors": [(m, _vec3(c)) for m, c in (colors or {}).items()],
        "crease_angle": crease_angle,
        "shadow_map": shadow_map,
        "sky": None if sky is None else _vec3(sky),
        "gloss": list((gloss or {}).items()),
        "occlusion": occlusion,
        "still": list(still),
        "min_val": min_val,
        "max_val": max_val,
        "eval_limit": eval_limit,
        "parallel": parallel,
        "ffmpeg": ffmpeg,
    }


def render_video(
    field,
    filename,
    res,
    camera,
    lights=None,
    params=(),
    *,
    duration=None,
    frames=None,
    fps=25.0,
    time_unit="seconds",
    size=(1280, 720),
    samples=2,
    background=(0.93, 0.94, 0.96),
    colors=None,
    crease_angle=30.0,
    shadow_map=2048,
    sky=None,
    gloss=None,
    occlusion=0.0,
    still=(),
    min_val=-1000.0,
    max_val=1000.0,
    eval_limit=1_000_000_000,
    inside=None,
    parallel=0,
    ffmpeg=None,
):
    """Render the animated ``field(p, t)`` to a video.

    ``p`` is the usual 4-tuple ``(x, y, z, params)``. ``camera(t)`` returns a
    :class:`Camera`, ``lights(t)`` a list of :class:`Light` (``None``:
    :func:`default_lights`). ``t`` is in seconds, or the frame number (as a
    float) with ``time_unit="frames"``.

    ``field`` may be a list of fields, one per separate part of the scene.
    Every part is one connected surface; parts may move independently, touch
    or overlap. ``res`` may then be a list with one resolution per part.

    The extension of ``filename`` selects the format: ``.mp4``, ``.mov``,
    ``.mkv``, ``.webm`` and ``.gif`` need the program ffmpeg (``ffmpeg=`` sets
    its path); a pattern like ``frame_%04d.png`` writes single images without
    it. Give the length as ``duration`` in seconds or as number of
    ``frames``.

    * ``samples`` -- antialiasing, N x N samples per pixel
    * ``colors`` -- dict from material id to sRGB color (0..1)
    * ``crease_angle`` -- faces meeting at a smaller angle are shaded smoothly
    * ``min_val``, ``max_val`` -- search volume for the surface. If the origin
      lies in air, bounds that fit the part tightly speed up every frame.
    * ``shadow_map`` -- size of the shadow maps in pixels; each spans the whole
      scene, large scenes need more for sharp shadows
    * ``still`` -- numbers of the parts that never change; a video meshes
      them only once
    * ``sky`` -- color straight up; ``background`` is then the horizon
    * ``gloss`` -- dict from material id to gloss (0 matt .. 1), glossy
      materials mirror the sky
    * ``occlusion`` -- darkens folds and corners narrower than about this
      distance (mm)
    * ``inside`` -- function ``inside(t)`` returning a list with a point inside
      each part. Replaces the search for the surface, which is much faster.
    * ``parallel`` -- frames computed at once, 0 = one per CPU thread; fewer
      need less memory

    Frames without material show the empty background. Returns a dict with
    ``frames`` and ``empty_frames``.
    """
    if (duration is None) == (frames is None):
        raise ValueError("give either duration (seconds) or frames")
    if not (fps > 0 and math.isfinite(fps)):
        raise ValueError(f"fps must be positive, got {fps}")
    if time_unit not in ("seconds", "frames"):
        raise ValueError(f"time_unit must be 'seconds' or 'frames', got {time_unit!r}")
    if frames is None:
        frames = round(duration * fps)
    if frames < 1:
        raise ValueError("a video needs at least 1 frame")
    per_unit = fps if time_unit == "seconds" else 1.0
    times = [i / per_unit for i in range(frames)]
    options = _options(fps, size, samples, background, colors, crease_angle, shadow_map,
                       sky, gloss, occlusion, still,
                       min_val, max_val, eval_limit, parallel, ffmpeg)
    parts, options["part_res"] = _adapt_parts(field, params, res)
    options["parts"] = len(parts)
    scenes = [_scene(camera, lights, t) for t in times]
    done, empty = _native.render_video(
        parts,
        filename,
        times,
        [cam for cam, _ in scenes],
        [lamps for _, lamps in scenes],
        options,
        inside and [[_vec3(p) for p in inside(t)] for t in times],
    )
    return {"frames": done, "empty_frames": empty}


def render_frame(
    field,
    filename,
    res,
    camera,
    lights=None,
    params=(),
    *,
    t=0.0,
    size=(1280, 720),
    samples=2,
    background=(0.93, 0.94, 0.96),
    colors=None,
    crease_angle=30.0,
    shadow_map=2048,
    sky=None,
    gloss=None,
    occlusion=0.0,
    still=(),
    min_val=-1000.0,
    max_val=1000.0,
    eval_limit=1_000_000_000,
):
    """Render the single image at time ``t`` to a PNG file, e.g. as a preview.
    Arguments as in :func:`render_video`; no ffmpeg needed."""
    options = _options(1.0, size, samples, background, colors, crease_angle, shadow_map,
                       sky, gloss, occlusion, still,
                       min_val, max_val, eval_limit)
    t = float(t)
    cam, lamps = _scene(camera, lights, t)
    parts, options["part_res"] = _adapt_parts(field, params, res)
    options["parts"] = len(parts)
    _native.render_frame(parts, filename, t, cam, lamps, options)
