"""Render a consistent, disposable multi-angle studio for explicit mesh objects.
Run only in a fresh background Blender process. Does not save the studio to the blend.
"""

import argparse
from contextlib import closing, contextmanager, ExitStack
import json
import math
from numbers import Real
from pathlib import Path
import runpy
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def world_points(obj, deps):
    current = obj.evaluated_get(deps)
    mesh = current.data
    xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz)
    mat = np.array(current.matrix_world)
    pts = xyz.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
    if not len(pts) or not np.isfinite(pts).all() or not mesh.polygons:
        raise ValueError(f"Empty or invalid evaluated mesh on {obj.name}")
    return pts


def bounds(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    boxes = []
    for obj in objects:
        if obj.type == "MESH":
            pts = world_points(obj, deps)
            boxes.append((pts.min(axis=0), pts.max(axis=0)))
    if not boxes:
        raise ValueError("No mesh objects")
    return np.array([np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)])


MODES = ("shaded", "clay", "cage", "wire", "curvature", "stripes")
DEFAULT_KEY_ELEVATION = math.degrees(math.atan(.75))  # Original sun direction had Z=.75 at unit radius.
CURVATURE = runpy.run_path(str(Path(__file__).with_name("curvature.py")))
MOTION = runpy.run_path(str(Path(__file__).with_name("inspect_motion.py")))


def _renders_toon(tree):
    """Walk live links upstream from the EEVEE output, including nested group instances."""
    output = tree.get_output_node("EEVEE") if tree else None
    if not output or output.mute:
        return False
    pending = [(socket, ()) for socket in output.inputs]
    seen = set()
    while pending:
        socket, groups = pending.pop()
        if not socket.enabled or not socket.is_linked or (socket, groups) in seen:
            continue
        seen.add((socket, groups))
        for link in socket.links:
            node, source = link.from_node, link.from_socket
            if not link.is_valid or link.is_muted or not source.enabled:
                continue
            if node.mute:
                # Blender bypasses a muted node using only its internal pass-through links.
                pending.extend((link.from_socket, groups) for link in node.internal_links if link.to_socket == source)
            elif node.bl_idname == "ShaderNodeShaderToRGB":
                return True
            elif node.type == "GROUP":
                if not node.node_tree or node in groups:
                    continue
                end = next((n for n in node.node_tree.nodes
                            if n.type == "GROUP_OUTPUT" and n.is_active_output), None)
                if end:
                    pending.extend((s, groups + (node,)) for s in end.inputs
                                   if s.identifier == source.identifier)
            elif node.type == "GROUP_INPUT" and groups:
                # The same group can be instanced with different external connections.
                pending.extend((s, groups[:-1]) for s in groups[-1].inputs
                               if s.identifier == source.identifier)
            else:
                pending.extend((s, groups) for s in node.inputs)
    return False


def _materials(current):
    """Resolve object overrides before the evaluated mesh's own material slots."""
    slots = current.material_slots
    return [slots[i].material if i < len(slots) and slots[i].link == "OBJECT" else mat
            for i, mat in enumerate(current.data.materials)]


def _assigned_slots(mesh):
    if len(mesh.materials) <= 1:
        return (0,) if mesh.materials and mesh.polygons else ()
    indices = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("material_index", indices)
    return np.unique(indices)


def _toon_material(objects):
    """Return the first connected toon material assigned to an evaluated face."""
    deps = bpy.context.evaluated_depsgraph_get()
    checked = set()
    for obj in objects:
        current = obj.evaluated_get(deps)
        materials = _materials(current)
        for index in _assigned_slots(current.data):
            mat = materials[min(index, len(materials) - 1)]
            if mat is not None and mat not in checked:
                if _renders_toon(mat.node_tree):
                    return mat.name
                checked.add(mat)
    return None


