"""Exercise modeling and review helpers in a throwaway background scene."""

from math import radians, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import runpy
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np


def main():
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use blender -b --factory-startup without a project file")
    base = Path(__file__).resolve().parent
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def require(ok, name):
        if not ok:
            raise AssertionError(name)
        print("PASS", name)

    def reject(fn):
        try:
            fn()
        except ValueError:
            return True
        return False

    geo = runpy.run_path(str(base / "geometry.py"))
    mr = runpy.run_path(str(base / "mesh_review.py"))
    mo = runpy.run_path(str(base / "inspect_motion.py"))
    ref = runpy.run_path(str(base / "reference_stage.py"))
    studio = runpy.run_path(str(base / "preview_studio.py"))
    preview = studio["preview"]

    def col(n, p=None):
        c = bpy.data.collections.new(n)
        (p or sc.collection).children.link(c)
        return c

    def empty(n, c, typ=None):
        o = bpy.data.objects.new(n, typ)
        c.objects.link(o)
        return o

    asset = col("Asset")
    a = col("Moving", asset)
    b = col("Fixed", asset)
    stage = col("Distant studio")
    # Closed annular section, oblique axis and rotated parent.
    ctrl = empty("Pivot", a)
    ctrl.location = (1.0, 1.0, 0.0)
    ctrl.rotation_euler[2] = pi / 2
    rim = geo["revolve"](
        stage,
        "Rim",
        [(0.08, -0.01), (0.1, -0.01), (0.1, 0.01), (0.08, 0.01)],
        segments=48,
        axis=(1, 1, 1),
        center=(0, 2, 0),
        parent=ctrl,
        loop=True,
        smooth=radians(35),
    )
    geo["bevel"](rim, 0.001, segments=2)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    r0 = mr["review"](rim)
    r1 = mr["review"](rim, deps)
    require(
        (rim.matrix_world.translation - Vector((-1, 1, 0))).length < 1e-6,
        "placement relative to rotated parent",
    )
    require(
        r0["counts"] == [192, 384, 192]
        and r0["quads"] == 192
        and r0["triangles"] == 384
        and r1["triangles"] > 384,
        "quad counts and evaluated topology differ",
    )
    require(
        not any(
            r[k]
            for r in [r0, r1]
            for k in [
                "isolated",
                "short_edges",
                "small_faces",
                "overused",
                "inconsistent_winding",
                "open_boundary",
            ]
        ),
        "hollow shaft has no open seams",
    )
    path = [(0, 0, 0), (0.04, 0, 0.03), (0.08, 0.01, 0.04)]
    strand = geo["sweep"](
        stage, "Taper", path, np.array([0.006, 0.004, 0]), segments=10, smooth=radians(60)
    )
    r = mr["review"](strand)
    require(
        r["quads"] == 10
        and r["triangular_faces"] == 10
        and r["ngons"] == 1
        and not r["open_boundary"],
        "NumPy radii and tapered pole",
    )
    require(
        reject(lambda: geo["sweep"](stage, "Bad", [(0, 0, 0), (1, 0, 0), (0, 0, 0)], 1.0))
        and reject(lambda: geo["sweep"](stage, "Bad", [(0, 0, 0), (0, 0, 0)], 1.0)),
        "duplicate point and reversal rejected",
    )
    require(
        reject(lambda: geo["loft"](stage, "Bad", [path, path[:2]]))
        and reject(lambda: geo["revolve"](stage, "Bad", [(0.0, 0.0), (1.0, 1.0)], loop=True)),
        "invalid sections rejected",
    )

    def cube(c, n, s, org=(0, 0, 0)):
        return geo["loft"](
            c,
            n,
            [
                [(x * s, y * s, z * s) for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
                for z in (-1, 1)
            ],
            origin=org,
        )

    moving = cube(a, "Sleeve", 0.45)
    fixed = cube(b, "Boss", 0.49)
    fixed.location = (0.131, 0.097, 0.019)
    other = cube(stage, "Far away", 10)
    other.location = (150, 150, 150)
    ink = bpy.data.materials.new("Ink")
    wire = mr["edge_overlay"]([fixed], stage, 0.002, ink)
    require(
        sum(len(v.points) - 1 for v in wire.data.splines) == 12,
        "box overlay has 12 true edges and no triangulated diagonals",
    )
    wire2 = mr["edge_overlay"](
        [rim], stage, 0.00017, ink, bpy.context.evaluated_depsgraph_get()
    )
    require(
        sum(len(v.points) - 1 for v in wire2.data.splines) == r1["counts"][1],
        "evaluated edge count after bevel",
    )
    cam = empty("Orbit", stage, bpy.data.cameras.new("Orbit"))
    cam.location = (0, -8, 0)
    cam.rotation_euler[0] = pi / 2
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 5
    sc.camera = cam
    for f, x in [(1, -1.8), (5, 0.28), (9, 3.25)]:
        moving.location.x = x
        moving.keyframe_insert(data_path="location", frame=f)
        ctrl.rotation_euler[2] = radians(f * 12.33)
        ctrl.keyframe_insert(data_path="rotation_euler", frame=f)
    sc.render.resolution_x = 1200
    sc.render.resolution_y = 750
    sc.frame_set(6, subframe=0.25)
    r = mo["sample"](
        bpy.context, asset.name, [1, 5, 9], cam, ("Moving", "Fixed"), ["Pivot", "Sleeve"]
    )["samples"]
    require(
        [len(t["intersections"]) for t in r] == [0, 1, 0],
        "interior crossing with safe end poses",
    )
    require(
        r[0]["meshes"] == 2 and r[0]["margins"]["left"] > 0 and r[-1]["margins"]["right"] < 0,
        "exclude studio and catch off-frame vertex",
    )
    require(
        sc.frame_current == 6 and sc.frame_subframe == 0.25,
        "restore initial scene frame and subframe",
    )
    require(
        r[0]["tracks"]["Pivot"]["matrix_world"] != r[1]["tracks"]["Pivot"]["matrix_world"]
        and abs(r[1]["tracks"]["Sleeve"]["maximum"][0] - 0.73) < 1e-5,
        "pivot and internal mesh tracked",
    )
    require(
        reject(lambda: mo["sample"](bpy.context, "Asset", [1], cam, ("Moving", "Asset"))),
        "overlapping scope rejected",
    )
    require(
        reject(lambda: mo["sample"](bpy.context, "Asset", [1], track=["Far away"])),
        "outside marker rejected",
    )
    cam.data.type = "PERSP"
    cam.data.lens = 55
    cam.data.shift_x = 0.15
    cam.data.shift_y = -0.09
    sc.render.pixel_aspect_y = 1.31
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = np.array([(-1, 0.2, -1), (0.77, 0, 0.67), (1.6, -0.8, 0.64)])
    ma = mo["frame_margins"](sc, deps, cam, pts)["margins"]
    uv = np.array([world_to_camera_view(sc, cam, Vector(p))[:2] for p in pts])
    v1 = np.array([ma["left"], ma["bottom"], ma["right"], ma["top"]])
    require(
        np.allclose(v1, np.hstack([uv.min(0), 1 - uv.max(0)]), atol=1.0e-6),
        "shifted perspective with non-square pixels agrees with Blender",
    )
    require(
        mo["frame_margins"](sc, deps, cam, np.array([(0, -9, 0)]))["margins"] is None,
        "point behind lens has no usable projection",
    )
    cam.data.type = "PANO"
    require(
        reject(lambda: mo["sample"](bpy.context, "Asset", [2], cam))
        and sc.frame_current == 6
        and sc.frame_subframe == 0.25,
        "restore state after failed sample",
    )
    cam.data.type = "ORTHO"
    # Odd-sized calibration target. Packing keeps the test independent of external art.
    with TemporaryDirectory() as scratch:
        tile = bpy.data.images.new("Test grid", width=641, height=427)
        tile.generated_type = "UV_GRID"
        tile.file_format = "PNG"
        tile.filepath_raw = str(Path(scratch) / "calibration.png")
        tile.save()
        q = ref["Sheet"](sc, tile.filepath_raw, 0.005, pack=True)
    m = q.matrix((223, 187), euler=(0.1, 0.2, 0.3))
    linked = q.link_mesh(fixed, m, name="Review")
    bpy.context.view_layer.update()
    require(
        q.verify() < 0.002
        and (q.project(linked.matrix_world.translation) - Vector((223, 187))).length < 0.002,
        "pixel-center registration and linked pose",
    )
    d1 = linked.data
    d1.materials.append(ink)
    background = q.comparison()
    require(
        linked.data == d1 and background.active_material and reject(lambda: q.comparison([])),
        "reference-only backdrop leaves linked meshes untouched",
    )
    background.hide_render = True
    # 95/641 rounds down in float32, which can add a stray column on the left.
    box = (95, 80, 320, 190)
    paths = [[(151.25, 140), (173, 126), (188, 124)], [(211, 125), (244, 137)], [(203, 157)]]
    require(
        reject(lambda: q.guides(box, step=0))
        and reject(lambda: q.guides(box, zoom=0))
        and reject(lambda: q.guides(box, paths=[[(320, 100)]]))
        and reject(lambda: q.guides(box, paths=[[]])),
        "invalid spacing, magnification and out-of-bounds or empty paths rejected",
    )
    grid, trace = q.guides(box, step=10, paths=paths, zoom=4)
    r = sc.render
    border = (r.border_min_x * q.w, (1 - r.border_max_y) * q.h,
              r.border_max_x * q.w, (1 - r.border_min_y) * q.h)
    require(
        r.use_border and r.use_crop_to_border and r.resolution_percentage == 400
        and np.allclose(border, box, atol=0.001) and q.verify() < 0.002
        and int(np.float32(r.border_min_x) * np.float32(q.w * 4)) == box[0] * 4
        and any(o.type == "FONT" and o.data.body == "140" for o in grid.objects),
        "magnified grid preserves full-image coordinates",
    )
    curves = trace.objects[0].data.splines
    strokes = [[q.project(p.co.xyz)[:] for p in line.points] for line in curves
               if (line.points[0].co - line.points[-1].co).length > 1e-6]
    require(
        len(strokes) == 2 and all(np.allclose(s, p, atol=0.002) for s, p in zip(strokes, paths))
        and len(curves) == len(strokes) + sum(map(len, paths)),
        "landmarks and separate visible intervals leave occluded gaps open",
    )
    plane = q.comparison([linked])
    require(
        fixed.data == d1
        and linked.data != d1
        and list(d1.materials) == [ink]
        and linked.active_material != ink
        and plane.active_material != linked.active_material
        and q.image.packed_file is not None,
        "comparison isolates source and material assignments",
    )
    # A modifier has its own bone set and mask, even on a shared binding cage.
    bound = cube(stage, "Skin", 0.5)
    indices = list(range(len(bound.data.vertices)))

    def bind(name):
        bpy.ops.object.armature_add()
        rig = bpy.context.active_object
        rig.data.bones[0].name = name
        group = bound.vertex_groups.new(name=name)
        group.add(indices, 1.0, "REPLACE")
        mod = bound.modifiers.new(name, "ARMATURE")
        mod.object = rig
        return mod, group

    def audit():
        bpy.context.view_layer.update()
        return mr["review"](bound, bpy.context.evaluated_depsgraph_get())

    primary, first = bind("Primary")
    secondary, second = bind("Secondary")
    secondary.show_viewport = False
    bound.modifiers.new("Smooth", "SUBSURF")
    report = audit()
    require(
        report["counts"][0] > 8
        and report["deform_groups"] == {"cage": 8, "unweighted": 0, "sum_outside_001": 0}
        and report["deform_modifiers"][1]["skipped"] == "disabled",
        "disabled modifier excluded and weights checked on the original cage",
    )
    secondary.show_viewport = True
    report = audit()
    require(
        report["deform_groups"] is None
        and [m["weights"]["sum_outside_001"] for m in report["deform_modifiers"]] == [0, 0],
        "two normalized bindings stay independent",
    )
    first.add([0], 0.25, "REPLACE")
    second.add([0], 0.75, "REPLACE")
    require(
        [m["weights"]["sum_outside_001"] for m in audit()["deform_modifiers"]] == [1, 1],
        "complementary errors cannot cancel between rigs",
    )
    first.remove([0])
    mask = bound.vertex_groups.new(name="Region")
    mask.add(indices[1:], 1.0, "REPLACE")
    primary.vertex_group = mask.name
    a, b = audit()["deform_modifiers"]
    require(
        a["tested"] == 7 and a["weights"]["unweighted"] == 0
        and b["tested"] == 8 and b["weights"]["sum_outside_001"] == 1,
        "mask limits only its own modifier",
    )
    primary.invert_vertex_group = True
    result = audit()["deform_modifiers"][0]
    require(
        result["tested"] == 1 and result["weights"]["unweighted"] == 1,
        "inverted mask exposes the previously excluded unweighted vertex",
    )
    # Include triangles sharing an edge and a coplanar pair among the controls.
    sample = geo["surface"](
        stage, "Crossing test",
        [(0, 0, 0), (2, 0, 0), (0, 2, 0), (2, 2, 0),
         (.3, .4, -1), (.3, .4, 1), (.7, .4, 1)],
        [(0, 1, 2), (1, 3, 2), (4, 5, 6)],
    )
    sample.location = (4, 5, 6)
    sample.scale = (-2, 3, .5)
    bpy.context.view_layer.update()
    require("self_crossings" not in mr["review"](sample), "crossing scan is opt-in")

    def scan(deps=None):
        return mr["review"](sample, deps, self_crossings=True)["self_crossings"]

    result = scan()
    require(result["pair_count"] == 1 and result["pairs"][0]["polygons"] == [0, 2]
            and any(np.allclose(result["pairs"][0]["world_point"], [x, 6.2, 6])
                    for x in (3.0, 3.4)),
            "strict crossing, shared edge excluded, world witness")
    sample.shape_key_add(name="Basis")
    raised = sample.shape_key_add(name="Clear")
    raised.data[4].co.z = 0.0
    raised.value = 1.0
    bpy.context.view_layer.update()
    require(scan()["pair_count"] == 1 and scan(deps)["pair_count"] == 0,
            "evaluated endpoint touch excluded, original cage unchanged")
    for v in raised.data[4:]:
        v.co.z = 0.0
    sample.data.update()
    bpy.context.view_layer.update()
    require(scan(deps)["pair_count"] == 0, "coplanar contact is outside the strict test")
    raised.data[4].co.z = -1
    raised.data[5].co.z = 1
    raised.data[6].co.z = 1
    sample.data.update()
    bpy.context.view_layer.update()
    require(scan(deps)["pair_count"] == 1, "evaluated crossing after key change")

    # Disjoint sheets whose generated walls cut through each other.
    sheets = geo["surface"](
        stage, "Thickened layers",
        [(0, 0, 0), (3, 0, 0), (3, 2, 0), (0, 2, 0),
         (1, .3, .25), (4, .3, .25), (4, 2.4, .25), (1, 2.4, .25)],
        [(0, 1, 2, 3), (4, 5, 6, 7)],
    )
    shell = sheets.modifiers.new("Both sides", "SOLIDIFY")
    shell.offset = 0
    shell.thickness = .42
    bpy.context.view_layer.update()
    require(mr["review"](sheets, self_crossings=True)["self_crossings"]["pair_count"] == 0
            and mr["review"](sheets, deps, self_crossings=True)["self_crossings"]["pair_count"] > 0,
            "thickening introduces crossings on an otherwise clear mesh")
    shell.thickness = .1
    bpy.context.view_layer.update()
    require(mr["review"](sheets, deps, self_crossings=True)["self_crossings"]["pair_count"] == 0,
            "separated walls after changing thickness")

    # Pan to a moving child, then restore the fixed wide camera for each next frame.
    marker = empty("Detail", stage)
    marker.parent = moving
    marker.location = (0.1, -0.3, 0.2)
    views = []

    def record(scene, *args):
        cam = scene.camera
        center = world_to_camera_view(scene, cam, marker.matrix_world.translation)
        views.append((scene.frame_current, cam.data.ortho_scale, np.array(cam.matrix_world), center[:2]))

    with TemporaryDirectory() as scratch:
        dest = Path(scratch) / "test.png"
        require(
            reject(lambda: preview([moving], dest, detail=marker))
            and reject(lambda: preview([moving], dest, detail=marker, detail_width=0)),
            "detail requires a target and positive width",
        )
        bpy.app.handlers.render_post.append(record)
        try:
            outputs = preview([moving, fixed], dest, frames=range(4, 7), angles=(35,),
                              detail=marker, detail_width=1.5, numbered=True, resolution=64, samples=1)
        finally:
            bpy.app.handlers.render_post.remove(record)
        require(
            [p.name for p in outputs] == [
                f"test-{i:02d}-f{frame}-az35{suffix}.png"
                for i, frame in enumerate(range(4, 7), 1) for suffix in ("", "-detail")
            ] and all(p.stat().st_size for p in outputs),
            "consecutive frames produce paired wide and detail PNGs",
        )
    wide, close = views[::2], views[1::2]
    require(
        [v[0] for v in wide] == [v[0] for v in close] == [4, 5, 6]
        and all(np.allclose(v[2], wide[0][2]) and v[1] == wide[0][1] for v in wide)
        and not np.allclose(wide[0][3], wide[-1][3])
        and all(np.allclose(v[3], (0.5, 0.5)) and v[1] == 1.5
                and np.allclose(v[2][:3, :3], wide[0][2][:3, :3]) for v in close),
        "fixed wide view and constant-scale close-up following the evaluated origin",
    )

    # Follow only the connected output of each group instance, including pass-through inputs.
    group = bpy.data.node_groups.new("Ramp", "ShaderNodeTree")
    group.interface.new_socket("Lit", in_out="INPUT", socket_type="NodeSocketShader")
    group.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    group.interface.new_socket("Plain", in_out="INPUT", socket_type="NodeSocketColor")
    group.interface.new_socket("Bypass", in_out="OUTPUT", socket_type="NodeSocketColor")
    lit, ramp, color = [group.nodes.new(n) for n in
                        ("NodeGroupInput", "ShaderNodeShaderToRGB", "NodeGroupOutput")]
    group.links.new(lit.outputs[0], ramp.inputs[0])
    group.links.new(ramp.outputs[0], color.inputs[0])
    group.links.new(lit.outputs["Plain"], color.inputs["Bypass"])
    skin, outline = bpy.data.materials.new("Skin"), bpy.data.materials.new("Outline")
    outline.use_backface_culling = outline.use_backface_culling_shadow = True
    tree = skin.node_tree
    tree.nodes.clear()
    diffuse, nested, emit, end = [tree.nodes.new(f"ShaderNode{n}") for n in
                                  ("BsdfDiffuse", "Group", "Emission", "OutputMaterial")]
    nested.node_tree = group
    diffuse.inputs[0].default_value = (1, 1, 1, 1)
    tree.links.new(diffuse.outputs[0], nested.inputs["Lit"])
    tree.links.new(emit.outputs[0], end.inputs["Surface"])
    tree.links.new(nested.outputs["Bypass"], emit.inputs["Color"])
    detects = studio["_renders_toon"]
    require(not detects(tree), "unused group output does not select EEVEE")
    bridge = tree.nodes.new("ShaderNodeGroup")
    bridge.node_tree = group
    wire_in = tree.links.new(nested.outputs["Color"], bridge.inputs["Plain"])
    tree.links.new(bridge.outputs["Bypass"], emit.inputs["Color"])
    require(detects(tree), "trace through the correct input of a second instance of the same group")
    wire_in.is_muted = True
    require(not detects(tree), "muted links do not select EEVEE")
    wire_in.is_muted = False
    ramp.mute = True
    require(not detects(tree), "muted Shader to RGB does not select EEVEE")
    ramp.mute = False
    end.target = "CYCLES"
    require(not detects(tree), "Cycles-only output does not select EEVEE")
    end.target = "ALL"

    # The rendered PNG must retain three bands, even if the engine name is correct.
    bands = tree.nodes.new("ShaderNodeValToRGB")
    bands.color_ramp.interpolation = "CONSTANT"
    stops = bands.color_ramp.elements
    stops[0].color = (0, 0, 1, 1)
    stops[1].position, stops[1].color = .68, (1, 0, 0, 1)
    stops.new(.26).color = (0, 1, 0, 1)
    tree.links.new(bridge.outputs["Bypass"], bands.inputs["Fac"])
    tree.links.new(bands.outputs["Color"], emit.inputs["Color"])
    require(detects(tree), "connected toon material reaches the shared output")
    # A leftover node that never reaches the output must not change an ordinary asset's preview.
    require(ink in list(fixed.data.materials), "plain asset carries the ink material")
    ink.node_tree.nodes.new("ShaderNodeShaderToRGB")
    fixed.data.materials.append(skin)
    bpy.context.view_layer.update()
    require(studio["_toon_material"]([fixed]) is None, "ignore unassigned toon material slots")
    fixed.material_slots[0].link = "OBJECT"
    fixed.material_slots[0].material = skin
    bpy.context.view_layer.update()
    require(studio["_toon_material"]([fixed]) == skin.name, "recognize a toon object override")
    fixed.data.materials[0] = skin
    fixed.material_slots[0].material = ink
    bpy.context.view_layer.update()
    require(studio["_toon_material"]([fixed]) is None, "ignore overridden toon mesh material")
    toon = cube(stage, "Toon", 0.5)
    toon.scale.x = -1
    toon.data.materials.append(skin)
    toon.data.materials.append(outline)
    smooth = toon.modifiers.new("Smooth", "SUBSURF")
    smooth.levels, smooth.render_levels = 0, 1
    hull = toon.modifiers.new("Hull", "SOLIDIFY")
    hull.use_flip_normals, hull.material_offset = True, 1
    hull.thickness = -.025
    cage = [len(toon.data.vertices), len(toon.data.edges), len(toon.data.polygons)]
    # One subdivision step: V' = V + E + F, E' = 2E + sum of face sides, F' = sum of face sides.
    sides = sum(len(p.vertices) for p in toon.data.polygons)
    fine = 2 * cage[1] + sides
    shots = []

    def inspect(scene, *args):
        shown = [o for o in scene.objects if not o.hide_render]
        shots.append(dict(
            engine=scene.render.engine, view=scene.view_settings.view_transform,
            camera=(scene.camera.matrix_world.copy(), scene.camera.data.ortho_scale),
            suns=sum(o.type == "LIGHT" and o.data.type == "SUN" for o in shown),
            lamps=sum(o.type == "LIGHT" for o in shown), source=toon in shown,
            clay=[len(o.data.edges) for o in shown if o.name.startswith("Clay ")],
            drawn=sum(len(s.points) - 1 for o in shown if o.type == "CURVE" for s in o.data.splines)))

    def stock():
        return len(bpy.data.meshes), len(bpy.data.curves)

    before = stock()
    with TemporaryDirectory() as scratch:
        dest = Path(scratch) / "toon.png"
        small = dict(resolution=64, samples=1)
        require(
            all(reject(lambda bad=bad: preview([toon], dest, **bad, **small)) for bad in [
                dict(modes=()), dict(modes=("clay", "clay")), dict(modes=("sketch",)),
                dict(lights="studio", key_angle=20), dict(engine="workbench"),
                dict(modes=("clay",), clay_hide=("Absent",)),
            ]) and not dest.exists(),
            "invalid modes, lights, engine and hidden material rejected before rendering",
        )
        bpy.app.handlers.render_post.append(inspect)
        try:
            outputs = preview([toon], dest, modes=("shaded", "clay", "cage", "wire"), **small)
            image = bpy.data.images.load(str(dest))
            pixels = np.array(image.pixels[:]).reshape(-1, 4)[:, :3]
            bpy.data.images.remove(image)
            require(all((np.max(abs(pixels - rgb), axis=1) < .05).sum() >= 5 for rgb in np.eye(3)),
                    "all three color bands visible in the toon preview")
            restored = not toon.hide_render  # The next run hides everything outside its own asset.
            plain = preview([fixed], Path(scratch) / "plain.png", **small)
        finally:
            bpy.app.handlers.render_post.remove(inspect)
        require([p.name for p in outputs + plain] ==
                ["toon.png", "toon-clay.png", "toon-cage.png", "toon-wire.png", "plain.png"],
                "one labeled file per pass")
    require(all((s["engine"], s["view"], s["suns"], s["lamps"]) == ("BLENDER_EEVEE", "Standard", 1, 1)
                for s in shots[:4])
            and (shots[4]["engine"], shots[4]["view"], shots[4]["suns"], shots[4]["lamps"])
            == ("CYCLES", "AgX", 0, 3),
            "connected nested ramp selects EEVEE and one key, a disconnected node keeps the studio")
    require(all(s["camera"] == shots[0]["camera"] for s in shots[:4]),
            "shaded, clay, cage and wire projections match")
    require([(s["source"], s["clay"], s["drawn"]) for s in shots[:4]] ==
            [(True, [], 0), (False, [fine], 0), (False, [cage[1]], cage[1]), (False, [fine], fine)],
            "clay and edges share a stage at render settings without the outline shell")
    # The floor of each run stays in the disposable scene.
    require(stock() == (before[0] + 2, before[1]) and restored
            and (smooth.levels, smooth.render_levels, smooth.show_viewport, hull.show_viewport)
            == (0, 1, True, True),
            "clay copies removed and modifiers restored")

    print("ALL CONTROL CASES PASSED", flush=True)


if __name__ == "__main__":
    main()
