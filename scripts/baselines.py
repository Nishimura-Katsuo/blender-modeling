"""Start an editable Blender project from a bundled character or append just its figure.

Regular Python: python -B path/to/scripts/baselines.py 02 --out hero.blend
Blender Python: figure = helper("baselines")["append"]("younger-woman")
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "assets" / "baselines"
BASES = ("01 Woman", "02 Younger Woman", "03 Man", "04 Younger Man",
         "05 Realistic Man", "06 Realistic Woman")


def source(base):
    """Return the file and collection using a number, name or filename stem."""
    key = " ".join(str(base).lower().replace("-", " ").split())
    for title in BASES:
        number, name = title.lower().split(" ", 1)
        if key in (number, str(int(number)), name, title.lower()):
            return ROOT / (title.lower().replace(" ", "-") + ".blend"), title
    raise ValueError(f"Unknown base {base!r}. Choose from {', '.join(BASES)}.")


def start(base, out):
    """Copy both studio scenes and their shared character without overwriting a file."""
    path, _ = source(base)
    target = Path(out).expanduser()
    if target.suffix.lower() != ".blend" or ROOT in target.resolve().parents:
        raise ValueError("Choose a new .blend file outside the baseline library.")
    data = path.read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as project:
        project.write(data)
    return target.resolve()


def append(base, parent=None):
    """Append an independent, local collection to a Blender project. Omit the studio."""
    import bpy

    path, title = source(base)
    if parent is None:
        parent = bpy.context.scene.collection
    if not parent.is_editable:
        raise ValueError("Choose an editable parent collection.")
    before = set(bpy.data.user_map())
    libraries = set(bpy.data.libraries)
    with bpy.data.libraries.load(str(path), link=False, assets_only=True,
                                 reuse_local_id=False, clear_asset_data=True) as (lib, local):
        if title not in lib.collections:
            raise ValueError(f"Missing collection asset {title!r} in {path.name}.")
        local.collections = [title]
    figure = local.collections[0]
    parent.children.link(figure)
    # Blender records an install path for future reuse. Overwrite the whole
    # stored string, then use the project directory. An empty path can turn
    # into the route to the disk root on the first Save As.
    for item in bpy.data.user_map().keys() - before:
        ref = item.library_weak_reference
        if ref and ref.filepath:
            ref.filepath = "/" * len(ref.filepath.encode("utf-8"))
            ref.filepath = "//"
    for lib in set(bpy.data.libraries) - libraries:
        if not lib.users_id:
            bpy.data.libraries.remove(lib)
    bpy.context.view_layer.update()
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", nargs="?", help="Number or name, e.g. 01 or younger-man")
    parser.add_argument("--out", type=Path, help="Fresh destination ending in .blend")
    parser.add_argument("--list", action="store_true", help="Show available bases")
    args = parser.parse_args()
    if args.list and args.base is None and args.out is None:
        for title in BASES:
            print(title, source(title)[0].name, sep="    ")
        return
    if args.list or args.base is None or args.out is None:
        parser.error("Supply a base and --out, or use --list alone.")
    try:
        print(start(args.base, args.out))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