def _flat_material(name, color, *, emit=False):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1) if emit else (*color, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    if emit:
        bsdf.inputs["Specular IOR Level"].default_value = 0
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = 1
    return mat


# Preserve pose deformers, but never label generated edges (even bevels) as editable.
_GENERATORS = {
    "ARRAY", "BEVEL", "BOOLEAN", "BUILD", "DECIMATE", "EDGE_SPLIT", "EXPLODE", "FLUID",
    "MASK", "MESH_SEQUENCE_CACHE", "MESH_TO_VOLUME", "MIRROR", "MULTIRES", "NODES",
    "OCEAN", "PARTICLE_INSTANCE", "REMESH", "SCREW", "SKIN", "SOLIDIFY", "SUBSURF",
    "TRIANGULATE", "VOLUME_TO_MESH", "WELD", "WIREFRAME",
}


def _point_deformer(mod):
    """Follow the output geometry only. A sampled panel may have its own generators."""
    if mod.type != "NODES" or not mod.node_group:
        return False
    active = next((n for n in mod.node_group.nodes
                   if n.type == "GROUP_OUTPUT" and n.is_active_output), None)
    if not active:
        return False
    socket = next((s for s in active.inputs if s.type == "GEOMETRY"), None)
    visited = set()
    while socket and len(socket.links) == 1:
        link = socket.links[0]
        node = link.from_node
        if node in visited or link.is_muted:
            return False
        visited.add(node)
        if node.type == "GROUP_INPUT":
            return link.from_socket.type == "GEOMETRY"
        if node.type == "REROUTE":
            socket = node.inputs[0]
        elif node.bl_idname in {"GeometryNodeSetPosition", "GeometryNodeStoreNamedAttribute",
                                "GeometryNodeCaptureAttribute"}:
            socket = node.inputs.get("Geometry")
        else:
            return False
    return False


def _outline_shell(obj, mod):
    """Only suppress an inverted hull if its offset selects separate, culled materials."""
    if not (mod.type == "SOLIDIFY" and mod.use_flip_normals and mod.material_offset):
        return False
    slots = _materials(obj)
    used = _assigned_slots(obj.data)
    for index in used:
        src = min(index, len(slots) - 1)
        dest = min(max(src + mod.material_offset, 0), len(slots) - 1)
        mat = slots[dest]
        if not mat or mat == slots[src] or not mat.use_backface_culling:
            return False
    return len(used) > 0


@contextmanager
def _study_modifiers(objects, stage):
    """Use render settings for framing, clay or the posed control cage, then restore the stack."""
    # A trim-only collection can still sample a panel with render-only thickness
    # or subdivision. Evaluate that dependency without including it in the shot.
    stages = dict.fromkeys(objects, stage)
    if stage != "cage":  # Attached cages run inside a render-stage context.
        for obj in objects:
            for mod in obj.modifiers:
                if not mod.show_render or not _point_deformer(mod):
                    continue
                for node in mod.node_group.nodes:
                    if node.bl_idname == "GeometryNodeObjectInfo":
                        socket = node.inputs["Object"]
                        if not socket.is_linked and socket.default_value is not None:
                            stages.setdefault(socket.default_value, "render")
    with ExitStack() as restore:
        restore.callback(bpy.context.view_layer.update)

        def put(mod, name, value):
            old = getattr(mod, name)
            if value != old:
                restore.callback(setattr, mod, name, old)
                setattr(mod, name, value)

        for obj, mode in stages.items():
            for mod in obj.modifiers:
                generated = mode == "cage" and mod.type in _GENERATORS and not _point_deformer(mod)
                show = mod.show_render and not generated
                if show and mod.type in {"SUBSURF", "MULTIRES"}:
                    put(mod, "levels", mod.render_levels)
                if show and mode == "clay" and _outline_shell(obj, mod):
                    show = False
                put(mod, "show_viewport", show)
        bpy.context.view_layer.update()
        yield bpy.context.evaluated_depsgraph_get()


def _study_meshes(objects, cage):
    # A cage can read another object's *finished* surface. Evaluate each such
    # cage first, with all other panels still at their render settings.
    if not cage:
        with _study_modifiers(objects, "clay") as deps:
            for obj in objects:
                yield obj, deps
        return
    attached = [o for o in objects if any(_point_deformer(m) for m in o.modifiers)]
    if attached:
        with _study_modifiers(objects, "render"):
            for obj in attached:
                with _study_modifiers([obj], "cage") as deps:
                    yield obj, deps
    rest = [o for o in objects if o not in attached]
    if rest:
        with _study_modifiers(rest, "cage") as deps:
            for obj in rest:
                yield obj, deps


def _snapshot(objects, clay, hidden, cage, resources):
    """Freeze the posed surfaces in world space. Never edit the original materials or normals."""
    copies = []
    with closing(_study_meshes(objects, cage)) as meshes:
        for obj, deps in meshes:
            current = obj.evaluated_get(deps)
            matrix = current.matrix_world.copy()
            drop = {i for i, mat in enumerate(_materials(current)) if mat and mat.name in hidden}
            mesh = bpy.data.meshes.new_from_object(current, depsgraph=deps)
            resources.callback(bpy.data.meshes.remove, mesh)
            if drop:
                bm = bmesh.new()
                try:
                    bm.from_mesh(mesh)
                    faces = [f for f in bm.faces if f.material_index in drop]
                    bmesh.ops.delete(bm, geom=faces, context="FACES")
                    bm.to_mesh(mesh)
                finally:
                    bm.free()
            if not mesh.polygons:
                continue
            normals = mesh.attributes.get("custom_normal")
            if normals is not None:
                mesh.attributes.remove(normals)
            mesh.materials.clear()
            mesh.materials.append(clay)
            mesh.polygons.foreach_set("material_index", np.zeros(len(mesh.polygons), dtype=np.int32))
            mesh.transform(matrix)
            if matrix.determinant() < 0:
                mesh.flip_normals()
            copy = bpy.data.objects.new(f"Clay {obj.name}", mesh)
            resources.callback(bpy.data.objects.remove, copy)
            copy["study_source"] = obj.name
            bpy.context.scene.collection.objects.link(copy)
            copy.hide_render = True
            copies.append(copy)
    if not copies:
        raise ValueError("No surface left for this review pass. Check the cage and hidden materials")
    return copies


def _map_material(layer, resources):
    """Emit the diagnostic palette directly, independent of lamps and normals."""
    mat = bpy.data.materials.new("Study " + layer)
    resources.callback(bpy.data.materials.remove, mat)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    color = tree.nodes.new("ShaderNodeVertexColor")
    color.layer_name = layer
    emit = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(color.outputs["Color"], emit.inputs["Color"])
    tree.links.new(emit.outputs[0], output.inputs["Surface"])
    return mat


@contextmanager
def _map_display(objects, material, floor):
    """Pin map colors even when another pass uses a graded scene or AgX."""
    scene = bpy.context.scene
    with ExitStack() as restore:
        def put(owner, key, value):
            restore.callback(setattr, owner, key, getattr(owner, key))
            setattr(owner, key, value)

        for obj in objects:
            slots = obj.data.materials
            restore.callback(slots.__setitem__, 0, slots[0])
            slots[0] = material
        if floor is not None:
            put(floor, "hide_render", True)
        put(bpy.context.view_layer, "material_override", None)
        put(scene.render, "film_transparent", True)
        put(scene.render, "dither_intensity", 0.)
        put(scene.render.image_settings, "color_management", "FOLLOW_SCENE")
        put(scene.cycles, "use_denoising", False)
        put(scene.display_settings, "display_device", "sRGB")
        view = scene.view_settings
        put(view, "look", "None")
        put(view, "view_transform", "Standard")
        put(view, "exposure", 0.)
        put(view, "gamma", 1.)
        put(view, "use_curve_mapping", False)
        put(view, "use_white_balance", False)
        yield



def _stripe_material(phase, resources):
    """Reflection stripes in a fixed world direction. Rotate the reflection environment by phase."""
    mat = bpy.data.materials.new("Study reflection stripes")
    resources.callback(bpy.data.materials.remove, mat)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new
    geom = tree.nodes.new("ShaderNodeNewGeometry")
    reflection = tree.nodes.new("ShaderNodeVectorMath")
    reflection.operation = "REFLECT"
    link(geom.outputs["Incoming"], reflection.inputs[0])
    link(geom.outputs["Normal"], reflection.inputs[1])
    slope = tree.nodes.new("ShaderNodeVectorMath")
    slope.operation = 'DOT_PRODUCT'
    slope.inputs[1].default_value = (0.72, 0.48, 0.5)
    link(reflection.outputs["Vector"], slope.inputs[0])
    angle = tree.nodes.new("ShaderNodeMath")
    angle.operation = 'MULTIPLY_ADD'
    angle.inputs[1].default_value = math.tau*4
    angle.inputs[2].default_value = math.radians(phase)
    link(slope.outputs["Value"], angle.inputs[0])
    wave = tree.nodes.new("ShaderNodeMath")
    wave.operation = 'SINE'
    link(angle.outputs[0], wave.inputs[0])
    band = tree.nodes.new("ShaderNodeValToRGB")
    band.color_ramp.elements[0].color = (.012, .018, .025, 1.)
    band.color_ramp.elements[0].position = .38
    band.color_ramp.elements[1].position = .86
    link(wave.outputs[0], band.inputs[0])
    emit = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    link(band.outputs["Color"], emit.inputs["Color"])
    link(emit.outputs[0], output.inputs["Surface"])
    return mat


class _ClayStages:
    """Reuse snapshots across angles, then free the meshes and curves at each frame change."""

    def __init__(self, objects, hidden, curvature_limit=None, floor=None, *,
                 variation_limit=None, compare_seams=False, stripe_phase=0.):
        self.variation, self.compare, self.phase = variation_limit, compare_seams, stripe_phase
        self.objects, self.hidden = objects, hidden
        self.limit, self.floor = curvature_limit, floor
        self.maps, self.reports = {}, []
        self.trace = runpy.run_path(str(Path(__file__).with_name("mesh_review.py")))["edge_overlay"]
        self.clay = _flat_material("Preview clay", (0.5, 0.5, 0.5))
        self.ink = _flat_material("Preview edges", (0.004, 0.008, 0.016), emit=True)
        self.surfaces, self.edges = {}, {}
        self.resources = ExitStack()

    def clear(self):
        self.resources.close()
        self.surfaces.clear()
        self.edges.clear()
        self.maps.clear()

    def close(self):
        self.clear()
        bpy.data.materials.remove(self.clay)
        bpy.data.materials.remove(self.ink)

    def _measure(self, surfaces, frame):
        time = MOTION["sample_time"](bpy.context.scene, frame)
        base = CURVATURE["PASSES"] + (("variation",) if self.variation is not None else ())
        sets = {}
        for suffix in (("", "-continuous") if self.compare else ("",)):
            names = sets[suffix] = []
            for mode in base:
                name = "Study " + mode + suffix
                while any(name in obj.data.attributes for obj in surfaces):
                    name += "_"
                names.append(name)
                self.maps[mode+suffix] = _map_material(name, self.resources)
        for obj in surfaces:
            mesh = obj.data
            for suffix, names in sets.items():
                fields = CURVATURE["from_mesh"](mesh, respect_uv_seams=not suffix,
                                                with_variation=self.variation is not None)
                masked = CURVATURE["paint"](mesh, fields, names, self.limit, variation_limit=self.variation)
                report = CURVATURE["summary"](fields, self.limit, self.variation)
                report.update(time, object=obj["study_source"], faces=len(mesh.polygons),
                              masked_faces=masked, respect_uv_seams=not suffix)
                if self.variation is not None:
                    report["variation"]["masked_faces"] = int((~CURVATURE["visible_faces"](
                        mesh, fields, "variation")).sum())
                if not suffix:
                    baseline = fields
                else:
                    report["coverage_change"] = CURVATURE["compare_fit"](mesh, baseline, fields)
                self.reports.append(report)
                if masked == len(mesh.polygons):
                    print(f"WARNING No supported curvature faces on {obj['study_source']!r} at frame {time['frame']}")

    @contextmanager
    def show(self, mode, radius, frame=None):
        cage = mode == "cage"
        if cage not in self.surfaces:
            self.surfaces[cage] = _snapshot(self.objects, self.clay, self.hidden, cage, self.resources)
        visible = list(self.surfaces[cage])
        if mode == "stripes" and mode not in self.maps:
            self.maps[mode] = _stripe_material(self.phase, self.resources)
        if (mode.startswith("curvature-") or mode.startswith("variation")) and mode not in self.maps:
            self._measure(visible, frame)
        if mode in {"wire", "cage"}:
            if cage not in self.edges:
                edge = self.trace(visible, bpy.context.scene.collection, radius, self.ink)
                self.resources.callback(bpy.data.curves.remove, edge.data)
                self.resources.callback(bpy.data.objects.remove, edge)
                edge.hide_render = True
                self.edges[cage] = edge
            self.edges[cage].data.bevel_depth = radius
            visible.append(self.edges[cage])
        render = bpy.context.scene.render
        with ExitStack() as restore:
            restore.callback(setattr, render, "use_freestyle", render.use_freestyle)
            render.use_freestyle = False
            if mode in self.maps:
                restore.enter_context(_map_display(visible, self.maps[mode], self.floor))
            for objects, hide in ((self.objects, True), (visible, False)):
                for obj in objects:
                    restore.callback(setattr, obj, "hide_render", obj.hide_render)
                    obj.hide_render = hide
            yield


def _uv_settings(obj, uv_map, uv_tiles):
    if uv_map is None:
        uv_map = next((layer.name for layer in obj.data.uv_layers if layer.active_render), None)
    if not uv_map or uv_map not in obj.data.uv_layers or not obj.data.polygons:
        raise ValueError(f"Need faces and UV map {uv_map or '(render)'} on {obj.name}")
    uv_tiles = 16 if uv_tiles is None else uv_tiles
    if not math.isfinite(uv_tiles) or uv_tiles <= 0:
        raise ValueError("UV checker scale must be finite and positive")
    return uv_map, uv_tiles


def _framing(path):
    """Load the wide-camera setup emitted by an earlier preview."""
    with Path(path).open(encoding="utf-8") as f:
        data = json.load(f)
    try:
        ok = (data["version"] == 1 and len(data["center"]) == 3 and data["angles"]
              and all(math.isfinite(v) for v in (*data["center"], *data["angles"], data["elevation"],
                                                  data["span"], data["width"], data["floor_z"]))
              and data["width"] > 0 and data["span"] > 0 and -90 < data["elevation"] < 90
              and type(data["resolution"]) is int and data["resolution"] >= 64)
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise ValueError(f"Invalid preview framing file: {path}")
    return data


def preview(objects, dest, *, angles=None, elevation=None, frames=None, resolution=None, samples=12,
            detail=None, detail_width=None, numbered=False, uv_check=None, uv_map=None, uv_tiles=None,
            modes=("shaded",), engine=None, lights=None, key_angle=None, key_elevation=None,
            view_transform=None, clay_hide=(),
            curvature_limit=None, match=None, save_framing=None, variation_limit=None,
            compare_seams=False, stripe_phase=0., verbose=False):
    """Return matching PNG paths for poses, close-ups, clay, edges, curvature and UV checks.

    The first wide view uses dest verbatim unless numbering the entire sequence.
    Curvature adds two signed maps, their fit check and one separate JSON report per run.
    Unset engine, lights and view transform follow the materials: EEVEE, one white key and
    Standard for lighting converted to color, otherwise Cycles, three area lights and AgX.
    Pass save_framing as a new JSON path and reuse it as match for a repeatable wide
    camera, studio scale and floor. Detail targets and pose times are independent.
    key_angle and key_elevation set the world-space direction toward the sun in degrees.
    Override either axis on a matched run without moving the camera or changing the other axis.
    """
    if not bpy.app.background:
        raise RuntimeError("This disposable studio is for a background process only")
    scene = bpy.context.scene
    dest = Path(dest)
    if save_framing is not None:
        save_framing = Path(save_framing)
        if save_framing.exists():
            raise FileExistsError(save_framing)
    locked = _framing(match) if match is not None else {}
    angles = tuple(angles if angles is not None else locked.get("angles", (25.6,)))
    if elevation is None:
        elevation = locked.get("elevation", 17.5)
    if resolution is None:
        resolution = locked.get("resolution", 768)
    if key_angle is not None or key_elevation is not None:
        if lights not in (None, "key"):
            raise ValueError("Key angle and elevation require key lights")
        lights = "key"
    if locked:
        if angles != tuple(locked["angles"]) or elevation != locked["elevation"] or resolution != locked["resolution"]:
            raise ValueError("Use the original angles, elevation and resolution with --match")
        engine = engine or locked.get("engine")
        lights = lights or locked.get("lights")
        if lights == "key":
            if key_angle is None:
                key_angle = locked.get("key_angle")
            if key_elevation is None:
                key_elevation = locked.get("key_elevation")
        view_transform = view_transform or locked.get("view_transform")
    if (detail is None) != (detail_width is None):
        raise ValueError("Supply both a detail object and a width in world units")
    if detail is not None:
        if not math.isfinite(detail_width) or detail_width <= 0:
            raise ValueError("Detail width must be finite and positive")
        bpy.context.view_layer.update()  # Include markers just linked by a study script.
        if bpy.context.view_layer.objects.get(detail.name) != detail:
            raise ValueError("Use a detail object in the active view layer")
    modes = tuple(modes)
    if not modes or len(set(modes)) != len(modes) or not set(modes) <= set(MODES):
        raise ValueError(f"Choose distinct modes from {', '.join(MODES)}")
    report = None
    if "curvature" in modes:
        if curvature_limit is None:
            curvature_limit = CURVATURE["DEFAULT_LIMIT"]
        if not math.isfinite(curvature_limit) or curvature_limit <= 0:
            raise ValueError("Curvature limit must be finite and positive in inverse Blender units")
        report = dest.with_name(f"{dest.stem}-curvature.json")
        if report.exists():
            raise FileExistsError(report)
        heat_modes = CURVATURE["PASSES"]
        if variation_limit is not None:
            if not math.isfinite(variation_limit) or variation_limit <= 0:
                raise ValueError("Choose a finite positive variation limit in inverse BU squared")
            heat_modes += ("variation",)
        if compare_seams:
            heat_modes += tuple(m + "-continuous" for m in heat_modes)
        modes = tuple(p for m in modes for p in (heat_modes if m == "curvature" else (m,)))
    elif curvature_limit is not None or variation_limit is not None or compare_seams:
        raise ValueError("Choose curvature in --modes before setting its options")
    if not math.isfinite(stripe_phase) or (stripe_phase and "stripes" not in modes):
        raise ValueError("Choose stripes and a finite phase in degrees")
    if engine not in {None, "cycles", "eevee"} or lights not in {None, "studio", "key", "scene"}:
        raise ValueError("Use the cycles or eevee engine and studio, key or scene lights")
    if key_angle is not None and (not isinstance(key_angle, Real) or not math.isfinite(key_angle)):
        raise ValueError("Key light angle must be finite")
    if key_elevation is not None and (not isinstance(key_elevation, Real) or not -90 <= key_elevation <= 90):
        raise ValueError("Key light elevation must be between -90 and 90 degrees")
    if frames is None:
        frames = [scene.frame_current + scene.frame_subframe]
    frames = [MOTION["frame_time"](scene, f) for f in frames]
    targets = [(frame, angle) for frame in frames for angle in angles]
    if (
        dest.suffix.lower() != ".png"
        or not targets
        or resolution < 64
        or samples < 1
        or not -90 < elevation < 90
        or not all(math.isfinite(a) for a in angles)
    ):
        raise ValueError("Supply PNG output, valid views and a positive resolution and sample count")
    digits = max(2, len(str(len(targets)))) if numbered else 2
    paths = [
        dest.with_name(f"{dest.stem}-{i:0{digits}d}-f{f}-az{a:g}.png")
        for i, (f, a) in enumerate(targets, start=1)
    ]
    if not numbered:
        paths[0] = dest
    close = [p.with_name(f"{p.stem}-detail.png") for p in paths] if detail is not None else []
    chosen = sorted({o for o in objects if o.type == "MESH"}, key=lambda o: o.name)
    checks = {}
    if uv_check is not None:
        bpy.context.view_layer.update()
        if uv_check not in chosen or bpy.context.view_layer.objects.get(uv_check.name) != uv_check:
            raise ValueError("Choose a UV check mesh in the preview collection and active view layer")
        uv_map, uv_tiles = _uv_settings(uv_check, uv_map, uv_tiles)
        checker = runpy.run_path(str(Path(__file__).with_name("surface_tools.py")))["uv_checker"]
        checks = {p: p.with_name(f"{p.stem}-uv.png") for p in paths + close}
    elif uv_map is not None or uv_tiles is not None:
        raise ValueError("Choose a UV check mesh before specifying its map or checker scale")
    studies = {p: {m: p.with_name(f"{p.stem}-{m}.png") for m in modes if m != "shaded"}
               for p in paths + close}
    shaded = paths + close if "shaded" in modes else []
    for path in shaded + list(checks.values()) + [p for group in studies.values() for p in group.values()]:
        if path.exists():
            raise FileExistsError(path)
    unknown = set(clay_hide) - {m.name for m in bpy.data.materials}
    if unknown:
        raise ValueError(f"No material named {', '.join(sorted(unknown))}")
    # Use one studio for the sequence, even when later poses change material assignments.
    boxes, toon, uv_toon = [], None, None
    with _study_modifiers(chosen, "render"):
        for frame in frames:
            MOTION["set_time"](scene, frame)
            boxes.append(bounds(chosen))
            toon = toon or _toon_material(chosen)
            # Diagnostic passes replace all source materials. A UV checker replaces only its target.
            if toon and engine == "cycles" and checks and not shaded and not uv_toon:
                uv_toon = _toon_material(o for o in chosen if o != uv_check)
    engine = engine or ("eevee" if toon else "cycles")
    lights = lights or ("key" if toon else "studio")
    view_transform = view_transform or ("Standard" if toon else "AgX")
    if lights == "key":
        key_angle = -35. if key_angle is None else float(key_angle)
        key_elevation = DEFAULT_KEY_ELEVATION if key_elevation is None else float(key_elevation)
    if lights == "scene" and scene.world is None and not any(
            o.type == "LIGHT" and not o.hide_render for o in scene.objects):
        raise ValueError("The scene has no world or visible lights to use")
    transform = scene.view_settings.view_transform if view_transform == "scene" else view_transform
    print(f"Engine {engine}, {lights} lights, {transform} view transform"
          + (f", toon shading in {toon!r}" if toon else ""))
    rendered_toon = toon if shaded else uv_toon
    if rendered_toon and engine == "cycles":
        print(f"WARNING Cycles cannot evaluate Shader to RGB in {rendered_toon!r}. Expect flat, wrong color")
    subjects = set(chosen)
    for o in scene.objects:
        if lights == "scene" and o.type in {"LIGHT", "LIGHT_PROBE"}:
            continue
        if o.type not in {"ARMATURE", "EMPTY"}:
            o.hide_render = o not in subjects
        elif o.instance_type != "NONE":
            o.hide_render = True
    # The shaded subject sets framing for all passes, even when the raw cage extends farther.
    low, high = np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)
    center = Vector(locked.get("center", (low + high) / 2))
    span = locked.get("span", float(max(high - low)))
    floor_z = locked.get("floor_z", float(low[2] - span * .001))
    if span <= 0:
        raise ValueError("Empty subject bounds")
    if lights != "scene":
        scene.world = bpy.data.worlds.new("Preview world")
        if lights == "studio":
            scene.world.color = (0.14, 0.17, 0.22)
    if engine == "eevee":
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = samples
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = scene.render.use_sequencer = scene.render.use_compositing = False
    if numbered or detail is not None or checks or modes != ("shaded",) or any(f % 1 for f in frames):
        scene.render.use_motion_blur = False
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    if view_transform != "scene":
        scene.view_settings.view_transform = view_transform
        if toon or view_transform != "AgX":
            scene.view_settings.look = "None"
        scene.view_settings.exposure, scene.view_settings.gamma = 0, 1
    bpy.ops.object.camera_add(location=center)
    cam = scene.camera = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.clip_start = span * 0.001
    cam.data.clip_end = span * 20
    corners = [
        Vector((x, y, z)) - center
        for x in (low[0], high[0])
        for y in (low[1], high[1])
        for z in (low[2], high[2])
    ]

    def point(angle):
        az = math.radians(angle)
        offset = Vector((math.sin(az), -math.cos(az), math.tan(math.radians(elevation)))).normalized()
        cam.location = center + offset * span * 4.5
        q = (-offset).to_track_quat("-Z", "Y")
        cam.rotation_euler = q.to_euler()
        return 2 * max(abs((q.inverted() @ v)[axis]) for v in corners for axis in (0, 1))

    required = max(point(angle) for angle in angles)
    cam.data.ortho_scale = locked.get("width", 1.19 * required)
    if locked and required > cam.data.ortho_scale:
        print("WARNING Subject bounds may clip in the locked view. Widen both studies together.")
    ground = None
    if lights != "scene" and elevation >= 0 and (key_elevation is None or key_elevation >= 0):
        bpy.ops.mesh.primitive_plane_add(size=span * 200, location=(center.x, center.y, floor_z))
        ground = bpy.context.object
        groundmat = bpy.data.materials.new("Studio floor")
        if groundmat.node_tree is None:
            groundmat.use_nodes = True
        bsdf = next(n for n in groundmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.115, 0.14, 0.175, 1)
        bsdf.inputs["Roughness"].default_value = 0.82
        ground.data.materials.append(groundmat)
    if lights == "key":
        # One white source keeps a cel ramp to a single terminator and its colors untinted.
        az, alt = math.radians(key_angle), math.radians(key_elevation)
        aim = Vector((math.sin(az) * math.cos(alt), -math.cos(az) * math.cos(alt), math.sin(alt)))
        bpy.ops.object.light_add(type="SUN", location=center + aim * span)
        lamp = bpy.context.object
        lamp.rotation_euler = aim.to_track_quat("Z", "Y").to_euler()
        lamp.data.energy = 3
    for offset, power, width, tint in [
        ((-1.35, -1.8, 2), 91, 1.5, (1, 0.92, 0.82)),
        ((1.65, -0.75, 1), 52, 1.25, (0.75, 0.9, 1)),
        ((0.1, 1.5, 1.9), 116, 1.25, (1, 0.92, 0.79)),
    ] if lights == "studio" else []:
        bpy.ops.object.light_add(type="AREA", location=center + Vector(offset) * span)
        lamp = bpy.context.object
        lamp.rotation_euler = (center - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp.data.energy = power * span**2
        lamp.data.shape = "DISK"
        lamp.data.size = width * span
        lamp.data.color = tint

    outputs = []
    stages = (_ClayStages(chosen, set(clay_hide), curvature_limit, ground,
                          variation_limit=variation_limit, compare_seams=compare_seams,
                          stripe_phase=stripe_phase) if modes != ("shaded",) else None)

    def render(path):
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"Render did not write {path}")
        outputs.append(path)

    def render_view(path):
        first = len(outputs)
        if "shaded" in modes:
            render(path)
        if checks:
            with checker(uv_check, uv_name=uv_map, tiles=uv_tiles):
                render(checks[path])
        for mode, study in studies[path].items():
            with stages.show(mode, 0.55 * cam.data.ortho_scale / resolution, posed):
                render(study)
        return outputs[first]

    wide, posed = cam.data.ortho_scale, None
    try:
        for i, ((frame, angle), path) in enumerate(zip(targets, paths)):
            if stages is not None and frame != posed:
                stages.clear()
            posed = frame
            MOTION["set_time"](scene, frame)
            scene.camera = cam
            point(angle)
            cam.data.ortho_scale = wide
            first = render_view(path)
            if verbose or i == 0:
                print(f"Frame {frame}, azimuth {angle:g}, elevation {elevation:g}: {first}")
            if detail is not None:
                deps = bpy.context.evaluated_depsgraph_get()
                anchor = detail.evaluated_get(deps).matrix_world.translation
                if not all(math.isfinite(v) for v in anchor):
                    raise ValueError(f"Invalid detail position at frame {frame}")
                # Pan in the image plane, preserving orientation, depth clipping and lighting.
                axis = cam.rotation_euler.to_matrix().col[2]
                delta = anchor - center
                cam.location += delta - axis * delta.dot(axis)
                cam.data.ortho_scale = detail_width
                first = render_view(close[i])
                if verbose or i == 0:
                    print(f"Detail at {detail.name}, width {detail_width:g}: {first}")
    finally:
        if stages is not None:
            stages.close()
    if report is not None:
        data = CURVATURE["legend"](curvature_limit, variation_limit)
        data.update(samples=stages.reports, angles=angles, elevation=elevation,
                    scene_scale_length=scene.unit_settings.scale_length)
        with report.open("x", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        print(f"Curvature range ±{curvature_limit:g} per BU, fit and coverage in {report}")
        # Count the default reading once. The seam comparison repeats the same surfaces.
        standard = [s for s in stages.reports if s["respect_uv_seams"]]
        limits = ["k_max", "k_min"] + (["variation"] if variation_limit is not None else [])
        counts = {key: sum(s[key]["clipped"] for s in standard) for key in limits}
        if any(counts.values()):
            counts_text = ", ".join(f"{key} {n}" for key, n in counts.items())
            print(f"Clipped vertex samples ({counts_text}). If the patch saturates, widen the "
                  "corresponding limit for all versions.")
        if compare_seams:
            changes = [s["coverage_change"] for s in stages.reports if not s["respect_uv_seams"]]
            gained, lost = (sum(r[k] for r in changes) for k in ("gained", "lost"))
            print(f"Ignoring marked UV seams · reliable face samples gained {gained}, lost {lost}")
    if save_framing is not None:
        setup = dict(version=1, center=list(center), span=span, floor_z=floor_z, width=wide,
                     angles=angles, elevation=elevation, resolution=resolution, engine=engine,
                     lights=lights, key_angle=key_angle, key_elevation=key_elevation, view_transform=view_transform)
        with save_framing.open("x", encoding="utf-8") as f:
            json.dump(setup, f, indent=2, allow_nan=False)
    print(f"Wrote {len(outputs)} images in {dest.parent}")
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--match", type=Path, help="Reuse a previous run's framing.json for the wide views")
    parser.add_argument("--angles", nargs="+", type=float)
    parser.add_argument("--elevation", type=float,
                        help="Degrees above horizontal. Negative angles omit the studio floor")
    schedule = parser.add_mutually_exclusive_group()
    schedule.add_argument("--frames", nargs="+", type=float, help="Pose times, including subframes")
    schedule.add_argument("--range", type=float, nargs="+", metavar="TIME",
                          help="START END [STEP]. Includes both endpoints. Default step 1")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--detail", help="Track the evaluated origin of this object in a second render")
    target.add_argument("--detail-point", type=float, nargs=3, metavar=("X", "Y", "Z"),
                        help="Center the close-up on a fixed world point in Blender units")
    parser.add_argument("--detail-width", type=float, help="Fixed close-up width in Blender units")
    parser.add_argument("--uv-check", metavar="MESH", help="Pair each view with a checker on this mesh")
    parser.add_argument("--uv-map", help="UV map for the checker (default: render UV map)")
    parser.add_argument("--uv-tiles", type=float, help="Checker squares per UV unit (default: 16)")
    parser.add_argument("--modes", nargs="+", choices=MODES, default=["shaded"],
                        help="Passes per view. Curvature adds signed maximum, minimum and fit-error maps")
    parser.add_argument("--curvature-limit", type=float, metavar="K",
                        help="Match curvature colors at ±K per Blender unit across runs (default 80)")
    parser.add_argument("--variation-limit", type=float, metavar="RATE",
                        help="With curvature, add a variation map in inverse BU squared")
    parser.add_argument("--compare-seams", action="store_true",
                        help="Also measure curvature ignoring only UV seam flags")
    parser.add_argument("--stripe-phase", type=float, default=0., help="Stripe offset in degrees")
    parser.add_argument("--verbose", action="store_true", help="List per-view files")
    parser.add_argument("--clay-hide", nargs="+", metavar="MATERIAL", default=[],
                        help="Drop faces with these materials, such as outline shells, from clay passes")
    parser.add_argument("--engine", choices=("cycles", "eevee"),
                        help="Default: eevee for an assigned material with a connected Shader to RGB, otherwise cycles")
    parser.add_argument("--lights", choices=("studio", "key", "scene"),
                        help="Three area lights, one white sun, or the file's lights and world. "
                             "Default: key for Shader to RGB, otherwise studio")
    parser.add_argument("--key-angle", type=float, help="Key light azimuth, measured like --angles (default: -35)")
    parser.add_argument("--key-elevation", type=float, help="Sun elevation in degrees from -90 to 90 "
                        "(default: 36.87). Negative values omit the preview floor. Camera stays fixed.")
    parser.add_argument("--view-transform", help="Use a Blender transform name or 'scene' to keep the saved "
                        "color settings. Default: Standard for Shader to RGB, otherwise AgX")
    parser.add_argument("--resolution", type=int)
    parser.add_argument("--samples", type=int, default=12)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Open a saved blend in a background process")
    if args.range:
        if len(args.range) not in (2, 3):
            parser.error("Use --range START END [STEP]")
        try:
            args.frames = [MOTION["frame_time"](bpy.context.scene, t)
                           for t in MOTION["frame_range"](*args.range)]
        except ValueError as error:
            parser.error(str(error))
    if args.match is None and args.angles is None:
        args.angles = [25.6, 125, 215, 315]
    if (args.detail is None and args.detail_point is None) != (args.detail_width is None):
        parser.error("Pair --detail or --detail-point with --detail-width")
    if args.detail_width is not None and (not math.isfinite(args.detail_width) or args.detail_width <= 0):
        parser.error("Use a finite, positive --detail-width in Blender units")
    detail = None
    if args.detail_point is not None:
        if not all(math.isfinite(value) for value in args.detail_point):
            parser.error("Use finite coordinates for --detail-point")
        detail = bpy.data.objects.new("Preview focus", None)
        detail.location = args.detail_point
        bpy.context.scene.collection.objects.link(detail)
    elif args.detail is not None:
        detail = bpy.context.view_layer.objects.get(args.detail)
        if detail is None:
            parser.error(f"No detail object in the active view layer named {args.detail!r}")
    objects = list(bpy.data.collections[args.collection].all_objects)
    uv_check = None
    if args.uv_check is not None:
        uv_check = bpy.context.view_layer.objects.get(args.uv_check)
        if uv_check is None or uv_check.type != "MESH" or uv_check not in objects:
            parser.error("Choose a --uv-check mesh in the collection and active view layer")
        try:
            _uv_settings(uv_check, args.uv_map, args.uv_tiles)
        except ValueError as error:
            parser.error(str(error))
    elif args.uv_map is not None or args.uv_tiles is not None:
        parser.error("Use --uv-map and --uv-tiles with --uv-check")
    args.out.mkdir(parents=True, exist_ok=False)
    preview(
        objects,
        args.out.resolve() / "preview.png",
        angles=args.angles,
        frames=args.frames,
        elevation=args.elevation,
        resolution=args.resolution,
        samples=args.samples,
        detail=detail,
        detail_width=args.detail_width,
        numbered=args.range is not None,
        uv_check=uv_check,
        uv_map=args.uv_map,
        uv_tiles=args.uv_tiles,
        modes=args.modes,
        curvature_limit=args.curvature_limit,
        variation_limit=args.variation_limit,
        compare_seams=args.compare_seams,
        stripe_phase=args.stripe_phase,
        verbose=args.verbose,
        engine=args.engine,
        lights=args.lights,
        key_angle=args.key_angle,
        key_elevation=args.key_elevation,
        view_transform=args.view_transform,
        clay_hide=args.clay_hide,
        match=args.match,
        save_framing=args.out / "framing.json",
    )
