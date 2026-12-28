"""Export a standalone diagnostic WebGL 2 viewer from a saved Blender scene.
Run in background with --disable-autoexec. No scene is saved. This is a geometry
inspection light, not a renderer for the source materials, shadows or occlusion.
"""
import argparse
import base64
from contextlib import ExitStack
import gzip
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
studio = runpy.run_path(str(HERE/"preview_studio.py"))
curv = studio["CURVATURE"]
read = curv["_read"]


def sample_mesh(obj, cage=False, compare=False):
    """Return only independent arrays. Face confidence must survive tessellation."""
    m = obj.data
    p = read(m.vertices, "co", 3, np.float32)
    n = read(m.vertex_normals, "vector", 3, np.float32)
    tr = read(m.loop_triangles, "vertices", 3)
    ids = read(m.loop_triangles, "polygon_index")
    if not len(tr) or not np.isfinite(p).all() or not np.isfinite(n).all():
        raise ValueError(f"No finite triangulated surface on {obj.name}")
    row = dict(name=obj["study_source"], p=p, normal=n, tris=tr, edge=read(m.edges, "vertices", 2),
               faces=read(m.polygons, "loop_start"), corners=read(m.loops, "vertex_index"),
               status=np.zeros(len(ids), np.uint8), fields=[], reports=[])
    if cage:
        return row
    first = None
    for j in range(1 + int(compare)):
        f = curv["from_mesh"](m, respect_uv_seams=(j == 0), with_variation=True)
        valid = [curv["visible_faces"](m, f, k) for k in ("error", "k_max", "variation")]
        # The three validity sets nest. Values 0/1/2/3 represent successively more coverage.
        level = sum(mask.astype(np.uint8) for mask in valid)
        row["status"] |= level[ids] << (2*j)
        attr = np.column_stack([f[k] for k in ("k_max", "k_min", "error", "variation")])
        attr = np.where(np.isfinite(attr), attr, 0.).astype("<f4")
        if not np.isfinite(attr).all():
            raise ValueError("Field exceeds viewer precision. Check scale or tiny edges.")
        row["fields"].append(attr)
        summary = dict(respect_uv_seams=j == 0, masked_faces=int((~valid[1]).sum()),
                       variation_masked=int((~valid[2]).sum()), peak=f["variation_peak"])
        if first is None:
            first = f
        else:
            summary["coverage_change"] = curv["compare_fit"](m, first, f)
        row["reports"].append(summary)
    return row


def snapshot(objects, compare=False, hidden=()):
    """Match the pose, render subdivision, control-edge and outline rules of preview_studio."""
    result = {}
    for stage in ("surface", "cage"):
        with ExitStack() as resources:
            mat = studio["_flat_material"]("Inspection", (.5, .5, .5))
            resources.callback(bpy.data.materials.remove, mat)
            use_cage = stage == "cage"
            copies = studio["_snapshot"](objects, mat, set(hidden), use_cage, resources)
            result[stage] = [sample_mesh(o, use_cage, compare) for o in copies]
    return result


def add_changes(before, after):
    """Signed movement along the baseline normal plus magnitude of tangent travel."""
    old = {r["name"]: r for r in before["surface"]}
    if old.keys() != {r["name"] for r in after["surface"]}:
        raise ValueError("Correspondence needs the same set of surfaces")
    for b in after["surface"]:
        a = old[b["name"]]
        if (a["p"].shape != b["p"].shape or any(not np.array_equal(a[k], b[k])
                                                for k in ("faces", "corners", "edge"))):
            raise ValueError(f"Connectivity differs on {b['name']}. Omit --corresponding.")
        delta = b["p"].astype(float)-a["p"]
        normals = a["normal"].astype(float)
        length = np.linalg.norm(normals, axis=1)
        if (length < 1.e-8).any():
            raise ValueError(f"Missing baseline normals on {b['name']}. Omit --corresponding.")
        normals /= length[:, None]
        along = (delta*normals).sum(axis=1)
        across = np.linalg.norm(delta-along[:, None]*normals, axis=1)
        a["change"] = np.zeros((len(along), 2), dtype="<f4")
        b["change"] = np.column_stack((along, across)).astype("<f4")


