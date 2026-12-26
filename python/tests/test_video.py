"""Tests for the video rendering bindings."""

import shutil
import subprocess

import numpy as np
import pytest

import xyzcadrs
from xyzcadrs import Camera, Light, render_frame, render_video

SMALL = dict(size=(64, 48), samples=1, min_val=-50, max_val=50)


def camera(t):
    return Camera.orbit((0, 0, 0), 60, azimuth=20, elevation=20)


def lights(t):
    return [Light.ambient(1.0)]


def ball(p, t):
    x, y, z = p[:3]
    return x * x + y * y + z * z < (5.0 + t) ** 2


def images(tmp_path):
    return [f.read_bytes() for f in sorted(tmp_path.glob("*.png"))]


def test_njit_and_python_fields_give_identical_frames(tmp_path):
    from numba import njit

    for name, field in (("py", ball), ("nb", njit(ball))):
        (tmp_path / name).mkdir()
        out = render_video(field, tmp_path / name / "%02d.png", 2.0, camera, lights,
                           frames=5, fps=2, **SMALL)
        assert out == {"frames": 5, "empty_frames": 0}
    a, b = images(tmp_path / "py"), images(tmp_path / "nb")
    assert len(set(a)) == 5
    assert a == b


def test_time_unit_and_single_frame(tmp_path):
    seen = []

    def cam(t):
        seen.append(t)
        return camera(t)

    args = dict(duration=2, fps=2, **SMALL)
    render_video(ball, str(tmp_path / "s%d.png"), 2.0, cam, lights, **args)
    render_video(ball, str(tmp_path / "f%d.png"), 2.0, cam, lights,
                 time_unit="frames", **args)
    assert seen == [0.0, 0.5, 1.0, 1.5, 0.0, 1.0, 2.0, 3.0]
    render_frame(ball, tmp_path / "one.png", 2.0, camera, lights, t=1.0, **SMALL)
    one = (tmp_path / "one.png").read_bytes()
    assert one == (tmp_path / "s2.png").read_bytes()
    assert one == (tmp_path / "f1.png").read_bytes()


def test_params_reach_the_field(tmp_path):
    from numba import njit

    def field(p, t):
        x, y, z, (r,) = p
        return 1 if x * x + y * y + z * z < r * r else 0

    for name, f, params in (("a", field, (6.0,)), ("b", njit(field), (6.0,)),
                            ("c", njit(field), (9.0,))):
        render_frame(f, tmp_path / f"{name}.png", 2.0, camera, None, params, **SMALL)
    a, b, c = images(tmp_path)
    assert a == b != c


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_mp4(tmp_path):
    path = tmp_path / "v.mp4"
    render_video(ball, path, 2.0, camera, duration=1, fps=10, **SMALL)
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", path, "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    assert len(raw) == 10 * 64 * 48 * 3
    assert [f.name for f in tmp_path.iterdir()] == ["v.mp4"]


def test_exceptions_in_the_field_propagate(tmp_path):
    def broken(p, t):
        if t > 1:
            raise RuntimeError("field broke")
        return ball(p, t)

    with pytest.raises(RuntimeError, match="field broke"):
        render_video(broken, tmp_path / "%d.png", 2.0, camera, frames=6, fps=2, **SMALL)
    with pytest.raises(RuntimeError, match="field broke"):
        render_frame(broken, tmp_path / "x.png", 2.0, camera, t=2, **SMALL)
    assert not (tmp_path / "x.png").exists()


def test_invalid_arguments(tmp_path):
    out = tmp_path / "%d.png"
    with pytest.raises(ValueError, match="either duration"):
        render_video(ball, out, 2.0, camera)
    with pytest.raises(ValueError, match="time_unit"):
        render_video(ball, out, 2.0, camera, frames=2, time_unit="ms")
    with pytest.raises(ValueError, match="unknown video format"):
        render_video(ball, tmp_path / "v.avi", 2.0, camera, frames=2)
    with pytest.raises(RuntimeError, match="Install ffmpeg"):
        render_video(ball, tmp_path / "v.mp4", 2.0, camera, frames=2, ffmpeg="/no/ffmpeg")
    with pytest.raises(ValueError, match="different"):
        render_frame(ball, tmp_path / "x.png", 2.0, lambda t: Camera((0, 0, 0)))


