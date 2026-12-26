"""Implicit geometry with a time parameter meets inflated cloth.

A jelly hops on a bellows pump, the pump fills an air mattress, and in the
end the jelly jumps onto it. Three kinds of motion share one time:

* pump and hose are fields ``f(p, t)``, meshed anew in every frame. The hose
  also reads from the simulation where the valve of the mattress is.
* the jelly is a field ``f(p, t)`` too, followed by one mesh of constant
  topology. So it can press into the mattress.
* the mattress is built by xyzcadrs and inflated by Blender's cloth solver.

Run it in Blender or with the Python module ``bpy``::

    python hybrid.py out.blend                        # simulate and save
    python hybrid.py out.blend frames/ [first last step width samples]

The saved file needs neither this script nor xyzcadrs, but the folder
``out_cache`` next to it.
"""

import math
import os
import sys

import bpy  # first: it provides mathutils
import numpy as np
from mathutils import Matrix, Vector
from numba import njit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../python"))
import xyzcadrs.physics as xph  # noqa: E402
from xyzcadrs.blender import render_to_blender  # noqa: E402

# Fields are written in decimetres, the scene is in metres.
DM = 0.1
FPS, SECONDS = 24, 14
SHOWN = 2.5                     # the mattress goes limp before this second
PUMP = -14.5                    # x of the pump
STROKES, BEAT, START = 8, 0.75, 3.0
LEAP = START + STROKES * BEAT + 0.35
LAND = LEAP + 0.85


# ------------------------------------------------ the time is everything
@njit
def pressed(t):
    """How far the pump is pushed down, 0..1."""
    u = (t - START) / BEAT
    if u <= 0 or u >= STROKES:
        # Crouch before the leap.
        c = min(max((t - LEAP + 0.3) / 0.3, 0.0), 1.0) if t < LEAP else 0.0
        return 0.45 * math.sin(math.pi * c)
    return 0.5 - 0.5 * math.cos(2 * math.pi * u)


@njit
def plate(t):
    """Height of the upper plate."""
    return 5.6 - 3.4 * pressed(t)


def air(t):
    """Every push adds its share, less against the growing pressure."""
    u = min(max((t - START) / BEAT, 0.0), STROKES)
    n = math.floor(u)
    pushed = n if n == STROKES else n + (pressed(t) if u - n < 0.5 else 1)
    return 0.22 + 0.9 * (1 - (1 - pushed / STROKES) ** 1.3)


@njit
def jelly_place(t):
    """x and z of the foot, and the stretch of the body."""
    if t < LEAP:
        return PUMP, plate(t) + 0.45, 1.08 - 0.3 * pressed(t)
    if t < LAND:
        u = (t - LEAP) / (LAND - LEAP)
        start, end = 6.05, 4.3
        z = start + (end - start) * u + 4 * 2.6 * u * (1 - u)
        return PUMP * (1 - u), z, 1.08 + 0.25 * math.sin(math.pi * u) * abs(1 - 2 * u)
    s = t - LAND
    swing = math.exp(-2.2 * s)
    z = 3.1 + swing * (1.2 * math.cos(7 * s) - 1.6 * math.sin(7 * s))
    return 0.0, z, 1.0 + swing * (0.08 * math.cos(7 * s) - 0.28 * math.sin(7 * s))


# ----------------------------------------------------------------- fields
@njit
def body(p, t):
    """Coordinates within the undeformed jelly and distance to its axis."""
    x0, z0, stretch = jelly_place(t)
    wide = 1 / math.sqrt(stretch)
    x, y, z = (p[0] - x0) / wide, p[1] / wide, (p[2] - z0) / stretch
    r = 2.5 * math.sqrt(max(1 - max((z - 1.6) / 3.6, 0.0) ** 2, 0.0))
    # Folds at the hem that wobble with the time.
    a = math.atan2(y, x)
    r += 0.16 * math.sin(6 * a + 1.5 * math.sin(5 * t)) * max(1 - z / 2.2, 0.0)
    r -= 0.5 * max(1 - z / 0.6, 0.0) ** 2
    return x, y, z, r


@njit
def jelly(p, t):
    x, y, z, r = body(p, t)
    return 1 if 0 < z < 5.2 and x * x + y * y < r * r else 0


EYES = -0.8, 1.05


