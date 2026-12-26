"""Somebody inflates a boat with a hand pump: xyzcadrs builds, Blender moves.

    python pump.py build  out.blend            # model, simulate, animate
    python pump.py render out.blend frames/ [first last step width samples]

Needs ``pip install bpy numba numpy`` (or run it with Blender's own Python).

Who does what:
* Every part is an implicit function and is meshed ONCE by xyzcadrs.
* Rigid parts (pump, oars, hat) are plain objects with key frames.
* The person is one mesh on a skeleton. The primitives of the implicit body
  know their bone, so the bone weights come out of the construction.
  Hands and feet follow targets by inverse kinematics.
* The boat is a cloth with inner pressure, the method of TheTesla/airshorts.
  Instead of a pressure ramp the amount of air is prescribed: p ~ n/V - 1.
* One function of time, ``strokes``, drives both the handle and the air.
* Hose, valve and rope read the simulated boat; so the cloth is baked first.
"""

import math
import os
import sys
import time

import bpy  # first: it provides bmesh and mathutils
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from numba import njit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../python"))
from xyzcadrs.blender import render_to_blender  # noqa: E402

FPS = 24
PRE = 90            # the boat goes limp before the film starts
FIRST = PRE + 1
STROKES = 17
LEAD = 14           # frames before the first stroke
DM = 0.1            # fields are written in decimetres, Blender uses metres

ORANGE = (0.90, 0.20, 0.02)
BLACK = (0.018, 0.018, 0.022)
SKIN, HAIR, SHIRT, VEST, JEANS, SHOE, DARK, LIP, CHEEK, WHITE = range(1, 11)
PAINT = {
    SKIN: (0.80, 0.46, 0.31), HAIR: (0.09, 0.035, 0.015), SHIRT: (0.03, 0.16, 0.36),
    VEST: (0.93, 0.55, 0.01), JEANS: (0.035, 0.065, 0.16), SHOE: (0.75, 0.73, 0.68),
    DARK: (0.012, 0.010, 0.010), LIP: (0.55, 0.08, 0.07), CHEEK: (0.82, 0.30, 0.22),
    WHITE: (0.9, 0.9, 0.9),
}


# ---------------------------------------------------------------- time
def schedule():
    """(start, end) of each stroke; they get slower as the boat gets hard."""
    f, out = FIRST + LEAD, []
    for i in range(STROKES):
        n = 22 + 8 * (i / (STROKES - 1)) ** 2
        out.append((f, f + n))
        f += n
    return out


PLAN = schedule()
LAST = int(PLAN[-1][1]) + 48


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def strokes(f):
    """Handle position (1 = up, 0 = down) and strokes of air delivered."""
    for i, (a, b) in enumerate(PLAN):
        if f < a:
            return 1.0, float(i)
        if f < b:
            u = (f - a) / (b - a)
            if u < 0.5:
                return 1 - ease(u / 0.5), i + ease(u / 0.5)
            return ease((u - 0.5) / 0.5), i + 1.0
    return 1.0, float(STROKES)


# ---------------------------------------------------------------- fields
@njit(cache=True)
def ring(x, y):
    """Signed distance to the centre line of the tube, seen from above."""
    qx, qy = abs(x) - 5.6, abs(y) - 0.6
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 4.0


@njit(cache=True)
def boat(p):
    x, y, z = p[:3]
    d = ring(x, y)
    if math.hypot(d, z) < 1.9:
        return 1
    return 1 if d < 0 and abs(z + 1.0) < 0.27 else 0


@njit(cache=True)
def segment(px, py, pz, a, b, ra, rb):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    qx, qy, qz = px - a[0], py - a[1], pz - a[2]
    u = (qx * ux + qy * uy + qz * uz) / max(ux * ux + uy * uy + uz * uz, 1e-9)
    u = min(max(u, 0.0), 1.0)
    return math.sqrt((qx - u * ux) ** 2 + (qy - u * uy) ** 2 + (qz - u * uz) ** 2) - (
        ra + (rb - ra) * u)


@njit(cache=True)
def shape(row, x, y, z):
    """Distance to one primitive: kind, a, b, radii, material, bone, blend."""
    if row[0] == 0:
        return segment(x, y, z, row[1:4], row[4:7], row[7], row[8])
    dx, dy, dz = (x - row[1]) / row[4], (y - row[2]) / row[5], (z - row[3]) / row[6]
    return (math.sqrt(dx * dx + dy * dy + dz * dz) - 1) * min(row[4], row[5], row[6])


@njit(cache=True)
def union(x, y, z, rows):
    """Smooth union of primitives."""
    d = 1e9
    for i in range(rows.shape[0]):
        e = shape(rows[i], x, y, z)
        k = rows[i, 11]
        h = max(k - abs(d - e), 0.0) / k
        d = min(d, e) - h * h * k / 4
    return 1 if d < 0 else 0