def test_list_of_parts(tmp_path):
    from numba import njit

    def left(p, t):
        return p[0] ** 2 + (p[1] + 15) ** 2 + p[2] ** 2 < 25

    def right(p, t):
        return p[0] ** 2 + (p[1] - 15) ** 2 + p[2] ** 2 < 25

    scenes = {"a": left, "b": [left], "c": [left, right], "d": (right, njit(left))}
    for name, field in scenes.items():
        render_frame(field, tmp_path / f"{name}.png", 2.0, camera, **SMALL)
    a, b, c, d = images(tmp_path)
    assert a == b != c == d
    with pytest.raises(ValueError, match="at least 1 part"):
        render_frame([], tmp_path / "x.png", 2.0, camera, **SMALL)


def test_shadow_part_resolution_and_inside(tmp_path):
    def floor(p, t):
        return abs(p[0]) < 15 and abs(p[1]) < 15 and -4 < p[2] < 0

    def blob(p, t):
        return p[0] ** 2 + p[1] ** 2 + (p[2] - 9) ** 2 < 16

    def sun(shadow):
        return lambda t: [Light.directional((0.3, 0.3, -1), 1.0, shadow=shadow)]

    parts = [floor, blob]
    render_frame(parts, tmp_path / "a.png", 2.0, camera, sun(False), **SMALL)
    render_frame(parts, tmp_path / "b.png", 2.0, camera, sun(True), **SMALL)
    render_frame(parts, tmp_path / "c.png", [2.0, 1.0], camera, sun(True), **SMALL)
    a, b, c = images(tmp_path)
    assert len({a, b, c}) == 3
    # Known points replace the search: it could not find anything here.
    seq = dict(SMALL, frames=1, eval_limit=1)
    render_video(parts, tmp_path / "d%d.png", 2.0, camera, sun(True),
                 inside=lambda t: [(0, 0, -2), (0, 0, 9)], **seq)
    assert (tmp_path / "d0.png").read_bytes() == b
    with pytest.raises(ValueError, match="one point per part"):
        render_video(parts, tmp_path / "e%d.png", 2.0, camera,
                     inside=lambda t: [(0, 0, 0)], **seq)
    with pytest.raises(ValueError, match="2 parts, but 1"):
        render_frame(parts, tmp_path / "e.png", [2.0], camera, **SMALL)


def test_sky_gloss_and_occlusion(tmp_path):
    def level(t):  # the horizon is in the picture
        return Camera.orbit((0, 0, 0), 60, azimuth=20, elevation=5)

    extras = [{}, {"sky": (0, 0, 1)}, {"gloss": {1: 1.0}}, {"occlusion": 3.0}]
    for i, extra in enumerate(extras):
        render_frame([ball, lambda p, t: abs(p[2] + 5) < 2 and max(map(abs, p[:2])) < 15],
                     tmp_path / f"{i}.png", 1.0, level, **SMALL, **extra)
    assert len(set(images(tmp_path))) == 4
    with pytest.raises(ValueError, match="gloss"):
        render_frame(ball, tmp_path / "x.png", 2.0, camera, gloss={1: 3}, **SMALL)


def test_exported_names():
    for name in xyzcadrs.__all__:
        assert hasattr(xyzcadrs, name)


def test_mesh_frames_and_track():
    from numba import njit
    from xyzcadrs import _native
    from xyzcadrs.video import _adapt

    @njit
    def ball(p, t):
        x, y, z = p[0] - 20 * t, p[1], p[2]
        return 3 if t < 2 and x * x + y * y + z * z < 25 else 0

    field = _adapt(ball, ())
    first, none = _native.mesh_frames(field, 0.8, [0.0, 2.0], min_val=-60.0, max_val=60.0)
    assert none is None
    points = np.frombuffer(first[0], np.float32).reshape(-1, 3)
    triangles = np.frombuffer(first[1], np.uint32).reshape(-1, 3)
    assert set(first[2]) == {3} and len(first[2]) == len(triangles)
    assert triangles.max() == len(points) - 1
    frames = _native.track(field, points.astype(float).tolist(), triangles.tolist(), [0.0, 1.0])
    end = np.frombuffer(frames[1], np.float32).reshape(-1, 3)
    # Every point moved along with the ball instead of around it.
    assert np.abs(end - points - (20, 0, 0)).max() < 1.0
    with pytest.raises(ValueError, match="lost"):
        _native.track(field, points.astype(float).tolist(), triangles.tolist(), [0.0, 2.0])

    def broken(p, t):
        raise KeyError("mine")
    with pytest.raises(KeyError):
        _native.mesh_frames(broken, 0.8, [0.0])
