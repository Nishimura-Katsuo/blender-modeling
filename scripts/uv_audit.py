"""Inspect a single paint atlas at cage and modifier output in background Blender.
Use one call per shared UV space. A uniform negative chart can be intentional.
Only tests positive-area overlaps larger than the stated UV tolerance.
"""
import argparse
import math
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

_read = runpy.run_path(str(Path(__file__).with_name("edit_checks.py")))["_read"]


def _cross(a, b):
    return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]


def _area(uv):
    return .5*_cross(uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0])


def _pairs(points, gap=0.):
    """Bounded batches of candidate box pairs. Touching counts for padding queries."""
    low, high = points.min(1), points.max(1)
    order = low[:, 0].argsort(kind="stable")
    low, high = low[order], high[order]
    ends = np.searchsorted(low[:, 0], high[:, 0] + gap, side="right")
    buf, size = [], 0
    for i, end in enumerate(ends):
        if end <= i+1:
            continue
        b = slice(i+1, end)
        js = np.flatnonzero((low[b, 1] <= high[i, 1]+gap) & (high[b, 1] >= low[i, 1]-gap)) + i+1
        if len(js):
            buf.append(np.column_stack((np.full(len(js), order[i]), order[js])))
            size += len(js)
        if size >= 30000:
            yield np.concatenate(buf)
            buf, size = [], 0
    if size:
        yield np.concatenate(buf)


def _charts(uv, verts, tolerance):
    """Pair triangles only across an actual two-sided mesh edge with matching endpoint UVs.
    Internal loop-triangle diagonals participate just like edges within an island.
    """
    n = len(uv)
    idx = verts.ravel()
    i = np.arange(len(idx))
    nxt = i//3*3 + (i+1)%3
    lt = idx < idx[nxt]
    a, b = np.where(lt, i, nxt), np.where(lt, nxt, i)
    key = idx[a].astype(np.int64)*(1+int(idx.max()))+idx[b]
    order = key.argsort()
    starts = np.r_[0, np.flatnonzero(np.diff(key[order]))+1]
    degree = np.diff(np.r_[starts, len(key)])
    active = starts[degree == 2]
    one, two = order[active], order[active+1]
    p = uv.reshape(-1, 2)
    diff = np.maximum(np.abs(p[a[one]]-p[a[two]]).max(1), np.abs(p[b[one]]-p[b[two]]).max(1))
    ok = diff <= tolerance
    left, right = one[ok], two[ok]
    boundary = np.ones(len(idx), bool)
    boundary[left] = boundary[right] = False
    # Connected components using vectorized hooking and path compression.
    parent = np.arange(n)
    x, y = left//3, right//3
    while len(x):
        lo, hi = np.minimum(parent[x], parent[y]), np.maximum(parent[x], parent[y])
        active = lo != hi
        if not active.any():
            break
        x, y = lo[active], hi[active]
        np.minimum.at(parent, y, x)
        while not np.array_equal(parent, parent[parent]):
            parent = parent[parent]
    _, labels = np.unique(parent, return_inverse=True)
    ends = np.flatnonzero(boundary)
    return (labels, ends//3, np.stack((p[ends], p[nxt[ends]]), 1),
            dict(max_joined_noise=float(diff[ok].max(initial=0.)),
                 nonmanifold_edges=int((degree > 2).sum()), boundary_sides=len(ends)))


def _overlaps(uv, verts, area, chart, tol, join):
    # Orient each triangle CCW. Intersect strict intervals on all six edge normals.
    keep = np.flatnonzero(np.abs(area) > 1.e-14)
    t, ids = uv[keep].copy(), verts[keep].copy()
    neg = area[keep] < 0
    t[neg], ids[neg] = t[neg, ::-1], ids[neg, ::-1]

    def test(a, b):
        edge = np.roll(a, -1, axis=1)-a
        other = _cross(edge[:, :, None], b[:, None]-a[:, :, None])
        span = _cross(edge, np.roll(a, 1, axis=1)-a)
        eps = tol*np.linalg.norm(edge, axis=2)
        return ((other.max(2) > eps) & (other.min(2) < span-eps)).all(1)

    count = noise = 0
    for pack in _pairs(t):
        x, y = pack.T
        valid = test(t[x], t[y]) & test(t[y], t[x])
        x, y = x[valid], y[valid]
        if not len(x):
            continue
        # Roundoff only at shared mesh vertices within a verified UV island.
        a, b = t[x], t[y].copy()
        same = (ids[x, :, None] == ids[y, None, :]) & (chart[keep[x]] == chart[keep[y]])[:, None, None]
        gap = np.abs(a[:, :, None]-b[:, None]).max(-1)
        ii, jj, kk = np.where(same & (gap <= join))
        b[ii, kk] = a[ii, jj]
        valid = test(a, b) & test(b, a)
        noise += int((~valid).sum())
        count += int(valid.sum())
        yield keep[x[valid]], keep[y[valid]], noise, count