@njit(cache=True)
def distances(rows, pts):
    out = np.empty((len(pts), len(rows)))
    for i in range(len(pts)):
        for j in range(len(rows)):
            out[i, j] = shape(rows[j], pts[i, 0], pts[i, 1], pts[i, 2])
    return out


def with_rows(function, rows):
    """Field of `function` for this list of primitives."""
    @njit
    def field(p):
        return function(p[0], p[1], p[2], rows)
    return field


def limb(a, b, ra, rb, mat, bone=0, k=0.12):
    return [0, *a, *b, ra, rb, mat, bone, k]


def egg(c, r, mat, bone=0, k=0.12):
    return [1, *c, *r, 0, 0, mat, bone, k]


@njit(cache=True)
def grab_rope(p):
    x, y, z = p[:3]
    d = ring(x, y)
    if d < 0.9 or d > 2.6 or z < -0.6 or z > 1.6:
        return 0
    # Position along the centre line, eight arcs per side.
    if abs(x) > 5.6:
        s = 5.6 + 4.6 * math.atan2(abs(x) - 5.6, abs(y))
    else:
        s = abs(x)
    u = (s / 1.6) % 1.0
    # Cleats on the tube.
    k = min(u, 1 - u) * 1.6
    h = math.hypot(d, z)
    phi = math.atan2(z, d)
    if math.sqrt(k * k + (1.9 * (phi - 0.45)) ** 2 + (h - 1.9) ** 2) < 0.24:
        return 1
    sag = 0.45 - 0.26 * 4 * u * (1 - u)
    return 1 if math.hypot(1.98 * (phi - sag), h - 2.0) < 0.085 else 0


@njit(cache=True)
def valve(p):
    x, y, z = p[:3]
    r = math.hypot(y, z)
    if 0 < x < 0.12 and r < 0.42:
        return 1
    return 1 if 0 <= x < 0.75 and r < 0.2 + 0.05 * (x % 0.2 < 0.1) else 0


@njit(cache=True)
def straw_hat(p):
    x, y, z = p[:3]
    r = math.hypot(x, y)
    edge = z + 0.035 * max(r - 1.2, 0.0) ** 2 + 0.012 * math.sin(16 * r)
    brim = r < 2.5 and abs(edge) < 0.09
    top = (x / 1.5) ** 2 + (y / 1.45) ** 2 + (z / 1.25) ** 2 < 1 and z > 0
    if top or brim:
        return 1
    band = 0.08 < z < 0.42 and (x / 1.58) ** 2 + (y / 1.53) ** 2 + (z / 1.4) ** 2 < 1
    return 2 if band else 0


@njit(cache=True)
def oar(p):
    x, y, z = p[:3]
    if 0 < x < 13.5 and math.hypot(y, z) < 0.17:
        return 1
    b = ((x - 14) / 1.7) ** 4 + (y / 0.72) ** 4 + ((z - 0.08 * y * y) / 0.1) ** 2
    return 1 if b < 1 else 0


@njit(cache=True)
def hills(p):
    x, y, z = p[:3]
    if z < -2 or abs(x) > 98 or y < 0 or y > 24:
        return 0
    h = 5 + 3.2 * math.sin(0.061 * x + 1) + 2.2 * math.sin(0.13 * x + 0.3 * y)
    h += 0.7 * math.sin(1.1 * x + 0.8 * y) * math.sin(0.9 * y - 0.5 * x)
    h += 0.35 * math.sin(2.7 * x + y) * math.sin(2.3 * y + 0.4 * x)
    return 1 if z < h * min(1.0, y / 5) * min(1.0, (24 - y) / 6) else 0


# ---------------------------------------------------------------- person
HIPS, SPINE, CHEST, HEAD = "hips", "spine", "chest", "head"
JOINTS = {
    HIPS: ((0, 0, 8.2), (0, 0, 9.6), None),
    SPINE: ((0, 0, 9.6), (0, 0, 11.2), HIPS),
    CHEST: ((0, 0, 11.2), (0, 0, 13.5), SPINE),
    HEAD: ((0, 0, 13.5), (0.1, 0, 16.0), CHEST),
}
for _s, _y in (("L", 1.0), ("R", -1.0)):
    JOINTS.update({
        f"thigh.{_s}": ((0, 0.85 * _y, 8.1), (0.22, 0.95 * _y, 4.45), HIPS),
        f"shin.{_s}": ((0.22, 0.95 * _y, 4.45), (-0.1, 1.0 * _y, 0.8), f"thigh.{_s}"),
        f"foot.{_s}": ((-0.1, 1.0 * _y, 0.8), (1.2, 1.1 * _y, 0.35), f"shin.{_s}"),
        f"upper.{_s}": ((0, 1.65 * _y, 13.0), (-0.22, 2.65 * _y, 10.45), CHEST),
        f"lower.{_s}": ((-0.22, 2.65 * _y, 10.45), (0.12, 3.45 * _y, 7.85), f"upper.{_s}"),
        f"hand.{_s}": ((0.12, 3.45 * _y, 7.85), (0.2, 3.65 * _y, 7.0), f"lower.{_s}"),
    })
