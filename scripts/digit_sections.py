"""Cross sections of a resting digit with a named nail group, in world Blender units.

Run in Blender on the evaluated, continuous skin. The tip axis is estimated from
the selection, so use separate landmarks for tight curls, grips or joint lengths.
"""
import argparse
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np


def _unit(v):
    length = np.linalg.norm(v)
    if not np.isfinite(length) or length < 1e-10:
        raise ValueError("Cannot establish a direction from this selection")
    return v / length


def _section(xyz, edges, faces, origin, axis):
    """Require a single closed contour. Each crossed edge belongs to two cut faces."""
    d = (xyz - origin) @ axis
    mask = d < 0
    cut = mask[edges[:, 0]] != mask[edges[:, 1]]
    if cut.sum() < 3:
        return None
    # Intersections with individual triangles give pairs of edge indices.
    touched = faces[cut[faces]]
    if np.any(np.bincount(touched, minlength=len(edges))[cut] != 2):
        return None
    links = {}
    for a, b in touched.reshape(-1, 2):
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    start = next(iter(links))
    here, last = start, None
    order = []
    while here in links:
        order.append(here)
        a, b = links.pop(here)
        here, last = (b if a == last else a), here
    if links or here != start:
        return None
    a, b = edges[order].T
    points = xyz[a] + (xyz[b] - xyz[a]) * (d[a] / (d[a] - d[b]))[:, None]
    return points if len(np.unique(points, axis=0)) >= 3 else None


def _measure(ring, tangent, nail_normal):
    if ring is None:
        return None
    across = np.cross(tangent, nail_normal)
    if np.linalg.norm(across) < 1e-6:
        raise ValueError("Nail normal is parallel to the digit. Check a manual section.")
    width = _unit(across)
    depth = np.cross(width, tangent)
    basis = np.stack((width, depth))
    origin = ring.mean(axis=0)
    uv = (ring - origin) @ basis.T
    lo, hi = uv.min(axis=0), uv.max(axis=0)
    return origin + (lo + hi) @ basis / 2, hi - lo


def sections(obj, digit, stations=17, deps=None):
    """Measure a gently curved finger or thumb. Use 'Thumb.L' and 'Nail Thumb.L', etc."""
    if not 5 <= stations <= 256:
        raise ValueError("Choose 5 to 256 stations")
    ob = obj.evaluated_get(deps or bpy.context.evaluated_depsgraph_get())
    if ob.type != 'MESH':
        raise ValueError("Expected a skin mesh")
    mesh = ob.data
    group, nail = (ob.vertex_groups[k].index for k in (digit, "Nail " + digit))
    ids, plate = [], []
    for v in mesh.vertices:
        weights = {item.group for item in v.groups if item.weight >= .5}
        if group in weights:
            ids.append(v.index)
        if nail in weights:
            plate.append(v.index)
    if not set(plate).issubset(ids):
        raise ValueError(f"Check the nail group outside {digit}")
    if len(ids) < 8 or len(plate) < 3:
        raise ValueError(f"Need the whole digit and a nail selection on {digit}")
    index = np.full(len(mesh.vertices), -1, dtype=np.int32)
    index[ids] = np.arange(len(ids))
    triangles = np.empty((len(mesh.loop_triangles), 3), dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles.ravel())
    triangles = index[triangles]
    triangles = triangles[np.all(triangles >= 0, axis=1)]
    pairs = np.stack((triangles, np.roll(triangles, -1, axis=1)), axis=-1)
    edges, inverse = np.unique(np.sort(pairs.reshape(-1, 2), axis=1), axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3)
    transform = np.array(ob.matrix_world)
    xyz = np.array([mesh.vertices[i].co[:] for i in ids]) @ transform[:3, :3].T + transform[:3, 3]
    nail_normals = np.array([mesh.vertices[i].normal[:] for i in plate])
    normal = _unit(nail_normals.mean(axis=0) @ np.linalg.inv(transform[:3, :3]))
    center = xyz.mean(axis=0)
    # The longest principal axis points toward the nail. Keep positions on
    # that axis fixed while refining the direction of each cutting plane.
    axis = np.linalg.eigh(np.cov(xyz.T))[1][:, -1]
    if (xyz[index[plate]].mean(axis=0) - center) @ axis < 0:
        axis = -axis
    z = (xyz - center) @ axis
    span = float(np.ptp(z))
    offsets = (np.arange(stations) + .5) * span / stations
    anchors = center + (z.max() - offsets[:, None]) * axis
    centers = {}
    for i, p in enumerate(anchors):
        result = _measure(_section(xyz, edges, faces, p, axis), axis, normal)
        if result is not None:
            centers[i] = result[0]
    rows = []
    for i, distance in enumerate(offsets):
        row = dict(from_tip_bu=float(distance), status="incomplete or multiple contours")
        rows.append(row)
        if i not in centers:
            continue
        # Estimate the tangent from neighbors on the same continuous span.
        lo, hi = i, i
        for _ in range(max(1, stations // 10)):
            if lo - 1 in centers:
                lo -= 1
            if hi + 1 in centers:
                hi += 1
        if hi == lo:
            row["status"] = "isolated section"
            continue
        t = _unit(centers[lo] - centers[hi])
        ring = _section(xyz, edges, faces, centers[i], t)
        measured = _measure(ring, t, normal)
        if measured is not None:
            point, (width, depth) = measured
            row.update(status="closed", center_bu=point.tolist(), toward_tip=t.tolist(),
                       width_bu=float(width), depth_bu=float(depth))
    for before, after in zip(rows, rows[1:]):
        if before["status"] == after["status"] == "closed":
            dot = np.dot(before["toward_tip"], after["toward_tip"])
            after["turn_from_previous_deg"] = float(np.degrees(np.arccos(np.clip(dot, -1, 1))))
    return dict(digit=digit, axis=axis.tolist(), nail_normal=normal.tolist(),
                projected_span_bu=span, sections=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--object", help="Body mesh, optional when unique")
    p.add_argument("--digit", action="append", required=True, help="Selection such as Thumb.R")
    p.add_argument("--stations", type=int, default=17)
    p.add_argument("--out", type=Path)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    candidates = [o for o in bpy.context.view_layer.objects if o.type == 'MESH'
                  and (not a.object or o.name == a.object)
                  and all(d in o.vertex_groups for d in a.digit)]
    if len(candidates) != 1:
        p.error("Choose one mesh with the requested selections using --object")
    obj = candidates[0]
    results = [sections(obj, digit, a.stations) for digit in a.digit]
    summary = [f"{r['digit']} · {sum(s['status'] == 'closed' for s in r['sections'])}/{a.stations} closed"
               for r in results]
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    save(dict(object=obj.name, digits=results), a.out, "sections", obj.name, summary)


if __name__ == "__main__":
    main()
