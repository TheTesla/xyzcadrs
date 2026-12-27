"""The Gospel of John in 15 scenes; figures by xyzcadrs, moved in Blender.

    python gospel.py frames/ [scene ...] [--stills] [--width=960] [--samples=8]

Writes frames/<scene>/0001.png ...; `gospel_text.py` holds the narration and
`gospel_times.json` the length of each spoken line, which sets the timing.
"""

import json
import math
import os
import random
import sys
import time

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures as F  # noqa: E402
from figures import (BLESS, DOWN, GROUND, KNEEL, OFFER, PRAY, SIT, Actor,  # noqa: E402
                     box, build, cached, cone, egg, limb, link, material)
from gospel_text import SCENES  # noqa: E402

FPS = 12
LEAD, GAP, TAIL = 1.5, 1.7, 1.9
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gospel_times.json")) as _f:
    TIMES = json.load(_f)


def cues(name):
    """Start and end of each spoken line, and the length of the scene."""
    t, out = LEAD, []
    for d in TIMES[name]:
        out.append((t, t + d))
        t += d + GAP
    return out, t - GAP + TAIL


# ----------------------------------------------------------- the cast
def jesus(**pose):
    return Actor(robe=(0.74, 0.69, 0.58), mantle=(0.33, 0.045, 0.035), hair="long",
                 beard=0.5, hair_color=(0.06, 0.03, 0.015), **pose)


COATS = [((0.16, 0.24, 0.34), (0.42, 0.33, 0.20)), ((0.36, 0.20, 0.10), None),
         ((0.23, 0.28, 0.14), (0.45, 0.38, 0.27)), ((0.48, 0.38, 0.25), (0.15, 0.09, 0.06)),
         ((0.33, 0.12, 0.09), None), ((0.20, 0.17, 0.26), (0.50, 0.42, 0.30)),
         ((0.52, 0.46, 0.36), (0.12, 0.20, 0.26)), ((0.40, 0.30, 0.10), None)]


def man(i, **pose):
    robe, mantle = COATS[i % len(COATS)]
    grey = i % 4 == 0
    return Actor(robe=robe, mantle=mantle, beard=(0.9, 0.3, 0.6)[i % 3],
                 hair_color=(0.36, 0.33, 0.30) if grey else (0.045 + 0.02 * (i % 3), 0.026, 0.014),
                 **pose)


def woman(robe=(0.42, 0.16, 0.12), scarf=(0.10, 0.18, 0.36), **pose):
    return Actor(robe=robe, scarf=scarf, hair="long", beard=0, size=0.94, **pose)


# ---------------------------------------------------------- the things
CLAY, WOOD, STONE = (0.42, 0.19, 0.09), (0.20, 0.10, 0.045), (0.42, 0.37, 0.29)
LINEN, BREAD, LEAF = (0.74, 0.70, 0.60), (0.55, 0.30, 0.10), (0.085, 0.13, 0.05)


def thing(name, rows, res, colors, at=(0, 0, 0), turn=0.0, size=20.0, scale=1.0):
    obj = cached(name, lambda: build(rows, res, name, dict(enumerate(colors, 1)), size=size))
    obj.location, obj.rotation_euler = at, (0, 0, math.radians(turn))
    obj.scale = (scale,) * 3
    return obj


def jar(at, scale=1.0, turn=0):
    rows = [egg((0, 0, 2.6), (1.75, 1.75, 2.4)), limb((0, 0, 0.3), (0, 0, 0.6), 0.9, 0.9, k=0.4),
            cone(4.4, 5.6, 0.95, 1.15, k=0.4), cone(4.7, 6.5, 0.8, 0.95, -2),
            limb((1.0, 0, 5.2), (1.75, 0, 4.4), 0.2, 0.2), limb((1.75, 0, 4.4), (1.6, 0, 3.4), 0.2, 0.2),
            limb((-1.0, 0, 5.2), (-1.75, 0, 4.4), 0.2, 0.2),
            limb((-1.75, 0, 4.4), (-1.6, 0, 3.4), 0.2, 0.2)]
    return thing("jar", rows, 0.12, (CLAY, (0.05, 0.025, 0.015)), at, turn, 9, scale)


def lamp(at, energy=25.0):
    rows = [egg((0, 0, 0.35), (0.75, 0.6, 0.35)), limb((0.5, 0, 0.4), (1.0, 0, 0.55), 0.22, 0.16),
            egg((1.1, 0, 1.0), (0.14, 0.14, 0.42), 2, k=0.01)]
    glow = material((1.0, 0.50, 0.12), glow=14.0)
    thing("lamp", rows, 0.05, (CLAY, glow), at, 0, 3)
    li = bpy.data.lights.new("Lamp", "POINT")
    li.energy, li.color, li.shadow_soft_size = energy, (1.0, 0.62, 0.30), 0.05
    link(bpy.data.objects.new("Lamp", li)).location = Vector(at) + Vector((0.11, 0, 0.25))
    return li


def basket(at, fish=False, scale=1.0):
    rows = [cone(0, 1.5, 1.5, 2.1), cone(0.4, 2.0, 1.4, 2.1, -1)]
    rnd = random.Random(3)
    for i in range(8):
        a = i * 2.4
        rows.append(egg((0.9 * math.cos(a) * (i % 3) / 1.6, 0.9 * math.sin(a) * (i % 3) / 1.6,
                         1.15 + 0.4 * rnd.random()), (0.75, 0.65, 0.38), 2, k=0.02))
    if fish:
        for y in (-0.4, 0.5):
            rows += [egg((0.2, y, 1.9), (1.2, 0.3, 0.25), 3, k=0.01)]
    return thing(f"basket{fish}", rows, 0.09,
                 ((0.34, 0.22, 0.09), BREAD, (0.35, 0.40, 0.42)), at, 0, 5, scale)


def fishing_boat(at, turn=0, scale=1.0):
    rows = [egg((0, 0, 7.5), (27, 8.5, 7.5)), egg((0, 0, 8.6), (25.4, 7.4, 7.4), -2),
            box((0, 0, 14), (40, 20, 6.2), -1),
            limb((3, 0, 1.4), (3, 0, 40), 0.55, 0.35, 2), limb((3, -12, 34), (3, 12, 34), 0.35, 0.35, 2),
            limb((3, -11, 32.9), (3, 11, 32.9), 0.75, 0.75, 3)]
    rows += [box((x, 0, 5.6), (1.3, 7.2, 0.3), 2) for x in (-13, -5, 11)]
    return thing("ship", rows, 0.38, (WOOD, (0.30, 0.17, 0.08), LINEN), at, turn, 45, scale)


def olive(at, scale=1.0, turn=0):
    rnd = random.Random(5)
    rows = [limb((0, 0, 0), (0.8, 0.3, 9), 2.0, 1.2, k=1), limb((0.8, 0.3, 9), (6, 2, 17), 1.1, 0.6, k=1),
            limb((0.8, 0.3, 9), (-5, -2, 17), 1.1, 0.6, k=1)]
    for _ in range(46):
        a, r, z = rnd.random() * 6.3, 10 * rnd.random() ** 0.6, 16 + 8 * rnd.random()
        q = 1.7 + 1.6 * rnd.random()
        rows.append(egg((r * math.cos(a), r * math.sin(a), z), (q, q, 0.8 * q), 2, k=0.6))
    return thing("olive", rows, 0.5, ((0.16, 0.12, 0.09), LEAF), at, turn, 32, scale)


def house(at, turn=0, scale=1.0, kind=0):
    w, h = ((22, 26), (30, 22), (18, 32))[kind]
    rows = [box((0, 0, h / 2), (w, 16, h / 2), r=0.4), box((0, 0, h + 1), (w + 0.5, 16.5, 1.2), r=0.3),
            box((0, 0, h + 3), (w - 1.5, 14.5, 2.9), -1),
            box((-w * 0.35, -16, 9), (4.2, 3, 10), -2), box((w * 0.4, -16, h * 0.68), (2, 3, 2.8), -2)]
    return thing(f"house{kind}", rows, 0.8, ((0.62, 0.50, 0.35), (0.05, 0.035, 0.025)),
                 at, turn, 50, scale)


