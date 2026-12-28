"""Object-mode tools for loose parts, scans and retopology. Blender Python + NumPy.
Fit functions return a world transform. Edits require a private, editable work mesh.
Distances are Blender units. See references/parts.md for assumptions and examples.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform


def fit_points(source, target, *, scale=False):
    """Least-squares rigid (optionally similarity) fit, no reflection or shear."""
    a, b = (np.asarray(points, dtype=float) for points in (source, target))
    if (
        a.shape != b.shape
        or a.ndim != 2
        or a.shape[1] != 3
        or len(a) < 3
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
    ):
        raise ValueError("Supply at least three finite pairs of 3D landmarks")
    ca, cb = a.mean(0), b.mean(0)
    x, y = a - ca, b - cb
    u, s, vt = np.linalg.svd(x.T @ y)
    if s[0] <= 0 or s[1] <= s[0] * 1e-8:
        raise ValueError("Landmarks must span at least a plane")
    sign = 1 if np.linalg.det(vt.T @ u.T) > 0 else -1
    rot = vt.T @ np.diag([1, 1, sign]) @ u.T
    k = float((s[0] + s[1] + sign * s[2]) / np.sum(x * x)) if scale else 1.0
    m = np.eye(4)
    m[:3, :3] = k * rot
    m[:3, 3] = cb - k * rot @ ca
    residual = np.linalg.norm(k * x @ rot.T - y, axis=1)
    return Matrix(m.tolist()), dict(
        scale=k, rms=float(np.sqrt(np.mean(residual**2))), worst=float(residual.max()), pairs=len(a)
    )


def world_surface(obj):
    """Build a tree whose polygon IDs index the returned world-space triangles."""
    if obj.type != "MESH" or obj.mode != "OBJECT":
        raise ValueError("Supply a mesh in Object Mode")
    obj.data.calc_loop_triangles()
    matrix = obj.matrix_world.copy()
    points = [matrix @ v.co for v in obj.data.vertices]
    triangles = [tuple(t.vertices) for t in obj.data.loop_triangles if t.area > 0]
    if not triangles or abs(matrix.to_3x3().determinant()) == 0:
        raise ValueError(f"Empty or singular surface {obj.name}")
    return BVHTree.FromPolygons(points, triangles, all_triangles=True), points, triangles


def refine_fit(
    moving,
    fixed,
    *,
    max_gap,
    initial=None,
    indices=None,
    keep=0.8,
    limit=3000,
    iterations=18,
    tolerance=1e-6,
):
    """Trimmed point-to-surface ICP on overlapping, roughly aligned rest geometry.
    The returned delta includes initial. Neither object is changed.
    """
    if moving == fixed or not 0 < keep <= 1 or not max_gap > 0 or limit < 3 or iterations < 1:
        raise ValueError("Expected two meshes, positive gap, sample count and trim fraction")
    tree, _, _ = world_surface(fixed)
    ids = list(indices) if indices is not None else range(len(moving.data.vertices))
    stride = max(1, math.ceil(len(ids) / limit))
    world = moving.matrix_world.copy()
    pts = [world @ moving.data.vertices[i].co for i in ids[::stride]]
    pose = initial.copy() if initial is not None else Matrix.Identity(4)

    def matches(mat):
        pairs = []
        for v in pts:
            p = mat @ v
            q, _, _, d = tree.find_nearest(p, max_gap)
            if q is not None:
                pairs.append((d, p, q))
        if len(pairs) < 3:
            raise ValueError("Too little overlap for ICP at this distance")
        pairs.sort(key=lambda t: t[0])
        used = pairs[: max(3, math.ceil(len(pairs) * keep))]
        return used, len(pairs), math.sqrt(sum(p[0] ** 2 for p in used) / len(used))

    hits, n, error = matches(pose)
    before, count, steps = error, n, 0
    for _ in range(iterations):
        step, _ = fit_points([p for _, p, q in hits], [q for _, p, q in hits])
        candidate = step @ pose
        new_hits, new_n, new_error = matches(candidate)
        if new_n < n or new_error >= error:
            break
        delta = error - new_error
        pose, hits, n, error = candidate, new_hits, new_n, new_error
        steps += 1
        if delta < tolerance:
            break
    return pose, dict(
        start_rms=before,
        rms=error,
        start_hits=count,
        hits=n,
        used=len(hits),
        sampled=len(pts),
        iterations=steps,
    )


def _private(obj):
    if (
        obj.type != "MESH"
        or obj.mode != "OBJECT"
        or obj.data.users != 1
        or obj.library
        or obj.data.library
        or obj.data.shape_keys
    ):
        raise ValueError("Use a private, local object-mode mesh without shape keys")


def _static(obj):
    _private(obj)
    if (
        obj.modifiers
        or obj.vertex_groups
        or not np.allclose(np.array(obj.matrix_world.to_3x3()), np.eye(3), atol=1e-6)
    ):
        raise ValueError("Apply rotation and scale on an unbound copy with no modifiers or groups")


def select_only(obj, others=()):
    bpy.ops.object.select_all(action="DESELECT")
    for item in [*others, obj]:
        item.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _apply(obj, modifier):
    select_only(obj)
    if "FINISHED" not in bpy.ops.object.modifier_apply(modifier=modifier.name):
        raise RuntimeError(f"Modifier failed on {obj.name}")
    if not obj.data.polygons:
        raise ValueError(f"Operation removed the entire surface of {obj.name}")


def clean(obj, *, weld=0.0, holes=0, orient=False, voxel=0.0):
    """Explicit repairs on a working copy. holes is a boundary edge-count limit."""
    _static(obj)
    if (
        weld < 0
        or voxel < 0
        or not math.isfinite(weld + voxel)
        or not isinstance(holes, int)
        or (holes and holes < 3)
    ):
        raise ValueError("Expected non-negative distances and zero or at least three hole edges")
    if weld or holes or orient:
        bm = bmesh.new()
        try:
            bm.from_mesh(obj.data)
            if weld:
                bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld)
                bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=weld)
            if holes:
                bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=holes)
            if orient:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            if not bm.faces:
                raise ValueError("Repair removed all faces")
            bm.to_mesh(obj.data)
        finally:
            bm.free()
        obj.data.update()
    if voxel:
        mod = obj.modifiers.new("Rebuild surface", "REMESH")
        mod.mode = "VOXEL"
        mod.voxel_size = voxel
        mod.adaptivity = 0
        _apply(obj, mod)
    return obj


def union(obj, other):
    """Exact Boolean on a work copy. The other mesh remains in place."""
    _static(obj)
    if other == obj or other.type != "MESH":
        raise ValueError("Supply a separate mesh operand")
    mod = obj.modifiers.new("Exact union", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "UNION", "EXACT", other
    _apply(obj, mod)
    return obj


def simplify(obj, triangles, *, post_weld=0.0):
    """Collapse an unbound copy. Optionally weld short edges introduced by collapse."""
    _static(obj)
    if type(triangles) is not int or triangles < 4:
        raise ValueError("Use a target of at least four triangles")
    if not math.isfinite(post_weld) or post_weld < 0:
        raise ValueError("Expected a non-negative weld distance")
    current = len(obj.data.loop_triangles)
    if current > triangles:
        mod = obj.modifiers.new("Triangle target", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(0.000001, (triangles - 1) / current)
        mod.use_collapse_triangulate = True
        _apply(obj, mod)
        if post_weld:
            clean(obj, weld=post_weld, orient=True)
    return len(obj.data.loop_triangles)


def _component_roots(obj):
    mesh = obj.data
    n = len(mesh.vertices)
    roots = np.arange(n, dtype=np.int32)
    edges = np.empty(2 * len(mesh.edges), dtype=np.int32)
    mesh.edges.foreach_get("vertices", edges)
    a, b = edges.reshape((-1, 2)).T
    while True:
        hi, lo = np.maximum(roots[a], roots[b]), np.minimum(roots[a], roots[b])
        if np.array_equal(hi, lo):
            break
        np.minimum.at(roots, hi, lo)
        while not np.array_equal(roots, roots[roots]):
            roots = roots[roots]
    return roots


def components(obj):
    """Vertex-connected components, including loose points. Does not prove solidity."""
    roots = _component_roots(obj)
    return int(np.count_nonzero(roots == np.arange(len(roots))))


def remove_enclosed(obj, *, max_faces):
    """Discard small, separate shells entirely inside the largest closed shell on a private copy.

    For an exterior-only model. Keep this off for mechanisms, section cuts and intentional cavities.
    Do not classify touching, intersecting or ambiguous shells as enclosed.
    """
    _static(obj)
    if type(max_faces) is not int or max_faces < 1:
        raise ValueError("Specify a positive face limit for enclosed shells")
    roots = _component_roots(obj)
    mesh = obj.data
    if not mesh.polygons:
        raise ValueError("Need mesh faces")
    starts = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_start", starts)
    vid = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", vid)
    labels = roots[vid[starts]]
    counts = np.bincount(labels)
    largest = int(counts.argmax())
    candidates = [i for i in np.flatnonzero(counts) if i != largest and counts[i] <= max_faces]
    report = dict(candidates=len(candidates), removed_shells=0, removed_faces=0)
    if not candidates:
        return report
    outside = bmesh.new()
    try:
        outside.from_mesh(mesh)
        bmesh.ops.delete(
            outside, geom=[v for v in outside.verts if roots[v.index] != largest], context="VERTS"
        )
        if any(not e.is_manifold for e in outside.edges) or any(not v.is_manifold for v in outside.verts):
            raise ValueError("Enclosure check requires a closed manifold exterior")
        bmesh.ops.recalc_face_normals(outside, faces=list(outside.faces))
        outside.normal_update()
        if outside.calc_volume(signed=True) <= 0:
            raise ValueError("Check the exterior winding before removing inner shells")
        shell = BVHTree.FromBMesh(outside)
    finally:
        outside.free()
    remove = set()
    rays = [Vector(v).normalized() for v in ((1, 0.17, 0.23), (0.31, 1, 0.07), (0.11, 0.27, 1))]
    rays += [-v for v in rays]
    tolerance = max(max(obj.dimensions) * 1e-7, 1e-10)
    for label in candidates:
        ids = np.flatnonzero(roots == label)
        mapping = {int(k): j for j, k in enumerate(ids)}
        points = [mesh.vertices[int(i)].co.copy() for i in ids]
        faces = [
            [mapping[k] for k in mesh.polygons[int(i)].vertices] for i in np.flatnonzero(labels == label)
        ]
        candidate = BVHTree.FromPolygons(points, faces)
        if shell.overlap(candidate):
            continue
        # With no boundary crossing, a connected surface lies on one side of the shell.
        # A ray from an interior point must first hit a face from its back side.
        hits = [shell.ray_cast(points[0], direction) for direction in rays]
        if all(
            hit[0] is not None and hit[3] > tolerance and hit[1].dot(direction) > 1e-5
            for direction, hit in zip(rays, hits)
        ):
            remove.add(label)
    if remove:
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if roots[v.index] in remove], context="VERTS")
            report.update(removed_shells=len(remove), removed_faces=len(mesh.polygons) - len(bm.faces))
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
    return report


def _deform_target(obj, rig):
    _private(obj)
    if rig.type != "ARMATURE" or obj.modifiers or obj.parent:
        raise ValueError("Supply an armature and an unparented target with no modifiers")
    allowed = {b.name for b in rig.data.bones if b.use_deform}
    if not allowed or any(g.name in allowed for g in obj.vertex_groups):
        raise ValueError("Need deform bones and a target with no existing groups for those bones")
    return allowed


def bind_rigid(obj, rig, bone):
    """Bind the entire object to exactly one bone, without proximity spill."""
    if bone not in _deform_target(obj, rig):
        raise ValueError(f"Unknown or non-deforming bone {bone}")
    obj.vertex_groups.new(name=bone).add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    obj.modifiers.new("Rigid attachment", "ARMATURE").object = rig


def transfer_weights(obj, donor, rig, *, max_gap, influences=4, bones=None):
    """Interpolate deform groups on the closest donor triangle in rest space.
    Resolve every hit before touching the target. Fail on distant or weightless samples.
    """
    deform = _deform_target(obj, rig)
    if bones is not None:
        if not set(bones) <= deform:
            raise ValueError("Unknown bones in region")
        deform &= set(bones)
    if obj == donor or not max_gap > 0 or type(influences) is not int or influences < 1:
        raise ValueError("Supply distinct meshes, a positive gap and an influence count")
    ids = {g.index: g.name for g in donor.vertex_groups if g.name in deform}
    tree, positions, faces = world_surface(donor)
    axes = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    world = obj.matrix_world.copy()
    weights, farthest = {}, 0.0
    for v in obj.data.vertices:
        point, _, i, distance = tree.find_nearest(world @ v.co, max_gap)
        if point is None:
            raise ValueError(f"No donor surface in range of {obj.name} vertex {v.index}")
        farthest = max(farthest, distance)
        face = faces[i]
        bary = barycentric_transform(point, *(positions[j] for j in face), *axes)
        blend = {}
        for idx, coeff in zip(face, bary):
            for g in donor.data.vertices[idx].groups:
                if g.group in ids and coeff > 0 and g.weight > 0:
                    name = ids[g.group]
                    blend[name] = blend.get(name, 0.0) + coeff * g.weight
        kept = sorted(blend.items(), key=lambda pair: (-pair[1], pair[0]))[:influences]
        total = sum(w for _, w in kept)
        if total <= 1e-7:
            raise ValueError(f"No usable donor weights for {obj.name} vertex {v.index}")
        for name, w in kept:
            weights.setdefault(name, []).append((v.index, w / total))
    for name, samples in weights.items():
        g = obj.vertex_groups.new(name=name)
        for idx, weight in samples:
            g.add([idx], weight, "REPLACE")
    obj.modifiers.new("Transferred skin", "ARMATURE").object = rig
    return dict(vertices=len(obj.data.vertices), bones=sorted(weights), farthest=farthest)
