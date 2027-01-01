"""Foil balloons: letters as formulas, inflated by Blender's cloth solver.

Each letter is a distance field made of strokes. xyzcadrs meshes it as a flat
bag of foil, Blender blows it up, and the vertices of all frames go into one
file for the film::

    python letters.py out/ [letters] [edge]
"""

import math
import os
import struct
import sys
import time

import bpy  # first: it provides mathutils
import numpy as np
from numba import njit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../python"))
import xyzcadrs.physics as xph  # noqa: E402
from xyzcadrs.blender import render_to_blender  # noqa: E402

HEIGHT, HALF = 1.5, 0.21        # of a letter, and half the width of a stroke
FLAT = 0.030                    # half the thickness of the empty bag
FPS, FRAMES = 60, 100
LOW, MID, TOP = HALF, HEIGHT / 2, HEIGHT - HALF


def arc(cx, cy, r, start, end, n=14):
    """Points on a circle, angles in degrees."""
    a = np.radians(np.linspace(start, end, n))
    return [(cx + r * math.cos(w), cy + r * math.sin(w)) for w in a]


# Strokes: lines through points, x to the right and y up.
LETTERS = {
    "x": (1.15, [[(0.21, LOW), (0.94, TOP)], [(0.21, TOP), (0.94, LOW)]]),
    "y": (1.17, [[(0.21, TOP), (0.585, 0.70)], [(0.96, TOP), (0.585, 0.70), (0.585, LOW)]]),
    "z": (1.15, [[(0.21, TOP), (0.94, TOP), (0.21, LOW), (0.94, LOW)]]),
    "c": (1.12, [arc(0.57, 0.93, 0.36, 35, 180) + arc(0.57, 0.57, 0.36, 180, 325)]),
    "a": (1.35, [[(0.21, LOW), (0.675, TOP), (1.14, LOW)], [(0.42, 0.44), (0.93, 0.44)]]),
    "d": (1.18, [[(0.21, TOP), (0.21, LOW)] + arc(0.56, 0.62, 0.41, -90, 0)
                 + arc(0.56, 0.88, 0.41, 0, 90) + [(0.21, TOP)]]),
    "r": (1.15, [[(0.21, LOW), (0.21, TOP)] + arc(0.62, 0.99, 0.30, 90, -90) + [(0.21, 0.69)],
                 [(0.52, 0.69), (0.94, LOW)]]),
    # Taller than the others: it sags when its strokes get round.
    "s": (1.16, [[(0.92, 1.57)] + arc(0.50, 1.23, 0.34, 90, 270) + arc(0.66, 0.55, 0.34, 90, -90)
                 + [(0.24, LOW)]]),
}


def field(name):
    """The letter as a flat bag, standing upright in the x-z plane."""
    width, strokes = LETTERS[name]
    lines = np.array([(*a, *b) for s in strokes for a, b in zip(s, s[1:])])
    lines[:, [0, 2]] -= width / 2

    @njit
    def bag(p):
        x, y, z = p[0], p[1], p[2]
        near = 1e9
        for i in range(len(lines)):
            ax, ay, bx, by = lines[i, 0], lines[i, 1], lines[i, 2], lines[i, 3]
            dx, dy = bx - ax, by - ay
            k = min(max(((x - ax) * dx + (z - ay) * dy) / (dx * dx + dy * dy + 1e-12), 0.0), 1.0)
            near = min(near, math.hypot(x - ax - k * dx, z - ay - k * dy))
        # Thin towards the seam.
        edge = near - HALF
        if edge >= 0:
            return 0
        half = FLAT * min(1.0, 0.7 - edge / (3.0 * FLAT))
        return 1 if abs(y) < half else 0
    return bag