def _padding(seg, charts, limit):
    """Return the closest inter-island boundary pair within the requested search distance."""
    best, witness = limit, None
    for pairs in _pairs(seg, limit):
        ii, jj = pairs.T
        disjoint = charts[ii] != charts[jj]
        i, j = ii[disjoint], jj[disjoint]
        if not len(i):
            continue
        a, b = seg[i], seg[j]
        # Test segment crossings (also relevant when a triangle collapsed).
        d, e = a[:, 1]-a[:, 0], b[:, 1]-b[:, 0]
        f = b[:, 0]-a[:, 0]
        denom = _cross(d, e)
        with np.errstate(divide="ignore", invalid="ignore"):
            u, v = _cross(f, e)/denom, _cross(f, d)/denom
        cross = np.flatnonzero((u >= 0) & (u <= 1) & (v >= 0) & (v <= 1))
        if len(cross):
            k = cross[0]
            p = a[k, 0]+u[k]*d[k]
            return 0., (i[k], j[k], p, p)
        for x, y, ix, iy in ((a, b, i, j), (b, a, j, i)):
            edge = y[:, 1]-y[:, 0]
            for pt in (x[:, 0], x[:, 1]):
                t = ((pt-y[:, 0])*edge).sum(1)/np.maximum((edge*edge).sum(1), 1.e-30)
                close = y[:, 0]+t.clip(0, 1)[:, None]*edge
                dist = np.linalg.norm(pt-close, axis=1)
                k = dist.argmin()
                if dist[k] <= best:
                    best = float(dist[k])
                    witness = ix[k], iy[k], pt[k], close[k]
    return best, witness


def _sample(obj, name, mask):
    mesh = obj.data
    layer = mesh.uv_layers.get(name) if name is not None else mesh.uv_layers.active
    if not layer or not len(mesh.polygons):
        raise ValueError(f"Need UV layer {name or '(active)'} and faces on {obj.name}")
    faces = _read(mesh.loop_triangles, "polygon_index")
    if callable(mask):
        mask = mask(obj)
    if mask is None:
        mask = np.ones(len(mesh.polygons), bool)
    mask = np.asarray(mask)
    if mask.dtype != bool or mask.shape != (len(mesh.polygons),):
        raise ValueError("Use a boolean mask indexed by polygon at this stage")
    take = np.flatnonzero(mask[faces])
    if not len(take):
        raise ValueError(f"Mask selected no UV faces on {obj.name}")
    loops = _read(mesh.loop_triangles, "loops", 3)[take]
    idx = _read(mesh.loop_triangles, "vertices", 3)[take]
    uv = _read(layer.data, "uv", 2, np.float32)[loops].astype(float)
    mat = np.asarray(obj.matrix_world)
    xyz = _read(mesh.vertices, "co", 3, np.float32) @ mat[:3, :3].T + mat[:3, 3]
    if not np.isfinite(xyz).all() or not np.isfinite(uv).all():
        raise ValueError("Nonfinite UVs or positions")
    return dict(name=obj.name, layer=layer.name, xyz=xyz, idx=idx, uv=uv, poly=faces[take],
                triangles=take, skipped=int((~mask).sum()), outside=int(((uv < 0) | (uv > 1)).any(2).sum()))


