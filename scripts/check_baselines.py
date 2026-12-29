"""Exercise the packaged characters from disposable projects in Blender 5.2."""
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import bpy

bases = runpy.run_path(str(Path(__file__).with_name("baselines.py")))
start, append = bases["start"], bases["append"]
EXPECTED = {
    # Mesh objects, total control vertices, body quads, lid group, garment support key
    "01 Woman": (36, 16678, 9318, "Upper margin.L", "Support   /   Top"),
    "02 Younger Woman": (18, 15766, 8838, "Lid top.L", "01   Top support"),
    "03 Man": (6, 12946, 10698, "Upper lid.L", None),
    "04 Younger Man": (6, 10213, 9030, "Lid upper.L", None),
}


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def body(collection):
    return max(collection.all_objects, key=lambda ob: len(ob.data.vertices))


def inspect_hands(title, ob):
    """Check the complete plate against the actual nail material, including its border."""
    plate_slot, count, selection = {
        "01": (2, 27, "Nails · fingers"),
        "02": (2, 27, "Nail beds"),
        "03": (9, 22, "Fingernails"),
        "04": (1, 15, "Nails • hand"),
    }[title[:2]]
    groups = {g.name: set() for g in ob.vertex_groups}
    for vertex in ob.data.vertices:
        for entry in vertex.groups:
            if entry.weight >= .5:
                groups[ob.vertex_groups[entry.group].name].add(vertex.index)
    plates = [set(p.vertices) for p in ob.data.polygons if p.material_index == plate_slot]
    all_digits = set()
    for side in (".L", ".R"):
        hand = set()
        label = title + " " + side
        for stem in ("Thumb", "Index", "Middle", "Ring", "Little"):
            digit = groups[stem + side]
            nail = groups["Nail " + stem + side]
            material = set().union(*(p for p in plates if p & digit))
            check(len(material) == count and material == nail < digit and not digit & all_digits,
                  label + " independent " + stem + " with complete nail")
            hand.update(digit)
            all_digits.update(digit)
        combined = groups[selection + side]
        check(set().union(*(p for p in plates if p & hand)) <= combined <= hand,
              label + " hand nail selection includes every rim and stays on the fingers")
        if title.startswith("02"):
            feet = groups["Nail beds feet" + side]
            check(feet and all(ob.data.vertices[i].co.z < .2 for i in feet),
                  label + " separate toenail beds")
        elif title.startswith("03"):
            check(groups["Nail crowns" + side] < combined, label + " separate nail crowns")
        elif title.startswith("04"):
            web = groups["Finger webs" + side]
            check(len(web) == 9 and not web & hand, label + " shared web controls stay independent")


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
    check(len(figure.all_objects) == count and all(ob.type == "MESH" for ob in figure.all_objects)
          and sum(len(o.data.vertices) for o in figure.all_objects) == total,
          title + " editable figure without studio objects")
    ob = body(figure)
    inspect_hands(title, ob)
    check(len(ob.data.polygons) == quads and all(len(f.vertices) == 4 for f in ob.data.polygons)
          and ob.data.uv_layers and lid in ob.vertex_groups
          and any(m.type == "SUBSURF" and m.show_render for m in ob.modifiers),
          title + " body cage, UVs, selection and subdivision")
    if support:
        check(ob.data.shape_keys.key_blocks[support].value == 1, title + " fitted support")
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


def check_append(title, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    existing = bpy.data.collections.new(title)
    scene.collection.children.link(existing)
    one = append(title, parent=existing)
    two = append(title)
    a, b = body(one), body(two)
    ma, mb = a.data.materials[0], b.data.materials[0]
    check(existing.children[one.name] == one and two.name in scene.collection.children
          and a.data != b.data and ma != mb
          and ma.node_tree.nodes["Live Skin"].node_tree != mb.node_tree.nodes["Live Skin"].node_tree,
          title + " independent meshes, materials and node groups despite name collisions")
    check(len(scene.objects) == 2 * EXPECTED[title][0] and not scene.camera and len(bpy.data.scenes) == 1
          and all(o.type == "MESH" and not o.library for o in scene.objects),
          title + " existing project keeps its studio")
    a["test edit"] = True
    name_a, name_b = a.name, b.name
    path = folder / (title + " pair.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    check(not bpy.data.libraries and set(bpy.utils.blend_paths(packed=False)) <= {"//"}
          and bpy.data.objects[name_a]["test edit"] and "test edit" not in bpy.data.objects[name_b],
          title + " local after reopening")


def run(folder):
    check(tuple(EXPECTED) == bases["BASES"], "all four numbered characters")
    for title in EXPECTED:
        number, name = title.split(" ", 1)
        src, _ = bases["source"](name)
        raw = src.read_bytes()
        path = start(number, folder / "working copies" / (name + ".blend"))
        check(raw == path.read_bytes() and path != src, title + " exact starter copy")
        inspect_file(title, path)
        check_append(title, folder)
        check(src.read_bytes() == raw, title + " original left intact")
    for key, dest, exc in [("05", folder / "bad.blend", ValueError), ("03", path, FileExistsError),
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