BONES = list(JOINTS)
# Grip of the closed hand, from the wrist (rest pose, arms hanging).
GRIP = np.array([-0.30, 0.12, -0.92])


def body_rows():
    """The figure as a list of blended primitives, each tied to a bone."""
    b = BONES.index
    rows = [
        egg((-0.05, 0, 8.5), (1.12, 1.42, 1.05), JEANS, b(HIPS), 0.3),
        limb((0, 0, 9.3), (0, 0, 10.4), 1.12, 1.10, SHIRT, b(SPINE), 0.4),
        limb((0, 0, 10.4), (0, 0, 12.3), 1.10, 1.18, SHIRT, b(CHEST), 0.4),
        limb((0, -1.15, 12.95), (0, 1.15, 12.95), 0.62, 0.62, SHIRT, b(CHEST), 0.6),
        limb((0, 0, 13.2), (0.08, 0, 14.6), 0.47, 0.45, SKIN, b(CHEST), 0.2),
    ]
    for s, y in (("L", 1.0), ("R", -1.0)):
        j = {n[:-2]: JOINTS[n][:2] for n in JOINTS if n.endswith(s)}
        rows += [
            limb(*j["thigh"], 0.86, 0.60, JEANS, b(f"thigh.{s}"), 0.25),
            limb(*j["shin"], 0.60, 0.40, JEANS, b(f"shin.{s}"), 0.1),
            egg((0.45, 1.05 * y, 0.38), (1.15, 0.50, 0.40), SHOE, b(f"foot.{s}"), 0.1),
            limb(j["shin"][1], (0.05, 1.02 * y, 0.5), 0.36, 0.36, SHOE, b(f"foot.{s}"), 0.1),
        ]
        a, e = map(np.array, j["upper"])
        w = np.array(j["lower"][1])
        rows += [
            limb(a, e, 0.55, 0.40, SKIN, b(f"upper.{s}"), 0.1),
            limb(a, a + 0.5 * (e - a), 0.66, 0.60, SHIRT, b(f"upper.{s}"), 0.08),
            limb(e, w, 0.40, 0.27, SKIN, b(f"lower.{s}"), 0.1),
        ]
        # Closed hand: the bar runs along y, fingers around its back side.
        def at(dx, dy, dz):
            return w + [dx, y * dy, dz]
        n = b(f"hand.{s}")
        rows.append(egg(at(0.06, 0.12, -0.50), (0.25, 0.46, 0.52), SKIN, n, 0.15))
        for i, dy in enumerate((-0.22, 0.0, 0.22, 0.43)):
            l = (0.95, 1.0, 0.97, 0.88)[i]
            knuckle = at(0.02, dy, -0.90 * l)
            mid, tip = at(-0.28, dy, -1.24 * l), at(-0.60, dy, -0.95 * l)
            rows += [limb(knuckle, mid, 0.15, 0.13, SKIN, n, 0.04),
                     limb(mid, tip, 0.13, 0.115, SKIN, n, 0.03)]
        root, tip = at(0.0, -0.30, -0.42), at(-0.42, -0.42, -0.72)
        rows += [limb(root, tip, 0.17, 0.14, SKIN, n, 0.08),
                 limb(tip, at(-0.62, -0.12, -0.80), 0.14, 0.12, SKIN, n, 0.04)]
    return np.array(rows, dtype=float)


def vest_rows():
    return np.array([
        limb((0, 0, 9.75), (0, 0, 12.35), 1.36, 1.42, VEST, 0, 0.3),
        limb((0, -0.75, 12.75), (0, 0.75, 12.75), 0.86, 0.86, VEST, 0, 0.4),
    ], dtype=float)


