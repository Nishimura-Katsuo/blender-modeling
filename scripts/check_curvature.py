"""Analytic controls with Python + NumPy. Run in factory-startup Blender for render checks too."""

import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import numpy as np


HERE = Path(__file__).resolve().parent
curvature = runpy.run_path(str(HERE / "curvature.py"))
estimate = curvature["estimate"]


def check(condition, label):
    if not condition:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def grid():
    u, v = np.mgrid[-10:11, -10:11].astype(float) / 10.
    ids = np.arange(u.size).reshape(u.shape)
    edges = np.vstack([np.column_stack((a.ravel(), b.ravel())) for a, b in (
        (ids[:-1], ids[1:]), (ids[:, :-1], ids[:, 1:]))])
    return u.ravel(), v.ravel(), ids, edges


def analytic():
    x, y, ids, edges = grid()
    mid = ids[10, 10]
    r = 3.
    plane = np.column_stack((x, y, 0*x))
    up = np.tile([0., 0., 1.], (len(x), 1))
    ball = np.column_stack((x, y, np.sqrt(r*r - x*x - y*y)))
    roll = np.column_stack((r*np.sin(x/r), y, r*np.cos(x/r)))
    saddle = np.column_stack((x, y, (x*x-y*y)/(2*r)))
    for label, p, n, expected in [
        ("plane", plane, up, (0, 0)),
        ("outward sphere", ball, ball, (1, 1)),
        ("inward sphere", ball, -ball, (-1, -1)),
        ("cylinder", roll, roll * [1, 0, 1], (1, 0)),
        ("saddle", saddle, np.column_stack((-x, y, r+0*x)), (1, -1)),
    ]:
        result = estimate(p, n, edges)
        pair = np.array([result[key][mid] for key in ("k_max", "k_min")])
        check(result["reliable"][mid] and np.allclose(pair*r, expected, atol=.003),
              f"{label} signed curvatures")
    measure = curvature["variation"]
    constant = measure(ball, edges, estimate(ball, ball, edges))
    check(np.nanmax(constant["variation"]) < 1.e-8, "constant sphere has no bend variation")
    fields = dict(k_max=x*0, k_min=-2*x-4, reliable=np.ones(len(x), bool))
    slope = measure(plane, edges, fields)
    check(np.allclose(slope["variation"], 2.), "variation detects a change of the smaller bend")
    fields["reliable"][mid] = False
    fields["k_min"][mid] = 900.
    check(np.isnan(measure(plane, edges, fields)["variation"][mid])
          and np.isclose(measure(plane, edges, fields)["variation_peak"]["rate"], 2.),
          "unreliable extremes cannot leak to adjacent samples")
    fields["k_min"] *= .5
    check(np.isclose(measure(2*plane, edges, fields)["variation_peak"]["rate"], .5),
          "inverse-square units under uniform scaling")
    tilted = estimate(np.roll(ball, 1, axis=1)*12 + [5, -10, 8], np.roll(ball, 1, axis=1), edges)
    check(np.allclose(tilted["k_min"], 1/(12*r), atol=1.e-9), "rigid placement and inverse scaling")
    # Coincident surfaces with opposite orientation must never share samples.
    both = estimate(np.vstack((ball, ball)), np.vstack((ball, -ball)), np.vstack((edges, edges+len(x))))
    check(np.allclose(both["k_max"][[mid, mid+len(x)]], [1/r, -1/r]), "disconnected touching surfaces")
    noisy = up.copy()
    noisy[ids[9:12, 9:12].ravel(), 0] = .4
    noisy[mid, 0] = 0.
    poor = estimate(plane, noisy, edges)
    check(poor["error"][mid] > curvature["ERROR_LIMIT"] and np.isnan(poor["k_min"][mid]),
          "inconsistent normals keep a measurable error and suppress unreliable curvature")
    thin = estimate(plane * [1, 0, 1], up, edges)
    check(np.isnan(thin["error"][mid]) and not thin["reliable"].any(), "collinear support rejected")
    empty = estimate(ball, ball, edges, np.ones(len(x), bool))
    check(not empty["reliable"].any() and curvature["summary"](empty, 1)["k_max"]["p05_p50_p95"] is None,
          "unsupported regions have no fabricated statistics")


