"""People, animals and things for films: built by xyzcadrs, moved by Blender.

Everything is a list of simple primitives that are blended into one implicit
field. Each primitive carries its material and, for people, its bone. So the
colors and the bone weights of the mesh come straight from the construction.
Fields are written in decimetres; the scene is in metres.
"""

import math
import os
import sys

import bpy  # first: it provides bmesh and mathutils
import numpy as np
from mathutils import Matrix, Vector
from numba import njit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../python"))
from xyzcadrs.blender import render_to_blender  # noqa: E402

DM = 0.1


# ----------------------------------------------------------- primitives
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
    kind = row[0]
    if kind == 0:                                   # limb
        return segment(x, y, z, row[1:4], row[4:7], row[7], row[8])
    if kind == 1:                                   # egg
        dx, dy, dz = (x - row[1]) / row[4], (y - row[2]) / row[5], (z - row[3]) / row[6]
        return (math.sqrt(dx * dx + dy * dy + dz * dz) - 1) * min(row[4], row[5], row[6])
    if kind == 2:                                   # box with round edges
        r = row[7]
        dx = abs(x - row[1]) - row[4] + r
        dy = abs(y - row[2]) - row[5] + r
        dz = abs(z - row[3]) - row[6] + r
        out = math.sqrt(max(dx, 0.0) ** 2 + max(dy, 0.0) ** 2 + max(dz, 0.0) ** 2)
        return out + min(max(dx, dy, dz), 0.0) - r
    # cloth: upright cone from (z0, r0) to (z1, r1), with folds
    z0, z1, r0, r1, folds, deep = row[1], row[2], row[3], row[4], row[5], row[6]
    u = min(max((z - z0) / (z1 - z0), 0.0), 1.0)
    r = math.hypot(x, y * row[7])
    r -= deep * (1 - u) * math.sin(folds * math.atan2(y, x))
    side = (r - (r0 + (r1 - r0) * u)) * 0.9
    return max(side, z0 - z, z - z1)


@njit(cache=True)
def union(x, y, z, rows):
    """Blend all primitives; a negative material cuts away."""
    d = 1e9
    for i in range(rows.shape[0]):
        e = shape(rows[i], x, y, z)
        if rows[i, 9] < 0:
            d = max(d, -e)
            continue
        k = rows[i, 11]
        h = max(k - abs(d - e), 0.0) / k
        d = min(d, e) - h * h * k / 4
    return d


@njit(cache=True)
def distances(rows, pts):
    out = np.empty((len(pts), len(rows)))
    for i in range(len(pts)):
        for j in range(len(rows)):
            out[i, j] = abs(shape(rows[j], pts[i, 0], pts[i, 1], pts[i, 2])) \
                if rows[j, 9] < 0 else shape(rows[j], pts[i, 0], pts[i, 1], pts[i, 2])
    return out


def limb(a, b, ra, rb, mat=1, bone=0, k=0.12):
    return [0, *a, *b, ra, rb, mat, bone, k]


def egg(c, r, mat=1, bone=0, k=0.12):
    return [1, *c, *r, 0, 0, mat, bone, k]


def box(c, half, mat=1, r=0.05, bone=0, k=0.02):
    return [2, *c, *half, r, 0, mat, bone, k]


def cone(z0, z1, r0, r1, mat=1, bone=0, k=0.05, folds=0, deep=0.0, flat=1.0):
    return [3, z0, z1, r0, r1, folds, deep, flat, 0, mat, bone, k]


# ------------------------------------------------------------- Blender
_MATERIALS = {}


def material(color, rough=0.8, glow=0.0, name="Paint"):
    k = (tuple(color), rough, glow)
    m = _MATERIALS.get(k)
    if m is None:
        m = _MATERIALS[k] = bpy.data.materials.new(name)
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value = rough
        if glow:
            b.inputs["Emission Color"].default_value = (*color, 1)
            b.inputs["Emission Strength"].default_value = glow
    return m


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def points(obj):
    co = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def mesh_of(field, res, name, size=20.0, scale=DM):
    obj, = render_to_blender(field, res, name=name, min_val=-size, max_val=size)
    obj.data.materials.clear()
    obj.data.transform(Matrix.Scale(scale, 4))
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    return obj