@njit(cache=True)
def life_vest(x, y, z, rows):
    if z < 9.35 or z > 13.55 or abs(y) > 1.30:
        return 0
    if x > 0 and (abs(y) < 0.05 or abs(y) < 0.2 + 0.5 * (z - 12.0)):
        return 0
    if z > 12.9 and abs(y) < 0.62:
        return 0
    puff = 0.05 * math.cos(2 * math.pi * z / 1.15)
    a = segment(x, y, z, rows[0, 1:4], rows[0, 4:7], rows[0, 7], rows[0, 8]) - puff
    b = segment(x, y, z, rows[1, 1:4], rows[1, 4:7], rows[1, 7], rows[1, 8])
    d = min(a, b) - max(0.4 - abs(a - b), 0.0) ** 2 / 1.6
    if abs((z % 1.15) - 0.575) < 0.10 and z < 12.0 and d < 0.03:
        return 2
    return 1 if d < 0 else 0


def head_rows():
    rows = [
        egg((0, 0, 0), (1.38, 1.26, 1.50), SKIN),
        egg((1.38, 0, -0.10), (0.20, 0.17, 0.17), SKIN, k=0.15),
        egg((-0.18, 0, 0.18), (1.42, 1.38, 1.46), HAIR, k=0.05),
        limb((-1.35, 0, 0.2), (-1.85, 0, -0.6), 0.34, 0.42, HAIR),
        limb((-1.85, 0, -0.6), (-1.75, 0, -2.0), 0.42, 0.22, HAIR),
        limb((1.29, 0, -0.62), (1.17, 0.38, -0.47), 0.075, 0.05, LIP, k=0.01),
        limb((1.29, 0, -0.62), (1.17, -0.38, -0.47), 0.075, 0.05, LIP, k=0.01),
    ]
    for y in (1, -1):
        rows += [
            egg((1.22, 0.45 * y, 0.16), (0.17, 0.17, 0.25), DARK, k=0.01),
            egg((1.385, 0.41 * y, 0.26), (0.05, 0.06, 0.06), WHITE, k=0.01),
            limb((1.27, 0.28 * y, 0.57), (1.13, 0.68 * y, 0.52), 0.06, 0.045, HAIR, k=0.01),
            egg((1.0, 0.76 * y, -0.27), (0.24, 0.24, 0.22), CHEEK, k=0.08),
            egg((0.0, 1.2 * y, -0.2), (0.60, 0.26, 0.95), HAIR, k=0.08),
        ]
    return np.array(rows, dtype=float)


# ---------------------------------------------------------------- pump
def pump_rows():
    return np.array([
        limb((0, 0, 0.3), (0, 0, 4.6), 0.55, 0.55, DARK, k=0.02),
        limb((0, 0, 4.6), (0, 0, 4.8), 0.62, 0.50, VEST, k=0.02),
        limb((0, -1.6, 0.16), (0, 1.6, 0.16), 0.2, 0.2, VEST, k=0.05),
        limb((-0.9, 0, 0.16), (0.9, 0, 0.16), 0.2, 0.2, VEST, k=0.3),
        limb((0.4, 0, 0.75), (1.0, 0, 0.75), 0.2, 0.17, VEST, k=0.05),
    ], dtype=float)


def handle_rows():
    return np.array([
        limb((0, 0, -4.6), (0, 0, 0), 0.10, 0.10, SHOE, k=0.02),
        limb((0, -1.75, 0), (0, 1.75, 0), 0.17, 0.17, DARK, k=0.1),
        limb((0, -0.3, 0), (0, 0.3, 0), 0.24, 0.24, VEST, k=0.05),
    ], dtype=float)


