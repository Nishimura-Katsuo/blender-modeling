"""Blender regression checks for production diagnostics. Factory-startup background process only."""
from pathlib import Path
import runpy
import sys
import tempfile
import base64
import gzip
import math
import json

import bpy
import numpy as np

here = Path(__file__).resolve().parent
mesh = runpy.run_path(str(here/"mesh_review.py"))
edit = runpy.run_path(str(here/"edit_checks.py"))
paint = runpy.run_path(str(here/"uv_audit.py"))
surface = runpy.run_path(str(here/"surface_tools.py"))
motion = runpy.run_path(str(here/"inspect_motion.py"))


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def make(name, points, faces, uv=None):
    m = bpy.data.meshes.new(name)
    m.from_pydata(points, [], faces)
    m.update()
    if uv is not None:
        layer = m.uv_layers.new(name="Paint")
        layer.data.foreach_set("uv", np.array(uv, np.float32).ravel())
    obj = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def recipes():
    geo = runpy.run_path(str(here/"geometry.py"))
    verts = [(0,0,0),(1,0,0),(1,1,0),(0,1,0)]
    faces = []
    rim = geo["extend_ring"](verts, faces, range(4), [(x,y,1) for x,y,z in verts])
    check(rim == [4,5,6,7] and faces[-1] == (3,0,4,7), "indexed ring extension")
    obj = make("Ring", verts, faces)
    sc = bpy.context.scene
    Sheet = runpy.run_path(str(here/"reference_stage.py"))["Sheet"]
    with tempfile.TemporaryDirectory() as temp:
        tile = bpy.data.images.new("Checker", width=192, height=128)
        tile.generated_type = 'UV_GRID'
        tile.file_format = 'PNG'
        tile.filepath_raw = str(Path(temp)/"checker.png")
        tile.save()
        q = Sheet(sc, tile.filepath_raw, .01)
        front, side = q.link_views(obj, [("Front",(35,55),(0,0,0),1),("Side",(150,55),(0,0,90),1)])
        check(front.data==side.data==obj.data and np.allclose(q.project(side.matrix_world.translation),
              (150,55), atol=.001) and abs(side.rotation_euler.z-math.pi/2)<.001,
              "degree-based placement with linked controls")
        sc.camera = q.camera
        overlay = mesh["camera_edges"]([front,side],sc)
        pixels = max(sc.render.resolution_x,sc.render.resolution_y)*sc.render.resolution_percentage/100
        check(abs(overlay.data.bevel_depth*pixels/sc.camera.data.ortho_scale-.55)<1.e-5, "camera edge radius")
    hull = runpy.run_path(str(here/"turntable_hull.py"))
    masks = np.zeros((4,40,40),dtype=bool)
    masks[:,10:30,10:30] = True
    grid, turns, view, score = hull["fit_hull"](masks, dict(center=(20,20),distance=1000),
                                (30,30,30), fit_step=3, step=2, reach=(2,), misses=1,
                                trials=[dict(center=(20,20),distance=900,tilt=2)])
    check(grid.any() and turns[0] == 0 and math.isfinite(score) and len(turns)==4,
          "hull fit, camera hypothesis and carve")
    hair = runpy.run_path(str(here/"hair.py"))
    left = [(-.16,0,1),(-.32,-.3,.62),(-.31,-.43,0),(-.12,-.35,-.55),(.18,-.2,-.86)]
    right = [(.16,0,1),(.34,-.3,.62),(.29,-.43,0),(.28,-.35,-.55),(.18,-.2,-.86)]
    obj, mat, report = hair["live_lock"](sc.collection, "Fringe", left, right,
        depth=[.05,.10,.10,.06,0], outward=(0,-1,.4), surface_weight=[.5,1,1,.25,0])
    check(report["reflective"] > 0 and report["tangent"] and mat.node_tree.nodes["Live hair"]
          and obj.modifiers[0].render_levels==2, "live lock, EEVEE material and flow controls")


