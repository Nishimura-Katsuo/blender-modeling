"""Exercise the Blender-only helpers with disposable, known geometry. No files required."""

from pathlib import Path
from tempfile import TemporaryDirectory
import runpy
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

folder = Path(__file__).resolve().parent
p = runpy.run_path(str(folder / "part_tools.py"))
s = runpy.run_path(str(folder / "surface_tools.py"))
review = runpy.run_path(str(folder / "mesh_review.py"))["review"]
h = runpy.run_path(str(folder / "turntable_hull.py"))


def check(condition, msg):
    if not condition:
        raise AssertionError(msg)
    print("PASS", msg)


def rejects(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


def cube(location=(0, 0, 0), size=2):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location)
    return bpy.context.object


def raw(points, faces):
    mesh = bpy.data.meshes.new("Test patch")
    mesh.from_pydata(points, [], faces)
    obj = bpy.data.objects.new("Patch", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def registration():
    reference = np.array([[1, 0, 0], [2, 1, 0], [0, 0, 0], [0, 0, 3], [0.1, 0.15, 0.3]])
    wanted = Matrix.Translation((1, 2, 3)) @ Matrix.Rotation(0.7, 4, "Z") @ Matrix.Scale(1.4, 4)
    matched = [wanted @ Vector(v) for v in reference]
    matrix, logs = p["fit_points"](reference, matched, scale=True)
    check(
        np.allclose(matrix, wanted, atol=1e-6) and logs["worst"] < 1.0e-6, "similarity fit with known scale"
    )
    mirrored = reference * [-1, 1, 1]
    matrix, logs = p["fit_points"](reference, mirrored)
    check(matrix.determinant() > 0.99 and logs["rms"] > 0.05, "reject reflection as a rigid solution")
    line = [[0, 0, 0], [1, 0, 0], [2, 0, 0]]
    check(rejects(lambda: p["fit_points"](line, line)), "reject collinear anchor pairs")
    goal = cube()
    moving = cube((0.04, -0.02, 0.033))
    before = moving.matrix_world.copy()
    matrix, logs = p["refine_fit"](moving, goal, keep=1, max_gap=0.15, iterations=50)
    check(
        logs["rms"] < logs["start_rms"] * 0.001
        and moving.matrix_world == before
        and (matrix @ moving.matrix_world.translation).length < 0.0001,
        "ICP reduces drift without editing input",
    )
    check(
        rejects(lambda: p["refine_fit"](moving, goal, max_gap=0.001, indices=[1, 2, 5])),
        "small overlap rejected",
    )


def repair():
    shell = cube()
    inside = cube((0.1, 0.2, 0.25), 0.1)
    visible = cube((1.5, 0, 0), 0.16)
    crossing = cube((-0.97, 0, 0), 0.24)
    p["select_only"](shell, [inside, visible, crossing])
    bpy.ops.object.join()
    check(p["components"](shell) == 4, "enclosure fixture has four components")
    detail = p["remove_enclosed"](shell, max_faces=6)
    check(
        detail["removed_faces"] == 6
        and detail["removed_shells"] == 1
        and p["components"](shell) == 3
        and min(v.co.x for v in shell.data.vertices) < -1.05
        and max(v.co.x for v in shell.data.vertices) > 1.5,
        "enclosure keeps external and intersecting pieces",
    )
    a, b = cube(), cube((1, 0.25, 0.5))
    p["union"](a, b)
    check(
        p["components"](a) == 1 and not review(a)["open_boundary"] and len(b.data.vertices) == 8,
        "Boolean union leaves operand intact",
    )
    holes = cube()
    bm = bmesh.new()
    bm.from_mesh(holes.data)
    bm.faces.ensure_lookup_table()
    bm.faces.remove(bm.faces[0])
    bm.to_mesh(holes.data)
    bm.free()
    check(review(holes)["open_boundary"] == 4, "deliberate hole detected")
    p["clean"](holes, holes=4, orient=True)
    check(review(holes)["open_boundary"] == 0, "bounded hole repaired")
    p["clean"](a, voxel=0.10)
    before = len(a.data.loop_triangles)
    after = p["simplify"](a, 650)
    check(0 < after <= 650 < before and not review(a)["open_boundary"], "voxel rebuild and triangle budget")
    check(rejects(lambda: p["simplify"](a, 250, post_weld=-1)), "invalid collapse weld rejected")
    p["simplify"](a, 250, post_weld=1.0e-6)
    check(len(a.data.loop_triangles) <= 250 and not review(a)["open_boundary"], "post-collapse weld")
    dup = a.copy()
    bpy.context.collection.objects.link(dup)
    check(rejects(lambda: p["clean"](a, weld=0.01)), "shared mesh protected")
    patch = raw([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2), (3, 4, 5)])
    check(p["components"](patch) == 2, "two unwelded islands recorded")
    p["clean"](patch, weld=0.00001)
    check(
        p["components"](patch) == 1 and len(patch.data.vertices) == 4, "weld joins coincident patch borders"
    )


