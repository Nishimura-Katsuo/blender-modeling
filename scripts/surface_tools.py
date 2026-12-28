"""Blender-only UV, material, view projection and high-to-low bake tools."""

from contextlib import contextmanager
import math
from pathlib import Path
import runpy

import bpy
import numpy as np
from mathutils import Vector

parts = runpy.run_path(str(Path(__file__).with_name("part_tools.py")))


def _uv_layer(mesh, name):
    layer = mesh.uv_layers.active if name is None else mesh.uv_layers.get(name)
    if layer is None or not mesh.polygons:
        raise ValueError(f"Need faces and UV map {name or '(active)'} on {mesh.name}")
    return layer


def _uv_coords(layer):
    uv = np.empty(len(layer.data) * 2, dtype=np.float32)
    layer.data.foreach_get("uv", uv)
    if not np.isfinite(uv).all():
        raise ValueError(f"Non-finite UV coordinates on {layer.name}")
    return uv.reshape((-1, 2))


def uv_report(obj, *, detailed=False, **options):
    """Quick active UV totals, or audit this object's charts, overlaps, spacing and stretch."""
    if detailed or options:
        audit = runpy.run_path(str(Path(__file__).with_name("uv_audit.py")))["audit"]
        return audit([obj], **options)
    mesh = obj.data
    layer = _uv_layer(mesh, None)
    indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("loops", indices)
    coords = _uv_coords(layer)
    tri = coords[indices].reshape((-1, 3, 2)).astype(np.float64)
    a, b = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    areas = 0.5 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    return dict(
        layer=layer.name,
        summed_area=float(areas.sum()),
        empty_triangles=int(np.count_nonzero(areas <= 1e-14)),
        triangles=len(areas),
        outside_tile=int(np.count_nonzero(((coords < -1.0e-5) | (coords > 1.00001)).any(axis=1))),
    )


def uv_edge_lengths(obj, edges, *, uv_name=None, tolerance=1e-5):
    """World lengths of named edges identified by UV endpoint pairs on the supplied mesh.

    Pass an evaluated object for the current pose. Reject missing or ambiguous
    edges, including stacked islands. Winding and vertex numbering may change.
    """
    if obj.type != "MESH" or not edges or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Supply a mesh, named UV edges and a positive finite tolerance")
    mesh = obj.data
    uv = _uv_coords(_uv_layer(mesh, uv_name)).astype(np.float64)
    # The next loop wraps inside each polygon, including its closing edge.
    starts = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_start", starts)
    following = np.arange(1, len(uv) + 1, dtype=np.int32)
    following[starts - 1] = np.roll(starts, 1)
    matrix = obj.matrix_world.to_3x3()
    result = {}
    for name, pair in edges.items():
        points = np.asarray(pair, dtype=float)
        if points.shape != (2, 2) or not np.isfinite(points).all():
            raise ValueError(f"{name}: expected two finite UV coordinates")
        if np.linalg.norm(points[0] - points[1]) <= 2 * tolerance:
            raise ValueError(f"{name}: endpoints too close for the UV tolerance")
        a, b = (np.sum((uv - p) ** 2, axis=1) <= tolerance ** 2 for p in points)
        matches = np.flatnonzero((a & b[following]) | (b & a[following]))
        ids = {mesh.loops[i].edge_index for i in matches}
        if len(ids) != 1:
            raise ValueError(f"{name}: expected one UV edge, found {len(ids)}")
        i, j = mesh.edges[ids.pop()].vertices
        length = (matrix @ (mesh.vertices[i].co - mesh.vertices[j].co)).length
        if not math.isfinite(length):
            raise ValueError(f"{name}: non-finite edge length")
        result[name] = length
    return result


@contextmanager
def uv_checker(obj, *, uv_name=None, tiles=16):
    """Temporarily show an unlit UV checker on one object in a study scene."""
    if obj.type != "MESH" or obj.mode != "OBJECT" or not math.isfinite(tiles) or tiles <= 0:
        raise ValueError("Use an Object Mode mesh and a positive finite checker scale")
    layer = _uv_layer(obj.data, uv_name)
    original = [(slot.link, slot.material) for slot in obj.material_slots]
    mat = _emission("UV check", layer.name)
    try:
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = layer.name
        checker = nodes.new("ShaderNodeTexChecker")
        checker.inputs["Scale"].default_value = tiles
        checker.inputs["Color1"].default_value = (0.025, 0.045, 0.075, 1)
        checker.inputs["Color2"].default_value = (0.8, 0.86, 0.93, 1)
        emit = next(n for n in nodes if n.type == "EMISSION")
        links.new(uv.outputs["UV"], checker.inputs["Vector"])
        links.new(checker.outputs["Color"], emit.inputs["Color"])
        if not original:
            obj.data.materials.append(None)
        # Keep per-face indices and other users of the mesh intact.
        for slot in obj.material_slots:
            slot.link = "OBJECT"
            slot.material = mat
        yield
    finally:
        for slot, (link, material) in zip(obj.material_slots, original):
            slot.link = link
            if link == "OBJECT":
                slot.material = material
        if not original:
            obj.data.materials.clear()
        bpy.data.materials.remove(mat)


