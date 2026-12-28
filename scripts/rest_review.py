"""Measure rest joints, evaluated joints and source skin assignments without saving."""
import argparse
import runpy
import math
from pathlib import Path
import sys

import bpy


def bindings(armature):
    """Report raw groups only. Masks, modifiers and envelopes can change effective weights."""
    deform = {bone.name for bone in armature.data.bones if bone.use_deform}
    counts = {name: 0 for name in deform}
    meshes, rigid = [], []
    for obj in bpy.context.view_layer.objects:
        if obj.parent == armature and obj.parent_type == 'BONE':
            rigid.append(dict(object=obj.name, bone=obj.parent_bone))
        if obj.type != 'MESH':
            continue
        mods = [m for m in obj.modifiers if m.type == 'ARMATURE' and m.object == armature]
        if not mods:
            continue
        names = {g.index: g.name for g in obj.vertex_groups if g.name in deform}
        no_group = unnormalized = max_groups = 0
        for vertex in obj.data.vertices:
            weights = [w for w in vertex.groups if w.group in names and w.weight > 0]
            if not weights:
                no_group += 1
                continue
            max_groups = max(max_groups, len(weights))
            if abs(sum(w.weight for w in weights)-1) > 1e-4:
                unnormalized += 1
            for w in weights:
                counts[names[w.group]] += 1
        meshes.append(dict(object=obj.name, vertices=len(obj.data.vertices),
                           no_positive_deform_group=no_group, max_influences=max_groups,
                           nonunit_positive_sums=unnormalized,
                           modifiers=[dict(name=m.name, enabled=m.show_viewport,
                                           groups=m.use_vertex_groups, envelopes=m.use_bone_envelopes,
                                           mask=m.vertex_group) for m in mods]))
    return meshes, rigid, counts


def review(armature, chains):
    """Return locations in armature space, ignoring object transforms."""
    rig = armature.data
    for chain in chains:
        if len(chain) < 2:
            raise ValueError("Each chain needs at least two joints")
        for name in chain:
            if name not in rig.bones:
                raise ValueError(f"Missing bone {name!r} in {armature.name!r}")
    saved = rig.pose_position
    try:
        if saved != "POSE":
            rig.pose_position = "POSE"
        bpy.context.view_layer.update()
        evaluated = armature.evaluated_get(bpy.context.evaluated_depsgraph_get())
        posed = {p.name: (p.head.copy(), p.tail.copy()) for p in evaluated.pose.bones}
    finally:
        if saved != "POSE":
            rig.pose_position = saved
            bpy.context.view_layer.update()
    meshes, rigid, counts = bindings(armature)
    bones = {}
    for bone in rig.bones:
        head, tail = posed[bone.name]
        bones[bone.name] = dict(
            parent=bone.parent.name if bone.parent else None,
            children=[c.name for c in bone.children],
            deform=bone.use_deform, connected=bone.use_connect,
            assigned_vertices=counts.get(bone.name, 0),
            rest_head=list(bone.head_local), rest_tail=list(bone.tail_local),
            posed_head=list(head), posed_tail=list(tail),
            rest_axes=[list(axis) for axis in bone.matrix_local.to_3x3().col],
        )
    result = []
    for chain in chains:
        links = []
        for a, b in zip(chain, chain[1:]):
            links.append(dict(start=a, end=b, direct_child=bones[b]["parent"] == a,
                              rest_gap=(rig.bones[a].tail_local-rig.bones[b].head_local).length,
                              posed_gap=(posed[a][1]-posed[b][0]).length))
        def bends(points):
            values = []
            for a, b, c in zip(points, points[1:], points[2:]):
                first, second = b-a, c-b
                values.append(math.degrees(first.angle(second))
                              if first.length and second.length else None)
            return values
        result.append(dict(joints=chain, links=links,
                           rest_bend_degrees=bends([rig.bones[n].head_local for n in chain]),
                           posed_bend_degrees=bends([posed[n][0] for n in chain])))
    action = armature.animation_data and armature.animation_data.action
    return dict(armature=armature.name, frame=bpy.context.scene.frame_current,
                action=action.name if action else None, mesh_bindings=meshes, rigid_parents=rigid,
                saved_display=saved, space="ARMATURE", bones=bones, chains=result)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--armature")
    parser.add_argument("--chain", action="append", nargs="+", default=[])
    parser.add_argument("--out", type=Path)
    opts = parser.parse_args(argv)
    rigs = [o for o in bpy.context.view_layer.objects if o.type == "ARMATURE"
            and (opts.armature is None or o.name == opts.armature)]
    if len(rigs) != 1:
        parser.error("Choose one armature in the active view layer with --armature")
    report = review(rigs[0], opts.chain)
    save = runpy.run_path(str(Path(__file__).with_name("review_io.py")))["save_report"]
    flags = [f"{r['start']} to {r['end']} · rest gap {r['rest_gap']:.5g} · posed gap {r['posed_gap']:.5g}"
             for chain in report["chains"] for r in chain["links"]
             if not r["direct_child"] or max(r["rest_gap"], r["posed_gap"]) > 1.e-6]
    gaps = len(flags)
    for binding in report["mesh_bindings"]:
        missing = binding["no_positive_deform_group"]
        nonunit = binding["nonunit_positive_sums"]
        if missing or nonunit:
            flags.append(f"{binding['object']} · raw groups · {missing} unassigned, {nonunit} nonunit sums")
    save(report, opts.out, "rest",
         f"{report['armature']} · {len(report['bones'])} bones · {gaps} links and "
         f"{len(flags)-gaps} bindings to inspect", flags)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
