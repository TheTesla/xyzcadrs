"""Moving implicit geometry and inflated cloth in one Blender scene.

A field with time parameter ``f(p, t)`` changes its shape in every frame, and
meshing it changes the vertices too. Blender's physics however needs the same
vertices throughout. This module offers both kinds and lets them meet::

    import xyzcadrs.physics as xph

    # Meshed anew in every frame: any shape, also with changing topology.
    xph.animate(bellows, 0.3, name="Bellows")

    # One mesh that follows the surface: collides with cloth.
    xph.animate(roller, 0.3, name="Roller", topology="fixed", collide=True)

    # Any closed mesh as a chamber; `air(t)` is the amount of air in it,
    # 1 = the volume it was built with.
    xph.inflate(tube, air=lambda t: min(0.2 + 0.1 * t, 1.1))

    xph.simulate()          # bake the cloth

    # Implicit geometry that depends on the simulation, `p[3]` holds the
    # values of `watch` in the current frame.
    xph.animate(hose, 0.3, name="Hose", watch=lambda: xph.position(tube, 17))

The time ``t`` is in seconds and starts with 0 at the first frame of the
scene. Lengths are those of the field times ``scale``.
"""

import os
import struct
import tempfile
from contextlib import contextmanager

import numpy as np

from . import _native
from .blender import _bpy, _preview_color
from .video import _adapt

__all__ = ["animate", "inflate", "simulate", "bake", "position", "stop", "paused"]


# ------------------------------------------------------------- fields
class _Watching:
    """Machine code for ``field((x, y, z, values), t)``; ``values`` is read
    from memory, so changing them needs no new compilation."""

    def __init__(self, dispatcher, count):
        import numba
        from numba.core import cgutils, types

        @numba.extending.intrinsic
        def pointer(typingctx, address):
            def codegen(context, builder, signature, args):
                return builder.inttoptr(args[0], cgutils.voidptr_t)
            return types.voidptr(address), codegen

        self.values = np.zeros(count)
        where, user = self.values.ctypes.data, dispatcher

        def trampoline(x, y, z, t):
            values = numba.carray(pointer(where), (count,), np.float64)
            return min(max(int(user((x, y, z, values), t)), 0), 255)

        self.cfunc = numba.cfunc("uint8(float64, float64, float64, float64)")(trampoline)
        self.address = self.cfunc.address


def _native_field(field, params, watch):
    """Native field and the function that refreshes the watched values."""
    if watch is None:
        return _adapt(field, tuple(params)), None
    if params:
        raise ValueError("give either params or watch")
    first = np.asarray(watch(), dtype=float).ravel()
    if hasattr(field, "py_func"):
        native = _Watching(field, len(first))
        values = native.values
    else:
        values = np.zeros(len(first))

        def native(p, t):
            return field((*p[:3], values), t)

    def refresh():
        new = np.asarray(watch(), dtype=float).ravel()
        if len(new) != len(values):
            raise ValueError(f"watch returned {len(new)} values instead of {len(values)}")
        values[:] = new
        return new.tobytes()
    return native, refresh


def _seconds(scene, frame):
    return (frame - scene.frame_start) * scene.render.fps_base / scene.render.fps