def table(at, turn=0, half=(11, 4)):
    x, y = half
    rows = [box((0, 0, 7.2), (x, y, 0.3))]
    rows += [box((i * (x - 1), j * (y - 0.7), 3.5), (0.4, 0.4, 3.5)) for i in (1, -1) for j in (1, -1)]
    return thing(f"table{half}", rows, 0.2, (WOOD,), at, turn, 25)


def bench(at, turn=0, long=9):
    rows = [box((0, 0, 3.9), (1.7, long, 0.35)), box((0, long - 1.5, 1.9), (1.3, 0.4, 1.9)),
            box((0, 1.5 - long, 1.9), (1.3, 0.4, 1.9))]
    return thing(f"bench{long}", rows, 0.2, (WOOD,), at, turn, 25)


def cross(at, turn=0, scale=1.0):
    rows = [box((0, 0, 15), (0.75, 0.75, 17)), box((0, 0, 26), (0.75, 10, 0.75))]
    return thing("cross", rows, 0.3, ((0.13, 0.075, 0.04),), at, turn, 36, scale)


def tomb(at, turn=0):
    """Rock with a chamber; the opening looks along -y."""
    rnd = random.Random(8)
    rows = [egg((0, 14, 6), (34, 17, 27), k=6)]
    for _ in range(26):
        a = rnd.random() * 3.1 + 3.14
        rows.append(egg((30 * math.cos(a), 12 + 13 * math.sin(a), 24 * rnd.random()),
                        (5 + 5 * rnd.random(), 4 + 3 * rnd.random(), 4 + 5 * rnd.random()), k=3))
    rows += [box((0, 0, 12), (12, 3.2, 14), r=1.0, k=1.5), box((0, 6, 9.5), (5, 16, 10.5), -2, r=2.5),
             box((0, 14, 9), (13, 9, 10), -2, r=2)]
    return thing("tomb", rows, 0.7, ((0.40, 0.34, 0.26), (0.16, 0.13, 0.10)), at, turn, 50)


def round_stone(at):
    rows = [limb((0, -0.6, 9.5), (0, 0.6, 9.5), 9.2, 9.2), box((0, -11, 9), (20, 10, 20), -1),
            box((0, 11, 9), (20, 10, 20), -1)]
    return thing("stone", rows, 0.35, (STONE,), at, 0, 22)


def sheep(at, turn=0, scale=1.0):
    rnd = random.Random(2)
    rows = [egg((0, 0, 5.2), (3.6, 1.9, 1.9))]
    for _ in range(60):
        a, u = rnd.random() * 6.3, 2 * rnd.random() - 1
        r = math.sqrt(1 - u * u)
        rows.append(egg((3.5 * u, 1.85 * r * math.cos(a), 5.2 + 1.85 * r * math.sin(a)), (0.75,) * 3, k=0.15))
    rows += [limb((3.3, 0, 6.2), (4.4, 0, 7.4), 0.9, 0.75, 1), limb((4.4, 0, 7.6), (5.7, 0, 6.9), 0.72, 0.42, 2)]
    for y in (1, -1):
        rows += [limb((4.4, 0.6 * y, 7.8), (4.3, 1.5 * y, 7.4), 0.22, 0.18, 2),
                 egg((5.0, 0.52 * y, 7.65), (0.12,) * 3, 3, k=0.01)]
        rows += [limb((x, y, 4), (x, 1.05 * y, 0.2), 0.42, 0.28, 2) for x in (2.2, -2.3)]
    return thing("sheep", rows, 0.17, ((0.66, 0.60, 0.48), (0.17, 0.12, 0.09), (0.01,) * 3), at, turn, 10, scale)


def dove(at):
    rows = [egg((0, 0, 0), (1.5, 0.6, 0.6)), egg((1.45, 0, 0.45), (0.5, 0.42, 0.42), k=0.3),
            limb((1.85, 0, 0.4), (2.15, 0, 0.3), 0.12, 0.04, 2), egg((-1.9, 0, 0.05), (0.9, 0.55, 0.1), k=0.2)]
    for y in (1, -1):
        rows += [egg((0.1, 1.5 * y, 0.5), (0.75, 1.5, 0.13), k=0.2), egg((-0.4, 3.0 * y, 0.9), (0.6, 1.3, 0.1), k=0.2)]
    white = material((0.9, 0.9, 0.88), glow=0.5)
    return thing("dove", rows, 0.07, (white, (0.5, 0.25, 0.1)), at, 0, 6)


def fire(at, energy=60.0):
    rnd = random.Random(1)
    rows = [limb((3 * math.cos(a), 3 * math.sin(a), 0.3), (-2 * math.cos(a), -2 * math.sin(a), 0.9), 0.4, 0.35)
            for a in (0.3, 1.4, 2.5)]
    rows += [egg((2.2 * rnd.random() - 1.1, 2.2 * rnd.random() - 1.1, 0.9), (0.5, 0.5, 0.35), 2) for _ in range(9)]
    rows += [egg((x, y, 1.7), (0.4, 0.4, z), 3, k=0.3) for x, y, z in ((0, 0, 1.5), (0.6, 0.3, 0.9), (-0.5, 0.4, 1.0))]
    thing("fire", rows, 0.13, ((0.05, 0.03, 0.02), material((1, 0.12, 0.02), glow=5.0),
                               material((1, 0.45, 0.08), glow=9.0)), at, 0, 5)
    li = bpy.data.lights.new("Fire", "POINT")
    li.energy, li.color, li.shadow_soft_size = energy, (1.0, 0.5, 0.2), 0.1
    link(bpy.data.objects.new("Fire", li)).location = Vector(at) + Vector((0, 0, 0.45))


def well(at):
    rows = []
    for ring in range(3):
        for i in range(12):
            a = (i + 0.5 * ring) * math.pi / 6
            rows.append(egg((7 * math.cos(a), 7 * math.sin(a), 0.9 + 1.5 * ring), (2.0, 2.0, 0.95), k=0.12))
    rows += [cone(-0.5, 3.2, 6, 6, 2)]
    rows += [limb((0, 8.2 * y, 0), (0, 8.2 * y, 20), 0.5, 0.45, 3) for y in (1, -1)]
    rows += [limb((0, -9.5, 19.5), (0, 9.5, 19.5), 0.5, 0.5, 3), limb((0, 0, 19), (0, 0, 9), 0.13, 0.13, 3),
             cone(6.5, 9, 1.0, 1.3, 3)]
    return thing("well", rows, 0.25, (STONE, (0.02, 0.03, 0.035), WOOD), at, 0, 24)


def staff(actor, s="R"):
    rows = [limb((0, 0, -8.5), (0, 0, 9), 0.17, 0.15), limb((0, 0, 9), (0.9, 0, 10.2), 0.15, 0.14),
            limb((0.9, 0, 10.2), (1.7, 0, 9.4), 0.14, 0.12)]
    return actor.hold(thing("staff", rows, 0.09, (WOOD,), size=12), s, (0, 0, -1.0), (0, 1.35, 0))


