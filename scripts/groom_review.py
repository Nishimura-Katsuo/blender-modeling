"""Sample fine hair against its evaluated skin, including strand radius.

For Blender Curves with embedded roots and an outward-facing, closed surface.
Run on a copy. Mesh normals give an approximate side near corners. A crossing
between consecutive samples can be missed. No ray or simulation guarantee.
"""
import argparse
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def _read(items, field, size=1, dtype="f4"):
    values = np.empty(len(items) * size, dtype=dtype)
    items.foreach_get(field, values)
    return values if size == 1 else values.reshape(-1, size)


def _samples(ob):
    # Request evaluated points along splines, including between the controls.
    copy = ob.copy()
    group = bpy.data.node_groups.new("Sample strands", 'GeometryNodeTree')
    try:
        bpy.context.scene.collection.objects.link(copy)
        group.is_modifier = True
        for side in ('INPUT', 'OUTPUT'):
            group.interface.new_socket(name="Geometry", in_out=side, socket_type='NodeSocketGeometry')
        source = group.nodes.new('NodeGroupInput')
        sample = group.nodes.new('GeometryNodeResampleCurve')
        target = group.nodes.new('NodeGroupOutput')
        if "Mode" in sample.inputs:
            sample.inputs["Mode"].default_value = 'Evaluated'
        else:
            sample.mode = 'EVALUATED'
        group.links.new(source.outputs[0], sample.inputs["Curve"])
        group.links.new(sample.outputs["Curve"], target.inputs[0])
        copy.modifiers.new("Evaluate splines", 'NODES').node_group = group
        deps = bpy.context.evaluated_depsgraph_get()
        data = copy.evaluated_get(deps).data
        offsets = _read(data.curve_offset_data, "value", dtype="i4")
        points = _read(data.attributes["position"].data, "vector", 3)
        radii = _read(data.attributes["radius"].data, "value")
        attr = data.attributes.get("Attached")
        valid = (_read(attr.data, "value", dtype="?") if attr and attr.domain == 'CURVE'
                 and attr.data_type == 'BOOLEAN' else None)
        return offsets, points, radii, valid
    finally:
        bpy.data.objects.remove(copy, do_unlink=True)
        bpy.data.node_groups.remove(group)
        bpy.context.view_layer.update()


def review(ob):
    """Return sample-based warnings with zero-based strand indices. Distances in world BU."""
    if ob.type != 'CURVES' or not ob.data.surface or ob.data.surface.type != 'MESH':
        raise ValueError("Choose hair Curves with a mesh surface")
    skin = ob.data.surface
    offsets, points, radii, attached = _samples(ob)
    if (len(offsets) < 2 or np.any(np.diff(offsets) < 2) or offsets[-1] != len(points)
            or len(radii) != len(points) or not np.isfinite(points).all()
            or not np.isfinite(radii).all() or np.any(radii < 0)):
        raise ValueError("Expected finite open splines, two or more samples each and valid radii")
    deps = bpy.context.evaluated_depsgraph_get()
    matrix = np.array(skin.evaluated_get(deps).matrix_world)
    scale = np.linalg.norm(matrix[:3, 0])
    basis = matrix[:3, :3]
    if (not np.allclose(matrix, np.array(ob.evaluated_get(deps).matrix_world), rtol=0, atol=1e-7)
            or scale <= 0 or not np.allclose(basis.T @ basis / scale**2, np.eye(3), atol=1e-6)):
        raise ValueError("Hair and skin need the same uniformly scaled coordinate frame")
    tree = BVHTree.FromObject(skin, deps)

    def signed(p):
        v = Vector(p)
        hit, normal, _, distance = tree.find_nearest(v)
        return distance if (v - hit).dot(normal) >= 0 else -distance

    heights = np.fromiter(map(signed, points), float, count=len(points))
    gap = heights - radii
    starts, ends = offsets[:-1], offsets[1:] - 1

    def returns(values):
        inside = values <= 0
        back = np.zeros(len(values), dtype=bool)
        back[1:] = ~inside[:-1] & inside[1:]
        back[starts] = False  # The preceding sample belongs to a different strand.
        return np.logical_or.reduceat(back, starts)

    flags = dict(root_outside=heights[starts] > 0,
                 never_exits=np.maximum.reduceat(heights, starts) <= 0,
                 center_returns=returns(heights), radius_returns=returns(gap),
                 tip_inside=heights[ends] < 0, tip_within_radius=gap[ends] <= 0)
    if attached is not None:
        if len(attached) != len(starts):
            raise ValueError("Expected one Attached value per strand")
        flags["unattached"] = ~attached
    return dict(groom=ob.name, surface=skin.name, strands=len(starts), samples=len(points),
                attached_attribute=attached is not None,
                minimum_tip_clearance_bu=float(gap[ends].min() * scale),
                flags={label: np.flatnonzero(mask).tolist() for label, mask in flags.items()})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--groom", action="append", help="Name of a hair object. Repeat or omit for all bound hair.")
    p.add_argument("--out", type=Path)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    objects = bpy.context.view_layer.objects
    hair = ([objects[name] for name in a.groom] if a.groom
            else [o for o in objects if o.type == 'CURVES' and o.data.surface])
    if not hair:
        p.error("No bound hair in this view layer")
    records = [review(ob) for ob in hair]
    issues = [f"{r['groom']} · {label} {len(ids)}" for r in records
              for label, ids in r["flags"].items() if ids]
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    save(records, a.out, "groom", f"{len(records)} grooms · {len(issues)} flagged categories", issues)


if __name__ == "__main__":
    main()