def _distortion(uv, xyz, resolution, describe):
    # Tangent-plane triangle Jacobian, independent of geometric normal direction.
    u, v = xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]
    length = np.linalg.norm(u, axis=1)
    area2 = np.linalg.norm(np.cross(u, v), axis=1)
    valid = np.flatnonzero((area2 > 0) & (np.abs(_area(uv)) > 1.e-14))
    if not len(valid):
        return dict(measured=0)
    span = length[valid]
    x = (u[valid]*v[valid]).sum(1)/span
    y = area2[valid]/span
    a = (uv[valid, 1]-uv[valid, 0])/span[:, None]
    b = (uv[valid, 2]-uv[valid, 0]-x[:, None]*a)/y[:, None]
    det = np.abs(_cross(a, b))
    total = (a*a+b*b).sum(1)
    largest_sq = .5*(total + np.sqrt(np.maximum(total**2-4*det**2, 0.)))
    stretch = largest_sq / np.maximum(det, 1.e-30)
    return dict(measured=len(valid), zero_world_area=int((area2 == 0).sum()),
                density_px_per_bu_p05_p50_p95=np.percentile(np.sqrt(det)*resolution, [5, 50, 95]).tolist(),
                stretch_p50_p95_max=np.percentile(stretch, [50, 95, 100]).tolist(),
                worst=describe(valid[stretch.argmax()]))


def audit(objects, *, uv_name=None, masks=None, resolution=4096, gap_px=8.,
          join_tolerance=5.e-7, overlap_tolerance=1.e-9, expected_sign=None):
    """Audit objects that share one square UV tile. Inputs may be source or evaluated.
    Masks map object names to boolean polygon arrays or callables on the current object.
    expected_sign may be +1, -1 or a mapping from object name to expected orientation.
    Without one, compare to each island's dominant signed area and report negative islands.
    """
    if (not all(map(math.isfinite, (resolution, gap_px, join_tolerance, overlap_tolerance)))
            or resolution <= 0 or gap_px < 0 or min(join_tolerance, overlap_tolerance) < 0):
        raise ValueError("Check texture size, gap and UV tolerances")
    objects = list(objects)
    names = {o.name for o in objects}
    if not objects or len(names) != len(objects) or set(masks or {})-names:
        raise ValueError("Choose unique mesh objects and matching mask names")
    if isinstance(expected_sign, dict) and set(expected_sign)-names:
        raise ValueError("Unknown object in orientation map")
    rows = [_sample(o, uv_name, (masks or {}).get(o.name)) for o in objects]
    uv = np.concatenate([r["uv"] for r in rows])
    verts = np.concatenate([r["idx"]+k for r, k in zip(rows, np.cumsum([0]+[len(r["xyz"]) for r in rows[:-1]]))])
    owner = np.repeat(np.arange(len(rows)), [len(r["idx"]) for r in rows])
    poly = np.concatenate([r["poly"] for r in rows])
    triangles = np.concatenate([r["triangles"] for r in rows])
    chart, edge_tri, segments, stats = _charts(uv, verts, join_tolerance)
    area = _area(uv)
    sign = np.where(np.abs(area) > 1.e-14, np.sign(area), 0).astype(int)
    count = np.bincount(chart)
    pos = np.bincount(chart[sign > 0], minlength=len(count))
    neg = np.bincount(chart[sign < 0], minlength=len(count))
    dominant = np.where(np.bincount(chart, weights=area) >= 0, 1, -1)
    bases = np.unique(chart, return_index=True)[1]
    expected = dominant.copy()
    if expected_sign is not None:
        for i, start in enumerate(bases):
            s = (expected_sign.get(rows[owner[start]]["name"], dominant[i])
                 if isinstance(expected_sign, dict) else expected_sign)
            if s not in (-1, 1):
                raise ValueError("Expected signs must be +1 or -1")
            expected[i] = s
    flips = np.flatnonzero((sign != 0) & (sign != expected[chart]))
    mixed = (pos > 0) & (neg > 0)

    def describe(j):
        return dict(object=rows[owner[j]]["name"], face=int(poly[j]), triangle=int(triangles[j]),
                    chart=int(chart[j]))

    stats.update(triangles=len(uv), summed_area=float(np.abs(area).sum()), charts=len(count),
                 resolution=resolution, join_tolerance=join_tolerance, overlap_tolerance=overlap_tolerance,
                 mixed_charts=int(mixed.sum()), negative_charts=int(((neg > 0) & (pos == 0)).sum()),
                 flipped=len(flips), empty_triangles=int((sign == 0).sum()),
                 flipped_examples=[describe(j) for j in flips[:12]],
                 empty_examples=[describe(j) for j in np.flatnonzero(sign == 0)[:12]],
                 orientation="Per chart, dominant UV area unless explicitly specified",
                 signed_charts=[dict(describe(j), positive=int(pos[i]), negative=int(neg[i]),
                                     expected=int(expected[i])) for i, j in enumerate(bases)],
                 parts=[dict(name=r["name"], layer=r["layer"], masked_faces=r["skipped"],
                             triangles=len(r["uv"]), outside_tile_corners=r["outside"]) for r in rows])
    stats["distortion"] = _distortion(uv, np.concatenate([r["xyz"] for r in rows])[verts],
                                       resolution, describe)
    tile = np.minimum(uv, 1-uv).min(axis=(1, 2))
    stats.update(tile_margin_px=float(tile.min()*resolution), tile_witness=describe(tile.argmin()))
    examples, within_examples, between_examples = [], [], []
    noise = total = between = 0
    for x, y, noise, total in _overlaps(uv, verts, area, chart, overlap_tolerance, join_tolerance):
        cross = owner[x] != owner[y]
        between += int(cross.sum())
        for target, subset in ((examples, None), (within_examples, False), (between_examples, True)):
            if len(target) >= 12:
                continue
            idx = range(min(len(x), 12-len(target))) if subset is None else np.flatnonzero(
                cross == subset)[:12-len(target)]
            target.extend([describe(x[i]), describe(y[i])] for i in idx)
    stats.update(overlap_pairs=total, between_objects=between, within_objects=total-between,
                 overlap_examples=examples, within_examples=within_examples, between_examples=between_examples,
                 same_vertex_roundoff_pairs=noise, gap_search_px=gap_px,
                 min_gap_within_search_px=None, gap_witness=None)
    if total:
        stats["padding"] = "Resolve overlaps first"
    elif len(count) < 2:
        stats["padding"] = "Single island"
    else:
        low, hit = _padding(segments, chart[edge_tri], gap_px/resolution)
        if hit is not None:
            i, j, x, y = hit
            stats["gap_witness"] = [dict(describe(edge_tri[k]), uv=p.tolist()) for k, p in ((i, x), (j, y))]
            stats["min_gap_within_search_px"] = low*resolution
            stats["padding"] = "Gap within search distance"
        else:
            stats["padding"] = "No island pair within search distance"
    return stats