def inspection(patch):
    view = runpy.run_path(str(here/"inspect_surface.py"))
    before = view["snapshot"]([patch], compare=True)
    a = before["surface"][0]
    current = dict(a, p=a["p"]+.001*a["normal"])
    view["add_changes"](before, {"surface":[current]})
    check(len(a["fields"]) == 2 and "coverage_change" in a["reports"][1]
          and np.allclose(current["change"][:,0], .001, atol=1.e-6)
          and np.max(current["change"][:,1]) < 1.e-6 and not a["change"].any(),
          "paired inspector fields and normal versus tangent motion")
    data = view["encode"](current, {patch.name})
    raw = gzip.decompress(base64.b64decode(data["payload"]))
    n = data["vertices"]
    size = n*(3+3+data["fields"]*4+2) + 3*data["triangles"] + 2*data["edges"]
    check(len(raw)==size*4 and sum(v for k, v in data["batches"])==3*len(a["tris"])
          and np.array_equal(np.frombuffer(raw, "<u4")[-2*data["edges"]:].reshape(-1,2),a["edge"])
          and np.array_equal(np.frombuffer(raw, "<f4", count=n*3).reshape(-1,3),current["p"]),
          "inspector payload retains evaluated positions, confidence batches and polygon edges")
    bad = dict(current, corners=np.roll(current["corners"],1))
    try:
        view["add_changes"](before, {"surface":[bad]})
    except ValueError as error:
        check("Connectivity" in str(error), "reject changed indices despite equal counts")
    else:
        raise AssertionError("Accepted non-corresponding surfaces")


def contact_case():
    asset = bpy.data.collections.new("Contact")
    bpy.context.scene.collection.children.link(asset)
    blade = make("Probe", [(20,0,0),(21,0,0),(21,1,0),(0,0,-1),(0,0,1),(0,.8,0)],
                 [(0,1,2),(3,4,5)])
    blade.vertex_groups.new(name="Tip").add([3,4,5],1.,"REPLACE")
    wall = make("Panel", [(-2,-1,0),(2,-1,0),(0,2,0)], [(0,1,2)])
    layers = []
    for obj in (blade,wall):
        c = bpy.data.collections.new(obj.name)
        c.objects.link(obj)
        asset.children.link(c)
        layers.append(c.name)
    bpy.context.view_layer.update()
    report = motion["sample"](bpy.context, asset.name, [1.5], pair=layers, nearest=True, region_a="Tip")
    hit = report["samples"][0]
    p = hit["contact_examples"][0]["first"][0]
    check(p["triangle"]==p["polygon"]==1 and p["vertices"]==[3,4,5]
          and hit["intersections"]==[[blade.name,wall.name]],
          "contact witness maps filtered hits to Blender triangle and polygon indices")
    # A key moves the panel out of contact. The raw cage still intersects.
    wall.shape_key_add(name="Basis")
    clear = wall.shape_key_add(name="Clearance")
    for v in clear.data:
        v.co.z += 5
    clear.value = 1.
    bpy.context.view_layer.update()
    moved = motion["sample"](bpy.context, asset.name, [1.5], pair=layers, region_a="Tip")
    check(moved["geometry"]=="evaluated" and not moved["samples"][0]["intersections"],
          "evaluated contacts follow the live shape key")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)/"motion.json"
        old = sys.argv
        try:
            sys.argv = ["blender", "--", "--collection",asset.name,"--pair",*layers,
                        "--region-a","Tip","--nearest","--cage","--out",str(out)]
            motion["main"]()
        finally:
            sys.argv = old
        source = json.loads(out.read_text(encoding="utf8"))
        row = source["samples"][0]
        check(source["geometry"]=="cage" and row["contact_examples"]==hit["contact_examples"]
              and row["nearest"]==hit["nearest"],
              "motion console summary keeps contact data on disk")


