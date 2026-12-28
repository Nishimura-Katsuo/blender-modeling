"""Cage and evaluated mesh diagnostics in world Blender units. Run in a clean Blender process.
Group membership and edit response do not certify deformation or styling.
"""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import argparse
import math
import runpy
import sys

import bpy
import numpy as np


def _read(items, key, width=1, dtype=np.int32):
    a = np.empty(len(items)*width, dtype=dtype)
    items.foreach_get(key, a)
    return a.reshape(-1, width) if width != 1 else a


def _points(obj, active_key=False):
    key = obj.active_shape_key if active_key else None
    p = _read(key.data if key else obj.data.vertices, "co", 3, np.float32)
    m = np.asarray(obj.matrix_world)
    x = p @ m[:3, :3].T + m[:3, 3]
    if not np.isfinite(x).all():
        raise ValueError(f"Nonfinite geometry on {obj.name}")
    return x


def _dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def _length(v):
    return np.linalg.norm(v, axis=-1)


def _unit(v):
    return v / np.maximum(_length(v)[..., None], 1.e-30)


def quad_report(obj, *, thickness=None, active_key=False):
    """Flag reflex corners and warp. Distance between diagonals is measured along the
    common projected face normal at their projected intersection, for convex quads only.
    Thickness may be a scalar or one positive world distance per mesh polygon.
    """
    me = obj.data
    ids = np.flatnonzero(_read(me.polygons, "loop_total") == 4)
    if not len(ids):
        return dict(quads=0, flagged=0, examples=[])
    corners = _read(me.polygons, "loop_start")[ids, None] + np.arange(4)
    idx = _read(me.loops, "vertex_index")[corners]
    p = _points(obj, active_key)[idx]
    a, b = np.roll(p, -1, axis=1) - p, np.roll(p, 1, axis=1) - p
    cross = np.cross(a, b)
    normal = _unit(cross.sum(axis=1))
    turn = _dot(cross, normal[:, None, :]) / np.maximum(_length(a)*_length(b), 1.e-30)
    minimum = turn.min(axis=1)
    # Each pair of opposite corners supplies the two triangle normals of one split.
    angle = np.degrees(np.arccos(np.clip(_dot(_unit(cross[:, :2]), _unit(cross[:, 2:])), -1, 1)))
    folded = angle.min(axis=1) >= 90
    usable = minimum > 1.e-9
    d, e, offset = p[:, 2]-p[:, 0], p[:, 3]-p[:, 1], p[:, 1]-p[:, 0]
    warp = np.abs(_dot(offset, _unit(np.cross(d, e))))
    warp[~usable] = 0
    ratio = None
    if thickness is not None:
        wall = np.broadcast_to(np.asarray(thickness, float), (len(me.polygons),))[ids]
        if not np.isfinite(wall).all() or (wall <= 0).any():
            raise ValueError("Thickness must be positive and finite in world BU")
        ratio = warp / wall
    flag = ~usable | folded
    if ratio is not None:
        flag |= ratio >= 1

    def detail(i):
        return dict(face=int(ids[i]), vertices=idx[i].tolist(), center=p[i].mean(0).tolist(),
                    min_corner_sine=float(minimum[i]), turns_deg=angle[i].tolist(),
                    warp=float(warp[i]) if usable[i] else None,
                    warp_over_thickness=float(ratio[i]) if usable[i] and ratio is not None else None)

    flags = np.flatnonzero(flag)
    return dict(quads=len(ids), nonpositive_or_degenerate=int((~usable).sum()),
                either_split_90=int((angle.max(1) >= 90).sum()), both_splits_90=int(folded.sum()),
                worst_corner=detail(minimum.argmin()), worst_split=detail(angle.max(1).argmax()),
                largest_warp=detail(warp.argmax() if warp.max() else np.argmax(usable)) if usable.any() else None,
                largest_ratio=detail(np.where(usable, ratio, -1).argmax())
                              if ratio is not None and usable.any() else None,
                flagged=len(flags), examples=[detail(i) for i in flags[np.argsort(minimum[flags])[:8]]],
                flagged_faces=ids[flags].tolist())


def _components(ids, graph):
    todo = set(ids)
    while todo:
        queue = [todo.pop()]
        piece = set(queue)
        while queue:
            more = graph[queue.pop()] & todo
            todo.difference_update(more)
            queue.extend(more)
            piece.update(more)
        yield piece


def _membership(obj, names, threshold):
    if isinstance(names, str):
        names = [names]
    groups = {obj.vertex_groups[n].index: n for n in names}
    if not groups:
        raise ValueError("Supply whole-part group names")
    selected = {n: set() for n in groups.values()}
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in groups and g.weight >= threshold:
                selected[groups[g.group]].add(v.index)
    return selected