def build(rows, res, name, colors, size=20.0, rough=0.8, scale=DM):
    """Mesh of the primitives; `colors[material]` paints the nearest faces."""
    rows = np.array(rows, dtype=float)

    @njit
    def field(p):
        return 1 if union(p[0], p[1], p[2], rows) < 0 else 0

    obj = mesh_of(field, res, name, size, scale)
    n = len(obj.data.polygons)
    mid = np.empty(n * 3)
    obj.data.polygons.foreach_get("center", mid)
    near = distances(rows, mid.reshape(-1, 3) / scale).argmin(axis=1)
    kinds = np.abs(rows[:, 9]).astype(int)
    used = sorted({int(k) for k in kinds})
    for m in used:
        c = colors[m]
        obj.data.materials.append(c if isinstance(c, bpy.types.Material) else material(c, rough))
    slots = np.array([used.index(m) for m in kinds], dtype=np.int32)
    obj.data.polygons.foreach_set("material_index", slots[near])
    obj["slots"] = used
    return obj


# -------------------------------------------------------------- people
SKIN, ROBE, BELT, HAIR, DARK, WHITE, LIP, SANDAL, MANTLE, SCARF = range(1, 11)
JOINTS = {
    "hips": ((0, 0, 8.2), (0, 0, 9.6), None),
    "spine": ((0, 0, 9.6), (0, 0, 11.2), "hips"),
    "chest": ((0, 0, 11.2), (0, 0, 13.5), "spine"),
    "head": ((0, 0, 13.5), (0.1, 0, 16.0), "chest"),
}
for _s, _y in (("L", 1.0), ("R", -1.0)):
    JOINTS.update({
        f"thigh.{_s}": ((0, 0.75 * _y, 8.1), (0.22, 0.8 * _y, 4.45), "hips"),
        f"shin.{_s}": ((0.22, 0.8 * _y, 4.45), (-0.1, 0.8 * _y, 0.8), f"thigh.{_s}"),
        f"foot.{_s}": ((-0.1, 0.8 * _y, 0.8), (1.2, 0.9 * _y, 0.35), f"shin.{_s}"),
        f"upper.{_s}": ((0, 1.6 * _y, 13.0), (-0.22, 2.6 * _y, 10.45), "chest"),
        f"lower.{_s}": ((-0.22, 2.6 * _y, 10.45), (0.12, 3.4 * _y, 7.85), f"upper.{_s}"),
        f"hand.{_s}": ((0.12, 3.4 * _y, 7.85), (0.2, 3.6 * _y, 7.0), f"lower.{_s}"),
    })
BONES = list(JOINTS)


def body_rows():
    b = BONES.index
    rows = [
        cone(0.75, 9.3, 1.75, 1.18, ROBE, b("hips"), 0.3, folds=11, deep=0.12, flat=0.9),
        cone(0.3, 1.9, 1.44, 1.38, -DARK, b("hips"), 0.3, folds=11, deep=0.10, flat=0.9),
        limb((0, 0, 9.3), (0, 0, 10.4), 1.10, 1.10, ROBE, b("spine"), 0.4),
        cone(9.25, 9.7, 1.24, 1.24, BELT, b("spine"), 0.05, flat=0.95),
        limb((0, 0, 10.4), (0, 0, 12.3), 1.10, 1.22, ROBE, b("chest"), 0.4),
        limb((0, -1.1, 12.95), (0, 1.1, 12.95), 0.64, 0.64, ROBE, b("chest"), 0.6),
        limb((0, 0, 13.2), (0.08, 0, 14.6), 0.46, 0.42, SKIN, b("chest"), 0.15),
    ]
    for s, y in (("L", 1.0), ("R", -1.0)):
        rows += [
            limb((-0.1, 0.75 * y, 2.6), (-0.05, 0.8 * y, 0.5), 0.34, 0.33, SKIN, b(f"foot.{s}")),
            egg((0.42, 0.85 * y, 0.36), (1.05, 0.44, 0.30), SKIN, b(f"foot.{s}")),
            egg((0.42, 0.85 * y, 0.12), (1.15, 0.50, 0.15), SANDAL, b(f"foot.{s}"), 0.02),
            limb((0.75, 0.45 * y, 0.45), (0.75, 1.25 * y, 0.45), 0.13, 0.13, SANDAL,
                 b(f"foot.{s}"), 0.03),
        ]
        a, e = (np.array(q) for q in JOINTS[f"upper.{s}"][:2])
        w = np.array(JOINTS[f"lower.{s}"][1])
        rows += [
            limb(a, e, 0.66, 0.56, ROBE, b(f"upper.{s}"), 0.15),
            limb(e, e + 0.86 * (w - e), 0.56, 0.62, ROBE, b(f"lower.{s}"), 0.1),
            limb(e + 0.6 * (w - e), w, 0.27, 0.25, SKIN, b(f"lower.{s}"), 0.03),
        ]

        def at(dx, dy, dz):
            return w + [dx, y * dy, dz]
        n = b(f"hand.{s}")
        rows.append(egg(at(0.06, 0.14, -0.50), (0.22, 0.44, 0.52), SKIN, n, 0.15))
        for i, dy in enumerate((-0.18, 0.05, 0.28, 0.48)):
            long = (0.92, 1.0, 0.95, 0.82)[i]
            mid = at(0.0, dy + 0.03, -1.22 * long)
            rows += [limb(at(0.06, dy, -0.88 * long), mid, 0.135, 0.125, SKIN, n, 0.04),
                     limb(mid, at(-0.16, dy + 0.05, -1.55 * long), 0.125, 0.105, SKIN, n, 0.03)]
        rows.append(limb(at(0.0, -0.22, -0.35), at(-0.16, -0.52, -0.85), 0.16, 0.12, SKIN, n, 0.1))
    return np.array(rows, dtype=float)