def check_atlas(obj):
    stats = uv_report(obj)
    if stats["outside_tile"] or stats["summed_area"] < 0.001 or stats["summed_area"] > 1.0001:
        raise ValueError(
            f"Invalid single-tile bake UVs on {obj.name}: {stats}. "
            "Check overlap, reduce the margin, increase resolution or unwrap by hand."
        )
    return stats


def smart_uv(obj, *, margin=0.012, angle=66):
    """Create a new non-overlapping target atlas. Existing layers remain available."""
    parts["_private"](obj)
    if not 0 <= margin < 0.5 or not 1 <= angle <= 89:
        raise ValueError("Use a UV margin in [0, .5) and a projection angle in [1, 89]")
    parts["select_only"](obj)
    layer = obj.data.uv_layers.new(name="BakeAtlas", do_init=False)
    obj.data.uv_layers.active = layer
    layer.active_render = True
    name = layer.name
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")
        if "FINISHED" not in bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle),
            island_margin=margin,
            margin_method="FRACTION",
            correct_aspect=False,
        ):
            raise RuntimeError("Smart UV projection failed")
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    check_atlas(obj)
    return obj.data.uv_layers[name]


def material(
    name,
    *,
    color=(0.38, 0.42, 0.48),
    roughness=0.48,
    metallic=0.0,
    albedo=None,
    normal=None,
    orm=None,
    normal_strength=1.0,
):
    """Simple Principled material, linear RGB constants, optional glTF channel packing."""
    if not math.isfinite(normal_strength) or normal_strength < 0:
        raise ValueError("Normal strength must be finite and non-negative")
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    m.diffuse_color = (*color, 1.0)
    shader.inputs["Base Color"].default_value = m.diffuse_color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness

    def tex(image, y, data=False):
        node = nodes.new("ShaderNodeTexImage")
        node.location = (-830, y)
        node.image = (
            image
            if isinstance(image, bpy.types.Image)
            else bpy.data.images.load(str(image), check_existing=False)
        )
        if data:
            node.image.colorspace_settings.name = "Non-Color"
        return node.outputs["Color"]

    if albedo:
        links.new(tex(albedo, 280), shader.inputs["Base Color"])
    if normal:
        node = nodes.new("ShaderNodeNormalMap")
        node.location = (-435, -380)
        node.inputs["Strength"].default_value = normal_strength
        links.new(tex(normal, -380, True), node.inputs["Color"])
        links.new(node.outputs["Normal"], shader.inputs["Normal"])
    if orm:
        node = nodes.new("ShaderNodeSeparateColor")
        node.location = (-435, -80)
        links.new(tex(orm, -60, True), node.inputs["Color"])
        links.new(node.outputs["Green"], shader.inputs["Roughness"])
        links.new(node.outputs["Blue"], shader.inputs["Metallic"])
        # glTF exporter recognizes the named group and Occlusion socket.
        group = bpy.data.node_groups.get("glTF Material Output")
        if group is None:
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        output = nodes.new("ShaderNodeGroup")
        output.node_tree = group
        output.location = (-180, -590)
        links.new(node.outputs["Red"], output.inputs["Occlusion"])
    return m