def selection_report(obj, names, *, threshold=0.5):
    """Inspect connectivity on each touched shell. Smaller complement pieces are
    potential omissions, including a detached terminal patch, or intentional cutoffs.
    """
    if not 0 <= threshold <= 1:
        raise ValueError("Expected a weight in [0,1]")
    graph = [set() for v in obj.data.vertices]
    for a, b in _read(obj.data.edges, "vertices", 2).tolist():
        graph[a].add(b)
        graph[b].add(a)

    def lengths(subset):
        return sorted((len(p) for p in _components(subset, graph)), reverse=True)

    shells = list(_components(range(len(graph)), graph))
    chosen = _membership(obj, names, threshold)
    counts = Counter(i for ids in chosen.values() for i in ids)
    out = {}
    for name, ids in chosen.items():
        border = {i for i in ids if graph[i] - ids}
        shared = {i for i in ids if counts[i] > 1}
        enclosed = []
        for shell in shells:
            if ids.isdisjoint(shell):
                continue
            parts = sorted(_components(shell - ids, graph), key=len, reverse=True)
            enclosed.extend(sorted(p) for p in parts[1:])

        out[name] = dict(vertices=len(ids), components=lengths(ids), attachment_sizes=lengths(border),
                         possible_omissions=enclosed, shared_boundary=sorted(shared & border),
                         shared_inside=sorted(shared - border))
    return out


def state(obj, *, active_key=False):
    """Take an independent numeric sample. Use active_key only for editable cage controls."""
    me = obj.data
    return dict(points=_points(obj, active_key), edges=_read(me.edges, "vertices", 2),
                loops=_read(me.loops, "vertex_index"), faces=_read(me.polygons, "loop_start"))


def _correspondence(a, b):
    if a["points"].shape != b["points"].shape or any(
            not np.array_equal(a[k], b[k]) for k in ("edges", "loops", "faces")):
        raise ValueError("Topology changed. Compare registered sections or landmarks instead.")


def change(before, after, protected=(), *, epsilon=1.e-7):
    """Compare like-indexed states. Report relative extremes with original local lengths."""
    _correspondence(before, after)
    x, y = before["points"], after["points"]
    keep = np.asarray(list(protected), dtype=np.int64)
    if not len(x) or (keep < 0).any() or (keep >= len(x)).any() or not math.isfinite(epsilon) or epsilon < 0:
        raise ValueError("Check sample, protected indices and movement tolerance")
    move = _length(y-x)
    a, b = before["edges"].T
    l0, l1 = _length(x[a]-x[b]), _length(y[a]-y[b])
    valid = np.flatnonzero(l0 > 0)
    result = dict(maximum=float(move.max()), vertex=int(move.argmax()), moved=int((move > epsilon).sum()),
                  tolerance=epsilon, zero_length_before=int(len(l0)-len(valid)),
                  zero_length_after=int((l1 == 0).sum()))
    if len(keep):
        k = int(keep[move[keep].argmax()])
        result["protected"] = dict(vertex=k, maximum=float(move[k]))
    if len(valid):
        factors = l1[valid]/l0[valid]
        for key, i in (("shortest_ratio", factors.argmin()), ("longest_ratio", factors.argmax())):
            k = int(valid[i])
            result[key] = dict(factor=float(factors[i]), edge=k, vertices=[int(a[k]), int(b[k])],
                               center=((x[a[k]]+x[b[k]])*.5).tolist(),
                               before=float(l0[k]), after=float(l1[k]))
    return result