# ---------------------------------------------------------------- Blender
def material(name, color, rough=0.6, coat=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    return m


def mesh(field, res, name, *, box=40.0, place=Matrix(), smooth=True):
    obj, = render_to_blender(field, res, name=name, min_val=-box, max_val=box)
    obj.data.materials.clear()
    obj.data.transform(place @ Matrix.Scale(DM, 4))
    if smooth:
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    return obj


def points(obj):
    co = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def painted(rows, res, name, rough=0.6, box=20.0):
    """Mesh primitives and give each face the material of the nearest one."""
    obj = mesh(with_rows(union, rows), res, name, box=box)
    n = len(obj.data.polygons)
    mid = np.empty(n * 3)
    obj.data.polygons.foreach_get("center", mid)
    near = distances(rows, mid.reshape(-1, 3) / DM).argmin(axis=1)
    used = sorted(set(rows[:, 9]))
    for m in used:
        obj.data.materials.append(material(f"{name}_{int(m)}", PAINT[int(m)], rough))
    slots = np.array([used.index(m) for m in rows[:, 9]], dtype=np.int32)
    obj.data.polygons.foreach_set("material_index", slots[near])
    return obj


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def key(obj, f, **props):
    for name, value in props.items():
        setattr(obj, name, value)
        obj.keyframe_insert(name, frame=f)


# --------------------------------------------------------- boat as a cloth
def make_boat():
    boat_obj = mesh(boat, 0.2, "Boat", box=15.0, place=Matrix.Translation((0, 0, 0.2)))
    bpy.context.view_layer.objects.active = boat_obj
    boat_obj.select_set(True)
    # Marching cubes leaves slivers, on which the cloth solver explodes.
    boat_obj.data.remesh_voxel_size = 0.036
    bpy.ops.object.voxel_remesh()
    bm = bmesh.new()
    bm.from_mesh(boat_obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    volume = bm.calc_volume(signed=True)
    bm.to_mesh(boat_obj.data)
    bm.free()
    boat_obj.data.polygons.foreach_set("use_smooth", [True] * len(boat_obj.data.polygons))

    co = points(boat_obj) / DM - [0, 0, 2.0]
    d = np.array([ring(x, y) for x, y, _ in co])
    # Position on the tube, for stripes that stay on the skin.
    a = boat_obj.data.attributes.new("tube", "FLOAT_VECTOR", "POINT")
    phi = np.arctan2(co[:, 2], d)
    a.data.foreach_set("vector", np.stack([phi, d, co[:, 2]], 1).ravel())
    floor = np.where((d < -1.75) & (np.abs(co[:, 2] + 1) < 0.4))[0]
    boat_obj.vertex_groups.new(name="floor").add(floor.tolist(), 1, "REPLACE")

    m = boat_obj.modifiers.new("Cloth", "CLOTH")
    s = m.settings
    s.quality, s.mass, s.air_damping = 8, 0.01, 1.0
    s.tension_stiffness = s.compression_stiffness = 40
    s.shear_stiffness, s.bending_stiffness = 20, 0.2
    s.tension_damping = s.compression_damping = s.shear_damping = 20
    s.bending_damping = 0.5
    # Threads between top and bottom keep the floor flat (drop stitch).
    s.use_internal_springs = True
    s.internal_spring_max_length = 0.075
    s.internal_spring_max_diversion = 0.5
    s.internal_tension_stiffness = s.internal_tension_stiffness_max = 40
    s.internal_compression_stiffness = s.internal_compression_stiffness_max = 0
    s.vertex_group_intern = "floor"
    # Gas law: pressure = factor * (target_volume / volume - 1).
    s.use_pressure = s.use_pressure_volume = True
    s.pressure_factor = 50
    c = m.collision_settings
    c.use_collision = c.use_self_collision = True
    c.distance_min = c.self_distance_min = 0.004
    c.collision_quality = 3
    c.self_friction = c.impulse_clamp = c.self_impulse_clamp = 0.5
    c.self_friction = 0.5

    path = 'modifiers["Cloth"].settings.target_volume'
    limp, full = 0.30, 1.16
    keys = [(1, 1.0), (60, limp)]
    keys += [(f, limp + (full - limp) * strokes(f)[1] / STROKES)
             for f in range(FIRST, LAST + 1, 2)]
    for f, k in keys:
        s.target_volume = volume * k
        boat_obj.keyframe_insert(path, frame=f)
    m.point_cache.frame_end = LAST

    skin = material("BoatSkin", ORANGE, 0.33, 0.25)
    nt = skin.node_tree
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "tube"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(at.outputs["Vector"], sep.inputs[0])

    def between(lo, hi):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = "COMPARE"
        n.inputs[1].default_value, n.inputs[2].default_value = (lo + hi) / 2, (hi - lo) / 2
        nt.links.new(sep.outputs[0], n.inputs[0])
        return n.outputs[0]

    last = None
    for mask, color in ((between(-0.10, 0.22), (0.8, 0.8, 0.76)),
                        (between(-0.75, -0.45), BLACK)):
        mixer = nt.nodes.new("ShaderNodeMix")
        mixer.data_type = "RGBA"
        nt.links.new(mask, mixer.inputs[0])
        mixer.inputs[6].default_value = (*ORANGE, 1)
        if last:
            nt.links.new(last, mixer.inputs[6])
        mixer.inputs[7].default_value = (*color, 1)
        last = mixer.outputs[2]
    nt.links.new(last, nt.nodes["Principled BSDF"].inputs["Base Color"])
    boat_obj.data.materials.clear()
    boat_obj.data.materials.append(skin)

    # Details of the boat ride on the simulated skin.
    rope = mesh(grab_rope, 0.07, "Rope", box=15.0, place=Matrix.Translation((0, 0, 0.2)))
    rope.data.materials.append(material("Rope", (0.02, 0.035, 0.13), 0.7))
    vplace = Matrix.Translation((1.145, 0.0, 0.225))
    nozzle = mesh(valve, 0.05, "Valve", box=3.0, place=vplace)
    nozzle.data.materials.append(material("Valve", BLACK, 0.4))
    for o in (rope, nozzle):
        bpy.context.view_layer.objects.active = o
        sd = o.modifiers.new("OnBoat", "SURFACE_DEFORM")
        sd.target, sd.falloff = boat_obj, 4
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.surfacedeform_bind(modifier=sd.name)
        print("bound", o.name, sd.is_bound)
    return boat_obj, nozzle


def bake():
    t0 = time.time()
    bpy.ops.ptcache.bake_all(bake=True)
    print(f"cloth baked in {time.time() - t0:.0f} s", flush=True)


# --------------------------------------------------------- person and pump
PUMP = Vector((1.62, -0.05, 0))
FACING = math.radians(180 + 28)         # towards the boat, a bit to the camera
STAND = 0.40                            # person behind the pump


def to_world(p):
    """Person frame (dm, looking along x) to the scene."""
    m = Matrix.Translation(PUMP) @ Matrix.Rotation(FACING, 4, "Z")
    return m @ Vector((p[0] * DM - STAND, p[1] * DM, p[2] * DM))


def make_person():
    arm = link(bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")))
    arm.matrix_world = (Matrix.Translation(PUMP) @ Matrix.Rotation(FACING, 4, "Z")
                        @ Matrix.Translation((-STAND, 0, 0)))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (a, b, parent) in JOINTS.items():
        bone = arm.data.edit_bones.new(name)
        bone.head, bone.tail = Vector(a) * DM, Vector(b) * DM
        bone.align_roll(Vector((1, 0, 0)))       # local z looks ahead
        if parent:
            bone.parent = arm.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    rows = body_rows()
    body = painted(rows, 0.085, "Body", 0.75)
    vest = mesh(with_rows(life_vest, vest_rows()), 0.09, "Vest", box=20.0)
    # The mesh alternates two materials where the straps are.
    vest.data.materials.append(material("Vest", PAINT[VEST], 0.45))
    for o, r in ((body, rows), (vest, rows[1:4])):
        # Bone weights: how much nearer a bone's primitives are than others.
        dist = distances(r, points(o) / DM)
        near = np.full((len(dist), len(BONES)), 99.0)
        for j, bone in enumerate(r[:, 10].astype(int)):
            near[:, bone] = np.minimum(near[:, bone], dist[:, j])
        w = np.exp(-(near - near.min(1, keepdims=True)) / 0.22)
        w[w < 0.02] = 0
        w /= w.sum(1, keepdims=True)
        for i, name in enumerate(BONES):
            g = o.vertex_groups.new(name=name)
            for v in np.nonzero(w[:, i])[0]:
                g.add([int(v)], w[v, i], "REPLACE")
        o.parent = arm
        o.modifiers.new("Rig", "ARMATURE").object = arm

    head = painted(head_rows(), 0.055, "Head", 0.6)
    hat = mesh(straw_hat, 0.06, "Hat", box=4.0,
               place=Matrix.Translation((-0.012, 0, 0.088)) @ Matrix.Rotation(-0.16, 4, "Y"))
    hat.data.materials.append(material("Straw", (0.72, 0.50, 0.19), 0.9))
    for o in (head, hat):
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", HEAD
        rest = arm.data.bones[HEAD].matrix_local.copy()
        tail = Matrix.Translation((0, arm.data.bones[HEAD].length, 0))
        o.matrix_parent_inverse = (rest @ tail).inverted()
        o.matrix_basis = Matrix.Translation((0.01, 0, 1.545))

    # Targets for hands and feet.
    aims = {}
    for s in "LR":
        for part, chain in (("lower", 2), ("shin", 2)):
            aim = link(bpy.data.objects.new(f"aim_{part}.{s}", None))
            aim.empty_display_size = 0.05
            ik = arm.pose.bones[f"{part}.{s}"].constraints.new("IK")
            ik.target, ik.chain_count = aim, chain
            aims[part, s] = aim
            end = {"lower": "hand", "shin": "foot"}[part]
            rot = arm.pose.bones[f"{end}.{s}"].constraints.new("COPY_ROTATION")
            rot.target = aim
        for n in (f"lower.{s}", f"shin.{s}"):    # hinges
            pb = arm.pose.bones[n]
            pb.lock_ik_y = pb.lock_ik_z = True
    return arm, aims


TOP, LOW = 9.3, 5.2      # heights of the handle


def animate(arm, aims, handle):
    base = Matrix.Rotation(FACING, 3, "Z")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    for f in range(FIRST, LAST + 1):
        up, _ = strokes(f)
        done = ease((f - PLAN[-1][1] - 4) / 22)
        h = LOW + (TOP - LOW) * up
        key(handle, f, location=PUMP + Vector((0, 0, h * DM)))
        down = 1 - up
        # Knees and back share the way down.
        hips = arm.pose.bones[HIPS]
        shift = Vector((-0.35 - 0.75 * down, 0, -0.12 - 1.05 * down)) * DM * (1 - 0.85 * done)
        rest = arm.data.bones[HIPS].matrix_local.to_3x3()
        key(hips, f, location=rest.inverted() @ shift)
        lean = (0.20 + 0.72 * down) * (1 - done)
        for name, part in ((HIPS, 0.40), (SPINE, 0.32), (CHEST, 0.28), (HEAD, -0.62)):
            turn = [lean * part, 0, 0]
            if name == HEAD:
                turn = [-lean * 0.55 + 0.10, 0.0, 0.0]
                turn[1] = 0.35 * done
            key(arm.pose.bones[name], f, rotation_euler=turn)
        for s, y in (("L", 1.0), ("R", -1.0)):
            grip = np.array([STAND / DM, 1.0 * y, h])
            tilt = 0.75 - 0.35 * down           # hand leans with the forearm
            offset = Matrix.Rotation(-tilt, 3, "Y") @ Vector((GRIP[0], y * GRIP[1], GRIP[2]))
            wrist = Vector(grip) - offset
            wave = 0.0
            if s == "L":
                wave = done
                swing = 0.7 * math.sin(0.33 * f)
                wrist = wrist.lerp(Vector((1.0, 4.1 + swing, 15.9)), wave)
            else:
                wrist = wrist.lerp(Vector((0.4, -2.9, 8.4)), done)
                tilt *= 1 - done
            aim = aims["lower", s]
            bone = arm.data.bones[f"hand.{s}"].matrix_local.to_3x3()
            turn = Matrix.Rotation(-tilt * (1 - wave) - 3.0 * wave, 3, "Y")
            aim.rotation_mode = "QUATERNION"
            q = (base @ turn @ bone).to_quaternion()
            if f > FIRST:
                q.make_compatible(aim.rotation_quaternion)
            key(aim, f, location=to_world(wrist), rotation_quaternion=q)
    for s in "LR":
        y = 1.0 if s == "L" else -1.0
        aim = aims["shin", s]
        aim.location = to_world((-0.1 + 0.3 * y, 1.5 * y, 0.8))
        aim.rotation_mode = "QUATERNION"
        aim.rotation_quaternion = (
            base @ arm.data.bones[f"foot.{s}"].matrix_local.to_3x3()).to_quaternion()


def make_hose(nozzle):
    """Bezier hose from the pump to the valve on the simulated boat."""
    curve = bpy.data.curves.new("Hose", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.resolution_u = "3D", 0.016, 24
    sp = curve.splines.new("BEZIER")
    sp.bezier_points.add(2)
    hose = link(bpy.data.objects.new("Hose", curve))
    curve.materials.append(material("Hose", (0.05, 0.05, 0.06), 0.45))
    out = PUMP + Matrix.Rotation(FACING, 3, "Z") @ Vector((0.10, 0, 0.075))
    ahead = Matrix.Rotation(FACING, 3, "Z") @ Vector((1, 0, 0))
    rest = points(nozzle)
    tip, root = (rest[:, 0] > rest[:, 0].max() - 0.01), (rest[:, 0] < rest[:, 0].min() + 0.01)
    for f in range(FIRST, LAST + 1):
        bpy.context.scene.frame_set(f)
        ev = nozzle.evaluated_get(bpy.context.evaluated_depsgraph_get())
        co = np.empty(len(ev.data.vertices) * 3)
        ev.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        end, back = Vector(co[tip].mean(0)), Vector(co[root].mean(0))
        axis = (end - back).normalized()
        mid = (out + end) / 2 + Vector((0.04, -0.20, 0))
        mid.z = 0.02
        side = (end - out).normalized() * 0.12
        side.z = 0
        spots = ((out, out - ahead * 0.1, out + ahead * 0.13), (mid, mid - side, mid + side),
                 (end - axis * 0.03, end + axis * 0.16, end - axis * 0.1))
        for bp, (c, l, r) in zip(sp.bezier_points, spots):
            bp.handle_left_type = bp.handle_right_type = "FREE"
            bp.co, bp.handle_left, bp.handle_right = c, l, r
            for h in ("co", "handle_left", "handle_right"):
                bp.keyframe_insert(h, frame=f)


# --------------------------------------------------------------- scenery
def make_scenery():
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=9)
    table = bpy.context.object
    table.name, table.hide_render = "Collision_Ground", True
    table.modifiers.new("Collision", "COLLISION")
    table.collision.thickness_outer = 0.003
    table.collision.cloth_friction = 2

    def noise(mat, scale, strength, colors=None):
        nt = mat.node_tree
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, 6
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], bump.inputs["Height"])
        b = nt.nodes["Principled BSDF"]
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        if colors:
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            for e, c in zip(ramp.color_ramp.elements, colors):
                e.color = (*c, 1)
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.7
            nt.links.new(n.outputs[0], ramp.inputs[0])
            nt.links.new(ramp.outputs[0], b.inputs["Base Color"])

    # Beach that slopes into the lake.
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=60, y_segments=60, size=30)
    for v in bm.verts:
        over = max(v.co.y - 3.4, 0)
        v.co.z = -0.075 * over + 0.05 * min(over, 1) * math.sin(0.9 * v.co.x) - 0.001
    beach = bpy.data.meshes.new("Beach")
    bm.to_mesh(beach)
    bm.free()
    beach.polygons.foreach_set("use_smooth", [True] * len(beach.polygons))
    sand = material("Sand", (0.6, 0.45, 0.28), 0.95)
    noise(sand, 9, 0.6, ((0.40, 0.28, 0.16), (0.60, 0.45, 0.28)))
    beach.materials.append(sand)
    link(bpy.data.objects.new("Beach", beach))
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 200, -0.16))
    lake = bpy.context.object
    lake.name = "Lake"
    water = material("Water", (0.012, 0.05, 0.07), 0.08)
    noise(water, 1.6, 0.55)
    lake.data.materials.append(water)

    shore = mesh(hills, 0.8, "FarShore", box=110.0,
                 place=Matrix.Translation((0, 62, -0.3)) @ Matrix.Scale(6.0, 4))
    green = material("Forest", (0.03, 0.085, 0.035), 1.0)
    noise(green, 1.2, 1.0, ((0.018, 0.05, 0.025), (0.05, 0.12, 0.045)))
    shore.data.materials.append(green)

    wood = material("Wood", (0.42, 0.19, 0.06), 0.45, 0.3)
    for i, (x, y, a) in enumerate(((-1.35, -1.28, 0.10), (-1.1, -1.48, 0.04))):
        o = mesh(oar, 0.07, f"Oar{i}", box=17.0,
                 place=Matrix.Translation((x, y, 0.022)) @ Matrix.Rotation(a, 4, "Z"))
        o.data.materials.append(wood)

    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle, sun.color = 4.2, 0.02, (1.0, 0.93, 0.82)
    link(bpy.data.objects.new("Sun", sun)).rotation_euler = (0.80, 0.25, -0.45)
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    nt = world.node_tree
    tc, sep = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.62, 0.78, 0.92, 1)
    ramp.color_ramp.elements[1].color = (0.13, 0.32, 0.70, 1)
    ramp.color_ramp.elements[1].position = 0.6
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    nt.nodes["Background"].inputs[1].default_value = 0.9

    cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
    cam.data.lens = 40
    scene.camera = cam
    for f, eye, to in ((FIRST, (-0.9, -4.6, 1.55), (0.45, 0, 0.62)),
                       (LAST, (0.25, -4.75, 1.45), (0.45, 0, 0.80))):
        eye, to = Vector(eye), Vector(to)
        key(cam, f, location=eye, rotation_euler=(to - eye).to_track_quat("-Z", "Y").to_euler())