@njit(cache=True)
def mantle_field(x, y, z, rows):
    """Cloth over the left shoulder, a shell around the body."""
    if z < 4.0 or y < -1.9:
        return 0
    d = union(x, y, z, rows)
    line = 0.80 * (y - 0.35) - 0.42 * (z - 11.6)
    lo = -1.0 if x > 0 else -2.0
    if x < -0.2 and z < 11:
        inside = y < 1.9 and y > -1.6
    else:
        inside = lo < line < 1.35 and y < 2.0
    ripple = 0.05 * math.sin(7 * line) + 0.03 * math.sin(4 * z + 3 * y)
    return 1 if inside and d < 0.17 + ripple else 0


def head_rows(hair="short", beard=0.0, old=False):
    rows = [
        egg((0, 0, 0), (1.26, 1.10, 1.45), SKIN),
        egg((0.35, 0, -0.75), (0.80, 0.78, 0.72), SKIN, k=0.3),
        egg((1.27, 0, -0.10), (0.22, 0.15, 0.24), SKIN, k=0.15),
        egg((-0.22, 0, 0.26), (1.27, 1.21, 1.36), HAIR, k=0.05),
        limb((1.12, 0.22, -0.66), (1.12, -0.22, -0.66), 0.07, 0.07, LIP, k=0.03),
    ]
    for y in (1, -1):
        rows += [
            egg((1.03, 0.40 * y, 0.12), (0.16, 0.19, 0.13), WHITE, k=0.02),
            egg((1.13, 0.39 * y, 0.12), (0.09, 0.10, 0.115), DARK, k=0.01),
            limb((1.14, 0.20 * y, 0.38), (0.98, 0.62 * y, 0.36), 0.065, 0.045, HAIR, k=0.02),
            egg((0.05, 1.09 * y, -0.1), (0.22, 0.12, 0.30), SKIN, k=0.05),
        ]
        if hair == "long":
            rows += [limb((-0.35, 0.95 * y, 0.2), (-0.45, 1.0 * y, -1.7), 0.42, 0.32, HAIR, k=0.2)]
    if hair == "long":
        rows += [limb((-0.75, 0, 0.0), (-0.85, 0, -1.9), 0.75, 0.62, HAIR, k=0.3)]
    if beard:
        rows += [
            egg((0.62, 0, -1.05), (0.62, 0.72, 0.42 + 0.35 * beard), HAIR, k=0.12),
            limb((1.13, 0.05, -0.50), (0.88, 0.62, -0.78), 0.10, 0.16, HAIR, k=0.05),
            limb((1.13, -0.05, -0.50), (0.88, -0.62, -0.78), 0.10, 0.16, HAIR, k=0.05),
            limb((0.45, 0.88, -0.2), (0.6, 0.62, -0.9), 0.20, 0.26, HAIR, k=0.1),
            limb((0.45, -0.88, -0.2), (0.6, -0.62, -0.9), 0.20, 0.26, HAIR, k=0.1),
        ]
    return rows