def _evaluated(obj):
    bpy.context.view_layer.update()
    return state(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


@contextmanager
def _private(obj):
    """Make an unlinked-data editing subject, retaining the actual modifier stack."""
    ctx = bpy.context
    if ctx.mode != "OBJECT" or obj.type != "MESH" or obj.is_evaluated:
        raise ValueError("Choose an original mesh in Object Mode in a disposable scene")
    original = _evaluated(obj)
    active = ctx.view_layer.objects.active
    selection = list(ctx.selected_objects)
    mode = tuple(ctx.tool_settings.mesh_select_mode)
    test = obj.copy()
    me = obj.data.copy()
    try:
        test.data = me
        ctx.scene.collection.objects.link(test)
        test.hide_select = test.hide_viewport = False
        test.hide_set(False)
        ctx.view_layer.update()
        if me.shape_keys and me.shape_keys == obj.data.shape_keys:
            raise RuntimeError("Probe copy shares keys")
        start = _evaluated(test)
        _correspondence(original, start)
        if not np.array_equal(original["points"], start["points"]):
            raise RuntimeError("Copy changed evaluation. Inspect object or collection dependencies.")
        yield test, start
    finally:
        if test.mode == 'EDIT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(test, do_unlink=True)
        if not me.users:
            bpy.data.meshes.remove(me)
        ctx.tool_settings.mesh_select_mode = mode
        ctx.view_layer.objects.active = active
        for item in selection:
            item.select_set(True)
        ctx.view_layer.update()



def group_edit(obj, name, delta=None, *, scale=None, pivot=None, protected=(), evaluated_protected=()):
    """Use Blender's actual Edit Mode selection on an isolated copy. Translate in world BU
    or scale on world axes about a supplied world pivot. Measure the active key's controls
    and evaluated result separately. No mirror, snapping or proportional editing.
    """
    if (delta is None) == (scale is None) or (scale is None) != (pivot is None):
        raise ValueError("Choose translation or scale with pivot")
    options = dict(orient_type="GLOBAL", mirror=False, use_proportional_edit=False, snap=False)
    if delta is not None:
        delta = np.asarray(delta, float)
        if delta.shape != (3,) or not np.isfinite(delta).all() or not _length(delta):
            raise ValueError("Supply a nonzero world-space displacement in BU")
        transform = bpy.ops.transform.translate
        spec = dict(delta=delta.tolist())
        options.update(value=spec["delta"])
    else:
        scale, pivot = np.asarray(scale, float), np.asarray(pivot, float)
        if (scale.shape != (3,) or pivot.shape != (3,) or not np.isfinite([scale,pivot]).all()
                or (scale <= 0).any() or (scale == 1).all()):
            raise ValueError("Supply positive scale factors that change shape and a world pivot")
        transform = bpy.ops.transform.resize
        spec = dict(scale=scale.tolist(), pivot=pivot.tolist())
        options.update(value=spec["scale"], center_override=spec["pivot"])
    with _private(obj) as (test, surface):
        source = state(test, active_key=True)
        group = test.vertex_groups[name]
        expected = _membership(test, [name], 0.5)[name]
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = test
        test.select_set(True)
        test.vertex_groups.active_index = group.index
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="VERT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.vertex_group_select()
        if 'FINISHED' not in transform(**options):
            raise RuntimeError("Group transform cancelled")
        bpy.ops.object.mode_set(mode="OBJECT")
        ids = {v.index for v in test.data.vertices if v.select}
        if not ids:
            raise ValueError(f"Nothing selectable in {name!r}")
        after = state(test, active_key=True)
        moved = set(np.flatnonzero(_length(after["points"]-source["points"]) > 1.e-7).tolist())
        fixed = set()
        if scale is not None:
            shift = (source["points"]-pivot)*(scale-1.)
            fixed = ids & set(np.flatnonzero(_length(shift) <= 1.e-7).tolist())
        return dict(group=name, **spec, selected=len(ids), pivot_stationary=sorted(fixed),
                    missing_above_half=sorted(expected-ids), extra_below_half=sorted(ids-expected),
                    unmoved_selected=sorted(ids-moved-fixed), moved_outside=sorted(moved-ids),
                    active_key=test.active_shape_key.name if test.active_shape_key else None,
                    cage=change(source, after, protected), evaluated=change(surface, _evaluated(test),
                                                                          evaluated_protected),
                    quads=quad_report(test, active_key=True))


def response(obj, controls, delta, *, samples=None):
    """Measure per-control changes on Blender's actual evaluated mesh in world BU.
    Returns (sample_ids, displacements[control, sample, xyz]). Use small sets.
    Each trial shifts the cage and all key positions together, retaining key deltas.
    """
    controls = list(controls)
    d = np.asarray(delta, float)
    if (not controls or len(set(controls)) != len(controls) or min(controls) < 0
            or max(controls) >= len(obj.data.vertices) or d.shape != (3,)
            or not np.isfinite(d).all() or not _length(d)):
        raise ValueError("Check cage controls and nonzero probe displacement in BU")
    with _private(obj) as (test, base):
        n = len(base["points"])
        at = np.arange(n) if samples is None else np.asarray(list(samples), dtype=np.int64)
        if not len(at) or at.min() < 0 or at.max() >= n:
            raise ValueError("Choose valid evaluated sample vertices")
        local = np.linalg.solve(np.asarray(test.matrix_world)[:3, :3], d)
        me = test.data
        result = np.empty((len(controls), len(at), 3))
        for j, i in enumerate(controls):
            rows = [me.vertices[i]]
            if me.shape_keys:
                rows += [k.data[i] for k in me.shape_keys.key_blocks]
            xyz = [v.co.copy() for v in rows]
            for v, p in zip(rows, xyz):
                v.co = np.asarray(p) + local
            if rows[0].co[:] == xyz[0][:]:
                raise ValueError("Probe below coordinate precision")
            me.update()
            if me.shape_keys:
                me.shape_keys.update_tag()
            b = _evaluated(test)
            _correspondence(base, b)
            result[j] = b["points"][at] - base["points"][at]
            for v, p in zip(rows, xyz):
                v.co = p
            me.update()
            if me.shape_keys:
                me.shape_keys.update_tag()
        restored = _evaluated(test)
        _correspondence(base, restored)
        if not np.array_equal(base["points"], restored["points"]):
            raise RuntimeError("Evaluation drifted during the probe")
        return at, result


def spacing_trial(obj, controls, *, fraction=0.15, protected=()):
    """Propose world-space tangent displacements on interior control rows without applying.
    Locks sharp, seam, open and nonmanifold edges. Limit travel to a fraction of
    the shortest incident edge. Caller supplies permitted controls and contact locks.
    """
    if not 0 < fraction <= .5:
        raise ValueError("Choose a trial fraction in (0, 0.5]")
    me = obj.data
    points = _points(obj)
    controls = set(controls) - set(protected)
    if not controls or min(controls) < 0 or max(controls) >= len(points):
        raise ValueError("Choose valid unlocked control indices")
    normal = _unit(_read(me.vertices, "normal", 3, np.float32)
                   @ np.linalg.inv(np.asarray(obj.matrix_world)[:3, :3]))
    count = np.bincount(_read(me.loops, "edge_index"), minlength=len(me.edges))
    graph = {i: [] for i in controls}
    for edge in me.edges:
        a, b = edge.vertices
        if count[edge.index] != 2 or edge.use_edge_sharp or edge.use_seam:
            controls.difference_update((a, b))
        if a in controls:
            graph[a].append(b)
        if b in controls:
            graph[b].append(a)
    moves = {}
    for i in sorted(controls):
        if not graph[i] or not _length(normal[i]):
            continue
        diff = points[graph[i]]-points[i]
        step = diff.mean(0)
        step -= step.dot(normal[i])*normal[i]
        limit = fraction*_length(diff).min()
        moves[i] = step*min(1., limit/max(_length(step), 1.e-30))
    return moves


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--object", required=True)
    p.add_argument("--group", action="append", default=[], help="Compare peer whole-part selections together. Nested groups overlap by design.")
    p.add_argument("--probe", help="One actual Edit Mode group to move on a disposable copy")
    transform = p.add_mutually_exclusive_group()
    transform.add_argument("--delta", type=float, nargs=3, help="World displacement in BU for the probe")
    transform.add_argument("--scale", type=float, nargs=3, help="Positive global XYZ scale factors")
    p.add_argument("--pivot", type=float, nargs=3, help="World center in BU for --scale")
    p.add_argument("--out", type=Path)
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if (bool(a.probe) != bool(a.delta or a.scale) or bool(a.scale) != bool(a.pivot)
            or not (a.group or a.probe)):
        p.error("Use --group or --probe with either --delta or --scale and --pivot")
    obj = bpy.context.view_layer.objects[a.object]
    rows = selection_report(obj, a.group + ([a.probe] if a.probe else []))
    data = dict(object=obj.name, groups=rows)
    issues = [f"{n} · vertices {v['vertices']}, components {len(v['components'])}, "
              f"possible omissions {len(v['possible_omissions'])}, shared interior {len(v['shared_inside'])}"
              for n, v in rows.items() if len(v["components"]) != 1 or v["possible_omissions"]
              or v["shared_inside"] or len(v["attachment_sizes"]) != 1]
    if a.probe:
        test = data["edit"] = group_edit(obj, a.probe, a.delta, scale=a.scale, pivot=a.pivot)
        for key in ("cage", "evaluated"):
            r = test[key]
            if "longest_ratio" in r:
                issues.insert(0, f"{a.probe} {key} · {r['moved']} moved, edge factors "
                              f"{r['shortest_ratio']['factor']:.4g} to {r['longest_ratio']['factor']:.4g}")
        if any(test[k] for k in ("unmoved_selected", "moved_outside", "extra_below_half", "missing_above_half")):
            issues.insert(0, "Inspect selection and movement differences")
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    save(data, a.out, "edit", f"{obj.name} · groups {len(rows)}", issues)


if __name__ == "__main__":
    main()
