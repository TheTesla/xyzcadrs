"""Moving fields and inflated cloth in Blender; needs the module ``bpy``."""

import numpy as np
import pytest

bpy = pytest.importorskip("bpy")
from numba import njit  # noqa: E402

import xyzcadrs.physics as xph  # noqa: E402
from xyzcadrs.blender import render_to_blender  # noqa: E402


@pytest.fixture
def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.frame_start, s.frame_end, s.render.fps = 1, 25, 24
    yield s
    xph._LIVE.clear()


def points(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    co = np.empty(3 * len(mesh.vertices))
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def shells(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    parent = list(range(len(mesh.vertices)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for a, b in mesh.edge_keys:
        parent[root(a)] = root(b)
    return len({root(i) for i in range(len(parent))})


@njit
def ring(p, t):
    """A disc of two materials that opens a hole at t = 0.5."""
    x, y, z = p[:3]
    r = x * x + y * y
    hole = 4 * (t - 0.5)
    if r > 25 or abs(z) > 1 or (hole > 0 and r < hole * hole):
        return 0
    return 1 if z > 0 else 2


def euler(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return len(mesh.vertices) - len(mesh.edges) + len(mesh.polygons)


def used(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return {(p.material_index, round(p.normal.z)) for p in mesh.polygons if abs(p.normal.z) > .99}


def test_free_topology_live_and_baked(scene, tmp_path):
    obj = xph.animate(ring, 0.5, name="Ring", inside=lambda t: (4.5, 0.2, 0.3), scale=0.1)

    def look():
        out = []
        for f in (1, 25, 1):
            scene.frame_set(f)
            out.append((len(points(obj)), euler(obj), sorted(used(obj))))
        return out
    live = look()
    assert live[0] == live[2]
    assert live[0][1] != live[1][1]
    assert np.ptp(points(obj)[:, 0]) == pytest.approx(1.0, abs=0.01)
    colors = [tuple(m.diffuse_color) for m in obj.data.materials]
    assert len(colors) == 2
    obj = xph.bake(obj, str(tmp_path / "ring.abc"))
    assert obj.name == "Ring" and not xph._LIVE
    assert [(n, e) for n, e, _ in look()] == [(n, e) for n, e, _ in live]
    assert [u for *_, u in look()] == [u for *_, u in live]
    assert [tuple(m.diffuse_color) for m in obj.data.materials] == colors


@njit
def ball(p, t):
    x, y, z = p[:3]
    h = 11 - 6 * min(t, 1.0)
    return 1 if x * x + y * y + (z - h) ** 2 < 9 else 0


@njit
def cushion(p):
    x, y, z = p[:3]
    return 1 if (x / 8) ** 4 + (y / 8) ** 4 + ((z - 2.5) / 2) ** 2 < 1 else 0


@njit
def tag(p, t):
    v = p[3]
    return 1 if (p[0] - v[0]) ** 2 + (p[1] - v[1]) ** 2 + (p[2] - v[2]) ** 2 < 1 else 0


def test_field_pushes_cloth_and_follows_it(scene, tmp_path):
    from mathutils import Matrix

    bag, = render_to_blender(cushion, 0.4, name="Bag")
    bag.data.transform(Matrix.Scale(0.1, 4))
    solid = xph.animate(ball, 0.4, name="Ball", scale=0.1, topology="fixed", collide=True,
                        cache=str(tmp_path))
    bpy.ops.mesh.primitive_plane_add(size=6)
    bpy.context.object.modifiers.new("Collision", "COLLISION")
    xph.inflate(bag, lambda t: 1.0, edge=0.06)
    xph.simulate()
    top = int(np.argmin(np.hypot(*points(bag)[:, :2].T) - 10 * points(bag)[:, 2]))
    mark = xph.animate(tag, 0.3, name="Mark", scale=0.1,
                       watch=lambda: [10 * c for c in xph.position(bag, top)],
                       inside=lambda t: [10 * c for c in xph.position(bag, top)])
    heights, count = [], set()
    for f in (1, 13, 25):
        scene.frame_set(f)
        z = 1.1 - 0.6 * min((f - 1) / 24, 1.0)
        assert np.abs(np.linalg.norm(points(solid) - (0, 0, z), axis=1) - 0.3).max() < 0.01
        count.add(len(points(solid)))
        cloth = points(bag)
        assert np.linalg.norm(cloth - (0, 0, z), axis=1).min() > 0.29    # not in the ball
        heights.append(cloth[top, 2])
        assert np.allclose(points(mark).mean(0), xph.position(bag, top), atol=0.01)
    assert len(count) == 1
    assert heights[2] < heights[0] - 0.1

    # A render evaluates the scene on its own; the field must see that state.
    seen = {}

    def look(s, depsgraph):
        now = bag.evaluated_get(depsgraph).data.vertices[top].co
        at = np.array([v.co for v in mark.data.vertices]).mean(0)
        seen[s.frame_current] = float(np.linalg.norm(at - np.array(now)))
    bpy.app.handlers.frame_change_post.append(look)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera, scene.render.engine = camera, "CYCLES"
    scene.cycles.samples, scene.render.resolution_x, scene.render.resolution_y = 1, 16, 16
    scene.render.filepath, scene.frame_step = str(tmp_path / "f"), 12
    bpy.ops.render.render(animation=True)
    bpy.app.handlers.frame_change_post.remove(look)
    assert set(seen) >= {1, 13, 25} and max(seen.values()) < 0.01


def test_inflate_reaches_the_volume(scene):
    import bmesh

    @njit
    def egg(p):
        return 1 if p[0] ** 2 + p[1] ** 2 + (p[2] / 1.4) ** 2 < 25 else 0

    bag, = render_to_blender(egg, 0.6, name="Egg")
    scene.gravity, scene.frame_end = (0, 0, 0), 60
    volume = []
    xph.inflate(bag, lambda t: 0.5 if t < 1.0 else 1.0, edge=0.8, pin=lambda x, y, z: z < -6)
    held = np.array([v.co[2] < -6 for v in bag.data.vertices])
    xph.simulate()
    scene.frame_set(1)
    rest = points(bag)[held]
    scene.frame_set(60)
    assert held.any() and np.allclose(points(bag)[held], rest, atol=1e-3)
    for f in (1, 24, 60):
        scene.frame_set(f)
        bm = bmesh.new()
        bm.from_mesh(bag.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
        volume.append(bm.calc_volume())
        bm.free()
    assert volume[1] / volume[0] == pytest.approx(0.5, abs=0.07)
    assert volume[2] / volume[0] == pytest.approx(1.0, abs=0.07)


def test_fixed_topology_keeps_materials(scene, tmp_path):
    @njit
    def two(p, t):
        x, y, z = p[0] - 8 * t, p[1], p[2]
        return 0 if x * x + y * y + z * z > 25 else (1 if z > 0 else 2)

    obj = xph.animate(two, 0.5, topology="fixed", cache=str(tmp_path))
    scene.frame_set(25)
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    slot = [m.name for m in obj.data.materials].index("Field_mat1")
    wrong = [p for p in mesh.polygons if abs(p.center.z) > 0.8
             and (p.material_index == slot) != (p.center.z > 0)]
    assert not wrong
    assert np.allclose(points(obj).mean(0), (8, 0, 0), atol=0.1)


def test_wrong_use(scene):
    with pytest.raises(ValueError, match="fixed"):
        xph.animate(ball, 0.5, collide=True)
    with pytest.raises(ValueError, match="free"):
        xph.animate(tag, 0.5, topology="fixed", watch=lambda: (0, 0, 0))
    with pytest.raises(ValueError, match="surface was lost"):
        xph.animate(ring, 0.5, topology="fixed", inside=lambda t: (4.5, 0.2, 0.3))
    assert not bpy.data.objects
