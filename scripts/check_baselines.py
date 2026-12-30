"""Exercise the packaged characters from disposable projects in Blender 5.2."""
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Vector

bases = runpy.run_path(str(Path(__file__).with_name("baselines.py")))
start, append = bases["start"], bases["append"]
sections = runpy.run_path(str(Path(__file__).with_name("digit_sections.py")))["sections"]
groom_review = runpy.run_path(str(Path(__file__).with_name("groom_review.py")))["review"]
EXPECTED = {
    # Mesh objects, total control vertices, body quads, lid group, garment support key
    "01 Woman": (36, 16678, 9318, "Upper margin.L", "Support   /   Top"),
    "02 Younger Woman": (18, 15766, 8838, "Lid top.L", "01   Top support"),
    "03 Man": (6, 12946, 10698, "Upper lid.L", None),
    "04 Younger Man": (6, 10213, 9030, "Lid upper.L", None),
    "05 Realistic Man": (6, 42857, 13378, "Upper lid.L", None),
    "06 Realistic Woman": (10, 46475, 13378, "Upper lid.L", "Cup contact"),
}
# Strand counts in groom name order. Both projects also have six lash, brow and tear curves.
GROOMS = {"05 Realistic Man": [41509, 19268, 16470, 35265, 3493],
          "06 Realistic Woman": [16064, 9132]}


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def body(collection):
    return max((o for o in collection.all_objects if o.type == "MESH"), key=lambda ob: len(ob.data.vertices))


def inspect_hands(title, ob):
    """Check complete plates using material faces or dedicated nail selections."""
    plate_slot, count, selection = {
        "01": (2, 27, "Nails · fingers"),
        "02": (2, 27, "Nail beds"),
        "03": (9, 22, "Fingernails"),
        "04": (1, 15, "Nails • hand"),
        "05": (None, None, "Fingernails"),
        "06": (None, None, "Fingernails"),
    }[title[:2]]
    groups = {g.name: set() for g in ob.vertex_groups}
    for vertex in ob.data.vertices:
        for entry in vertex.groups:
            if entry.weight >= .5:
                groups[ob.vertex_groups[entry.group].name].add(vertex.index)
    plates = [set(p.vertices) for p in ob.data.polygons if p.material_index == plate_slot]
    all_digits = set()
    for side in (".L", ".R"):
        hand, all_nails = set(), set()
        label = title + " " + side
        for stem in ("Thumb", "Index", "Middle", "Ring", "Little"):
            digit = groups[stem + side]
            nail = groups["Nail " + stem + side]
            if plate_slot is None:
                # These bodies use one skin material for the entire hand.
                complete = len(nail) == (12 if stem == "Thumb" else 18)
            else:
                material = set().union(*(p for p in plates if p & digit))
                complete = len(material) == count and material == nail
            check(complete and nail < digit and not digit & all_digits,
                  label + " independent " + stem + " with complete nail")
            all_nails.update(nail)
            hand.update(digit)
            all_digits.update(digit)
        combined = groups[selection + side]
        check(all_nails <= combined <= hand and (plate_slot is not None or combined == all_nails),
              label + " hand nail selection includes every rim and stays on the fingers")
        cuts = sections(ob, "Thumb" + side)["sections"]
        closed = [r for r in cuts if r["status"] == "closed"]
        check(len(closed) >= 4 and len(closed) < len(cuts)
              and all(min(r["width_bu"], r["depth_bu"]) > 0 for r in closed)
              and all("width_bu" not in r for r in cuts if r["status"] != "closed"),
              label + " thumb sections omit the open web")
        if title.startswith("02"):
            feet = groups["Nail beds feet" + side]
            check(feet and all(ob.data.vertices[i].co.z < .2 for i in feet),
                  label + " separate toenail beds")
        elif title.startswith("03"):
            check(groups["Nail crowns" + side] < combined, label + " separate nail crowns")
        elif title.startswith("04"):
            web = groups["Finger webs" + side]
            check(len(web) == 9 and not web & hand, label + " shared web controls stay independent")


def grooms(collection):
    return sorted((o for o in collection.all_objects if o.type == "CURVES"), key=lambda o: o.name)