def encode(row, support):
    """Pre-sort index batches by polygon confidence. Never draw tessellation diagonals as edges."""
    status = row["status"]
    order = status.argsort(kind="stable")
    ids, counts = np.unique(status, return_counts=True)
    batches = [[int(k), int(n*3)] for k, n in zip(ids, counts)]
    attrs = [row["p"], row["normal"], *row["fields"]]
    if "change" in row:
        attrs.append(row["change"])
    buffers = [np.ascontiguousarray(a, dtype="<f4") for a in attrs]
    buffers.extend([row["tris"][order].astype("<u4"), row["edge"].astype("<u4")])
    raw = b"".join(a.tobytes() for a in buffers)
    return dict(name=row["name"], support=not support or row["name"] in support, batches=batches,
                vertices=len(row["p"]), triangles=len(row["tris"]), edges=len(row["edge"]),
                fields=len(row["fields"]), change="change" in row, reports=row["reports"],
                payload=base64.b64encode(gzip.compress(raw, compresslevel=3, mtime=0)).decode("ascii"))


def capture(args, frame):
    ctx = bpy.context
    studio["MOTION"]["set_time"](ctx.scene, frame)
    if args.collection:
        objects = sorted((o for o in bpy.data.collections[args.collection].all_objects
                          if o.name in ctx.view_layer.objects and o.type == "MESH"
                          and not o.hide_render), key=lambda o: o.name)
    else:
        objects = [ctx.view_layer.objects[n] for n in args.object]
    names = {o.name for o in objects}
    if not objects or len(names) != len(objects) or any(o.type != "MESH" for o in objects):
        raise ValueError("Choose explicit unique meshes in the active view layer")
    if set(args.support)-names:
        raise ValueError(f"Unknown support meshes {set(args.support)-names}")
    if set(args.clay_hide)-set(bpy.data.materials.keys()):
        raise ValueError("Unknown hidden material")
    sample = snapshot(objects, args.compare_seams, args.clay_hide)
    for arr in sample.values():
        if set(args.support)-{r["name"] for r in arr}:
            raise ValueError("No visible faces on a support object")
    return sample