@njit(cache=True)
def scarf_field(p):
    x, y, z = p[0], p[1], p[2]
    top = math.sqrt(((x + 0.2) / 1.48) ** 2 + (y / 1.42) ** 2 + ((z - 0.25) / 1.55) ** 2)
    drape = math.sqrt(((x + 0.35) / 1.45) ** 2 + (y / 1.5) ** 2) if -2.3 < z < 0.3 else 9.0
    d = min(top, drape + 0.03 * math.sin(9 * math.atan2(y, x)))
    face = x > 0.35 and abs(y) < 1.02 and z < 0.95
    neck = drape < 0.55 and z < -1.4
    return 1 if d < 1 and not face and not neck else 0


_CACHE = {}


def cached(name, make):
    """Mesh once, then hand out copies with their own materials."""
    base = _CACHE.get(name)
    if base is None:
        base = _CACHE[name] = make()
        bpy.context.scene.collection.objects.unlink(base)
    obj = base.copy()
    obj.data = base.data.copy()
    return link(obj)


def reset():
    _CACHE.clear()
    _MATERIALS.clear()


def recolor(obj, colors):
    for i, m in enumerate(obj["slots"]):
        if m in colors:
            obj.data.materials[i] = material(colors[m])


def weigh(obj, rows):
    pts = points(obj) / DM
    dist = distances(rows, pts)
    b = BONES.index
    near = np.full((len(pts), len(BONES)), 99.0)
    for j, bone in enumerate(rows[:, 10].astype(int)):
        near[:, bone] = np.minimum(near[:, bone], dist[:, j])
    soft = np.full((len(pts), 1), 0.22)
    # Skirt: shared by the legs, stiff at the hips.
    x, y, z = pts.T
    hang = np.hypot(x, y)
    skirt = (z < 9.3) & (hang < 2.3) & (near[:, [b("foot.L"), b("foot.R")]].min(1) > 0.05)
    skirt |= (z < 9.3) & (z > 1.6) & (hang < 2.3)
    near[skirt] = 99.0
    for s, sign in (("L", 1.0), ("R", -1.0)):
        side = np.maximum(0.8 - sign * y, 0) * 0.8
        near[skirt, b(f"thigh.{s}")] = (side + np.maximum(4.6 - z, 0) * 0.9
                                        + np.maximum(z - 7.6, 0) * 0.9)[skirt]
        near[skirt, b(f"shin.{s}")] = (side + np.maximum(z - 4.4, 0) * 0.9)[skirt]
    near[skirt, b("hips")] = (np.maximum(8.4 - z, 0) * 0.55)[skirt]
    soft[skirt] = 0.55
    w = np.exp(-(near - near.min(1, keepdims=True)) / soft)
    w[w < 0.03] = 0
    w /= w.sum(1, keepdims=True)
    for i, name in enumerate(BONES):
        g = obj.vertex_groups.new(name=name)
        for v in np.nonzero(w[:, i])[0]:
            g.add([int(v)], w[v, i], "REPLACE")
    return obj


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


REST = dict(at=(0, 0, 0), face=0.0, hip=(0, 0), lean=0.0, turn=0.0, nod=0.0, twist=0.0,
            lh=(0.5, 2.9, 7.8), rh=(0.5, -2.9, 7.8), lf=(-0.1, 0.9, 0.8), rf=(-0.1, -0.9, 0.8),
            roll=0.0, toes=0.0)
KNEEL = dict(hip=(0.2, -3.9), lf=(-3.4, 0.9, 0.7), rf=(-3.4, -0.9, 0.7))
SIT = dict(hip=(-0.4, -3.5), lf=(3.4, 1.0, 0.8), rf=(3.4, -1.0, 0.8),
           lh=(3.2, 1.4, 6.2), rh=(3.2, -1.4, 6.2))
GROUND = dict(hip=(-0.4, -6.9), lf=(4.3, 1.2, 0.8), rf=(4.6, -1.2, 0.8),
              lh=(3.2, 1.6, 4.6), rh=(3.2, -1.6, 4.6), lean=0.1)