def inspect_realistic(title, figure, ob):
    hair = grooms(figure)
    check("Skin finish" in ob.data.materials[0].node_tree.nodes and "Skin" in ob.data.uv_layers
          and len(ob.vertex_groups) == 83 and len(ob.data.vertices) == 13380,
          title + " skin, UVs and edit selections")
    check(sum(o.type == "CURVE" for o in figure.all_objects) == 6
          and [len(h.data.curves) for h in hair] == GROOMS[title], title + " facial curves and fine hair")
    for groom, count in zip(hair, GROOMS[title], strict=True):
        report = groom_review(groom)
        check(groom.data.surface == ob and groom.data.surface_uv_map == "Skin"
              and report["attached_attribute"] and report["strands"] == count
              and not any(report["flags"].values()),
              title + " sampled attachment and clearance on " + groom.name)
    check(list(bpy.data.scenes.keys()) == ["01   Full figure", "02   Portrait"], title + " scenes")
    for scene in bpy.data.scenes:
        bpy.context.window.scene = scene
        lamps = [o for o in scene.objects if o.type == "LIGHT"]
        reflector, = [o for o in lamps if "Reflector" in o.name]
        eyes = reflector.light_linking.receiver_collection
        check(scene.collection.children[title] == figure and scene.render.engine == "CYCLES"
              and scene.render.filepath.startswith("//") and not scene.render.use_stamp_filename
              and eyes and {o.name for o in eyes.all_objects} == {"Eye.L", "Eye.R"}
              and (scene.frame_start, scene.frame_end) == (1, 6),
              title + " studio and eye light link in " + scene.name)
        cameras = set()
        for frame in range(1, 7):
            scene.frame_set(frame)
            cameras.add(scene.camera)
        check(len(cameras) == 6 and cameras <= set(scene.objects), title + " six cameras in " + scene.name)


def inspect_file(title, project):
    bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=False, use_scripts=False)
    count, total, quads, lid, support = EXPECTED[title]
    figures = [c for c in bpy.data.collections if c.asset_data]
    catalog = (bases["ROOT"] / "blender_assets.cats.txt").read_text(encoding="utf-8")
    check(len(figures) == 1 and figures[0].name == title and min(figures[0].preview.image_size) > 128
          and figures[0].asset_data.catalog_id + ":Character bases/Portraits:" in catalog,
          title + " catalog and thumbnail")
    figure = figures[0]
    check(not bpy.data.libraries and not any(bpy.utils.blend_paths(packed=False))
          and not any(t.use_module for t in bpy.data.texts), title + " self-contained")
    meshes = [o for o in figure.all_objects if o.type == "MESH"]
    extra = 6 + len(GROOMS[title]) if title in GROOMS else 0
    check(len(figure.all_objects) == count + extra and len(meshes) == count
          and sum(len(o.data.vertices) for o in meshes) == total,
          title + " editable figure without studio objects")
    ob = body(figure)
    inspect_hands(title, ob)
    check(len(ob.data.polygons) == quads and all(len(f.vertices) == 4 for f in ob.data.polygons)
          and ob.data.uv_layers and lid in ob.vertex_groups
          and any(m.type == "SUBSURF" and m.show_render for m in ob.modifiers),
          title + " body cage, UVs, selection and subdivision")
    if support:
        check(ob.data.shape_keys.key_blocks[support].value == 1, title + " fitted support")
    if title in GROOMS:
        inspect_realistic(title, figure, ob)
        return
    skin = ob.data.materials[0].node_tree.nodes
    controls = skin["Live Skin"].node_tree.nodes
    check(controls["Portrait mix"].outputs[0].default_value == 1 and "Cast relief" in skin
          and "Chin sweep" in controls and "Broad light" in controls
          and any(m.node_tree and "Iris and lens" in m.node_tree.nodes for m in bpy.data.materials),
          title + " live face and eye controls")
    check(list(bpy.data.scenes.keys()) == ["01   Portrait", "02   Full figure"], title + " scenes")
    for scene in bpy.data.scenes:
        bpy.context.window.scene = scene
        lines = scene.view_layers[0].freestyle_settings.linesets
        check(scene.collection.children[title] == figure and scene.camera in list(scene.objects)
              and sum(o.type == "LIGHT" for o in scene.objects) == 3
              and scene.render.engine == "BLENDER_EEVEE" and scene.render.use_freestyle
              and len(lines) == 4 and scene.render.filepath.startswith("//")
              and not scene.render.use_stamp_filename, title + " " + scene.name)
        scene.frame_set(1)
        front = scene.camera.matrix_world.copy()
        scene.frame_set(7)
        check(scene.camera.matrix_world != front, title + " camera orbit in " + scene.name)


