"""Blender 5.2 read-only mesh diagnostics.
blender -b --disable-autoexec asset.blend --python-exit-code 1 -P mesh_review.py -- [--evaluated] [--self-crossings] [--prefix Head] [--out result.json]
Counts are observations. Interpret against the intended topology of each part.
"""
import argparse
import runpy
import math
import sys
from pathlib import Path
import bpy
import bmesh

def _bindings(source, current, render):
    """Audit original cage weights for each Armature modifier independently."""
    for mod in current.modifiers:
        if mod.type != 'ARMATURE' or not mod.use_vertex_groups:
            continue
        arm = mod.object
        info = dict(modifier=mod.name, armature=arm.name if arm else None,
                    show_viewport=mod.show_viewport, show_render=mod.show_render,
                    envelopes=mod.use_bone_envelopes, mask=mod.vertex_group or None,
                    inverted=bool(mod.vertex_group and mod.invert_vertex_group),
                    tested=0, weights=None)
        enabled = mod.show_render if render else mod.show_viewport
        mask = source.vertex_groups.get(mod.vertex_group) if mod.vertex_group else None
        if not enabled:
            info['skipped'] = 'disabled'
        elif arm is None:
            info['skipped'] = 'missing armature'
        elif mod.vertex_group and mask is None:
            info['skipped'] = 'missing mask on cage'
        else:
            names = {b.name for b in arm.data.bones if b.use_deform}
            ids = {g.index for g in source.vertex_groups if g.name in names}
            mask_id = mask.index if mask is not None else -1
            tested = unweighted = outside = 0
            for vertex in source.data.vertices:
                total = coverage = 0.0
                for g in vertex.groups:
                    if g.group in ids:
                        total += g.weight
                    if g.group == mask_id:
                        coverage = g.weight
                if mask_id >= 0 and (1.0 - coverage if info['inverted'] else coverage) <= 0:
                    continue
                tested += 1
                unweighted += total <= 1.e-6
                outside += abs(total - 1.0) > .001
            info.update(tested=tested, weights=dict(cage=len(source.data.vertices),
                        unweighted=unweighted, sum_outside_001=outside))
        yield info


def _strict_hit(a, b):
    """Segment against triangle interiors in both directions, in local coordinates."""
    tol = 1.e-6  # dimensionless margin for endpoints and barycentric boundaries
    for edges, target in ((a, b), (b, a)):
        origin, second, third = target
        u, v = second - origin, third - origin
        normal = u.cross(v)
        for i, start in enumerate(edges):
            direction = edges[(i + 1) % 3] - start
            denom = normal.dot(direction)
            if abs(denom) <= 1.e-7 * normal.length * direction.length:
                continue
            t = normal.dot(origin - start) / denom
            if not tol < t < 1 - tol:
                continue
            # Project along the segment. The determinant above also gives the
            # signed area scale for the two triangle coordinates.
            offset = start - origin
            s = offset.cross(v).dot(direction) / denom
            r = u.cross(offset).dot(direction) / denom
            if min(s, r, 1 - s - r) > tol:
                return start + t * direction
    return None


def _self_crossings(mesh, matrix):
    """One witness per distinct, nonadjacent triangle pair crossing strictly."""
    from mathutils.bvhtree import BVHTree
    triangles = mesh.loop_triangles
    pairs = []
    unresolved = []
    if len(triangles) > 1:
        points = [v.co.copy() for v in mesh.vertices]
        indices = [tri.vertices[:] for tri in triangles]
        tree = BVHTree.FromPolygons(points, indices, all_triangles=True)
        for i, j in tree.overlap(tree):
            if i >= j or not set(indices[i]).isdisjoint(indices[j]):
                continue
            a = [points[k] for k in indices[i]]
            b = [points[k] for k in indices[j]]
            point = _strict_hit(a, b)
            if point is None:
                unresolved.append([i, j])
                continue
            pairs.append(dict(triangles=[i, j],
                              polygons=[triangles[i].polygon_index, triangles[j].polygon_index],
                              world_point=list(matrix @ point)))
    pairs.sort(key=lambda pair: pair['triangles'])
    return dict(pair_count=len(pairs), unresolved_candidates=len(unresolved),
                unresolved_triangles=sorted(unresolved), pairs=pairs)