def unchanged_outlines():
    """A local bulge between two identical projection envelopes must still be visible."""
    x, y, ids, edges = grid()
    base = np.column_stack((x, y, .2*(1-x*x-y*y)))
    normal = np.column_stack((.4*x, .4*y, np.ones_like(x)))
    raised, tilted = base.copy(), normal.copy()
    dx, dy, radius, height = x-.5, y-.5, .35, .018
    w = np.maximum(0., 1-(dx*dx+dy*dy)/radius**2)
    raised[:, 2] += height*w**3
    tilted[:, :2] += (6*height*w**2/radius**2)[:, None]*np.column_stack((dx, dy))
    check(all(np.array_equal(bound(base[ids, 2], axis=axis), bound(raised[ids, 2], axis=axis))
              for axis in (0, 1) for bound in (np.min, np.max)), "both pairs of outlines match")
    before, after = estimate(base, normal, edges), estimate(raised, tilted, edges)
    peak = ids[15, 15]
    check(all(after[k][peak] > 2*before[k][peak] for k in ("k_max", "k_min"))
          and after["reliable"][peak] and before["k_max"][ids[5, 5]] == after["k_max"][ids[5, 5]],
          "both principal curvatures detect the hidden bulge and preserve a distant control")


def rendered(bpy, tmp):
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use Blender in background with --factory-startup and no project")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    studio = runpy.run_path(str(HERE / "preview_studio.py"))
    preview = studio["preview"]
    u, v, ids, _ = grid()
    mesh = bpy.data.meshes.new("Sheet")
    faces = np.column_stack([a.ravel() for a in
                             (ids[:-1, :-1], ids[1:, :-1], ids[1:, 1:], ids[:-1, 1:])])
    points = np.column_stack((u, u*0, v)).tolist()
    mesh.from_pydata(points, [], faces.tolist())
    mesh.update()
    obj = bpy.data.objects.new("Bend", mesh)
    scene.collection.objects.link(obj)
    center = ids[10, 10]
    fields = curvature["from_mesh"](mesh)
    check(fields["reliable"][center] and not fields["reliable"][ids[0]].any(),
          "open edge excluded while the interior remains measurable")
    edge = next(e for e in mesh.edges if center in e.vertices[:])
    for prop in ("use_seam", "use_edge_sharp"):
        setattr(edge, prop, True)
        check(not curvature["from_mesh"](mesh)["reliable"][center], f"excludes {prop}")
        second = curvature["from_mesh"](mesh, respect_uv_seams=False, with_variation=True)
        check(bool(second["reliable"][center]) == (prop == "use_seam")
              and bool(getattr(edge, prop)) and not second["reliable"][ids[0]].any(),
              f"alternate reading respects boundaries and preserves {prop}")
        setattr(edge, prop, False)
    # Every incident edge at the join has two faces, but the vertex has two separate fans.
    joined = bpy.data.meshes.new("Pinch")
    second = np.where(faces == center, center, faces + len(points))
    joined.from_pydata(points + points, [], np.vstack((faces, second)).tolist())
    joined.update()
    pins = curvature["from_mesh"](joined)
    check(not pins["reliable"][center] and pins["reliable"][ids[5, 5]],
          "point-only join cannot mix two surface fits")
    bpy.data.meshes.remove(joined)
    original = bpy.data.materials.new("Source")
    mesh.materials.append(original)
    obj.shape_key_add(name="Basis")
    bend = obj.shape_key_add(name="Cylinder")
    cylinder = np.column_stack((2*np.sin(u/2), 2*(1-np.cos(u/2)), v))
    bend.data.foreach_set("co", cylinder.astype(np.float32).ravel())
    for frame in (1, 2):
        bend.value = frame-1
        bend.keyframe_insert("value", frame=frame)
    obj.scale = (-2, 2, 2)
    sub = obj.modifiers.new("Production", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    scene.frame_set(1)
    attrs = list(mesh.attributes.keys())
    dest = tmp / "bend.png"
    options = dict(angles=(0,), elevation=-5, resolution=80, samples=1, detail=obj,
                   detail_width=2., frames=[1, 1.4, 2], modes=("curvature", "clay"), curvature_limit=.25)
    for bad in (0, -1., float("inf"), float("nan")):
        try:
            preview([obj], dest, modes=("curvature",), curvature_limit=bad)
        except ValueError:
            continue
        raise AssertionError("Invalid curvature scale accepted")
    report = tmp / "bend-curvature.json"
    for late in (report, tmp / "bend-03-f2-az0-detail-curvature-fit.png"):
        late.touch()
        try:
            preview([obj], dest, **options)
        except FileExistsError:
            check(list(tmp.iterdir()) == [late] and late.stat().st_size == 0, "preflight " + late.name)
        else:
            raise AssertionError("Existing diagnostic output accepted")
        late.unlink()

    shots = []

    def record(sc, *args):
        shots.append((np.array(sc.camera.matrix_world), sc.camera.data.ortho_scale,
                      sc.view_settings.view_transform, sc.frame_current + sc.frame_subframe))

    bpy.app.handlers.render_post.append(record)
    try:
        outputs = preview([obj], dest, **options)
    finally:
        bpy.app.handlers.render_post.remove(record)
    check(len(outputs) == len(shots) == 24 and all(p.stat().st_size for p in outputs),
          "paired maps, fit and clay at three pose times and two scales")
    for start in range(0, 24, 4):
        group = shots[start:start+4]
        check(all(np.allclose(s[0], group[0][0]) and s[1] == group[0][1] for s in group)
              and [s[2] for s in group] == ["Standard"]*3 + ["AgX"],
              f"matching cameras and restored transform, group {start//4+1}")
    data = json.loads(report.read_text(encoding="utf-8"))
    flat, partial, curved = data["samples"]
    check([s["frame"] for s in data["samples"]] == [1, 1.4, 2]
          and partial.get("evaluated_frame", partial["frame"]) == shots[8][3]
          and .01 < partial["k_max"]["p05_p50_p95"][1] < .24, "measure and label the actual partial bend")
    check(data["curvature_limit"] == .25 and flat["vertices"] > len(mesh.vertices)
          and abs(flat["k_max"]["p05_p50_p95"][1]) < .001
          and abs(curved["k_max"]["p05_p50_p95"][1] - .25) < .002
          and abs(curved["k_min"]["p05_p50_p95"][1]) < .001,
          "one evaluation per frame with animation, mirrored world scale and render subdivision")
    for index, target in ((0, "ZERO"), (1, "ZERO"), (2, "DARK"), (16, "RED"), (17, "ZERO"), (20, "RED")):
        image = bpy.data.images.load(str(outputs[index]))
        try:
            rgb = np.array(image.pixels[:]).reshape(80, 80, 4)[37:43, 37:43, :3].mean(axis=(0, 1))
            # Blender exposes these byte PNGs in their stored sRGB space.
            check(np.allclose(rgb*255, curvature[target], atol=2), f"{outputs[index].name} uses {target}")
        finally:
            bpy.data.images.remove(image)
    edge = next(e for e in mesh.edges if center in e.vertices[:])
    edge.use_seam = True
    multi = preview([obj], tmp/"comp.png", angles=[0], elevation=-5, frames=[2], resolution=80,
                    samples=1, modes=("stripes","curvature"), stripe_phase=40.,
                    variation_limit=1., compare_seams=True)
    info = json.loads((tmp/"comp-curvature.json").read_text(encoding="utf-8"))
    standard, continuous = info["samples"]
    check(len(multi) == 9 and "variation" in standard and "variation" in continuous
          and continuous["coverage_change"]["gained"] > 0
          and continuous["masked_faces"] < standard["masked_faces"] and edge.use_seam,
          "stripe, signed, fit and variation passes on both seam policies")
    edge.use_seam = False
    mats = set(bpy.data.materials)
    stages = studio["_ClayStages"]([obj], set(), .25)
    try:
        with stages.show("curvature-min", 1.e-4):
            raise RuntimeError("simulated render failure")
    except RuntimeError as exc:
        if str(exc) != "simulated render failure":
            raise
    finally:
        stages.close()
    check(mesh.materials[0] == original and list(mesh.attributes.keys()) == attrs
          and (sub.levels, sub.render_levels) == (0, 1) and not obj.hide_render
          and scene.view_settings.view_transform == "AgX" and not scene.render.film_transparent
          and set(bpy.data.materials) == mats and set(bpy.data.meshes) == {mesh},
          "source data and map state restored after success and failure")


if __name__ == "__main__":
    analytic()
    unchanged_outlines()
    if "bpy" in sys.modules:
        with TemporaryDirectory() as folder:
            rendered(sys.modules["bpy"], Path(folder))
    print("ALL CURVATURE CONTROLS PASSED")