def check_hair_edit(title, one, two):
    """Translating one body's mesh should carry its hair without moving the other copy."""
    a, b = body(one), body(two)
    left, right = grooms(one), grooms(two)
    check(len(left) == len(right) == len(GROOMS[title])
          and all(s.data != t.data and s.data.surface == a and t.data.surface == b
                  for s, t in zip(left, right)), title + " independent hair targets")

    def sample():
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        return [h.evaluated_get(deps).data.points[0].position.copy() for h in left + right]

    before = sample()
    delta = Vector((.001, 0, 0))
    a.data.transform(Matrix.Translation(delta), shape_keys=True)
    a.data.update()
    after = sample()
    check(all((q - p - (delta if i < len(left) else Vector())).length < 1e-6
              for i, (p, q) in enumerate(zip(before, after))), title + " hair follows only its own skin")


def check_append(title, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    existing = bpy.data.collections.new(title)
    scene.collection.children.link(existing)
    one = append(title, parent=existing)
    two = append(title)
    a, b = body(one), body(two)
    ma, mb = a.data.materials[0], b.data.materials[0]
    group = "Skin finish" if title in GROOMS else "Live Skin"
    check(existing.children[one.name] == one and two.name in scene.collection.children
          and a.data != b.data and ma != mb
          and ma.node_tree.nodes[group].node_tree != mb.node_tree.nodes[group].node_tree,
          title + " independent meshes, materials and node groups despite name collisions")
    extra = 6 + len(GROOMS[title]) if title in GROOMS else 0
    allowed = {"MESH", "CURVE", "CURVES"} if extra else {"MESH"}
    check(len(scene.objects) == 2 * (EXPECTED[title][0] + extra)
          and not scene.camera and len(bpy.data.scenes) == 1
          and all(o.type in allowed and not o.library for o in scene.objects),
          title + " existing project keeps its studio")
    a["test edit"] = True
    name_a, name_b = a.name, b.name
    pair = one.name, two.name
    path = folder / (title + " pair.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    check(not bpy.data.libraries and set(bpy.utils.blend_paths(packed=False)) <= {"//"}
          and bpy.data.objects[name_a]["test edit"] and "test edit" not in bpy.data.objects[name_b],
          title + " local after reopening")
    if title in GROOMS:
        check_hair_edit(title, *(bpy.data.collections[n] for n in pair))


def run(folder):
    check(tuple(EXPECTED) == bases["BASES"], "all six numbered characters")
    check({path for path in bases["ROOT"].glob("*.blend")} == {bases["source"](n)[0] for n in EXPECTED},
          "the catalog covers every packaged project")
    for title in EXPECTED:
        number, name = title.split(" ", 1)
        src, _ = bases["source"](name)
        check(all(bases["source"](alias) == (src, title)
                  for alias in (number, int(number), title, name, src.stem)),
              title + " numeric and named selectors")
        raw = src.read_bytes()
        path = start(number, folder / "working copies" / (name + ".blend"))
        check(raw == path.read_bytes() and path != src, title + " exact starter copy")
        inspect_file(title, path)
        check_append(title, folder)
        check(src.read_bytes() == raw, title + " original left intact")
    for key, dest, exc in [("07", folder / "bad.blend", ValueError), ("03", path, FileExistsError),
                           ("02", folder / "bad.png", ValueError), ("01", bases["ROOT"] / "test.blend", ValueError)]:
        try:
            start(key, dest)
        except exc:
            check(True, "refuse " + dest.name)
        else:
            raise AssertionError(dest)


if __name__ == "__main__":
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use blender -b --factory-startup without a project file")
    with TemporaryDirectory(prefix="base-check-") as tmp:
        run(Path(tmp))