def exterior_mask(obj, deps, uv_name=None):
    """Identify original material faces after Solidify and Bevel on a private, verified copy.
    Assumes the original shell is the intended paint side. Other stacks need explicit masks.
    """
    current = obj.evaluated_get(deps)
    mods = [m.type for m in current.modifiers if m.show_viewport]
    n = len(current.data.polygons)
    if 'SOLIDIFY' not in mods and 'BEVEL' not in mods:
        return np.ones(n, bool)
    before = _sample(current, uv_name, None)
    transform = np.asarray(current.matrix_world).copy()
    old = _read(current.data.polygons, "material_index")
    test = obj.copy()
    me = obj.data.copy()
    tags = []
    try:
        test.data = me
        bpy.context.scene.collection.objects.link(test)
        test.hide_viewport = False
        test.hide_set(False)

        def add(name):
            tags.append(bpy.data.materials.new(name))
            me.materials.append(tags[-1])
            return len(me.materials)-1

        if not len(me.materials):
            add("Source")
        split = len(me.materials)
        if old.max(initial=0) >= split:
            raise ValueError("Unexpected generated material slots. Supply an explicit mask.")
        inside, rim, bevel = add("Lining"), add("Wall"), add("Fillet")
        for m in test.modifiers:
            if m.show_viewport and m.type == 'SOLIDIFY':
                if m.use_rim_only or m.use_flip_normals:
                    raise ValueError("Reversed or rim-only shell requires an explicit paint mask")
                m.material_offset, m.material_offset_rim = inside, rim
                if m.material_offset < split or m.material_offset_rim < split:
                    raise ValueError("Insufficient material tag range")
            if m.show_viewport and m.type == 'BEVEL':
                m.material = bevel
                if m.material != bevel:
                    raise ValueError("Bevel tag not retained")
        bpy.context.view_layer.update()
        tagged = test.evaluated_get(deps)
        after = _sample(tagged, uv_name, None)
        # Match topology and coordinates exactly. Bevel may round generated UVs
        # by one float step when material indices change. Only use the tags here.
        ulp = np.spacing(np.abs(before["uv"]).astype(np.float32))
        if (not np.array_equal(np.asarray(tagged.matrix_world), transform) or
                any(not np.array_equal(before[k], after[k]) for k in ("xyz", "idx", "poly")) or
                np.any(np.abs(before["uv"]-after["uv"]) > 2*ulp)):
            raise ValueError("Face tagging altered geometry or UVs. Supply an explicit paint mask.")
        result = _read(tagged.data.polygons, "material_index") < split
        if not result.any() or ('SOLIDIFY' in mods and result.all()):
            raise ValueError("Could not establish a paintable shell")
        return result
    finally:
        bpy.data.objects.remove(test, do_unlink=True)
        if not me.users:
            bpy.data.meshes.remove(me)
        for material in tags:
            if not material.users:
                bpy.data.materials.remove(material)
        bpy.context.view_layer.update()



