"""Measure evaluated scene objects or raw source cages (--cage) in a disposable Blender process. No saves.

Use --collection for the asset. Optionally choose a camera or check triangle
intersections between two disjoint collections. Times are inclusive in frames.
--nearest adds bidirectional vertex-to-triangle probes, not a collision certificate.
"""
import argparse
from fractions import Fraction
import runpy
import math
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def meshes(layer, name):
    scope = set(bpy.data.collections[name].all_objects)
    objects = [o for o in layer.objects if o in scope and o.type == 'MESH']
    if not objects:
        raise ValueError(f"No direct meshes in view layer for {name!r}")
    return sorted(objects, key=lambda o: o.name)


def geometry(objects, deps=None, triangles=False):
    """World-space vertices and optional Blender loop triangles in native order. Omit deps for cage."""
    for obj in objects:
        current = obj.evaluated_get(deps) if deps is not None else obj
        mesh = current.data
        if not mesh.vertices:
            continue
        points = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', points.ravel())
        matrix = np.asarray(current.matrix_world)
        points = points @ matrix[:3, :3].T + matrix[:3, 3]
        if not np.isfinite(points).all():
            raise ValueError(f"Nonfinite positions on {obj.name}")
        faces = None
        if triangles:
            faces = np.empty((len(mesh.loop_triangles), 3), np.int32)
            mesh.loop_triangles.foreach_get('vertices', faces.ravel())
        yield obj.name, points, faces


def frame_margins(scene, deps, camera, points):
    """Fractions of full frame. A negative margin indicates clipping."""
    camera = camera.evaluated_get(deps)
    if camera.type != 'CAMERA' or camera.data.type not in ('ORTHO', 'PERSP'):
        raise ValueError("Use a perspective or orthographic camera")
    r = scene.render
    projection = camera.calc_matrix_camera(
        deps, x=r.resolution_x, y=r.resolution_y,
        scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    view = np.asarray(camera.matrix_world.normalized().inverted())
    local = points @ view[:3, :3].T + view[:3, 3]
    depths = -local[:, 2]
    near, far = float(depths.min()), float(depths.max())
    clipped = near < camera.data.clip_start or far > camera.data.clip_end
    result = dict(depth=[near, far], depth_clipped=bool(clipped))
    if near <= 0 and camera.data.type == 'PERSP':
        return dict(result, margins=None)
    p = np.asarray(projection)
    clip = local @ p[:, :3].T + p[:, 3]
    xy = .5 * (1 + clip[:, :2] / clip[:, 3:4])
    left, bottom = xy.min(axis=0)
    right, top = 1 - xy.max(axis=0)
    return dict(result, margins=dict(left=float(left), right=float(right),
                                      bottom=float(bottom), top=float(top)))


def frame_range(a, b, step=1):
    """Include the end exactly once, including for a decimal step like 0.1."""
    start, stop, stride = (Fraction(str(n)) for n in (a, b, step))
    if stride <= 0 or start > stop:
        raise ValueError("Use an ascending range and positive step")
    t = start
    while t < stop:
        yield float(t)
        t += stride
    yield float(stop)


def frame_time(scene, frame):
    """Validate before Blender can silently clamp the frame. Keep old integer labels."""
    limits = scene.bl_rna.functions['frame_set'].parameters['frame']
    if not math.isfinite(frame) or not limits.hard_min <= frame <= limits.hard_max:
        raise ValueError("Frame time outside Blender's supported range")
    return int(frame) if int(frame) == frame else float(frame)


def set_time(scene, frame):
    """Blender reports negative subframes before zero but requires a positive input."""
    t = frame_time(scene, frame)
    whole = math.floor(t)
    scene.frame_set(whole, subframe=t-whole)
    return t


def sample_time(scene, requested=None):
    """Join reports by requested time while retaining Blender's rounded sample."""
    actual = frame_time(scene, scene.frame_current + scene.frame_subframe)
    if requested is None or requested == actual:
        return {"frame": actual}
    return {"frame": requested, "evaluated_frame": actual}


def _region(current, vertices, faces, name):
    """Retain triangles whose three vertices at this stage belong to this group."""
    group = current.vertex_groups.get(name)
    if group is None:
        raise ValueError(f"Missing contact group {name!r} on {current.name}")
    ids = np.fromiter((any(g.group == group.index and g.weight >= .5 for g in v.groups)
                       for v in current.data.vertices), bool, len(vertices))
    return ids[faces].all(axis=1)


def _probe(points, target, box):
    """Bound a two-surface gap from above. Cull points outside the best radius."""
    lo, hi = box
    offsets = np.maximum(np.maximum(lo-points, points-hi), 0)
    lower = np.einsum('ij,ij->i', offsets, offsets)
    best = math.inf
    sample = None
    for i in np.argsort(lower):
        if lower[i] > best*best:
            break
        hit, _, _, distance = target.find_nearest(points[i])
        if hit is not None and distance < best:
            best = float(distance)
            sample = dict(distance=best, vertex=points[i].tolist(), surface=list(hit))
    if sample is None:
        raise ValueError("No usable contact triangles")
    return sample


def _pairs(parts, left, right, nearest, witnesses=None):
    """Use the same triangles for overlap and distance. Ignore loose vertices."""
    boxes, points = {}, {}
    trees = {}
    for name in sorted(left | right):
        if name not in parts or not len(parts[name][1]):
            if nearest:
                raise ValueError(f"No contact triangles on {name!r}")
            continue
        v, f = parts[name]
        used = v[np.unique(f)] if nearest else v
        boxes[name] = (used.min(0), used.max(0))
        points[name] = used

    def tree(name):
        if name not in trees:
            v, f = parts[name]
            trees[name] = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True)
        return trees[name]

    hits, readings = [], []
    for a in sorted(left & boxes.keys()):
        lo, hi = boxes[a]
        for b in sorted(right & boxes.keys()):
            start, end = boxes[b]
            if not ((lo > end).any() or (hi < start).any()):
                pairs = tree(a).overlap(tree(b))
                if pairs:
                    hits.append([a, b])
                    if witnesses is not None:
                        i, j = min(pairs)
                        witnesses.append((a, b, i, j, len(pairs)))
            if nearest:
                ab = _probe(points[a], tree(b), boxes[b])
                ba = _probe(points[b], tree(a), boxes[a])
                readings.append(dict(pair=[a, b], a_to_b=ab, b_to_a=ba))
    return hits, readings