def build(path):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.frame_start, scene.frame_end = FPS, 1, LAST
    make_scenery()
    _, nozzle = make_boat()
    arm, aims = make_person()
    turn = Matrix.Rotation(FACING, 4, "Z")
    pump = painted(pump_rows(), 0.07, "Pump", 0.4)
    pump.matrix_world = Matrix.Translation(PUMP) @ turn
    handle = painted(handle_rows(), 0.05, "Handle", 0.35)
    handle.rotation_euler = (0, 0, FACING)
    animate(arm, aims, handle)
    print(f"model ready after {time.time() - t0:.0f} s", flush=True)
    if "--no-bake" not in sys.argv:
        bake()
        make_hose(nozzle)
    scene.frame_start = FIRST
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True)
    print(f"saved after {time.time() - t0:.0f} s, frames {FIRST}..{LAST}", flush=True)


def render(path, out, first=None, last=None, step=1, width=1280, samples=24):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))
    if "cycles" not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module="cycles")
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = int(samples), True
    s.cycles.max_bounces, s.cycles.diffuse_bounces = 4, 2
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y = int(width), int(width) * 9 // 16
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    boat_obj = bpy.data.objects["Boat"]
    sub = boat_obj.modifiers.new("Smooth", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    for f in range(int(first or FIRST), int(last or LAST) + 1, int(step)):
        s.frame_set(f)
        s.render.filepath = os.path.abspath(os.path.join(out, f"{f:04d}.png"))
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} in {time.time() - t0:.1f} s", flush=True)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    {"build": build, "render": render}[args[0]](*args[1:])