def assign(obj, mat):
    parts["_private"](obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.material_index = 0


def _camera(view):
    image = bpy.data.images.load(str(view["image"]), check_existing=True)
    origin = Vector(view["eye"])
    aim = Vector(view["target"])
    direction = (origin - aim).normalized()
    right = Vector(view.get("up", (0, 0, 1))).cross(direction).normalized()
    height = direction.cross(right).normalized()
    width = view["width"]
    if right.length < 0.9 or width <= 0 or min(image.size) == 0:
        raise ValueError("Use an orthographic view with positive width and up independent of sight line")
    return image, origin, direction, right / width, height * (image.size[0] / (image.size[1] * width))


def _emission(name, uv_name, image=None, fallback=(0.5, 0.02, 0.45)):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    links.new(emit.outputs[0], out.inputs["Surface"])
    emit.inputs["Color"].default_value = (*fallback, 1)
    if image is not None:
        uv = nodes.new("ShaderNodeUVMap")
        uv.uv_map = uv_name
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.extension = "CLIP"
        links.new(uv.outputs["UV"], tex.inputs["Vector"])
        mix = nodes.new("ShaderNodeMixRGB")
        mix.inputs[1].default_value = (*fallback, 1)
        links.new(tex.outputs["Alpha"], mix.inputs[0])
        links.new(tex.outputs["Color"], mix.inputs[2])
        links.new(mix.outputs[0], emit.inputs["Color"])
    return m


def project_views(obj, views, *, min_cos=0.25, fallback=(0.5, 0.02, 0.45)):
    """Replace materials on a disposable high mesh. One orthographic source per face.
    Check frame bounds at all corners and visibility at the centroid on this object.
    """
    parts["_private"](obj)
    if not views or not 0 < min_cos <= 1 or obj.modifiers:
        raise ValueError("Need calibrated views, 0 < min_cos <= 1 and an applied high mesh")
    cameras = [_camera(v) for v in views]
    tree, points, _ = parts["world_surface"](obj)
    normals = obj.matrix_world.to_3x3().inverted().transposed()
    eps = max(max(obj.dimensions) * 1e-5, 1e-8)
    mesh = obj.data
    layer = mesh.uv_layers.new(name="Reference", do_init=False)
    mesh.materials.clear()
    mesh.materials.append(_emission("Uncovered", layer.name, fallback=fallback))
    for i, (image, *_) in enumerate(cameras):
        mesh.materials.append(_emission(f"View {i + 1}", layer.name, image, fallback))
    counts = [0] * (len(views) + 1)
    areas = [0.0] * len(counts)
    for face in mesh.polygons:
        center = obj.matrix_world @ face.center
        normal = (normals @ face.normal).normalized()
        best, selected, uvs = min_cos, 0, None
        for j, (_, origin, sight, dx, dy) in enumerate(cameras, 1):
            cosine = normal.dot(sight)
            distance = (origin - center).dot(sight)
            if cosine < best or distance <= eps:
                continue
            coords = [points[i] - origin for i in face.vertices]
            uv = [(0.5 + p.dot(dx), 0.5 + p.dot(dy)) for p in coords]
            if any(min(pair) < 0 or max(pair) > 1 for pair in uv):
                continue
            if tree.ray_cast(center + sight * eps, sight, distance - eps)[0] is not None:
                continue
            selected, uvs, best = j, uv, cosine
        face.material_index = selected
        counts[selected] += 1
        areas[selected] += face.area
        if uvs:
            for index, uv in zip(face.loop_indices, uvs):
                layer.data[index].uv = uv
    mesh.update()
    return dict(
        uncovered_faces=counts[0], per_view_faces=counts[1:], uncovered_area_fraction=areas[0] / sum(areas)
    )


def point_emission(obj, values, name):
    """Drive an emission bake with one linear RGB triplet per vertex, in mesh order."""
    parts["_private"](obj)
    n = len(obj.data.vertices)
    rgb = np.asarray(values, dtype=np.float32)
    if rgb.shape != (n, 3) or not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
        raise ValueError("Expected finite linear RGB in [0,1] per vertex")
    colors = obj.data.color_attributes.new(name=name, type="FLOAT_COLOR", domain="POINT")
    rgba = np.ones((n, 4), dtype=np.float32)
    rgba[:, :3] = rgb
    colors.data.foreach_set("color", rgba.ravel())
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = colors.name
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    links.new(attr.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    assign(obj, mat)
    return mat


def bake(high, low, outfile, *, kind="NORMAL", size=1024, cage, distance, margin=8, data_map=False):
    """Bake one pair with Cycles using the active UV of a one-material low mesh.
    Leaves an unconnected image datablock and a PNG. Keeps the source graph intact.
    """
    dest = Path(outfile).resolve()
    if dest.exists() or dest.suffix.lower() != ".png":
        raise ValueError("Use a new PNG output")
    if (
        high == low
        or len(low.data.materials) != 1
        or low.active_material is None
        or not low.data.uv_layers.active
        or not low.active_material.node_tree
        or high.hide_render
        or low.hide_render
        or high.hide_get()
        or low.hide_get()
    ):
        raise ValueError(
            "Need visible separate meshes and one node material plus active UV on the low mesh"
        )
    if (
        kind not in {"NORMAL", "EMIT", "AO", "DIFFUSE"}
        or cage < 0
        or distance <= 0
        or not 16 <= size <= 8192
        or not 0 <= margin < size // 2
    ):
        raise ValueError("Invalid bake type, dimensions, margin or ray settings")
    check_atlas(low)
    scene = bpy.context.scene
    original = scene.render.engine, scene.cycles.samples
    previous, active = list(bpy.context.selected_objects), bpy.context.view_layer.objects.active
    nodes = low.active_material.node_tree.nodes
    was_active = nodes.active
    image = bpy.data.images.new(
        dest.stem, width=size, height=size, alpha=False, is_data=data_map or kind in {"NORMAL", "AO"}
    )
    node = nodes.new("ShaderNodeTexImage")
    node.image = image
    nodes.active = node
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 8 if kind == "AO" else 1
        parts["select_only"](low, [high])
        opts = dict(
            type=kind,
            target="IMAGE_TEXTURES",
            margin=margin,
            use_clear=True,
            use_selected_to_active=True,
            use_cage=False,
            cage_extrusion=cage,
            max_ray_distance=distance,
            normal_space="TANGENT",
            uv_layer=low.data.uv_layers.active.name,
        )
        if kind == "DIFFUSE":
            opts["pass_filter"] = {"COLOR"}
        if "FINISHED" not in bpy.ops.object.bake(**opts):
            raise RuntimeError(f"Blender failed to bake {kind}")
        image.filepath_raw = str(dest)
        image.file_format = "PNG"
        image.save()
        return image
    finally:
        nodes.remove(node)
        nodes.active = was_active
        scene.render.engine, scene.cycles.samples = original
        bpy.ops.object.select_all(action="DESELECT")
        for obj in previous:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = active