def _load_bmesh(bm, current, deps):
    """Keep basis-sized key arrays off evaluated BMesh reads (Blender 5.2)."""
    mesh = current.data
    if not mesh.shape_keys or not (deps is not None or current.is_evaluated or mesh.is_evaluated):
        if mesh.shape_keys and any(len(k.data) != len(mesh.vertices) for k in mesh.shape_keys.key_blocks):
            raise ValueError("Source shape key lengths disagree with the cage")
        bm.from_mesh(mesh)
        return False

    # new_from_object strips source keys from evaluated geometry. Fail closed if
    # the private snapshot no longer has exactly the same coordinates and topology.
    import numpy as np
    graph = deps if deps is not None else bpy.context.evaluated_depsgraph_get()
    copy = bpy.data.meshes.new_from_object(current, preserve_all_data_layers=True, depsgraph=graph)
    try:
        if copy.shape_keys:
            raise RuntimeError("Expected a keyless evaluated mesh snapshot")
        for collection, key, width, dtype in (
                ("vertices", "co", 3, np.float32), ("edges", "vertices", 2, np.int32),
                ("loops", "vertex_index", 1, np.int32), ("loops", "edge_index", 1, np.int32),
                ("polygons", "loop_start", 1, np.int32)):
            a, b = getattr(mesh, collection), getattr(copy, collection)
            x, y = np.empty(len(a)*width, dtype), np.empty(len(b)*width, dtype)
            a.foreach_get(key, x)
            b.foreach_get(key, y)
            if not np.array_equal(x, y):
                raise RuntimeError(f"Snapshot mismatch in {collection}.{key} on {current.name}")
        bm.from_mesh(copy)
        return True
    finally:
        bpy.data.meshes.remove(copy)


def review(obj, deps=None, *, self_crossings=False, quad_turns=False, thickness=None):
    """Inspect cage or evaluated geometry in world BU. Binding counts use the source cage."""
    if obj.type!='MESH':
        raise TypeError(obj.type)
    if obj.mode=='EDIT':
        raise RuntimeError(f"Exit Edit Mode to inspect committed data on {obj.name}")
    current = obj.evaluated_get(deps) if deps is not None else obj
    bm=bmesh.new()
    try:
        snapshot = _load_bmesh(bm, current, deps)
        mat=current.matrix_world.copy()
        bm.transform(mat)
        bm.normal_update()
        if not all(math.isfinite(x) for v in bm.verts for x in v.co):
            raise ValueError(f"Non-finite coordinates in {obj.name}")
        box=[(min(v.co[i] for v in bm.verts),max(v.co[i] for v in bm.verts))
             for i in range(3)] if bm.verts else []
        size=[b-a for a,b in box]
        eps=max(1.e-14,max(size,default=0.)*1.e-7)
        render = deps is not None and deps.mode == 'RENDER'
        bindings = list(_bindings(obj.original, current, render))
        # Preserve the single-binding summary without combining independent rigs.
        active = [item for item in bindings if item.get('skipped') != 'disabled']
        weights = active[0]['weights'] if len(active) == 1 else None
        result = dict(name=obj.name,mesh=current.data.name,counts=[len(bm.verts),len(bm.edges),len(bm.faces)],
                    triangles=sum(len(f.verts)-2 for f in bm.faces),quads=sum(len(f.verts)==4 for f in bm.faces),
                    triangular_faces=sum(len(f.verts)==3 for f in bm.faces),
                    ngons=sum(len(f.verts)>4 for f in bm.faces),
                    world_minmax=box,size=size,negative_scale=mat.to_3x3().determinant()<0,
                    open_boundary=sum(e.is_boundary for e in bm.edges),
                    wires=sum(e.is_wire for e in bm.edges),
                    isolated=sum(not v.link_edges for v in bm.verts),
                    overused=sum(len(e.link_faces)>2 for e in bm.edges),
                    inconsistent_winding=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                    short_edges=sum(e.calc_length()<=eps for e in bm.edges),
                    small_faces=sum(f.calc_area()<=eps*eps for f in bm.faces),
                    length_epsilon=eps,deform_groups=weights,deform_modifiers=bindings)
    finally:
        bm.free()
    if snapshot:
        result["snapshot"] = "Keyless copy with identical evaluated positions, edges and loops"
    if quad_turns or thickness is not None:
        turns = runpy.run_path(str(Path(__file__).with_name("edit_checks.py")))["quad_report"]
        result["quad_turns"] = turns(current, thickness=thickness)
    if self_crossings:
        result['self_crossings'] = _self_crossings(current.data, mat)
    return result

def edge_overlay(objects, target, radius, material, deps=None):
    """Add one static curve tracing mesh edges at the current frame in world space.

    Pass a depsgraph to inspect evaluated geometry. Match the visible surfaces to
    the sampled stage before rendering. Use a disposable scene for this operation.
    """
    if radius <= 0:
        raise ValueError("Curve radius must be positive")
    curve = bpy.data.curves.new("Evaluated edges" if deps is not None else "Cage edges", "CURVE")
    curve.dimensions = '3D'
    curve.bevel_depth, curve.bevel_resolution = radius, 0
    curve.materials.append(material)
    try:
        for obj in objects:
            if obj.type != 'MESH':
                continue
            if obj.mode == 'EDIT':
                raise RuntimeError("Exit Edit Mode before sampling edges")
            current = obj.evaluated_get(deps) if deps is not None else obj
            mesh, matrix = current.data, current.matrix_world
            points = [(*(matrix @ v.co), 1.) for v in mesh.vertices]
            adj = [set() for _ in points]
            for edge in mesh.edges:
                i, j = edge.vertices
                adj[i].add(j)
                adj[j].add(i)
            # Use a chain per trail to avoid allocating a spline for every edge.
            for start in range(len(points)):
                while adj[start]:
                    i, chain = start, [start]
                    while adj[i]:
                        j = adj[i].pop()
                        adj[j].remove(i)
                        chain.append(j)
                        i = j
                    spline = curve.splines.new('POLY')
                    spline.points.add(len(chain)-1)
                    spline.points.foreach_set('co', [v for k in chain for v in points[k]])
        if not curve.splines:
            raise ValueError("No visible edge data supplied")
    except Exception:
        bpy.data.curves.remove(curve)
        raise
    overlay = bpy.data.objects.new(curve.name, curve)
    target.objects.link(overlay)
    overlay.visible_shadow = False
    return overlay