def intersections(parts, left, right):
    """Two-set surface overlap. Excludes solid containment and clearance distance."""
    yield from _pairs(parts, left, right, False)[0]


def sample(context, collection, frames, camera=None, pair=None, track=(), *,
           nearest=False, region_a=None, region_b=None, cage=False):
    """Sample raw control meshes or evaluated surfaces. Restore the frame even on failure."""
    scene, layer = context.scene, context.view_layer
    objects = meshes(layer, collection)
    names = {o.name for o in objects}
    scope = set(bpy.data.collections[collection].all_objects)
    tracked = [layer.objects[name] for name in track]
    if any(o not in scope for o in tracked):
        raise ValueError("Track only members of the scoped asset")
    if camera is not None and camera.name not in layer.objects:
        raise ValueError("Camera must belong to the active view layer")
    if (nearest or region_a or region_b) and not pair:
        raise ValueError("Distance and region checks require --pair")
    regions = {}
    if pair:
        left, right = [{o.name for o in meshes(layer, n)} for n in pair]
        if left & right or not (left | right) <= names:
            raise ValueError("Overlap groups must be disjoint subsets of the asset")
        for side, group in ((left, region_a), (right, region_b)):
            if group:
                regions.update(dict.fromkeys(side, group))
    if camera and scene.render.use_border:
        raise ValueError("Disable render border to measure full-frame margins")
    start = scene.frame_current + scene.frame_subframe
    samples = []
    try:
        for frame in frames:
            frame = set_time(scene, frame)
            deps = context.evaluated_depsgraph_get()
            def subject(obj):
                return obj if cage else obj.evaluated_get(deps)
            parts = {n: (v, f) for n, v, f in geometry(objects, None if cage else deps, bool(pair))}
            if not parts:
                raise ValueError(f"No vertices at frame {frame}")
            points = np.concatenate([v for v, _ in parts.values()])
            row = dict(sample_time(scene, frame), meshes=len(parts), vertices=len(points),
                       minimum=points.min(0).tolist(), maximum=points.max(0).tolist())
            if len(parts) < len(names):
                row['empty_meshes'] = sorted(names - parts.keys())
            if tracked:
                row['tracks'] = {}
                for obj in tracked:
                    item = dict(matrix_world=[list(v) for v in subject(obj).matrix_world])
                    if obj.name in parts:
                        pos = parts[obj.name][0]
                        item.update(minimum=pos.min(0).tolist(), maximum=pos.max(0).tolist())
                    row['tracks'][obj.name] = item
            if camera:
                row.update(frame_margins(scene, deps, camera, points))
            if pair:
                indices = {}
                for name, group in regions.items():
                    if name not in parts:
                        raise ValueError(f"Empty mesh in contact check: {name!r}")
                    obj = subject(layer.objects[name])
                    v, f = parts[name]
                    indices[name] = np.flatnonzero(_region(obj, v, f, group))
                    chosen = f[indices[name]]
                    if not len(chosen):
                        raise ValueError(f"No full triangles in {name!r} group {group!r}")
                    parts[name] = (v, chosen)
                witnesses = []
                row['intersections'], readings = _pairs(parts, left, right, nearest, witnesses)
                row["contact_examples"] = []
                for a, b, i, j, count in witnesses:
                    example = []
                    for name, slot in ((a, i), (b, j)):
                        tri = int(indices[name][slot]) if name in indices else int(slot)
                        t = subject(layer.objects[name]).data.loop_triangles[tri]
                        example.append(dict(object=name, triangle=tri, polygon=t.polygon_index,
                                            vertices=list(t.vertices)))
                    row["contact_examples"].append(dict(triangle_pairs=count, first=example))
                if nearest:
                    row['nearest'] = readings
            samples.append(row)
    finally:
        set_time(scene, start)
    if not samples:
        raise ValueError("Supply at least one frame")
    report = dict(collection=collection, geometry="cage" if cage else "evaluated",
                  camera=camera.name if camera else None,
                  scale_length=scene.unit_settings.scale_length, groups=pair, samples=samples)
    if regions:
        report['contact_regions'] = regions
    return report