def _fill(mesh, frame, scale, slots):
    """Replace the geometry of a Blender mesh by raw buffers."""
    mesh.clear_geometry()
    if frame is None:
        return
    vertices = np.frombuffer(frame[0], np.float32) * np.float32(scale)
    corners = np.frombuffer(frame[1], np.uint32).astype(np.int32)
    count = len(corners) // 3
    mesh.vertices.add(len(vertices) // 3)
    mesh.vertices.foreach_set("co", vertices)
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set("vertex_index", corners)
    mesh.polygons.add(count)
    mesh.polygons.foreach_set("loop_start", np.arange(0, 3 * count, 3, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(count, dtype=bool))
    ids = np.frombuffer(frame[2], np.uint8)
    if len(slots) > 1:
        table = np.zeros(256, dtype=np.int32)
        for material, slot in slots.items():
            table[material] = slot
        mesh.polygons.foreach_set("material_index", table[ids])
    mesh.update(calc_edges=True)


# ------------------------------------------------ meshed in every frame
_LIVE = {}              # session id of the object -> _Live
_PAUSE = [0]
_DEPSGRAPH = [None]     # the one that is being updated, a render has its own


class _Live:
    def __init__(self, obj, field, refresh, res, scale, limits, inside):
        self.uid, self.field, self.refresh = obj.session_uid, field, refresh
        self.res, self.scale, self.limits, self.inside = res, scale, limits, inside
        self.slots = {}
        self.ready = {}
        self.shown = None

    def meshes(self, times):
        inside = self.inside and [tuple(map(float, self.inside(t))) for t in times]
        low, high, budget = self.limits
        found = [None] * len(times)
        # Without limits, look close to the origin first: small parts are
        # easily missed in a large volume.
        for a, b in ((low, high),) if inside or low is not None else ((-60, 60), (-1000, 1000)):
            left = [i for i, mesh in enumerate(found) if mesh is None]
            if left:
                new = _native.mesh_frames(self.field, self.res, [times[i] for i in left],
                                          min_val=-1000.0 if a is None else float(a),
                                          max_val=1000.0 if b is None else float(b),
                                          eval_limit=budget, inside=inside)
                for i, mesh in zip(left, new):
                    found[i] = mesh
        return found

    def update(self, scene):
        bpy = _bpy()
        obj = next((o for o in bpy.data.objects if o.session_uid == self.uid), None)
        if obj is None:
            _LIVE.pop(self.uid, None)
            return
        now = scene.frame_current_final
        state = self.refresh() if self.refresh else None
        if self.shown == (now, state):
            return
        if self.refresh:
            frame, = self.meshes([_seconds(scene, now)])
        else:
            if now not in self.ready:
                # Compute some frames ahead, one per processor.
                ahead = [now + i for i in range(os.cpu_count() or 1)]
                ahead = [f for f in ahead if f == now or f <= scene.frame_end]
                self.ready = dict(zip(ahead, self.meshes([_seconds(scene, f) for f in ahead])))
            frame = self.ready[now]
        if frame is not None:
            for material in sorted(set(frame[2]) - set(self.slots)):
                self.slots[material] = len(self.slots)
                if len(obj.data.materials) < len(self.slots):
                    m = bpy.data.materials.new(f"{obj.name}_mat{material}")
                    m.diffuse_color = _preview_color(material, bpy)
                    m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = m.diffuse_color
                    obj.data.materials.append(m)
        _fill(obj.data, frame, self.scale, self.slots)
        self.shown = (now, state)


def _before(scene, *_):
    if not _PAUSE[0]:
        for live in [v for v in _LIVE.values() if not v.refresh]:
            live.update(scene)


def _after(scene, depsgraph=None):
    # The simulation is up to date now. Blender evaluates the scene once more
    # if a mesh changes here.
    if _PAUSE[0]:
        return
    _DEPSGRAPH[0] = depsgraph
    try:
        for live in [v for v in _LIVE.values() if v.refresh]:
            live.update(scene)
    finally:
        _DEPSGRAPH[0] = None


def _register():
    bpy = _bpy()
    for handlers, function in ((bpy.app.handlers.frame_change_pre, _before),
                               (bpy.app.handlers.frame_change_post, _after)):
        if function not in handlers:
            handlers.append(bpy.app.handlers.persistent(function))


@contextmanager
def paused():
    """Do not mesh moving fields within this block."""
    _PAUSE[0] += 1
    try:
        yield
    finally:
        _PAUSE[0] -= 1


def stop(obj):
    """Leave a live object as it is now."""
    _LIVE.pop(obj.session_uid, None)


# -------------------------------------------- one mesh for all frames
def _remesh(obj, edge):
    """Even triangles with edges of about `edge` in object units. The faces
    take their material from the nearest old one."""
    bpy = _bpy()
    import bmesh
    from mathutils.kdtree import KDTree
    old = KDTree(len(obj.data.polygons))
    slots = [p.material_index for p in obj.data.polygons]
    if any(slots):
        for p in obj.data.polygons:
            old.insert(p.center, p.index)
        old.balance()
    obj.data.remesh_voxel_size, obj.data.remesh_voxel_adaptivity = edge, 0.0
    with bpy.context.temp_override(object=obj, active_object=obj):
        bpy.ops.object.voxel_remesh()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    volume, closed = bm.calc_volume(signed=True), all(e.is_manifold for e in bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.polygons.foreach_set("use_smooth", np.ones(len(obj.data.polygons), dtype=bool))
    if any(slots):
        for p in obj.data.polygons:
            p.material_index = slots[old.find(p.center)[1]]
    return volume, closed


def _write_pc2(path, start, frames):
    with open(path, "wb") as f:
        f.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, len(frames[0]) // 12, start, 1.0,
                            len(frames)))
        f.writelines(frames)


def _follow(obj, field, scale, edge, cache):
    """Give `obj` a cache in which its mesh follows the field."""
    scene = _bpy().context.scene
    _remesh(obj, edge)
    points = np.empty(3 * len(obj.data.vertices))
    obj.data.vertices.foreach_get("co", points)
    corners = np.empty(3 * len(obj.data.polygons), dtype=np.int32)
    obj.data.polygons.foreach_get("vertices", corners)
    numbers = range(scene.frame_start, scene.frame_end + 1)
    frames = _native.track(field, (points.reshape(-1, 3) / scale).tolist(),
                           corners.reshape(-1, 3).tolist(),
                           [_seconds(scene, f) for f in numbers])
    frames = [(np.frombuffer(b, np.float32) * np.float32(scale)).tobytes() for b in frames]
    obj.data.vertices.foreach_set("co", np.frombuffer(frames[0], np.float32))
    obj.data.update()
    if cache is None:
        cache = tempfile.mkdtemp(prefix="xyzcadrs_")
    path = os.path.join(os.path.abspath(cache), f"{obj.name}.pc2")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write_pc2(path, scene.frame_start, frames)
    m = obj.modifiers.new("Surface", "MESH_CACHE")
    m.cache_format, m.filepath, m.frame_start = "PC2", path, scene.frame_start
    return m


# ----------------------------------------------------------------- API
def animate(field, res, *, name="Field", params=(), watch=None, topology="free", collide=False,
            edge=None, cache=None, scale=1.0, inside=None, min_val=None, max_val=None,
            eval_limit=1_000_000_000, collection=None):
    """Blender object that shows ``field(p, t)``.

    ``topology="free"`` meshes every frame when it is needed, in the viewport
    as well as in a render. The script has to run again after loading the
    file; :func:`bake` makes the animation independent of it.

    ``topology="fixed"`` computes all frames of the scene now. One mesh with
    edges of about ``edge`` (default 1.5 ``res``) follows the surface; the
    motion is stored as ``<name>.pc2`` in the folder ``cache`` (default: a
    temporary one). It must not split, merge or open holes. Only this kind
    can ``collide`` with cloth (``True`` or the distance to keep) and has
    motion blur.

    ``watch`` is a function returning numbers, e.g. positions from the
    simulation. The field finds them in ``p[3]``, in the state of the current
    frame. ``inside(t)`` returns a point in the material. It saves the search
    for the surface, which may miss small parts far from the origin.
    """
    bpy = _bpy()
    if topology not in ("free", "fixed"):
        raise ValueError(f"topology must be 'free' or 'fixed', got {topology!r}")
    if collide and topology == "free":
        raise ValueError("cloth can only collide with topology='fixed'")
    if watch is not None and topology == "fixed":
        raise ValueError("watch needs topology='free'")
    if (min_val is None) != (max_val is None):
        raise ValueError("give both min_val and max_val")
    scene = bpy.context.scene
    native, refresh = _native_field(field, params, watch)
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    (collection or scene.collection).objects.link(obj)
    live = _Live(obj, native, refresh, res, scale,
                 (min_val, max_val, eval_limit), inside)
    try:
        if topology == "free":
            live.update(scene)
            if not obj.data.vertices:
                print(f"xyzcadrs: {name} is empty now. If it should not be, give inside= "
                      "or min_val= and max_val= close to the part.")
            _LIVE[obj.session_uid] = live
            _register()
            return obj
        live.ready = {scene.frame_current_final: live.meshes([0.0])[0]}
        live.update(scene)
        if not obj.data.vertices:
            raise ValueError("the field is empty in the first frame")
        edge = edge or 1.5 * res * scale
        _follow(obj, native, scale, edge, cache)
    except Exception:
        bpy.data.meshes.remove(obj.data)    # and the object with it
        raise
    if collide:
        obj.modifiers.new("Collision", "COLLISION")
        obj.collision.thickness_outer = 0.08 * edge if collide is True else float(collide)
        obj.collision.cloth_friction = 5.0
    return obj


def _group(obj, name, where):
    chosen = [v.index for v in obj.data.vertices if where(*v.co)]
    if not chosen:
        raise ValueError(f"{name} selects no vertex")
    obj.vertex_groups.new(name=name).add(chosen, 1.0, "REPLACE")
    return name


def inflate(obj, air, *, edge=None, stiffness=40.0, bending=0.2, pressure=None, quality=16,
            mass=0.05, gap=None, threads=None, thread_length=None, pin=None):
    """Turn a closed mesh into an inflatable chamber.

    ``air(t)`` is the amount of air: 1 fills the volume the chamber was built
    with, less leaves it limp, more makes it firm. The pressure follows from
    the gas law, ``pressure * (air / volume - 1)`` with the volume relative to
    the built one, so squeezing the chamber raises it. By default it is chosen
    such that the volume follows the air closely.

    The method is that of TheTesla/airshorts: cloth with inner pressure and
    self collision. The mesh is evened out first (``edge``, default 1/60 of
    the size), because the cloth solver does not stand the slivers of
    marching cubes.

    ``mass`` is that of each vertex; too light a chamber hovers.
    ``quality`` is the number of steps per frame. If something fast breaks
    through the cloth, raise it.

    ``threads(x, y, z)`` selects places where threads of up to
    ``thread_length`` join opposite walls and keep them flat. ``pin(x, y, z)``
    selects places that stay where they are.
    """
    bpy = _bpy()
    scene = bpy.context.scene
    edge = edge or max(obj.dimensions) / 60
    volume, closed = _remesh(obj, edge)
    # Air pushes on areas, cloth pulls on edges: keep the ratio in all sizes.
    pressure = 2.5 / edge if pressure is None else pressure
    gap = 0.08 * edge if gap is None else gap
    if not closed or volume <= 0:
        raise ValueError("the chamber must be one closed surface")
    m = obj.modifiers.new("Air", "CLOTH")
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.air_damping = quality, mass, 1.0
    s.tension_stiffness = s.compression_stiffness = stiffness
    s.shear_stiffness, s.bending_stiffness = stiffness / 2, bending
    s.tension_damping = s.compression_damping = s.shear_damping = 20
    s.bending_damping = 0.5
    s.use_pressure = s.use_pressure_volume = True
    s.pressure_factor = pressure
    c.use_collision = c.use_self_collision = True
    c.distance_min = c.self_distance_min = gap
    c.collision_quality, c.self_friction = 3, 0.5
    c.impulse_clamp = c.self_impulse_clamp = 0.5
    if threads is not None:
        if thread_length is None:
            raise ValueError("threads need a thread_length")
        _group(obj, "threads", threads)
        s.use_internal_springs, s.vertex_group_intern = True, "threads"
        s.internal_spring_max_length, s.internal_spring_max_diversion = thread_length, 0.5
        s.internal_tension_stiffness = s.internal_tension_stiffness_max = stiffness
        s.internal_compression_stiffness = s.internal_compression_stiffness_max = 0.0
    if pin is not None:
        s.vertex_group_mass = _group(obj, "pin", pin)
    path = f'modifiers["{m.name}"].settings.target_volume'
    for f in range(scene.frame_start, scene.frame_end + 1):
        s.target_volume = max(float(air(_seconds(scene, f))), 1e-3) * volume
        obj.keyframe_insert(path, frame=f)
    m.point_cache.frame_start, m.point_cache.frame_end = scene.frame_start, scene.frame_end
    return m


def simulate():
    """Bake all physics of the scene; the result is saved with the file."""
    bpy = _bpy()
    scene = bpy.context.scene
    with paused():
        scene.frame_set(scene.frame_start)
        bpy.ops.ptcache.free_bake_all()
        bpy.ops.ptcache.bake_all(bake=True)
    scene.frame_set(scene.frame_start)


def position(obj, *vertices):
    """Current world position of vertices, or their mean, for ``watch``."""
    bpy = _bpy()
    now = obj.evaluated_get(_DEPSGRAPH[0] or bpy.context.evaluated_depsgraph_get())
    points = [now.matrix_world @ now.data.vertices[i].co for i in vertices]
    return tuple(sum(p[k] for p in points) / len(points) for k in range(3))


def bake(obj, path):
    """Store a live object as Alembic file and show that instead.

    Works for changing topology. The Blender file then needs neither the
    script nor xyzcadrs. Returns the object, which keeps its materials.
    """
    bpy = _bpy()
    scene = bpy.context.scene
    path = os.path.abspath(path)
    if not path.endswith(".abc"):
        raise ValueError("the file name must end with .abc")
    if obj.session_uid not in _LIVE:
        raise ValueError(f"{obj.name} is not a live object")
    name, before = obj.name, set(bpy.data.objects)
    # The exporter writes a mesh without modifiers only once.
    obj.modifiers.new("Moving", "DISPLACE").strength = 0.0
    with bpy.context.temp_override(selected_objects=[obj], active_object=obj, object=obj):
        for o in scene.objects:
            o.select_set(o == obj)
        bpy.ops.wm.alembic_export(filepath=path, selected=True, start=scene.frame_start,
                                  end=scene.frame_end, face_sets=True, uvs=False,
                                  as_background_job=False)
    stop(obj)
    bpy.ops.wm.alembic_import(filepath=path, set_frame_range=False, as_background_job=False)
    new, = set(bpy.data.objects) - before
    new.data.materials.clear()
    for m in obj.data.materials:
        new.data.materials.append(m)
    bpy.data.objects.remove(obj)
    new.name = name
    return new