def camera_edges(objects, scene, *, deps=None, pixels=.55):
    """Build a static edge overlay for an orthographic, auto-fit, square-pixel camera.
    pixels gives the line radius. Use a matching snapshot and omit the studio in delivery.
    """
    camera, render = scene.camera, scene.render
    if (not camera or camera.type != "CAMERA" or camera.data.type != "ORTHO"
            or camera.data.sensor_fit != "AUTO" or render.pixel_aspect_x != render.pixel_aspect_y
            or not math.isfinite(pixels) or pixels <= 0):
        raise ValueError("Choose an auto-fit orthographic camera, square pixels and a positive line radius")
    span = max(render.resolution_x, render.resolution_y)*render.resolution_percentage/100
    radius = pixels*camera.data.ortho_scale/span
    ink = bpy.data.materials.new("Control edges")
    ink.diffuse_color = (.002, .006, .008, 1.)
    if ink.node_tree is None:
        ink.use_nodes = True
    bsdf = next(n for n in ink.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = ink.diffuse_color
    try:
        return edge_overlay(objects, scene.collection, radius, ink, deps)
    except Exception:
        bpy.data.materials.remove(ink)
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',default='')
    p.add_argument('--collection',help='Exact collection name, including nested children')
    p.add_argument('--out',type=Path)
    p.add_argument('--evaluated',action='store_true')
    p.add_argument('--self-crossings', action='store_true',
                   help='List strict crossings between triangles with no shared vertices per mesh')
    p.add_argument('--quad-turns', action='store_true', help='Check corner turns and both quad splits')
    p.add_argument('--thickness', type=float, help='Compare diagonal warp with a wall thickness in world BU')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get() if args.evaluated else None
    scope = None
    if args.collection:
        scope = set(bpy.data.collections[args.collection].all_objects)
    models = [o for o in bpy.context.view_layer.objects
              if o.type == 'MESH' and o.name.startswith(args.prefix)
              and (scope is None or o in scope)]
    if not models:
        raise RuntimeError(f"No matching mesh in the current view layer for {args.prefix!r}")
    body=dict(blender=bpy.app.version_string,scene=scene.name,frame=scene.frame_current,
              scale_length=scene.unit_settings.scale_length,evaluated=args.evaluated,
              objects=[review(o,deps,self_crossings=args.self_crossings,
                              quad_turns=args.quad_turns, thickness=args.thickness) for o in sorted(models,key=lambda a:a.name)])
    if args.collection:
        body['collection'] = args.collection
    issues = []
    for row in body['objects']:
        flags = [f"{key} {row[key]}" for key in ('open_boundary', 'wires', 'isolated', 'overused',
                 'inconsistent_winding', 'short_edges', 'small_faces') if row[key]]
        hits = row.get("self_crossings", {})
        if hits.get("pair_count") or hits.get("unresolved_candidates"):
            flags.insert(0, f"crossings {hits['pair_count']}, unresolved {hits['unresolved_candidates']}")
        if hits.get("pairs"):
            flags.append(f"first polygons {hits['pairs'][0]['polygons']}")
        for binding in row["deform_modifiers"]:
            weights = binding["weights"]
            if weights and weights["sum_outside_001"]:
                flags.append(f"{binding['modifier']} · {weights['unweighted']} unweighted, "
                             f"{weights['sum_outside_001']} nonunit sums")
            elif binding.get("skipped"):
                flags.append(f"{binding['modifier']} skipped ({binding['skipped']})")
        q = row.get("quad_turns")
        if q and q.get("flagged"):
            flags.append(f"inspect {q['flagged']} quads, e.g. face {q['examples'][0]['face']}")
        if flags:
            issues.append(f"{row['name']}  " + ", ".join(flags))
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    stage = 'evaluated' if args.evaluated else 'cage'
    scope = "strict crossings checked" if args.self_crossings else "crossings not checked"
    save(body, args.out, "mesh",
         f"{stage} · {len(models)} meshes · {scope} · {len(issues)} with review flags", issues)


if __name__ == '__main__':
    main()