def weights():
    arm = bpy.data.armatures.new("Test")
    rig = bpy.data.objects.new("Rig", arm)
    bpy.context.collection.objects.link(rig)
    p["select_only"](rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, x in [("A", 0.0), ("B", 1.0)]:
        bone = arm.edit_bones.new(name)
        bone.head, bone.tail = (x, 0.0, 0.0), (x, 1.0, 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    donor = raw([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)])
    donor.location.x = 2
    donor.vertex_groups.new(name="A").add([0, 2], 1.0, "REPLACE")
    donor.vertex_groups.new(name="B").add([1], 1.0, "REPLACE")
    points = [(2.25, 0.25, 0.03), (2.75, 0.02, 0.03), (2.1, 0.6, 0.03)]
    target = raw(points, [(0, 1, 2)])
    bpy.context.view_layer.update()
    check(
        rejects(lambda: p["transfer_weights"](target, donor, rig, max_gap=0.01))
        and not target.vertex_groups
        and not target.modifiers,
        "distance failure is atomic",
    )
    p["transfer_weights"](target, donor, rig, max_gap=0.04)
    check(
        abs(target.vertex_groups["A"].weight(0) - 0.75) < 1e-6
        and abs(target.vertex_groups["B"].weight(1) - 0.75) < 1e-6
        and review(target)["deform_groups"]["sum_outside_001"] == 0,
        "world-space barycentric weights normalized",
    )
    prop = cube((0.7, 0, 0), 0.12)
    p["bind_rigid"](prop, rig, "B")
    rig.pose.bones["B"].location.x = 0.35
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    result = prop.evaluated_get(deps)
    deltas = [(a.co - b.co).length for a, b in zip(result.data.vertices, prop.data.vertices)]
    check(
        len(prop.vertex_groups) == 1 and max(abs(d - 0.35) for d in deltas) < 1e-6,
        "rigid attachment moves intact through a pose",
    )
    check(rejects(lambda: p["bind_rigid"](prop, rig, "A")), "existing binding protected")


def pixels(image):
    data = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(data)
    return data.reshape((-1, 4))


def uv_motion():
    # Two quads share a moving edge but use different UV islands.
    obj = raw([(x, y, 0) for y in range(3) for x in range(2)],
              [(0, 1, 3, 2), (2, 3, 5, 4)])
    obj.scale = (-2, 3, 1)
    mesh = obj.data
    layer = mesh.uv_layers.new(name="Cloth")
    for i, corner in enumerate(layer.data):
        x, y, _ = mesh.vertices[mesh.loops[i].vertex_index].co
        corner.uv = (x * .4 + (.6 if i >= 4 else 0), y * .5)
    edges = {"seam": ((0, .5), (.4, .5)), "other": ((1, .5), (.6, .5)),
             "fixed": ((0, 0), (.4, 0)), "closing": ((0, 0), (0, .5))}
    obj.shape_key_add(name="Basis")
    pinch = obj.shape_key_add(name="Bend")
    pinch.data[2].co.x, pinch.data[3].co.x = .125, .875
    before = s["uv_report"](obj)
    for weight in (0, .5, 1, 0):
        pinch.value = weight
        posed = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        widths = s["uv_edge_lengths"](posed, edges, uv_name="Cloth")
        expected = 2 - .5 * weight
        # The closing edge tilts as its upper endpoint moves inwards.
        check(s["uv_report"](posed) == before
              and np.isclose(widths["closing"], np.hypot(3, .25 * weight))
              and widths["seam"] == widths["other"] == expected and widths["fixed"] == 2,
              f"posed seam and rigid control with unchanged UVs at weight {weight}")
    check(rejects(lambda: s["uv_edge_lengths"](obj, {"diagonal": ((0, 0), (.4, .5))}))
          and rejects(lambda: s["uv_edge_lengths"](obj, edges, uv_name="Missing"))
          and rejects(lambda: s["uv_edge_lengths"](obj, edges, tolerance=float("nan"))),
          "UV measurements reject non-edges, missing maps and invalid tolerance")
    # Stack an unrelated edge over the fixed control.
    layer = mesh.uv_layers["Cloth"]
    layer.data[6].uv, layer.data[7].uv = (.4, 0), (0, 0)
    check(rejects(lambda: s["uv_edge_lengths"](obj, edges)), "ambiguous UV edge rejected")

    original, second, override = [s["material"](n) for n in ("First", "Second", "Override")]
    mesh.materials.append(original)
    mesh.materials.append(second)
    mesh.polygons[1].material_index = 1
    other = obj.copy()
    bpy.context.collection.objects.link(other)
    obj.material_slots[1].link = "OBJECT"
    obj.material_slots[1].material = override
    materials = set(bpy.data.materials)
    try:
        with s["uv_checker"](obj, uv_name="Cloth", tiles=12):
            mat = obj.material_slots[0].material
            check(obj.material_slots[1].material == mat and mat not in materials
                  and [slot.material for slot in other.material_slots] == [original, second],
                  "UV checker confined to one instance of a shared mesh")
            raise RuntimeError("simulated failed preview")
    except RuntimeError as exc:
        if str(exc) != "simulated failed preview":
            raise
    check(set(bpy.data.materials) == materials
          and [(slot.link, slot.material) for slot in obj.material_slots] ==
          [("DATA", original), ("OBJECT", override)]
          and [poly.material_index for poly in mesh.polygons] == [0, 1],
          "UV checker restores assignments after a failed preview")


def uv_preview(tmp):
    preview = runpy.run_path(str(folder / "preview_studio.py"))["preview"]
    bpy.ops.mesh.primitive_plane_add(rotation=(np.pi / 2, 0, 0))
    obj = bpy.context.object
    # A blank editing layer must not override the default render UVs.
    layers = obj.data.uv_layers
    layers.active = layers.new(name="Blank", do_init=False)
    layers[0].active_render = True
    dest = tmp / "pose.png"
    options = dict(uv_check=obj, angles=(0,), elevation=0, detail=obj, detail_width=1.5,
                   resolution=64, samples=1, uv_tiles=8)
    # Reject a collision on the last PNG before writing the first.
    last = tmp / "pose-detail-uv.png"
    last.touch()
    try:
        preview([obj], dest, **options)
    except FileExistsError:
        check(not dest.exists() and last.stat().st_size == 0, "UV preview rejects overwrite up front")
    else:
        raise AssertionError("Existing checker output accepted")
    last.unlink()
    outputs = preview([obj], dest, **options)
    check([p.stem for p in outputs] == ["pose", "pose-uv", "pose-detail", "pose-detail-uv"]
          and not obj.material_slots, "paired UV views restore an unassigned mesh")
    for path in outputs:
        image = bpy.data.images.load(str(path))
        try:
            center = pixels(image).reshape(64, 64, 4)[12:52, 12:52, :3]
            check((center.std() > .2) == path.stem.endswith("-uv"), f"checker contrast in {path.name}")
        finally:
            bpy.data.images.remove(image)


def surface(tmp):
    # Test with solid calibration swatches, without any artwork or image edit.
    camera_sets = []
    for name, rgb, eye in [("front", (1, 0, 0), (0, -4, 0)), ("back", (0, 1, 0), (0, 4, 0))]:
        swatch = bpy.data.images.new(name, width=64, height=64, alpha=True)
        swatch.generated_color = (*rgb, 1)
        swatch.filepath_raw = str(tmp / (name + ".png"))
        swatch.file_format = "PNG"
        swatch.save()
        camera_sets.append(dict(eye=eye, target=[0, 0, 0], width=2.2, image=swatch.filepath_raw))
    high, low = cube(), cube(size=1.97)
    report = s["project_views"](high, camera_sets)
    check(
        report["per_view_faces"] == [1, 1] and report["uncovered_faces"] == 4,
        "orthographic coverage and facing",
    )
    occluded = raw(
        [(-1, -0.2, -1), (1, -0.2, -1), (0, -0.2, 1), (-1, 0, -1), (1, 0, -1), (0, 0, 1)],
        [(0, 1, 2), (3, 4, 5)],
    )
    bpy.context.view_layer.update()
    oc = s["project_views"](occluded, [camera_sets[0]])
    check(oc["per_view_faces"] == [1] and oc["uncovered_faces"] == 1, "occluded triangle rejected")
    layer = s["smart_uv"](low, margin=0.04)
    check(len(layer.data) == 24 and layer.active_render, "new target UV atlas")
    check(s["uv_report"](low)["summed_area"] > 0.1, "useful UV area")
    collapsed = cube((4, 0, 0))
    for uv in collapsed.data.uv_layers.active.data:
        uv.uv = (0.0, 0.0)
    check(rejects(lambda: s["check_atlas"](collapsed)), "collapsed atlas rejected")
    material = s["material"]("Plain")
    s["assign"](low, material)
    scene = bpy.context.scene
    orig = scene.render.engine, scene.cycles.samples
    opts = dict(size=128, cage=0.06, distance=0.1, margin=2)
    normal = s["bake"](high, low, tmp / "normal.png", **opts)
    color = s["bake"](high, low, tmp / "albedo.png", kind="EMIT", **opts)
    check(
        (scene.render.engine, scene.cycles.samples) == orig and (tmp / "normal.png").stat().st_size > 100,
        "bake restores render settings",
    )
    data = pixels(color)
    check(
        (pixels(normal)[:, 2] > 0.9).mean() > 0.15
        and np.any((data[:, 0] > 0.95) & (data[:, 1] < 0.05))
        and np.any((data[:, 1] > 0.95) & (data[:, 0] < 0.05)),
        "tangent normals and two projected colors baked",
    )
    check(rejects(lambda: s["bake"](high, low, tmp / "normal.png", **opts)), "bake refuses overwrite")
    wanted = np.array([1.0, 0.37, 0.19], np.float32)
    n = len(high.data.vertices)
    check(rejects(lambda: s["point_emission"](high, np.zeros((n + 1, 3)), "Bad")), "wrong sample count")
    check(rejects(lambda: s["point_emission"](high, np.full((n, 3), np.nan), "Bad")), "nonfinite samples")
    s["point_emission"](high, np.tile(wanted, (n, 1)), "Packed")
    packed = s["bake"](high, low, tmp / "packed.png", kind="EMIT", data_map=True, **opts)
    inside = pixels(packed)
    covered = inside[inside[:, 0] > 0.99, :3]
    check(
        len(covered) > len(inside) * 0.1 and np.allclose(np.median(covered, axis=0), wanted, atol=0.009),
        "point emission preserves packed channel values without a color transform",
    )
    mat = s["material"]("Surface", normal=normal, albedo=color, orm=tmp / "back.png")
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    check(
        all(bsdf.inputs[k].is_linked for k in ("Base Color", "Normal", "Metallic", "Roughness"))
        and normal.colorspace_settings.name == "Non-Color",
        "PBR channels linked, normals treated as data",
    )


def turntable():
    # Points on opposite faces of the box project just either side of the same pixel.
    row, col = np.indices((64, 64))
    box = [(abs(col - 31.5) < half) & (abs(row - 31.5) < 10) for half in (8, 4)]
    camera = dict(center=(31.5, 31.5), distance=1000)
    block = h["carve"](box, [0, 90], camera, (32, 32, 32), step=1)
    check(block.sum() == 16 * 8 * 20
          and not h["coverage"](block, 1, box, [0, 90], camera).any(),
          "an exact box reprojects without a spurious pixel along either outline")

    # Balls have exact outlines at every angle. One alone barely constrains the turns.
    radius, spot = 30, Vector((40, -20, 10))
    others = [(18, Vector((-45, 15, 40))), (22, Vector((5, 50, -35)))]
    row, col = np.mgrid[0:200, 0:200]

    def outline(turn, extra=()):
        shape = np.zeros(row.shape, bool)
        for r, p in [(radius, spot), *extra]:
            right = (Matrix.Rotation(np.radians(turn), 3, "Z") @ p).x
            shape |= (col - 100 - right) ** 2 + (row - 100 + p.z) ** 2 <= r**2
        return shape

    turns = np.arange(24) * 15.0
    masks = [outline(t) for t in turns]
    view, size = dict(center=(100, 100), distance=1e6), (180, 180, 120)
    solid = h["carve"](masks, turns, view, size, step=3, misses=0)
    obj = h["to_mesh"](solid, 3)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    closed = all(len(e.link_faces) == 2 for e in bm.edges)
    volume = bm.calc_volume(signed=True) / (4 / 3 * np.pi * radius**3)
    bm.free()
    middle = np.mean([v.co for v in obj.data.vertices], axis=0)
    check(closed and 0.9 < volume < 1.1, "carved mesh closed, facing out and at the right volume")
    check(np.abs(middle - np.array(spot)).max() < 3, "carved ball on the correct side at the correct depth")
    unseen = [outline(7.5)]
    stats = h["coverage"](solid, 3, unseen, [7.5], view)
    wrong = h["coverage"](solid, 3, unseen, [187.5], view)
    check(stats.shape == (1, 2) and stats.max() < .2 and wrong.min() > .6,
          "held-out projection flags both missing and excess silhouette area at the wrong turn")
    empty = h["coverage"](np.zeros_like(solid), 3, unseen, [7.5], view)
    check(np.array_equal(empty, [[1, 0]]), "empty projection misses the entire outline without excess")
    pair = h["carve"](masks[:2], turns[:2], view, size)
    check(0 < pair.sum() < pair.size
          and rejects(lambda: h["carve"](masks[:2], turns[:2], view, size, misses=2))
          and rejects(lambda: h["carve"](masks, turns, view, size, step=0))
          and rejects(lambda: h["coverage"](solid, 3, unseen, [float("nan")], view)),
          "small-view carve remains constrained and rejects invalid allowances, steps and turns")
    uneven = turns + 8 * np.sin(np.radians(turns))
    group, room = [outline(t, others) for t in turns], (180, 180, 150)
    fitted, score = h["fit_turns"](group, uneven, view, room, step=3)
    check(
        score < h["uncovered"](group, uneven, view, room, 3) and np.abs(fitted - turns).mean() < 2.5,
        "uneven turning corrected",
    )
    cropped = [np.roll(masks[0], -60, 1) | (col == 0)] + masks[1:]
    check(
        rejects(lambda: h["carve"](masks, turns[1:], view, size))
        and rejects(lambda: h["carve"](cropped, turns, view, size)),
        "missing turn and cropped outline rejected",
    )


if __name__ == "__main__":
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use a new --factory-startup background process")
    for fn in (registration, repair, weights, turntable, uv_motion):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fn()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with TemporaryDirectory() as d:
        uv_preview(Path(d))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        surface(Path(d))
    print("ALL PART CONTROL CASES PASSED")