PRAY = dict(lh=(2.7, 0.35, 11.6), rh=(2.7, -0.35, 11.6))
BLESS = dict(rh=(3.0, -2.0, 14.2))
OFFER = dict(lh=(4.4, 1.2, 10.8), rh=(4.4, -1.2, 10.8))
DOWN = dict(lh=REST["lh"], rh=REST["rh"])


class Actor:
    """A figure with time-dependent pose: `act(t, dur, param=value, ...)`."""

    def __init__(self, robe=(0.55, 0.45, 0.33), mantle=None, hair="short", beard=0.6,
                 hair_color=(0.05, 0.028, 0.015), skin=(0.50, 0.29, 0.17), scarf=None,
                 belt=(0.20, 0.11, 0.06), size=1.0, **pose):
        rows = body_rows()
        self.rig = arm = link(bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")))
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (a, b, parent) in JOINTS.items():
            bone = arm.data.edit_bones.new(name)
            bone.head, bone.tail = Vector(a) * DM, Vector(b) * DM
            bone.align_roll(Vector((1, 0, 0)))
            if parent:
                bone.parent = arm.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        arm.hide_render = True
        plain = {m: (0.5, 0.5, 0.5) for m in range(1, 11)}
        self.parts = []
        body = cached("body", lambda: weigh(build(rows, 0.11, "Body", plain), rows))
        recolor(body, {ROBE: robe, BELT: belt, SKIN: skin, SANDAL: (0.13, 0.07, 0.035),
                       DARK: tuple(0.25 * c for c in robe)})
        skins = [body]
        if mantle:
            def make():
                @njit
                def field(p):
                    return mantle_field(p[0], p[1], p[2], rows)
                return weigh(mesh_of(field, 0.13, "Mantle"), rows)
            cloak = cached("mantle", make)
            cloak.data.materials.append(material(mantle))
            skins.append(cloak)
        for o in skins:
            o.parent = arm
            o.modifiers.new("Rig", "ARMATURE").object = arm
        head = cached(f"head{hair}{beard}", lambda: build(head_rows(hair, beard), 0.075, "Head",
                                                          plain, size=6.0))
        recolor(head, {SKIN: skin, HAIR: hair_color, DARK: (0.02, 0.012, 0.01),
                       WHITE: (0.8, 0.78, 0.74), LIP: tuple(0.75 * c for c in skin)})
        tops = [head]
        if scarf:
            veil = cached("scarf", lambda: mesh_of(scarf_field, 0.09, "Scarf", 6.0))
            veil.data.materials.append(material(scarf))
            tops.append(veil)
        tail = Matrix.Translation((0, arm.data.bones["head"].length, 0))
        for o in tops:
            o.parent, o.parent_type, o.parent_bone = arm, "BONE", "head"
            o.matrix_parent_inverse = (arm.data.bones["head"].matrix_local @ tail).inverted()
            o.matrix_basis = Matrix.Translation((0.012, 0, 1.535)) @ Matrix.Scale(0.98, 4)
        self.parts = skins + tops
        arm.scale = (size,) * 3
        self.aims = {}
        for s in "LR":
            for k, bone in (("h", "lower"), ("f", "shin")):
                aim = link(bpy.data.objects.new("aim", None))
                aim.parent = arm
                ik = arm.pose.bones[f"{bone}.{s}"].constraints.new("IK")
                ik.target, ik.chain_count = aim, 2
                # Knees point ahead, elbows down and back.
                pole = link(bpy.data.objects.new("pole", None))
                pole.parent = arm
                y = 1 if s == "L" else -1
                pole.location = Vector((9, y, 9) if k == "f" else (-6, 5 * y, 4)) * DM
                ik.pole_target = pole
                ik.pole_angle = math.radians(90 if k == "f" else -90)
                self.aims[s.lower() + k] = aim
            rot = arm.pose.bones[f"foot.{s}"].constraints.new("COPY_ROTATION")
            rot.target = self.aims[s.lower() + "f"]
            self.aims[s.lower() + "f"].rotation_mode = "QUATERNION"
            self.aims[s.lower() + "f"].rotation_quaternion = \
                arm.data.bones[f"foot.{s}"].matrix_local.to_quaternion()
        self.tracks = {k: [(-1.0, -1.0, np.array(v, float))] for k, v in {**REST, **pose}.items()}
        self.phase = np.random.rand() * 6
        self.floor = None  # height of the ground at (x, y)

    def act(self, t, dur=1.0, **changes):
        for k, v in changes.items():
            self.tracks[k].append((t, t + dur, np.array(v, float)))
        return self

    def value(self, k, t):
        v = self.tracks[k][0][2]
        for a, b, to in self.tracks[k][1:]:
            if t > a:
                u = (t - a) / max(b - a, 1e-6)
                # Walking has a constant speed.
                v = v + (to - v) * (min(u, 1.0) if k == "at" else ease(u))
        return v

    def hold(self, obj, s="R", at=(0.0, 0.0, -0.9), turn=(0, 0, 0)):
        """Put a thing in a hand; `at` is in dm from the wrist, rest pose."""
        arm, name = self.rig, f"hand.{s}"
        bone = arm.data.bones[name]
        obj.parent, obj.parent_type, obj.parent_bone = arm, "BONE", name
        tail = Matrix.Translation((0, bone.length, 0))
        obj.matrix_parent_inverse = (bone.matrix_local @ tail).inverted()
        w = Vector(JOINTS[name][0]) + Vector(at)
        obj.location, obj.rotation_euler = w * DM, turn
        return obj

    def animate(self, frames, fps):
        arm = self.rig
        bones = arm.pose.bones
        for pb in bones:
            pb.rotation_mode = "XYZ"
        rest = arm.data.bones["hips"].matrix_local.to_3x3().inverted()
        walked, before = 0.0, None
        for f in range(1, frames + 1):
            t = (f - 1) / fps
            v = {k: self.value(k, t) for k in self.tracks}
            at = v["at"]
            if self.floor:
                at = np.array([at[0], at[1], self.floor(at[0], at[1])])
            step = 0.0 if before is None else float(np.linalg.norm(at[:2] - before[:2]))
            before = at
            walked += step
            go = min(step * fps / 0.7, 1.0)
            arm.location = Vector(at)
            arm.rotation_euler = (0, float(v["roll"]), math.radians(float(v["face"])))
            arm.keyframe_insert("location", frame=f)
            arm.keyframe_insert("rotation_euler", frame=f)
            swing = 2 * math.pi * walked / 1.15
            breath = 0.012 * math.sin(1.7 * t + self.phase)
            for s, sign in (("l", 1.0), ("r", -1.0)):
                a = swing + (0 if s == "l" else math.pi)
                raised = min(max((v[s + "h"][2] - 8.0) / 1.5, 0.0), 1.0)
                foot = v[s + "f"] + go * np.array([2.3 * math.sin(a), 0,
                                                   1.1 * max(math.cos(a), 0)])
                hand = v[s + "h"] + go * np.array([-1.3 * math.sin(a), 0, 0]) * (
                    v[s + "h"][2] < 9) + [
                        0, 0, 6 * breath + raised * v["hip"][1]]
                for k, p in ((s + "f", foot), (s + "h", hand)):
                    self.aims[k].location = Vector(p) * DM
                    self.aims[k].keyframe_insert("location", frame=f)
                # Kneeling, the feet lie stretched out: toes pointing back.
                foot = self.aims[s + "f"]
                foot.rotation_quaternion = (
                    Matrix.Rotation(math.radians(float(v["toes"])), 3, "Y")
                    @ arm.data.bones[f"foot.{s.upper()}"].matrix_local.to_3x3()).to_quaternion()
                foot.keyframe_insert("rotation_quaternion", frame=f)
            drop = -0.25 * go * abs(math.sin(swing))
            hips = bones["hips"]
            hips.location = rest @ Vector((v["hip"][0], 0, v["hip"][1] + drop - 0.08)) * DM
            hips.keyframe_insert("location", frame=f)
            lean, twist = float(v["lean"]) + breath, float(v["twist"])
            for name, r in (("hips", (0.30 * lean, 0, 0)),
                            ("spine", (0.35 * lean, 0.5 * twist, 0)),
                            ("chest", (0.35 * lean, 0.5 * twist, 0)),
                            ("head", (float(v["nod"]) - 0.35 * lean, float(v["turn"]), 0))):
                bones[name].rotation_euler = r
                bones[name].keyframe_insert("rotation_euler", frame=f)