def bones(name):
    """Few lines through the strokes, for shadows."""
    def few(points, tolerance=0.02):
        (ax, ay), (bx, by) = points[0], points[-1]
        length = math.hypot(bx - ax, by - ay)
        off = [abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / length if length > 1e-6
               else math.hypot(x - ax, y - ay) for x, y in points]
        k = max(range(len(points)), key=off.__getitem__)
        if off[k] < tolerance:
            return [points[0], points[-1]]
        return few(points[:k + 1], tolerance)[:-1] + few(points[k:], tolerance)
    width, strokes = LETTERS[name]
    lines = [(ax - width / 2, ay, bx - width / 2, by) for s in map(few, strokes)
             for (ax, ay), (bx, by) in zip(s, s[1:])]
    return struct.pack("<I", len(lines)) + np.array(lines, np.float32).tobytes()


def air(t):
    """Almost everything within the first beat, then it is firm."""
    u = min(max((t - 2 / FPS) / 0.5, 0.0), 1.0)
    return 1.0 + FULL * (1 - (1 - u) ** 1.6)


def steady(points, model):
    """Take out how the balloon as a whole has drifted and turned."""
    a, b = points - points.mean(0), model - model.mean(0)
    u, _, v = np.linalg.svd(a.T @ b)
    turn = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ v))]) @ v
    return (a @ turn + model.mean(0)).astype(np.float32).ravel()


def inflate(name, folder, edge):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.frame_start, scene.frame_end = FPS, 1, FRAMES
    scene.gravity = (0, 0, 0)
    start = time.time()
    bag, = render_to_blender(field(name), 0.011, name=name, min_val=-3.0, max_val=3.0)
    print(f"{name}: meshed after {time.time() - start:.1f} s, {len(bag.data.polygons)} faces", flush=True)
    cloth = xph.inflate(bag, air, edge=edge, stiffness=STIFF, bending=BEND, quality=QUALITY,
                        mass=MASS, pressure=PRESS / edge)
    cloth.settings.air_damping = 2.0
    print(f"{name}: evened out after {time.time() - start:.1f} s, {len(bag.data.vertices)} vertices", flush=True)
    # Foil out of the packet has creases.
    mesh = bag.data
    co = np.empty(3 * len(mesh.vertices), np.float32)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    rng = np.random.default_rng(sum(map(ord, name)))
    bump = np.zeros(len(co))
    for _ in range(40):
        k = rng.normal(size=2) * rng.uniform(6, 40)
        bump += np.sin(co[:, [0, 2]] @ k + rng.uniform(0, 6.28)) / np.linalg.norm(k)
    co[:, 1] += (CREASE * bump).astype(np.float32)
    mesh.vertices.foreach_set("co", co.ravel())
    start = time.time()
    xph.simulate()
    took = time.time() - start
    triangles = np.empty(3 * len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("vertices", triangles)
    frames = []
    for f in range(1, FRAMES + 1):
        scene.frame_set(f)
        now = bag.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        now.vertices.foreach_get("co", co_ := np.empty(co.size, np.float32))
        frames.append(co_)
    frames = np.array([steady(f.reshape(-1, 3), co) for f in frames])
    with open(os.path.join(folder, name + ".foil"), "wb") as out:
        out.write(struct.pack("<4sIII", b"FOIL", len(co), len(mesh.polygons), FRAMES))
        out.write(triangles.astype(np.uint32).tobytes())
        out.write(frames.tobytes())
        out.write(bones(name))
    last = frames[-1].reshape(-1, 3)
    a, b, c = (last[triangles.reshape(-1, 3)[:, i]] for i in range(3))
    volume = np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6
    still = np.abs(frames[-1] - frames[-2]).max()
    print(f"{name}: {len(co)} vertices, {took:.0f} s, size {np.ptp(last, axis=0).round(2)}, "
          f"volume {volume:.3f}, last step {still:.4f}", flush=True)
    return bag


# Foil hardly stretches, but bends easily.
FULL, STIFF, BEND, QUALITY, MASS, PRESS, CREASE = 5.0, 300.0, 0.005, 20, 0.05, 2.5, 0.008

if __name__ == "__main__":
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    names = sys.argv[2] if len(sys.argv) > 2 else "xyzcadrs"
    edge = float(sys.argv[3]) if len(sys.argv) > 3 else 0.015
    for letter in names:
        inflate(letter, folder, edge)