def build(args):
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Run in a disposable background process with a saved .blend")
    if args.out.suffix.lower() != ".html" or args.out.exists():
        raise ValueError("Choose a fresh .html path")
    if args.corresponding and not args.before:
        raise ValueError("--corresponding needs --before")
    scene = bpy.context.scene
    frame = args.frame if args.frame is not None else scene.frame_current+scene.frame_subframe
    units = float(scene.unit_settings.scale_length)
    samples = [capture(args, frame)]
    if args.before:
        if not args.before.is_file() or args.before.suffix.lower() != ".blend":
            raise ValueError("Choose a saved baseline .blend")
        if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(args.before.resolve()),
                                                      load_ui=False, use_scripts=False):
            raise RuntimeError("Could not reopen the comparison file")
        if not math.isclose(units, bpy.context.scene.unit_settings.scale_length, rel_tol=1.e-6):
            raise ValueError("Baseline and current scene unit scales differ")
        samples.insert(0, capture(args, frame))
        if args.corresponding:
            add_changes(*samples)
    all_points = [r["p"] for s in samples for items in s.values() for r in items]
    lo, hi = np.min([p.min(0) for p in all_points], 0), np.max([p.max(0) for p in all_points], 0)
    center = (hi.astype(float)+lo)*.5
    size = float(np.linalg.norm(hi-lo))
    if not math.isfinite(size) or not size:
        raise ValueError("Invalid or zero bounds")
    start = dict(target=args.target or center.tolist(), height=args.height if args.height is not None else 1.10*size,
                 yaw=args.angles[0], pitch=args.angles[1], light=args.light[0], altitude=args.light[1],
                 phase=0., limit=args.limit, rate=args.variation_limit, travel=size*.002,
                 mode="clay", layout="pair" if args.before else "single", layers=True, continuous=False)
    if args.view:
        preset = json.loads(args.view.read_text(encoding="utf8"))
        if preset.get("version") != 1 or set(preset.get("state", {})) != set(start):
            raise ValueError("Use an exported inspector view")
        if preset.get("frame") != frame or preset.get("units") != units:
            raise ValueError("Match saved frame and unit scale before replaying this view")
        start = preset["state"]
    if (start["layout"] not in {"single", "detail", "pair", "before"}
            or start["mode"] not in {"clay","bands","cage","edges","fit","max","min","variation",
                                     "stripes","normal","tangent"}
            or (start["layout"] in {"pair","before"} and not args.before)
            or (start["mode"] in {"normal", "tangent"} and not args.corresponding)
            or (start["continuous"] and not args.compare_seams)
            or (not start["layers"] and not args.support)
            or not isinstance(start["continuous"], bool) or not isinstance(start["layers"], bool)
            or abs(start["pitch"]) > 90 or abs(start["altitude"]) > 90):
        raise ValueError("Saved view requires compatible layers, angles and comparison options")
    if (len(start["target"]) != 3 or not all(map(math.isfinite, [frame, units, *start["target"],
            *(start[k] for k in ("height","yaw","pitch","light","altitude","phase","limit","rate","travel"))]))
            or min(start[k] for k in ("height","limit","rate","travel")) <= 0):
        raise ValueError("Check camera and color ranges")
    scenes = [{k: [encode(m, args.support) for m in rows] for k, rows in s.items()} for s in samples]
    setup = dict(start=start, center=center.tolist(), extent=size, units=units, frame=frame,
                 compare=args.compare_seams, supports=bool(args.support), changes=args.corresponding,
                 fitLimit=curv["ERROR_LIMIT"], scenes=scenes)
    template = (HERE/"surface_view.html").read_text(encoding="utf8")
    code = (HERE/"surface_view.js").read_text(encoding="utf8")
    data = json.dumps(setup, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    page = template.replace("/* SCRIPT */", code).replace("/* DATA */", data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as out:
        out.write(page)
    total = sum(len(r["tris"]) for s in samples for r in s["surface"])
    print(f"{len(samples)} scene(s) · {total} evaluated triangles · {args.out.resolve()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    scope = p.add_mutually_exclusive_group(required=True)
    scope.add_argument("--collection", help="Visible render meshes in a named collection")
    scope.add_argument("--object", action="append", help="Mesh name. Repeat to include accessories.")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--before", type=Path, help="Aligned earlier .blend with matching scope")
    p.add_argument("--support", action="append", default=[], help="Keep this mesh when hiding layers")
    p.add_argument("--clay-hide", action="append", default=[], help="Omit a material from all views")
    p.add_argument("--corresponding", action="store_true", help="Enable pointwise changes for identical indexing")
    p.add_argument("--compare-seams", action="store_true")
    p.add_argument("--frame", type=float)
    p.add_argument("--angles", type=float, nargs=2, default=[30., 5.], metavar=("TURN","TILT"))
    p.add_argument("--light", type=float, nargs=2, default=[-52., 30.], metavar=("ANGLE","HEIGHT"))
    p.add_argument("--target", type=float, nargs=3, help="World center in BU")
    p.add_argument("--height", type=float, help="Vertical span in BU")
    p.add_argument("--limit", type=float, default=curv["DEFAULT_LIMIT"])
    p.add_argument("--variation-limit", type=float, default=curv["VARIATION_LIMIT"])
    p.add_argument("--view", type=Path, help="Use a saved inspection view as initial settings")
    build(p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []))