def cases():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    xy = np.array([[.1,.1], [.3,.1], [.3,.3], [.1,.3]])
    square = [(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)]
    quad = [(0,1,2,3)]
    old = make("Square", square, quad, xy)
    other = make("Near", square, quad, xy + [.205,0.])
    turn = edit["quad_report"](old, thickness=.1)
    check(turn["flagged"] == 0 and turn["largest_ratio"]["warp_over_thickness"] == 0, "flat quad")
    warped = make("Bent", square[:2]+[(1.,1.,.3),square[3]], quad)
    r = edit["quad_report"](warped, thickness=.1)
    check(r["flagged"] == 1 and 1.4 < r["largest_ratio"]["warp_over_thickness"] < 1.51,
          "both diagonal depths compared to wall thickness")
    concave = make("Reflex", square[:2]+[(.25,.25,0.),square[3]], quad)
    check(edit["quad_report"](concave)["nonpositive_or_degenerate"] == 1, "reflex corner")
    overlap = paint["audit"]([old, other], resolution=1000, gap_px=6)
    check(overlap["charts"] == 2 and overlap["overlap_pairs"] == 0
          and abs(overlap["min_gap_within_search_px"]-5.) < .001
          and abs(overlap["tile_margin_px"]-100.) < .001, "shared atlas padding and tile margin")
    other.data.uv_layers.active.data.foreach_set("uv", (xy + [.19,0.]).astype('f').ravel())
    stats = paint["audit"]([old, other])
    check(stats["between_objects"] == stats["overlap_pairs"] > 0 and stats["between_examples"]
          and not stats["within_examples"] and stats["padding"] == "Resolve overlaps first",
          "positive-area overlap across objects")
    mirror = make("Mirror", square, quad, xy[::-1])
    check(paint["audit"]([mirror])["flipped"] == 0
          and paint["audit"]([mirror], expected_sign=1)["flipped"] == 2
          and paint["audit"]([mirror], expected_sign=-1)["negative_charts"] == 1,
          "intentional mirror versus explicit orientation")
    q = make("Cut", square, [(0,1,2),(2,3,0)], [*xy[:3],xy[2]+[0,2.e-7],xy[3],xy[0]])
    stats = surface["uv_report"](q, detailed=True)
    check(stats["charts"] == 1 and stats["overlap_pairs"] == 0 and stats["max_joined_noise"] > 0
          and paint["audit"]([q], join_tolerance=0)["charts"] == 2,
          "corresponding vertex indices before UV tolerance")
    q.data.uv_layers.active.data[4].uv = (.23,.17)
    stats = paint["audit"]([q])
    check(stats["flipped"] == stats["mixed_charts"] == stats["within_objects"] == 1
          and stats["within_examples"] and stats["between_objects"] == 0,
          "folded triangle inside the same island")
    check(paint["audit"]([q], masks={q.name: [True,False]})["triangles"] == 1, "stage-specific mask")
    q.data.uv_layers.active.data[4].uv = (.1,.1)
    check(paint["audit"]([q])["empty_triangles"] == 1, "zero triangle area")
    old.modifiers.new("Shell", "SOLIDIFY").thickness = .05
    bevel = old.modifiers.new("Fillet", "BEVEL")
    bevel.width = .005
    bevel.segments = 2
    dg = bpy.context.evaluated_depsgraph_get()

    def size():
        return tuple(len(k) for k in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.shape_keys))

    baseline = size()
    mask = paint["exterior_mask"](old, dg, "Paint")
    stats = paint["audit"]([old.evaluated_get(dg)], masks={old.name:mask})
    check(mask.sum() == 1 and stats["triangles"] == 2 and stats["overlap_pairs"] == 0
          and size() == baseline and not old.data.materials, "temporary lining, rim and bevel tags restored")

    # Editable grid with a deliberately omitted central patch and an unrelated island.
    x = [(i,j,0.) for j in range(7) for i in range(7)]
    faces = [(a,a+1,a+8,a+7) for a in range(42) if a%7 < 6]
    patch = make("Patch", x+[(10,0,0),(11,0,0),(10,1,0)], faces+[(49,50,51)])
    around = [i for i in range(49) if max(abs(i%7-3),abs(i//7-3)) == 1]
    def group(name, ids):
        patch.vertex_groups.new(name=name).add(ids, 1., "REPLACE")
    group("Donut", around)
    group("Patch", around+[24])
    group("Neighbor", [19,20,25,26,27])
    r = edit["selection_report"](patch, ["Donut","Neighbor"])
    s = edit["selection_report"](patch, ["Patch","Neighbor"])
    check(r["Donut"]["possible_omissions"] == [[24]] and s["Patch"]["possible_omissions"] == []
          and s["Patch"]["shared_boundary"] == [25] and not s["Patch"]["shared_inside"],
          "complement holes, disconnected source shell and intentional shared rim")
    patch.data.vertices[24].co.x += .2
    patch.data.update()
    moves = edit["spacing_trial"](patch, [1, 23, 24], protected=[23])
    check(set(moves)=={24} and -.13 < moves[24][0] < -.11 and abs(moves[24][2]) < 1.e-6,
          "bounded tangential redistribution proposal with contact locks")
    patch.shape_key_add(name="Basis")
    key = patch.shape_key_add(name="Fit")
    key.data[24].co.z += .2
    key.value = .25
    sub = patch.modifiers.new("Subdivide", "SUBSURF")
    sub.levels=2
    dg = bpy.context.evaluated_depsgraph_get()
    baseline = size()
    v = edit["state"](patch)
    w = edit["_evaluated"](patch)
    rep = mesh["review"](patch, dg, self_crossings=True, quad_turns=True)
    check(rep.get("snapshot") and rep["counts"][0] == len(w["points"]) and size()==baseline
          and not rep["self_crossings"]["pair_count"], "keyed subdivision exact snapshot")
    class Failing:
        def from_mesh(self, data):
            assert not data.shape_keys
            raise RuntimeError("simulated BMesh error")
    try:
        mesh["_load_bmesh"](Failing(), patch.evaluated_get(dg), dg)
    except RuntimeError as ex:
        check(str(ex) == "simulated BMesh error" and size()==baseline, "failed keyless read releases data")
    else:
        raise AssertionError("Failure was not propagated")
    for graph in (None,dg):
        evaluated = patch.evaluated_get(graph) if graph is not None else patch
        _, _, tris = next(motion["geometry"]([patch], graph, True))
        check(np.array_equal(tris,[t.vertices[:] for t in evaluated.data.loop_triangles]),
              "native Blender triangles in original order")
    result = edit["group_edit"](patch, "Patch", (0,0,.12), protected=[1,2])
    check(not result["moved_outside"] and result["selected"] == 9
          and result["cage"]["protected"]["maximum"] == 0
          and result["cage"]["longest_ratio"]["factor"] > 1.001
          and result["evaluated"]["moved"] > 9, "actual Edit Mode group and local strain")
    old_index = patch.active_shape_key_index
    patch.active_shape_key_index = 1
    scaled = edit["group_edit"](patch, "Patch", scale=(1.,1.,1.25), pivot=(0.,0.,0.))
    check(scaled["active_key"] == "Fit" and len(scaled["pivot_stationary"])==8
          and not scaled["unmoved_selected"] and not scaled["moved_outside"]
          and abs(scaled["cage"]["maximum"]-.05)<1.e-6 and scaled["evaluated"]["moved"]>0,
          "length trial distinguishes active key controls from the evaluated mix and fixed pivot")
    patch.active_shape_key_index = old_index
    samples, changes = edit["response"](patch, [24,23], [0,0,.001])
    check(changes.shape==(2,len(w["points"]),3) and changes[:,:,2].max() > .00025
          and np.abs(changes[:,:,2]).max()<.00101 and np.abs(changes[:,:,:2]).max() < 1.e-6
          and not (np.abs(changes[:,:,2])>0).all(), "measured subdivision influence with keys")
    check(np.array_equal(edit["state"](patch)["points"],v["points"])
          and np.array_equal(edit["_evaluated"](patch)["points"],w["points"])
          and key.value == .25 and size()==baseline, "source, key and modifier state preserved")
    inspection(patch)
    check(size()==baseline and np.array_equal(edit["_evaluated"](patch)["points"],w["points"]),
          "inspector releases temporary data and restores modifier settings")
    signals = list(motion["review_flags"]([dict(frame=2, margins=dict(left=-.05, right=.05)),
                                           dict(frame=4, margins=None, depth_clipped=True)]))
    check(len(signals)==2 and "left" in signals[0] and "depth" in signals[1],
          "motion summary catches frame and depth clipping")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)/"report.json"
        save = runpy.run_path(str(here/"review_io.py"))["save_report"]
        save(rep, out, "mesh", "snapshot")
        try:
            save({}, out, "mesh", "overwrite")
        except FileExistsError:
            check(json.loads(out.read_text(encoding='utf8'))["snapshot"], "reports exclusive and readable")
        else:
            raise AssertionError("Overwrote a report")
    contact_case()
    recipes()
    print("ALL REVIEW CASES PASSED")


if __name__ == "__main__":
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use a disposable Blender background process")
    cases()