# --------------------------------------------------------- the stage
class Stage:
    def __init__(self, name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        F.reset()
        self.name, self.actors = name, []
        self.cues, self.length = cues(name)
        self.frames = round(self.length * FPS)
        self.scene = bpy.context.scene
        self.scene.render.fps, self.scene.frame_end = FPS, self.frames
        self.cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
        self.scene.camera = self.cam

    def cast(self, *actors):
        self.actors += actors
        return actors if len(actors) > 1 else actors[0]

    def sky(self, top, low, strength=1.0, stars=False):
        w = bpy.data.worlds.new("Sky")
        self.scene.world = w
        nt = w.node_tree
        tc, sep = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*low, 1), (*top, 1)
        ramp.color_ramp.elements[1].position = 0.5
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs[2], ramp.inputs[0])
        bg = nt.nodes["Background"]
        nt.links.new(ramp.outputs[0], bg.inputs[0])
        bg.inputs[1].default_value = strength
        self.world = bg.inputs[1]
        if stars:
            ball = cached("star", lambda: build([egg((0, 0, 0), (1, 1, 1))], 0.4, "star",
                                                {1: material((0.9, 0.93, 1), glow=6.0)}, size=2))
            ball.location = (0, 0, -50)
            rnd = random.Random(4)
            for _ in range(260):
                o = ball.copy()
                a, h = rnd.random() * 6.3, math.asin(0.08 + 0.9 * rnd.random())
                d = 150
                o.location = (d * math.cos(a) * math.cos(h), d * math.sin(a) * math.cos(h), d * math.sin(h))
                o.scale = (1.8 + 2.8 * rnd.random() ** 3,) * 3
                link(o)

    def sun(self, high, side, energy, color=(1, 0.93, 0.82), soft=0.03):
        """Sun `high` degrees above the horizon, coming from direction `side`."""
        li = bpy.data.lights.new("Sun", "SUN")
        li.energy, li.color, li.angle = energy, color, soft
        h, s = math.radians(high), math.radians(side)
        d = Vector((math.cos(h) * math.cos(s), math.cos(h) * math.sin(s), math.sin(h)))
        link(bpy.data.objects.new("Sun", li)).rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        return li

    def fill(self, at, energy, color=(1, 0.8, 0.6), size=1.0):
        li = bpy.data.lights.new("Fill", "POINT")
        li.energy, li.color, li.shadow_soft_size = energy, color, size
        o = link(bpy.data.objects.new("Fill", li))
        o.location = at
        return o

    def ground(self, color, height=lambda x, y: 0.0, size=60, cells=150, rough=0.5):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=cells, y_segments=cells, size=size)
        for v in bm.verts:
            # Finer in the middle.
            v.co.x, v.co.y = (math.copysign(abs(c / size) ** 1.8 * size, c) for c in v.co.xy)
            v.co.z = height(v.co.x, v.co.y)
        me = bpy.data.meshes.new("Ground")
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        m = bpy.data.materials.new("Ground")
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 1.0
        geo, n = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeTexNoise")
        ramp, bump = nt.nodes.new("ShaderNodeValToRGB"), nt.nodes.new("ShaderNodeBump")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 3.0, 8
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], ramp.inputs[0])
        for e, k, at in zip(ramp.color_ramp.elements, (0.62, 1.15), (0.35, 0.65)):
            e.color, e.position = (*(k * c for c in color), 1), at
        nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = rough, 0.05
        nt.links.new(n.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        me.materials.append(m)
        return link(bpy.data.objects.new("Ground", me))

    def water(self, z=0.0, color=(0.015, 0.06, 0.075), waves=0.3, size=400):
        bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
        o = bpy.context.object
        m = bpy.data.materials.new("Water")
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value = 0.07
        tc, n = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeTexNoise")
        n.noise_dimensions = "4D"
        n.inputs["Scale"].default_value = 1.8
        for f, w in ((1, 0.0), (self.frames, self.length * 0.35)):
            n.inputs["W"].default_value = w
            n.inputs["W"].keyframe_insert("default_value", frame=f)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = waves, 0.1
        nt.links.new(tc.outputs["Position"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        o.data.materials.append(m)
        return o

    def room(self, wall=(0.42, 0.33, 0.23), size=(4.2, 3.0, 2.9)):
        """Back wall, side walls, floor and beams; open to the camera."""
        x, y, z = (10 * c for c in size)
        rows = [box((0, y + 1, z / 2), (x + 2, 1, z / 2 + 1)), box((x + 1, 0, z / 2), (1, y, z / 2 + 1)),
                box((-x - 1, 0, z / 2), (1, y, z / 2 + 1)), box((0, 0, -0.5), (x, y, 0.5), 3)]
        rows += [box((i * x / 3, 0, z), (0.9, y, 0.9), 2) for i in (-2.4, -1.2, 0, 1.2, 2.4)]
        rows += [box((x * 0.45, y, z * 0.62), (3.2, 4, 4.2), -4, r=1.5)]
        return thing(f"room{size}", rows, 0.6, (wall, WOOD, (0.24, 0.18, 0.12), (0.02, 0.03, 0.07)), size=50)

    def fade(self, socket_owner, attr, *steps):
        for t, v in steps:
            setattr(socket_owner, attr, v)
            socket_owner.keyframe_insert(attr, frame=1 + t * FPS)

    def move(self, obj, *steps, ease=True):
        """Key the place of a thing: (t, (x, y, z))."""
        for f in range(1, self.frames + 1):
            t, p = (f - 1) / FPS, Vector(steps[0][1])
            for (a, _), (b, q) in zip(steps, steps[1:]):
                u = min(max((t - a) / (b - a), 0), 1)
                p = p.lerp(Vector(q), F.ease(u) if ease else u) if t > a else p
            obj.location = p
            obj.keyframe_insert("location", frame=f)

    def only(self, start, end, *things):
        """Show things (or actors) between two times only."""
        parts = [q for o in things for q in (o.parts if isinstance(o, Actor) else [o])]
        for o in parts:
            for f in range(1, self.frames + 1):
                o.hide_render = not start <= (f - 1) / FPS < end
                o.keyframe_insert("hide_render", frame=f)

    def shots(self, *shots):
        """(until, eye0, eye1, target0, target1, lens)"""
        start, i = 0.0, 0
        for f in range(1, self.frames + 1):
            t = (f - 1) / FPS
            if t >= shots[i][0] and i + 1 < len(shots):
                start, i = shots[i][0], i + 1
            until, e0, e1, a0, a1, lens = shots[i]
            u = min((t - start) / (min(until, self.length) - start), 1)
            eye, aim = Vector(e0).lerp(Vector(e1), u), Vector(a0).lerp(Vector(a1), u)
            self.cam.location = eye
            self.cam.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
            self.cam.data.lens = lens
            self.cam.keyframe_insert("location", frame=f)
            self.cam.keyframe_insert("rotation_euler", frame=f)
            self.cam.data.keyframe_insert("lens", frame=f)

    def finish(self):
        for a in self.actors:
            a.animate(self.frames, FPS)


def bumps(x, y, scale=0.1, high=1.0):
    return high * noise.noise((x * scale, y * scale, 1.7))


def far_hills(x, y, near=16, high=0.16):
    d = max(math.hypot(x, y) - near, 0)
    return high * d * (0.75 + 0.8 * noise.noise((x * 0.045, y * 0.045, 0.3))) if d else 0.0


DAY = dict(top=(0.13, 0.30, 0.62), low=(0.66, 0.74, 0.80))
SAND, GRASS = (0.50, 0.36, 0.21), (0.17, 0.20, 0.07)


# --------------------------------------------------------- the scenes
def prolog(s):
    (a, b), (c, d) = s.cues
    s.sky((0.05, 0.12, 0.32), (0.95, 0.50, 0.20), 0.0)
    s.water(0, (0.01, 0.03, 0.05), 0.35, 1500)
    orb = thing("orb", [egg((0, 0, 0), (10, 10, 10))], 0.8,
                (material((1.0, 0.78, 0.45), glow=12.0),), size=12)
    end = s.length
    s.move(orb, (0, (0, 60, 5.2)), (c, (0, 60, 5.2)), (end, (0, 60, 9)))
    for t, k in ((0, 0.001), (1.0, 0.03), (b, 0.5), (d, 3.2)):
        orb.scale = (k,) * 3
        orb.keyframe_insert("scale", frame=1 + t * FPS)
    s.fade(s.world, "default_value", (0, 0.0), (b, 0.012), (c + 1, 0.12), (end, 0.95))
    s.shots((99, (0, -12, 2.4), (0, -4, 3.0), (0, 60, 7), (0, 60, 9), 40))


def jordan(s):
    (a, b), (c, d) = s.cues
    s.sky(**DAY)
    s.sun(42, -60, 3.6)
    s.ground(SAND, lambda x, y: -1.15 + 1.45 * F.ease((abs(y - 0.3) - 1.9) / 3.2)
             + bumps(x, y, 0.3, 0.15) + far_hills(x, y), 90)
    s.water(0, (0.03, 0.10, 0.09), 0.25)
    john = s.cast(Actor(robe=(0.25, 0.14, 0.07), hair="long", beard=1.0, belt=(0.06, 0.03, 0.02),
                        at=(-0.75, 0.3, -0.72), face=20))
    lord = s.cast(jesus(at=(3.3, 3.6, 0.0), face=215))
    lord.act(0.2, b - 0.2, at=(0.35, 0.45, -0.72)).act(b, 0.8, face=185)
    john.act(a - 0.4, 1.2, rh=(4.2, -1.6, 13.2), face=35).act(b, 1.0, face=5, rh=(4.6, -0.5, 14.6))
    lord.act(b + 0.2, 1.2, lean=0.45, nod=0.35, **PRAY).act(c + 1.2, 1.6, lean=0.0, nod=-0.35)
    john.act(c + 1.0, 1.4, rh=(3.2, -2.6, 13.4), nod=-0.3)
    s.cast(man(1, at=(-2.6, 4.4, 0.22), face=-60), woman(at=(-1.6, 4.9, 0.3), face=-80, **PRAY),
           man(5, at=(-0.6, 5.2, 0.35), face=-85))
    olive((-6, 7.5, 0.3), 1.1)
    olive((6.5, 9, 0.3), 1.3, 70)
    bird = dove((0, 0, 0))
    bird.rotation_euler = (0, 0.5, math.radians(-150))
    s.move(bird, (0, (4, 3, 9)), (c - 0.2, (3, 2, 6.0)), (c + 3.2, (0.42, 0.40, 1.42)))
    glow = s.fill((0.3, 0.3, 3.2), 0, (1, 0.9, 0.7), 0.3)
    s.fade(glow.data, "energy", (0, 0), (c, 0), (c + 2.5, 130))
    s.shots((b + 0.7, (-3.4, -4.6, 1.5), (-2.6, -4.6, 1.4), (0.4, 1.5, 0.7), (0.0, 1.0, 0.7), 34),
            (99, (0.6, -3.9, 1.0), (0.3, -3.3, 0.9), (0.0, 0.3, 0.85), (-0.1, 0.3, 0.8), 38))


def kana(s):
    (a, b), (c, d) = s.cues
    s.sky(**DAY, strength=0.7)
    s.room((0.55, 0.45, 0.32))
    s.sun(48, -110, 2.6)
    s.fill((-1.5, -1.5, 2.6), 60)
    for i in range(6):
        jar((-2.35 + 0.52 * i, -0.4 + 0.12 * (i % 2), 0), 1.12, 40 * i)
    # The surface in each jar rises and turns to wine.
    wine = bpy.data.materials.new("Wine")
    base = wine.node_tree.nodes["Principled BSDF"].inputs
    base["Roughness"].default_value = 0.08
    for t, col in ((0, (0.10, 0.25, 0.30, 1)), (b + 0.3, (0.10, 0.25, 0.30, 1)), (c, (0.20, 0.004, 0.02, 1))):
        base["Base Color"].default_value = col
        base["Base Color"].keyframe_insert("default_value", frame=1 + t * FPS)
    for i in range(6):
        bpy.ops.mesh.primitive_circle_add(vertices=24, radius=0.099, fill_type="NGON")
        o = bpy.context.object
        o.data.materials.append(wine)
        x, y = -2.35 + 0.52 * i, -0.4 + 0.12 * (i % 2)
        s.move(o, (0, (x, y, 0.50)), (a + 1 + 0.4 * i, (x, y, 0.50)), (a + 2.4 + 0.4 * i, (x, y, 0.605)))
    lord = s.cast(jesus(at=(1.0, 0.1, 0), face=195))
    lord.act(a - 0.3, 1.0, rh=(4.4, -1.6, 11.2)).act(b, 1.2, **BLESS).act(c + 1, 1, **DOWN)
    helper = s.cast(man(1, at=(-1.55, 0.35, 0), face=-90, lean=0.35, lh=(4.2, 1.0, 9.0), rh=(4.2, -1.0, 9.0)))
    helper.hold(jar((0, 0, 0), 0.6), "R", (0.4, 0.8, -2.0), (0, 0, 0))
    helper.act(b, 1.2, lean=0.0).act(c - 0.8, 0.8, turn=0.4)
    other = s.cast(man(4, at=(-2.5, 0.45, 0), face=-60, lean=0.2, **OFFER))
    other.act(b, 1.0, lean=0.0)
    table((0.9, 1.75, 0), half=(14, 3.5))
    bride = s.cast(woman((0.62, 0.56, 0.48), (0.70, 0.62, 0.50), at=(0.6, 2.25, 0), face=-90, **SIT))
    groom = s.cast(man(6, at=(1.3, 2.25, 0), face=-90, **SIT))
    steward = s.cast(man(3, at=(-0.35, 1.2, 0), face=-75, rh=(3.0, -0.7, 11.4)))
    for w in (bride, groom):
        w.act(b, 1.5, turn=0.5 if w is groom else 0.2)
    cup = [cone(0, 1.2, 0.35, 0.55), limb((0, 0, 0), (0, 0, -0.5), 0.12, 0.3), egg((0, 0, 1.2), (0.45, 0.45, 0.08), 2)]
    steward.hold(thing("cup", cup, 0.05, ((0.45, 0.30, 0.10), (0.2, 0.004, 0.02)), size=2), "R", (-0.6, 0, -1.1), (0, 1.5, 0))
    steward.act(b + 0.5, 1.0, rh=(2.3, -0.5, 13.3), nod=-0.25).act(c - 0.2, 0.9, rh=(3.8, -1.6, 13.8), nod=0.0, face=-60)
    s.shots((b + 0.6, (-2.3, -3.5, 1.75), (-1.5, -3.3, 1.6), (-0.7, 0.2, 0.75), (-0.5, 0.2, 0.8), 30),
            (99, (-0.9, -2.6, 1.75), (-0.6, -2.0, 1.75), (-0.1, 1.3, 1.1), (0.0, 1.3, 1.2), 32))


def nikodemus(s):
    (a, b), = s.cues
    s.sky((0.006, 0.012, 0.045), (0.02, 0.035, 0.09), 1.0, stars=True)
    s.sun(40, 150, 0.35, (0.55, 0.68, 1.0))
    s.ground((0.32, 0.26, 0.20), lambda x, y: -3.4, rough=0.2)
    rows = [box((0, 0, -0.5), (42, 26, 0.5), 2), box((0, 24, 3), (60, 1.5, 4), r=0.5), box((-40, 0, 3), (1.5, 26, 4), r=0.5)]
    thing("parapet", rows, 0.8, ((0.45, 0.37, 0.27), (0.30, 0.23, 0.16)), size=65)
    for x, y, k, q in ((-9, 13, 0, 1.0), (-3, 16, 2, 1.0), (4, 14, 1, 1.1), (10, 17, 0, 1.2)):
        house((x, y, -3.4), 0, q * 1.35, k)
    table((0, 0.35, 0), half=(4, 3.5)).scale = (1, 1, 0.8)
    lamp((-0.05, 0.3, 0.60), 16)
    bench((-0.95, 0.3, 0), 0, 6)
    bench((0.95, 0.3, 0), 0, 6)
    lord = s.cast(jesus(at=(-0.92, 0.3, 0), face=-6, **SIT))
    guest = s.cast(Actor(robe=(0.10, 0.10, 0.22), mantle=(0.42, 0.33, 0.16), beard=1.0, hair_color=(0.45, 0.43, 0.40),
                         scarf=(0.55, 0.50, 0.42), at=(0.92, 0.3, 0), face=186, **SIT))
    lord.act(a, 1.2, rh=(3.6, -2.2, 11.5)).act(a + 3, 1.2, rh=(4.2, -1.0, 10.4), lean=0.12).act(b - 1.8, 1.4, rh=(1.6, -0.4, 11.3))
    guest.act(a + 2, 1.5, lean=0.22, turn=0.1).act(b - 1, 1.2, nod=0.3)
    s.shots((99, (0.5, -3.7, 1.55), (0.1, -2.7, 1.3), (0, 0.4, 1.02), (0, 0.4, 1.05), 36))


def brunnen(s):
    (a, b), (c, d) = s.cues
    s.sky(**DAY)
    s.sun(52, -55, 4.0)
    s.ground(SAND, lambda x, y: bumps(x, y, 0.2, 0.12) * min(1, max(math.hypot(x, y) - 2, 0) / 3) + far_hills(x, y), 90)
    well((0, 0.4, 0))
    olive((-3.6, 4.0, 0), 1.25)
    olive((7, 9, 0), 1.2, 120)
    for x, y, k in ((9, 24, 0), (14, 27, 1), (5, 28, 2)):
        house((x, y, 1.4), 15, 1.0, k)
    lord = s.cast(jesus(at=(-0.85, -0.15, 0), face=-50, **SIT))
    guest = s.cast(woman(at=(5.0, 1.0, 0), face=190, lh=(2.6, 2.0, 9.6), rh=(2.4, -0.8, 10.8)))
    guest.hold(jar((0, 0, 0), 0.62), "R", (-0.4, 1.0, -3.4))
    guest.act(0, b + 0.4, at=(1.35, -0.35, 0)).act(b, 0.8, face=172)
    lord.act(a + 1, 1.5, face=-15, turn=0.1).act(b + 0.4, 1.0, rh=(4.2, -1.2, 9.8))
    lord.act(c, 1.0, rh=(3.6, -2.6, 12.2)).act(c + 2.6, 1.2, rh=(1.4, -0.3, 11.0))
    guest.act(c + 1.5, 1.2, nod=0.15).act(d - 0.6, 1.4, nod=0.35, lean=0.2)
    s.shots((b + 0.9, (-2.6, -5.0, 1.7), (-2.0, -4.8, 1.6), (1.4, 0.4, 0.9), (0.7, 0.3, 0.9), 32),
            (99, (0.7, -3.6, 1.35), (0.5, -3.0, 1.3), (0.25, 0, 0.95), (0.25, 0, 1.0), 36))


def brot(s):
    (a, b), (c, d), (e, g) = s.cues

    def hill(x, y):
        return 1.2 * math.exp(-(x * x + (y - 1) ** 2) / 90) + bumps(x, y, 0.15, 0.25) + far_hills(x, y, 34, 0.12)
    s.sky(**DAY)
    s.sun(38, -140, 3.8, (1, 0.90, 0.74))
    s.ground(GRASS, hill, 110, 190)
    ring = [man(i, at=(100 + 2 * i, 0, 0), **GROUND) for i in range(5)] + [woman(at=(112, 0, 0), **GROUND),
                                                                        woman((0.3, 0.34, 0.2), (0.6, 0.52, 0.4), at=(114, 0, 0), **GROUND)]
    for w in ring:
        w.animate(1, FPS)
    s.scene.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    sets = []
    for w in ring:
        inv = w.rig.matrix_world.inverted()
        group = []
        for o in w.parts:
            ev = o.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(ev)
            me.transform(inv @ ev.matrix_world)
            group.append(me)
            o.hide_render = True
        sets.append(group)
    rnd = random.Random(12)
    spots = []
    while len(spots) < 130:
        ang, r = rnd.uniform(0, 2 * math.pi), 3.4 + 15 * rnd.random() ** 0.8
        x, y = r * math.cos(ang), r * math.sin(ang)
        if (y < -2.5 and abs(x) < 2.6) or any(math.hypot(x - p, y - q) < 1.15 for p, q in spots):
            continue
        spots.append((x, y))
        for me in sets[rnd.randrange(len(sets))]:
            o = link(bpy.data.objects.new("Crowd", me))
            o.location = (x, y, hill(x, y))
            o.rotation_euler = (0, 0, math.atan2(-y, -x) + rnd.uniform(-0.3, 0.3))
    z = hill(0, 0)
    lord = s.cast(jesus(at=(0, 0, z), face=-80))
    boy = s.cast(Actor(robe=(0.45, 0.36, 0.2), beard=0, size=0.68, at=(1.9, -1.0, hill(1.9, -1)), face=160, **OFFER))
    boy.hold(basket((0, 0, 0), True, 0.8), "R", (-0.3, 1.3, -1.2), (0, 1.5, 0))
    boy.act(0.2, b - 0.5, at=(0.75, -0.55, hill(0.75, -0.55)))
    s.cast(man(0, at=(-1.2, 0.35, hill(-1.2, 0.35)), face=-50), man(2, at=(1.4, 0.7, hill(1.4, 0.7)), face=-120))
    lord.act(a, 1.0, face=-45, nod=0.2).act(b, 1.4, face=-85, lh=(3.2, 2.8, 14.5), rh=(3.2, -2.8, 14.5), nod=-0.35)
    lord.act(d - 0.8, 1.2, nod=0, **OFFER)
    lord.hold(thing("loaf", [egg((0, 0, 0), (1.1, 0.9, 0.5))], 0.08, (BREAD,), size=2), "R", (-0.5, 0.4, -1.3))
    for x, y in ((-0.7, -0.9), (0.1, -1.1), (-0.2, -1.5)):
        basket((x, y, hill(x, y)), False, 0.9)
    s.shots((b + 0.5, (0.9, -4.0, z + 1.4), (0.7, -3.4, z + 1.4), (0.3, 0, z + 0.95), (0.3, 0, z + 1.0), 36),
            (99, (0, -5.0, z + 1.9), (0, -12.5, z + 5.6), (0, 0, z + 1.1), (0, 2, z + 0.2), 34))


def see(s):
    (a, b), (c, d), (e, g) = s.cues
    s.sky((0.008, 0.016, 0.04), (0.05, 0.075, 0.12), 1.0)
    s.sun(38, -75, 2.0, (0.55, 0.68, 1.0))
    # Sea as a grid with a sum of waves; it calms down at the last line.
    n = 170
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1)
    me = bpy.data.meshes.new("Sea")
    bm.to_mesh(me)
    bm.free()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co[:, :2] = np.sign(co[:, :2]) * np.abs(co[:, :2]) ** 2.2 * 90
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    water = s.water(-50, (0.01, 0.035, 0.05), 0.5).data.materials[0]
    me.materials.append(water)
    link(bpy.data.objects.new("Sea", me))
    waves = ((0.32, 0.55, 0.35, 1.5), (0.16, -0.4, 0.95, 2.0), (0.09, 1.5, 0.8, 2.6), (0.05, 2.4, -1.7, 3.4))

    def level(x, y, t):
        calm = 1 - 0.85 * F.ease((t - e) / 2.2)
        return calm * sum(h * np.sin(p * x + q * y + w * t) for h, p, q, w in waves)

    def update(scene, *_):
        t = (scene.frame_current - 1) / FPS
        co[:, 2] = level(co[:, 0], co[:, 1], t)
        me.vertices.foreach_set("co", co.ravel())
        me.update()
    s.on_frame = update
    ship = fishing_boat((-1.6, 0.6, 0), 12)
    crew = s.cast(man(0, face=0, **SIT), man(1, face=-20, **SIT), man(2, face=-10, **SIT), man(5, face=10))
    seats = ((-1.3, 0.25, 0.22), (-0.5, -0.25, 0.22), (-0.5, 0.3, 0.22), (0.75, 0.0, 0.12))
    for f in range(1, s.frames + 1):
        t = (f - 1) / FPS
        h, p, r = level(-1.6, 0.6, t), level(0.4, 0.9, t) - level(-3.6, 0.2, t), level(-1.7, 1.4, t) - level(-1.5, -0.2, t)
        ship.location = (-1.6, 0.6, h - 0.42)
        ship.rotation_euler = (0.4 * r, -0.2 * p, math.radians(12))
        ship.keyframe_insert("location", frame=f)
        ship.keyframe_insert("rotation_euler", frame=f)
    for w, at in zip(crew, seats):
        w.tracks["at"][0][2][:] = at
        w.rig.parent = ship
    crew[0].act(c, 1, lh=(4, 2, 11), rh=(4, -2, 11))
    crew[1].act(c + 0.3, 0.8, rh=(4.5, -1.5, 13)).act(e + 0.5, 1.5, rh=(3.2, -1.4, 6.2))
    crew[3].act(c, 0.8, lean=-0.2, **OFFER).act(e + 0.6, 1.4, lean=0.15, **PRAY)
    lord = s.cast(jesus(at=(9.5, 2.6, 0.05), face=196))
    lord.act(b + 0.5, g - b, at=(3.1, 1.0, 0.05)).act(e - 0.5, 1.2, rh=(3.6, -2.4, 13.4), lh=(3.4, 2.4, 10.5))
    glow = s.fill((9, 1.2, 2.4), 170, (1, 0.86, 0.62), 0.4)
    glow.data.use_shadow = True
    s.move(glow, (0, (9.0, 1.2, 2.4)), (b + 0.5, (9.0, 1.2, 2.4)), (g + 0.5, (2.7, -0.4, 2.4)), ease=False)
    s.shots((b + 0.8, (-5.6, -6.4, 1.5), (-4.8, -6.2, 1.6), (-1.0, 0.6, 1.3), (-0.6, 0.6, 1.3), 30),
            (e - 0.7, (-4.8, -3.6, 1.9), (-4.4, -3.6, 1.9), (3.5, 1.6, 0.9), (2.0, 1.2, 0.9), 34),
            (99, (0.9, -4.6, 1.3), (0.9, -4.0, 1.3), (1.2, 0.9, 1.0), (1.2, 0.9, 1.05), 32))


def street(s):
    s.ground((0.46, 0.36, 0.24), lambda x, y: far_hills(x, y, 40), 90)
    for x, y, turn, k in ((-5.2, 5.0, 0, 0), (0.2, 6.2, 0, 1), (6.0, 5.4, 0, 2), (-9.0, 1.0, 60, 1),
                          (10, 2.0, -60, 0), (-2.0, 11, 0, 2), (4.5, 12, 0, 0)):
        house((x, y, 0), turn, 1.05, k)


def blinder(s):
    (a, b), (c, d) = s.cues
    s.sky(**DAY)
    s.sun(46, -50, 4.0)
    street(s)
    rows = [box((0, 0, 1.2), (16, 8, 1.6), r=0.3), box((0, 0, 2.6), (14, 6, 2), -1, r=0.2), box((0, 0, 1.4), (14.2, 6.2, 0.6), 2)]
    thing("pool", rows, 0.3, (STONE, material((0.03, 0.12, 0.14), 0.06)), (2.9, 1.5, 0), 0, 20)
    lord = s.cast(jesus(at=(-1.2, 0.1, 0), face=0, lean=0.3, rh=(4.2, 0.3, 10.8), nod=0.2))
    blind = s.cast(man(1, at=(-0.52, 0.1, 0), face=180, nod=-0.25, **KNEEL))
    lord.act(b - 0.2, 1.0, rh=(4.2, -1.8, 10.5), lean=0.05)
    blind.act(b + 0.2, 0.9, hip=(0, 0), lf=F.REST["lf"], rf=F.REST["rf"], nod=0.0, face=60)
    cut = b + 1.1
    blind.act(cut, 0.05, at=(2.6, 0.45, 0), face=90, lean=0.75, lh=(3.6, 0.5, 12.0), rh=(3.6, -0.5, 12.0), nod=0.4)
    blind.act(c - 0.3, 1.3, lean=-0.12, nod=-0.4, face=-65, lh=(3.0, 3.8, 13.6), rh=(3.0, -3.8, 13.6))
    lord.act(cut, 0.05, at=(0.4, 1.0, 0), face=-10, lh=(1.6, 0.4, 10.6), rh=(1.6, -0.4, 10.6))
    s.cast(woman(at=(4.7, 0.6, 0), face=160, **PRAY), man(3, at=(5.4, 1.2, 0), face=175))
    s.shots((cut, (-0.8, -3.0, 1.25), (-0.8, -2.6, 1.2), (-0.8, 0.1, 1.0), (-0.8, 0.1, 1.05), 38),
            (99, (2.0, -4.2, 1.5), (2.2, -3.3, 1.4), (2.4, 0.5, 1.0), (2.5, 0.5, 1.15), 34))


def hirte(s):
    (a, b), = s.cues

    def hill(x, y):
        return bumps(x, y, 0.12, 0.5) + far_hills(x, y, 22, 0.15)
    s.sky((0.20, 0.30, 0.52), (0.95, 0.62, 0.34), 0.9)
    s.sun(16, 200, 4.2, (1.0, 0.70, 0.42))
    s.ground((0.20, 0.21, 0.07), hill, 100, 190)
    olive((-6.5, 7, hill(-6.5, 7)), 1.4)
    olive((8, 11, hill(8, 11)), 1.4, 50)
    end = s.length
    lord = s.cast(jesus(at=(-3.4, 0.6, hill(-3.4, 0.6)), face=-14, rh=(2.6, -3.0, 10.4)))
    staff(lord)
    for i in range(6):
        x1, y1 = -3.4 + 0.5 * (i + 1), 0.6 - 0.12 * (i + 1)
        lord.act(i * end / 6, end / 6, at=(x1, y1, hill(x1, y1)))
    lord.act(a + 1.6, 1.0, lh=(3.0, 3.0, 9.8), turn=-0.3)
    rnd = random.Random(7)
    for i in range(11):
        x, y = -4.6 - 0.75 * (i // 3) + 0.3 * rnd.random(), -0.7 + 0.95 * (i % 3) + 0.3 * rnd.random()
        size = 0.62 if i % 4 == 1 else 0.95
        o = sheep((x, y, 0), -12, size)
        phase = rnd.random() * 6
        for f in range(1, s.frames + 1):
            t = (f - 1) / FPS
            u = 3.0 * t / end
            px, py = x + u, y - 0.72 * t / end
            o.location = (px, py, hill(px, py) + 0.03 * abs(math.sin(5 * t + phase)))
            o.rotation_euler = (0, 0.05 * math.sin(5 * t + phase), math.radians(-12 + 6 * math.sin(0.8 * t + phase)))
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
    s.shots((99, (-0.6, -5.4, 1.5), (0.4, -4.6, 1.3), (-3.0, 0.4, 0.75), (-1.6, 0.2, 0.85), 32))


def garden(s, dark=False):
    s.ground((0.34, 0.27, 0.17), lambda x, y: bumps(x, y, 0.2, 0.10) + far_hills(x, y, 20), 90)
    tomb((0, 1.6, -0.1))
    olive((-5.5, 3.2, 0), 1.2)
    olive((6.4, 5.0, 0), 1.3, 80)


def lazarus(s):
    (a, b), (c, d) = s.cues
    s.sky((0.16, 0.27, 0.48), (0.70, 0.70, 0.66), 0.8)
    s.sun(40, -120, 3.4, (1, 0.90, 0.75))
    garden(s)
    stone = round_stone((0, 0.88, 0))
    s.move(stone, (0, (0, 0.88, 0)), (b - 1.6, (0, 0.88, 0)), (c - 0.2, (-1.95, 0.88, 0)))
    lord = s.cast(jesus(at=(1.35, -1.0, 0), face=130, rh=(1.6, -0.5, 10.8), lh=(1.6, 0.5, 10.2)))
    maria = s.cast(woman(at=(-0.75, -0.95, 0), face=-5, nod=0.35, **{**KNEEL, **PRAY}))
    martha = s.cast(woman((0.22, 0.27, 0.33), (0.62, 0.55, 0.44), at=(-1.35, -0.4, 0), face=-20, **PRAY))
    s.cast(man(2, at=(2.5, -0.4, 0), face=165), man(4, at=(3.1, 0.2, 0), face=170))
    lord.act(a, 1.2, face=165, rh=(3.6, -2.0, 11.2)).act(b - 0.3, 1.2, face=92, rh=(1.8, -0.6, 10.8))
    lord.act(c - 0.5, 0.8, rh=(3.4, -2.2, 15.0), lh=(3.6, 2.4, 11.5), lean=-0.05)
    risen = s.cast(Actor(robe=(0.72, 0.69, 0.62), mantle=(0.66, 0.62, 0.54), scarf=(0.72, 0.69, 0.62), belt=(0.6, 0.56, 0.5),
                         beard=0.6, at=(0, 3.4, 0.05), face=-90, lh=(1.7, 0.3, 9.2), rh=(1.7, -0.3, 9.2)))
    risen.act(c + 0.2, 2.8, at=(0, 1.0, 0.03))
    maria.act(d - 0.4, 1.0, face=65, nod=-0.2, **OFFER)
    martha.act(d - 0.2, 0.8, face=35, lean=-0.1, lh=(2.2, 1.6, 13.6), rh=(2.2, -1.6, 13.6))
    s.fill((0, 3.0, 1.6), 14, (1, 0.8, 0.55), 0.2)
    s.shots((b + 0.8, (-0.3, -4.9, 1.45), (-0.2, -4.4, 1.4), (-0.1, -0.7, 0.95), (-0.1, -0.7, 1.0), 34),
            (99, (0.45, -4.6, 1.6), (0.35, -3.9, 1.55), (0.1, 0.6, 0.95), (0.05, 0.8, 0.95), 34))


def fuesse(s):
    (a, b), (c, d) = s.cues
    s.sky((0.01, 0.015, 0.04), (0.02, 0.03, 0.07), 1.0)
    s.room((0.40, 0.31, 0.21))
    lamp((1.7, 2.3, 0.75), 28)
    lamp((-1.9, 2.3, 0.75), 28)
    table((0, 2.25, 0), half=(24, 3))
    s.fill((0.9, -2.4, 2.5), 190, (1, 0.72, 0.46), 0.5)
    bench((0, 0.75, 0), 90, 26)
    crew = [s.cast(man(i, at=(-2.0 + 0.8 * k, 0.72, 0), face=-90, **SIT)) for k, i in enumerate((1, 2, 0, 3, 5, 6))]
    peter = crew[2]
    lord = s.cast(jesus(at=(-0.4, -0.42, 0), face=90, lean=0.7, nod=0.15, toes=165.0, **{**KNEEL, "lh": (4.6, 1.2, 2.6), "rh": (4.6, -1.0, 2.6)}))
    # Seen from behind: the robe sinks onto the calves instead of standing open.
    for o in lord.parts[:2]:
        o.data = o.data.copy()
        for v in o.data.vertices:
            x, z = v.co.x / F.DM, v.co.z / F.DM
            if x < -0.45 and z < 5.0:
                v.co.x = (-0.45 + (x + 0.45) * (1 - 0.75 * F.ease((5.0 - z) / 2.0))) * F.DM
    for t in np.arange(0.4, b, 0.9):
        side = 1 if int(t / 0.9) % 2 else -1
        lord.act(float(t), 0.8, rh=(4.9 + 0.4 * side, -0.8, 2.4), lh=(4.5 - 0.4 * side, 1.1, 2.8))
    rows = [cone(0, 1.5, 1.8, 2.6), cone(0.4, 2, 2.1, 2.6, -1), cone(0.3, 0.9, 2.2, 2.35, 2)]
    thing("basin", rows, 0.12, ((0.50, 0.30, 0.13), material((0.05, 0.16, 0.18), 0.05)), (-0.4, 0.22, 0), 0, 5)
    jar((0.25, -0.35, 0), 0.75)
    for k, w in enumerate(crew):
        w.act(a + 0.2 * k, 1.2, turn=0.45 * (1 if k < 2 else -1 if k > 2 else 0), nod=0.25)
    peter.act(a, 1.0, lh=(2.2, 2.6, 9.6), rh=(2.2, -2.6, 9.6)).act(b, 1.2, lh=SIT["lh"], rh=SIT["rh"], nod=0.35)
    lord.act(b + 0.2, 1.4, lean=0.0, nod=-0.1, lh=(3.0, 2.6, 9.0), rh=(3.4, -2.2, 10.4))
    lord.act(c + 2.2, 1.2, rh=(1.6, -0.3, 11.0))
    for w in crew:
        w.act(c + 0.5, 1.2, nod=0.12)
    s.shots((b + 0.5, (-2.0, -2.9, 1.0), (-1.7, -2.6, 0.95), (-0.4, 0.2, 0.7), (-0.4, 0.2, 0.7), 34),
            (99, (0.9, -3.9, 1.6), (0.5, -3.4, 1.5), (-0.1, 0.5, 0.85), (-0.2, 0.5, 0.9), 30))


def golgatha(s):
    (a, b), (c, d) = s.cues

    def hill(x, y):
        return 2.6 * math.exp(-((x - 0.5) ** 2 / 50 + (y - 9) ** 2 / 22)) + bumps(x, y, 0.35, 0.12)
    s.sky((0.035, 0.04, 0.075), (0.62, 0.20, 0.07), 0.85)
    s.sun(7, 78, 1.6, (1.0, 0.45, 0.20))
    s.ground((0.16, 0.115, 0.08), hill, 90, 190)
    # The way: dark figures against the evening sky.
    lord = s.cast(Actor(robe=(0.62, 0.55, 0.45), hair="long", beard=0.5, at=(-3.2, 0, hill(-3.2, 0)), face=0, lean=0.55,
                        nod=-0.1, rh=(2.8, -0.9, 13.0), lh=(2.6, 1.2, 12.0)))
    lord.act(0, b + 0.8, at=(-0.2, 0, hill(-0.2, 0)))
    beam = cross((0, 0, 0), 0, 0.8 * 0.8)
    lord.floor = hill

    def carry(scene):
        """The post lies on the right shoulder, its foot trails on the ground."""
        rig = lord.rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        on = rig.matrix_world @ rig.pose.bones["upper.R"].head + Vector((0, -0.05, 0.12))
        far = 1.42
        x = on.x - 1.0
        for _ in range(20):
            x = on.x - math.sqrt(far ** 2 - (on.z - hill(x, on.y) - 0.05) ** 2)
        foot = Vector((x, on.y, hill(x, on.y) + 0.05))
        z = (on - foot).normalized()
        y = Vector((0, 0, 1)).cross(z).cross(z).normalized()
        turn = Matrix((y.cross(z), y, z)).transposed().to_4x4()
        beam.matrix_world = Matrix.Translation(foot) @ turn @ Matrix.Scale(0.8 * 0.8, 4)
    s.on_frame = carry
    guards = s.cast(man(3, at=(-5.0, 0.9, hill(-5, 0.9)), face=0), woman(at=(-6.0, -0.2, hill(-6, -0.2)), face=0, **PRAY))
    for w, x in zip(guards, (-5.0, -6.0)):
        w.floor = hill
        y = float(w.tracks["at"][0][2][1])
        w.act(0, b + 0.8, at=(x + 3, y, hill(x + 3, y)))
    # The hill, seen from afar.
    cut = b + 0.8
    s.only(0, cut, lord, beam, *guards)
    later = []
    for x, y, q in ((0.5, 9, 1.0), (-2.6, 9.6, 0.9), (3.6, 9.6, 0.9)):
        later.append(cross((x, y, hill(x, y) - 0.1), 90, q))
        skin = (0.42, 0.25, 0.15)
        w = Actor(robe=(0.45, 0.38, 0.30), hair="long", beard=0.5, skin=skin, at=(x, y - 0.13, hill(x, y) + 0.98 * q + 0.0), face=-90,
                  size=0.97 * q, lh=(-0.3, 5.6, 13.9), rh=(-0.3, -5.6, 13.9), nod=0.1, lf=(0.3, 0.35, 0.4), rf=(0.3, -0.35, 0.4))
        later.append(s.cast(w))
        if x == 0.5:
            w.act(d - 0.2, 1.6, nod=0.65)
    later += s.cast(woman((0.10, 0.15, 0.28), (0.14, 0.20, 0.36), at=(-0.6, 7.6, hill(-0.6, 7.6)), face=60, nod=-0.3, **PRAY),
           man(1, at=(-1.2, 7.5, hill(-1.2, 7.5)), face=50, nod=-0.3),
           woman(at=(1.5, 7.7, hill(1.5, 7.7)), face=120, nod=0.4, **{**KNEEL, **PRAY}))
    s.only(cut, 99, *later)
    s.fill((-2.5, 3.0, 5.0), 260, (0.75, 0.62, 0.62), 1.0)
    s.fade(s.world, "default_value", (0, 0.85), (c, 0.85), (d + 1.2, 0.28))
    s.shots((b + 0.8, (-1.6, -5.4, 0.55), (-1.0, -5.4, 0.55), (-1.6, 0, 1.15), (-1.0, 0, 1.15), 32),
            (99, (0.5, -3.6, 1.2), (0.5, -1.6, 1.4), (0.5, 9, 4.0), (0.5, 9, 4.0), 34))


def ostern(s):
    (a, b), (c, d) = s.cues
    s.sky((0.05, 0.09, 0.22), (0.85, 0.48, 0.28), 0.42)
    sun = s.sun(12, -35, 0.8, (1.0, 0.66, 0.40))
    s.fade(sun, "energy", (0, 0.5), (b, 1.0), (s.length, 3.6))
    s.fade(s.world, "default_value", (0, 0.30), (b, 0.45), (s.length, 0.9))
    garden(s)
    round_stone((-1.9, 0.95, 0))
    s.fill((0, 3.0, 1.2), 90, (1.0, 0.86, 0.60), 0.25)
    maria = s.cast(woman((0.45, 0.13, 0.10), (0.50, 0.20, 0.16), at=(4.2, -2.6, 0), face=150, **PRAY))
    maria.act(0.2, 4.6, at=(0.35, -0.6, 0)).act(4.4, 0.8, face=95).act(5.2, 1.2, nod=0.2, lean=0.25)
    maria.act(b - 1.2, 1.4, nod=0.5, lh=(1.7, 0.4, 13.4), rh=(1.7, -0.4, 13.4), **KNEEL)
    cut = b + 0.6
    lord = s.cast(Actor(robe=(0.86, 0.83, 0.76), mantle=(0.80, 0.74, 0.60), hair="long", beard=0.5, hair_color=(0.06, 0.03, 0.015),
                        at=(12, -9, 0), face=140))
    lord.act(cut, 0.02, at=(1.75, -1.7, 0), face=142)
    lord.act(c - 0.4, 1.0, rh=(3.6, -1.8, 10.8), lh=(2.6, 2.4, 9.0))
    maria.act(d - 0.5, 1.0, face=-38, nod=-0.35, lean=-0.05, lh=(3.6, 1.2, 11.8), rh=(3.6, -1.2, 11.8))
    s.shots((cut, (2.6, -5.4, 1.5), (1.4, -4.6, 1.4), (0.4, 0.4, 0.95), (0.1, 0.4, 0.9), 32),
            (99, (-1.6, -3.9, 1.2), (-1.2, -3.6, 1.15), (1.0, -1.0, 0.95), (1.05, -1.0, 0.95), 34))


def thomas(s):
    (a, b), (c, d) = s.cues
    s.sky((0.02, 0.03, 0.07), (0.04, 0.05, 0.10), 1.0)
    s.room((0.44, 0.35, 0.25))
    s.fill((0.5, -2.2, 2.6), 140, (1, 0.78, 0.52), 0.5)
    lamp((-2.6, 2.4, 0.75), 20)
    table((-2.4, 2.4, 0), half=(9, 3))
    lord = s.cast(Actor(robe=(0.86, 0.83, 0.76), mantle=(0.80, 0.74, 0.60), hair="long", beard=0.5, hair_color=(0.06, 0.03, 0.015),
                        at=(-0.55, 0.1, 0), face=-12, lh=(3.4, 2.6, 10.6), rh=(3.4, -2.2, 10.6)))
    s.fill((-0.7, 0.9, 2.3), 26, (1, 0.9, 0.7), 0.3)
    doubter = s.cast(man(6, at=(1.3, -0.1, 0), face=175))
    doubter.act(0.1, 1.2, at=(0.35, 0.02, 0), rh=(4.6, 0.2, 10.4)).act(a + 0.6, 1.1, rh=(2.2, -0.4, 11.8), lh=(2.2, 0.4, 11.8), nod=0.2)
    doubter.act(a + 1.3, 1.2, at=(0.5, 0.02, 0), nod=-0.1, **KNEEL)
    for i, (x, y, f) in enumerate(((-1.8, 1.3, -40), (-0.7, 1.7, -80), (0.4, 1.8, -100), (1.3, 1.5, -130), (2.2, 1.0, -160))):
        s.cast(man(i, at=(x, y, 0), face=f)).act(a + 0.5 + 0.3 * i, 1.0, **(PRAY if i % 2 else {"nod": 0.2}))
    lord.act(c - 0.4, 1.2, rh=(3.0, -4.2, 12.9), lh=(2.4, 2.4, 9.2), nod=0.2)
    s.shots((b + 0.8, (0.9, -3.6, 1.45), (0.6, -3.1, 1.35), (0.0, 0.3, 1.0), (0.0, 0.3, 0.95), 34),
            (99, (1.5, -2.7, 1.1), (1.2, -2.5, 1.1), (-0.1, 0.1, 1.1), (-0.1, 0.1, 1.15), 36))


def ufer(s):
    (a, b), (c, d), (e, g) = s.cues

    def beach(x, y):
        return -0.10 * max(y - 2.2, -3) + bumps(x, y, 0.4, 0.05) if y < 30 else -3
    s.sky((0.14, 0.24, 0.48), (1.0, 0.58, 0.30), 0.75)
    s.sun(9, 70, 3.0, (1.0, 0.62, 0.34))
    s.ground(SAND, beach, 90, 190)
    s.water(-0.12, (0.03, 0.07, 0.10), 0.35, 1500)
    orb = thing("orb", [egg((0, 0, 0), (10, 10, 10))], 0.8, (material((1.0, 0.72, 0.38), glow=10.0),), size=12, scale=5.0)
    s.move(orb, (0, (60, 170, 8)), (s.length, (60, 170, 17)))
    ship = fishing_boat((3.6, 8.6, -0.55), 200, 0.95)
    s.move(ship, (0, (5.2, 10.5, -0.5)), (c, (3.2, 6.3, -0.42)))
    z = beach(0, 0)
    fire((0, 0, z), 45)
    fish = [egg((x, 0.6 * x - 0.4, 2.7), (1.3, 0.35, 0.3), k=0.02) for x in (-0.6, 0.7)]
    thing("fish", fish, 0.08, ((0.40, 0.36, 0.30),), (0, 0, z), 0, 4)
    basket((-0.75, -0.35, beach(-0.75, -0.35)), False, 0.9)
    lord = s.cast(Actor(robe=(0.86, 0.83, 0.76), mantle=(0.80, 0.74, 0.60), hair="long", beard=0.5, hair_color=(0.06, 0.03, 0.015),
                        at=(-1.1, 0.5, beach(-1.1, 0.5)), face=50))
    lord.act(b, 1.0, rh=(3.6, -2.6, 13.6)).act(c, 1.0, rh=(4.2, -1.0, 11.0), lh=(3.4, 3.0, 10.4), face=25)
    lord.act(d + 0.4, 1.4, face=10, **GROUND)
    goals = ((1.0, 0.95, 215), (1.35, -0.1, 180), (0.15, 1.35, 265), (0.95, -0.95, 140))
    for k, ((x, y, f), i) in enumerate(zip(goals, (0, 1, 2, 5))):
        x0, y0 = 1.6 + 0.6 * k, 4.6 + 0.35 * k
        w = s.cast(man(i, at=(x0, y0, beach(x0, y0)), face=math.degrees(math.atan2(y - y0, x - x0))))
        w.act(b - 0.6 + 0.3 * k, d - b + 1.0, at=(x, y, beach(x, y))).act(d + 0.4 + 0.3 * k, 0.8, face=f)
        w.act(d + 0.8 + 0.3 * k, 1.4, **GROUND).act(e + 1 + 0.5 * k, 1.0, rh=(3.4, -0.8, 7.5), nod=0.1)
    s.shots((b + 0.8, (-3.4, -4.4, 1.7), (-3.0, -4.2, 1.6), (0.6, 3.0, 0.9), (0.6, 2.8, 0.9), 32),
            (e - 0.4, (-0.6, -4.6, 1.5), (-0.5, -4.2, 1.4), (0.3, 1.0, 0.8), (0.2, 0.8, 0.75), 32),
            (99, (-0.4, -4.6, 1.5), (-0.6, -9.0, 3.4), (0.3, 1.0, 0.9), (1.5, 6.0, 2.0), 32))


# ----------------------------------------------------------- rendering
def render(name, out, width, samples, stills):
    t0 = time.time()
    s = Stage(name)
    s.on_frame = None
    globals()[name](s)
    s.finish()
    r = s.scene.render
    if "cycles" not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module="cycles")
    r.engine = "CYCLES"
    c = s.scene.cycles
    c.samples, c.use_denoising, c.max_bounces, c.diffuse_bounces = samples, True, 3, 2
    c.sample_clamp_indirect = 3.0
    r.use_persistent_data = True
    r.resolution_x, r.resolution_y = width, width * 9 // 16
    s.scene.view_settings.view_transform = "AgX"
    s.scene.view_settings.look = "AgX - Medium High Contrast"
    folder = os.path.join(os.path.abspath(out), name)
    os.makedirs(folder, exist_ok=True)
    print(f"{name}: {s.frames} frames, ready after {time.time() - t0:.0f} s", flush=True)
    todo = range(1, s.frames + 1)
    if stills:
        todo = [round(1 + u * (s.frames - 1)) for u in (0.18, 0.5, 0.88)]
    for f in todo:
        path = os.path.join(folder, f"{f:04d}.png")
        if os.path.exists(path) and not stills:
            continue
        s.scene.frame_set(f)
        if s.on_frame:
            s.on_frame(s.scene)
        r.filepath = path
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"{name} {f}/{s.frames} {time.time() - t1:.1f} s", flush=True)


if __name__ == "__main__":
    opts = dict(a[2:].split("=") for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    for scene in names[1:] or [n for n, _, _ in SCENES]:
        render(scene, names[0], int(opts.get("width", 960)), int(opts.get("samples", 8)), "--stills" in sys.argv)