def review_flags(rows):
    """Point to visible cropping, invalid inputs and contact witnesses across the whole clip."""
    for row in rows:
        frame = row["frame"]
        if row.get("contact_examples"):
            pair = row["contact_examples"][0]["first"]
            location = " / ".join(f"{t['object']} face {t['polygon']}" for t in pair)
            yield f"frame {frame} · {len(row['intersections'])} intersecting pairs · {location}"
        sides = [k for k, v in (row.get("margins") or {}).items() if v < 0]
        if sides:
            yield f"frame {frame} · cropped on {', '.join(sides)}"
        if row.get("depth_clipped") or row.get("empty_meshes"):
            yield f"frame {frame} · inspect depth clipping or empty inputs"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection', required=True)
    parser.add_argument('--cage', action='store_true', help='Raw source meshes without key or modifier deformation')
    parser.add_argument('--camera', help='Exact camera object name')
    parser.add_argument('--pair', nargs=2, metavar=('GROUP_A', 'GROUP_B'))
    parser.add_argument('--nearest', action='store_true',
                        help='Also report vertex-to-surface samples both ways, in world BU')
    for side in ('a', 'b'):
        parser.add_argument('--region-'+side, metavar='VERTEX_GROUP',
                            help='Restrict this side of --pair to triangles with all weights >= 0.5')
    parser.add_argument('--track', action='append', default=[], metavar='OBJECT',
                        help='World matrix and any mesh bounds. Repeat for more objects.')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--frames', nargs='+', type=float)
    group.add_argument('--range', nargs=3, type=float, metavar=('START', 'END', 'STEP'))
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    scene = bpy.context.scene
    frames = args.frames or [scene.frame_current + scene.frame_subframe]
    if args.range:
        frames = frame_range(*args.range)
    camera = bpy.data.objects[args.camera] if args.camera else None
    try:
        report = sample(bpy.context, args.collection, frames, camera, args.pair, args.track,
                        nearest=args.nearest, region_a=args.region_a, region_b=args.region_b, cage=args.cage)
    except ValueError as exc:
        parser.error(str(exc))
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    rows = report["samples"]
    flags = list(review_flags(rows))
    summary = f"{report['geometry']} · samples {len(rows)} · review flags {len(flags)}"
    if args.nearest:
        distance, frame = min((r[key]["distance"], row["frame"]) for row in rows
                              for r in row["nearest"] for key in ("a_to_b", "b_to_a"))
        summary += f" · closest sample {distance:.5g} BU at frame {frame}"
    save(report, args.out, "motion", summary, flags)


if __name__ == '__main__':
    main()