@njit
def eye(p, t):
    """Ball with a pupil that looks at the mattress; ``p[3]`` is its x."""
    x, y, z, r = body(p, t)
    x, y, z = x - p[3][0], y + 2.0, z - 3.45
    if x * x + y * y + z * z > 0.3:
        return 0
    return 2 if (x - 0.12) ** 2 + (z + 0.03) ** 2 < 0.07 and y < 0 else 1


@njit
def mouth(p, t):
    """A smile, a skin on the jelly. It opens in the air."""
    x, y, z, r = body(p, t)
    x -= 0.12
    if y > 0 or abs(x) > 0.75 or abs(math.hypot(x + 0.12, y) - r) > 0.06:
        return 0
    wide = 0.45 if LEAP < t < LAND + 0.4 else 0.13
    low = 2.2 + 0.5 * x * x
    return 1 if low - wide * (1 - (x / 0.75) ** 2) < z < low + 0.05 else 0


@njit
def pump(p, t):
    """Material 1: plates, 2: bellows."""
    x, y, z = p[0] - PUMP, p[1], p[2]
    top, r = plate(t), math.hypot(x, y)
    if z < 0 or z > top + 0.4:
        return 0
    if z < 0.5 or z > top:
        return 1 if r < 3.0 else 0
    if x > 0 and y * y + (z - 0.9) ** 2 < 0.2 and x < 3.3:
        return 1                                    # connection of the hose
    u = 6 * (z - 0.5) / (top - 0.5) % 1.0
    return 2 if r < 2.0 + 0.75 * (1 - abs(2 * u - 1)) else 0


@njit
def hose(p, t):
    """From the pump to the valve at ``p[3]``; every push sends a bulge."""
    v = p[3]
    ax, az, dx = PUMP + 3.1, 0.9, 1.8
    best = 1e9
    px, py, pz = ax, 0.0, az
    for i in range(1, 33):
        u = i / 32
        a, b, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        qx = a * ax + b * (ax + dx) + c * (v[0] - dx) + d * v[0]
        qy = b * -1.2 + c * 1.2 + d * v[1]
        qz = a * az + b * 0.35 + c * 0.35 + d * v[2]
        ex, ey, ez = qx - px, qy - py, qz - pz
        s = (p[0] - px) * ex + (p[1] - py) * ey + (p[2] - pz) * ez
        s = min(max(s / (ex * ex + ey * ey + ez * ez), 0.0), 1.0)
        far = math.sqrt((p[0] - px - s * ex) ** 2 + (p[1] - py - s * ey) ** 2
                        + (p[2] - pz - s * ez) ** 2)
        beat = (t - START) / BEAT
        phase = beat % 1.0 * 1.6 - 0.2 - (i - 1 + s) / 32
        bulge = 0.26 * math.exp(-60 * phase * phase) if 0 < beat < STROKES else 0.0
        best = min(best, far - 0.3 - bulge)
        px, py, pz = qx, qy, qz
    return 1 if best < 0 else 0


@njit
def mattress(p):
    """Channels side by side, as in a real one."""
    x, y, z = p[:3]
    high = 1.55 + 0.5 * math.sqrt(abs(math.sin(math.pi * y / 3.2)))
    edge = (abs(x) / 8.5) ** 8 + (abs(y) / 6.4) ** 8
    return 1 if edge < 1 and abs(z - 2.1) < high * (1 - edge) ** 0.35 else 0


def seam(x, y, z):
    """Where threads join top and bottom (in metres)."""
    from_seam = abs((y / DM + 1.6) % 3.2 - 1.6)
    return from_seam < 0.35 and abs(x) < 0.78 and abs(y) < 0.6


# ------------------------------------------------------------------ scene
def on_body(x, y, z, t):
    """Where the point of the undeformed jelly is at the time t."""
    x0, z0, stretch = jelly_place(t)
    wide = 1 / math.sqrt(stretch)
    if z < 3:                                       # just below the skin
        y = -body((x0 + x * wide, y * wide, z0 + z * stretch), t)[3]
    return x0 + x * wide, y * wide, z0 + z * stretch


def paint(obj, *colors, rough=0.45, soft=0.0):
    for slot, color in zip(obj.data.materials, colors):
        shader = slot.node_tree.nodes["Principled BSDF"].inputs
        shader["Base Color"].default_value = slot.diffuse_color = (*color, 1)
        shader["Roughness"].default_value = rough
        shader["Subsurface Weight"].default_value = soft