def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--object", action="append", help="Repeat for meshes sharing an atlas")
    group.add_argument("--collection")
    p.add_argument("--uv", help="Layer name, otherwise active on each object")
    p.add_argument("--resolution", type=int, default=4096)
    p.add_argument("--gap-px", type=float, default=8.)
    p.add_argument("--join-tolerance", type=float, default=5.e-7)
    p.add_argument("--overlap-tolerance", type=float, default=1.e-9)
    p.add_argument("--expected-sign", type=int, choices=[1, -1])
    p.add_argument("--exterior", action="store_true", help="Mask generated Solidify and Bevel faces")
    p.add_argument("--exclude-material", action="append", default=[])
    p.add_argument("--out", type=Path)
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    studio = runpy.run_path(str(Path(__file__).with_name("preview_studio.py")))
    layer = bpy.context.view_layer
    objects = ([layer.objects[n] for n in args.object] if args.object else
               sorted((o for o in bpy.data.collections[args.collection].all_objects
                       if o.name in layer.objects and o.type == "MESH"), key=lambda o: o.name))
    if not objects or any(o.type != "MESH" for o in objects):
        p.error("Choose mesh objects in the active view layer")
    results = {}
    messages = []
    with studio["_study_modifiers"](objects, "render") as dg:
        for stage in ("cage", "evaluated"):
            visible = {}
            if stage == "evaluated" and args.exterior:
                visible = {o.name: exterior_mask(o, dg, args.uv) for o in objects}
            current = [o.evaluated_get(dg) for o in objects] if stage == "evaluated" else objects
            if args.exclude_material:
                for o in current:
                    excluded = [i for i, slot in enumerate(o.material_slots)
                                if slot.material and slot.material.name in args.exclude_material]
                    visible[o.name] = (visible.get(o.name, True) &
                                       ~np.isin(_read(o.data.polygons, "material_index"), excluded))
            r = results[stage] = audit(current, masks=visible, uv_name=args.uv, resolution=args.resolution,
                                       gap_px=args.gap_px, join_tolerance=args.join_tolerance,
                                       overlap_tolerance=args.overlap_tolerance, expected_sign=args.expected_sign)
            gap = r["min_gap_within_search_px"]
            finding = f"{gap:.2f} px" if gap is not None else r["padding"]
            messages.append(f"{stage} · {r['charts']} islands · {r['flipped']} flipped · "
                            f"{r['empty_triangles']} collapsed · overlaps {r['within_objects']} within, "
                            f"{r['between_objects']} between meshes · tile {r['tile_margin_px']:.2f} px · {finding}")
            examples = r["flipped_examples"] or r["empty_examples"] or next(iter(r["overlap_examples"]), [])
            if examples:
                messages.append("Inspect " + ", ".join(f"{f['object']} face {f['face']}" for f in examples[:2]))
    if any(r["between_objects"] for r in results.values()):
        messages.insert(0, "Confirm shared paint target. Different tiles can have the same UV layer name.")
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    save(results, args.out, "uv", f"One atlas · meshes {len(objects)}", messages)


if __name__ == "__main__":
    main()