def surroundings(scene):
    bpy.ops.mesh.primitive_plane_add(size=60)
    ground = bpy.context.object
    ground.modifiers.new("Collision", "COLLISION")
    ground.collision.cloth_friction = 20
    ground.collision.thickness_outer = 0.004
    ground.data.materials.append(bpy.data.materials.new("Ground"))
    paint(ground, (0.30, 0.46, 0.20), rough=0.9)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = 3.6, 0.06, (1.0, 0.94, 0.85)
    sun.rotation_euler = (0.75, -0.25, -0.5)
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new("Sky")
    light = scene.world.node_tree.nodes["Background"].inputs
    light[0].default_value, light[1].default_value = (0.55, 0.75, 1.0, 1), 0.7
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.lens = 40
    scene.collection.objects.link(camera)
    scene.camera = camera
    for second, place, target in ((SHOWN, (-1.1, -3.9, 1.5), (-0.65, 0, 0.45)),
                                  (LEAP, (-0.8, -4.0, 1.4), (-0.6, 0, 0.6)),
                                  (LAND + 0.6, (0.3, -3.0, 1.35), (-0.05, 0, 0.42)),
                                  (SECONDS, (0.5, -2.8, 1.3), (-0.02, 0, 0.42))):
        camera.location = place
        look = Vector(target) - camera.location
        camera.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
        for path in ("location", "rotation_euler"):
            camera.keyframe_insert(path, frame=1 + second * FPS)


def build(path):
    path = os.path.abspath(path)
    cache = os.path.splitext(path)[0] + "_cache"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.frame_start, scene.frame_end = FPS, 1, SECONDS * FPS
    surroundings(scene)

    blob = xph.animate(jelly, 0.2, name="Jelly", topology="fixed", collide=True, edge=0.022,
                       scale=DM, cache=cache)
    paint(blob, (0.85, 0.08, 0.16), rough=0.15, soft=0.2)
    bed, = render_to_blender(mattress, 0.35, name="Mattress")
    bed.data.transform(Matrix.Scale(DM, 4))
    paint(bed, (0.05, 0.32, 0.75), rough=0.35)
    xph.inflate(bed, air, edge=0.036, threads=seam, thread_length=0.5,
                pin=lambda x, y, z: z < 0.03 and abs(x) < 0.25 and abs(y) < 0.2)
    xph.simulate()

    # The valve is the vertex in the middle of the side facing the pump.
    points = np.array([v.co for v in bed.data.vertices])
    valve = int(np.argmin(np.abs(points[:, 1]) + np.abs(points[:, 2] - 0.21) + points[:, 0]))
    bellows = xph.animate(pump, 0.14, name="Pump", scale=DM, inside=lambda t: (PUMP, 0, 0.2))
    paint(bellows, (0.90, 0.60, 0.08), (0.10, 0.10, 0.12))
    line = xph.animate(hose, 0.14, name="Hose", scale=DM,
                       watch=lambda: [c / DM for c in xph.position(bed, valve)],
                       inside=lambda t: (PUMP + 3.12, 0, 0.9))
    paint(line, (0.75, 0.78, 0.80), rough=0.3)
    face = [xph.animate(eye, 0.06, name=f"Eye{i}", scale=DM, params=(x,),
                        inside=lambda t, x=x: on_body(x, -2.0, 3.45, t))
            for i, x in enumerate(EYES)]
    face.append(xph.animate(mouth, 0.05, name="Mouth", scale=DM,
                            inside=lambda t: on_body(0, -2.5, 2.15, t)))
    paint(face[0], (0.95, 0.95, 0.95), (0.02, 0.02, 0.03), rough=0.1)
    paint(face[1], (0.95, 0.95, 0.95), (0.02, 0.02, 0.03), rough=0.1)
    paint(face[2], (0.12, 0.0, 0.02))
    for obj in (bellows, line, *face):
        xph.bake(obj, os.path.join(cache, f"{obj.name}.abc"))
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()


def render(path, out, first=None, last=None, step=1, width=1280, samples=24):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    scene = bpy.context.scene
    bpy.ops.preferences.addon_enable(module="cycles")
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = width, width * 9 // 16
    scene.view_settings.view_transform = "Standard"
    for frame in range(first or round(SHOWN * FPS), (last or scene.frame_end) + 1, step):
        scene.render.filepath = os.path.join(os.path.abspath(out), f"{frame:04d}.png")
        if not os.path.exists(scene.render.filepath):
            scene.frame_set(frame)
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if len(args) > 1:
        render(*args[:2], *map(int, args[2:]))
    else:
        build(args[0])
