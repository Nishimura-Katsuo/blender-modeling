"""Render one existing light from several directions without moving the camera.

Blender 5.2, saved scene in a disposable background process. Examples after --:

    --light "Soft key" --frame 2 --quick --out scout
    --light "Soft key" --frame 2 --direction 0 61 --direction 0 68 --out confirm
    --light "Soft key" --frame 2 --direction -110 30 --direction 110 30 --out rear
    --light "Key area" --pivot 0 -.04 1.55 --direction -55 34 --out side

Angles in degrees point TOWARD the lamp, azimuth from -Y toward +X, elevation
above XY. Sun rotates in place. A local lamp needs a world-space pivot in BU.
Position and orientation orbit together, preserving distance and aim offset.
Use an editable lamp at a fixed pose. Its parent can be animated. Check light
links, visibility and drivers. Use a copy with direct lamp animation or aiming
constraints baked into a static transform if they override the requested poses.
The saved view comes first. Open sheet.html alongside the PNGs and sweep.json.
"""
import argparse
from contextlib import contextmanager
from html import escape
import json
import math
from pathlib import Path
import runpy
import sys

import bpy
from mathutils import Matrix, Vector

MOTION = runpy.run_path(str(Path(__file__).with_name('inspect_motion.py')))


def _angles(v):
    if v.length < 1.e-9:
        raise ValueError('The light cannot be at its pivot')
    xy = math.hypot(v.x, v.y)
    a = math.degrees(math.atan2(v.x, -v.y)) if xy > v.length * 1.e-6 else 0.
    return a, math.degrees(math.atan2(v.z, xy))


def _direction(az, el):
    a, h = map(math.radians, (az, el))
    return Vector((math.sin(a)*math.cos(h), -math.cos(a)*math.cos(h), math.sin(h)))


def _schedule(start, directions):
    a, h = start
    if directions is None:
        # Include a useful horizontal arc even for a vertical starting key.
        mid = h if abs(h) < 66 else 32.
        directions = [(a+d, mid) for d in (0, -65, 65, -115, 115)]
        directions += [(a, v) for v in (12, 60, 78)]
    result = [start]
    for az, el in directions:
        if not math.isfinite(az) or not math.isfinite(el) or not -90 <= el <= 90:
            raise ValueError('Use finite angles with elevation in [-90, 90]')
        pair = ((az + 180.) % 360. - 180., float(el))
        if all((_direction(*pair)-_direction(*old)).length > 1.e-6 for old in result):
            result.append(pair)
    if len(result) < 2:
        raise ValueError('Select at least one direction distinct from the saved light')
    return result


def _orbit(saved, origin, start, pair):
    a0, h0 = start
    a1, h1 = pair
    def turn(deg, axis):
        return Matrix.Rotation(math.radians(deg), 4, axis)
    delta = turn(a1, 'Z') @ turn(h0-h1, 'X') @ turn(-a0, 'Z')
    mat = delta @ saved
    mat.translation = origin + delta.to_3x3() @ (saved.translation-origin)
    return mat


def _camera(scene):
    obj = scene.camera
    if not obj or obj.type != 'CAMERA':
        raise ValueError('Choose a render camera in the saved scene')
    cam = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = cam.data
    return dict(name=obj.name, matrix=[list(row) for row in cam.matrix_world],
                type=data.type, lens=data.lens, ortho_scale=data.ortho_scale,
                shift=[data.shift_x, data.shift_y], sensor=[data.sensor_width, data.sensor_height])


def _renderable(layer, lamp):
    if layer.exclude or layer.collection.hide_render:
        return False
    return (lamp.name in layer.collection.objects or
            any(_renderable(child, lamp) for child in layer.children))


def _lighting(scene, lamp):
    # Other lights parented to the key would silently turn a one-light test
    # into a rig turn. Also catch animated color or power tied to rotation.
    return {o.name: dict(power=o.data.energy, color=list(o.data.color),
                         matrix=None if o == lamp else [list(row) for row in o.matrix_world])
            for o in scene.objects if o.type == 'LIGHT' and not o.hide_render}


def _verify(scene, camera, lamp, wanted, lighting):
    bpy.context.view_layer.update()
    if _camera(scene) != camera:
        raise ValueError('Camera moved with the lamp. Separate their controls for this study.')
    if _lighting(scene, lamp) != lighting:
        raise ValueError('A second light moved or lamp power/color changed. Isolate the key rotation.')
    actual = lamp.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
    if max(abs(a-b) for row, ref in zip(actual, wanted) for a, b in zip(row, ref)) > 1.e-4:
        raise ValueError('Key pose overridden. Check parent scale, constraints, drivers and animation.')
    return actual.copy()


def _files(tree, visited):
    if tree is None or tree in visited:
        return
    visited.add(tree)
    for n in tree.nodes:
        if n.type == 'OUTPUT_FILE' and not n.mute:
            yield n
        if n.type == 'GROUP':
            yield from _files(n.node_tree, visited)


@contextmanager
def _study(scene, lamp, quick):
    render = scene.render
    fmt = render.image_settings
    # Restore original channels, including noncanonical Euler angles, not a
    # fresh matrix decomposition. Do not move the shared turntable parent.
    attrs = ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')
    pose = {a: tuple(getattr(lamp, a)) for a in attrs}
    old_fmt = (fmt.file_format, fmt.color_mode, fmt.color_depth)
    percent, ink = render.resolution_percentage, render.use_freestyle
    engine = scene.eevee if render.engine == 'BLENDER_EEVEE' else scene.cycles
    sample_attr = 'taa_render_samples' if render.engine == 'BLENDER_EEVEE' else 'samples'
    samples = getattr(engine, sample_attr)
    outputs = list(_files(scene.compositing_node_group, set())) if render.use_compositing else []
    if any(not n.id_data.is_editable for n in outputs):
        raise ValueError('Disable linked compositor File Outputs in a study copy')
    try:
        # A render must never write auxiliary images to production paths.
        for n in outputs:
            n.mute = True
        fmt.file_format, fmt.color_mode, fmt.color_depth = 'PNG', 'RGBA', '8'
        if quick:
            render.resolution_percentage = min(percent, 50, max(1, 51200 // max(
                render.resolution_x, render.resolution_y)))
            render.use_freestyle = False
            if samples == 0 or samples > 16:
                setattr(engine, sample_attr, 16)
        bpy.context.view_layer.update()
        yield getattr(engine, sample_attr)
    finally:
        for attr, value in pose.items():
            setattr(lamp, attr, value)
        fmt.file_format, fmt.color_mode, fmt.color_depth = old_fmt
        if quick:
            render.resolution_percentage, render.use_freestyle = percent, ink
            setattr(engine, sample_attr, samples)
        for n in outputs:
            n.mute = False
        bpy.context.view_layer.update()


def _render(scene, path):
    status = bpy.ops.render.render(write_still=False, scene=scene.name)
    if 'FINISHED' not in status:
        raise RuntimeError(f'Render failed for {path.name}')
    bpy.data.images['Render Result'].save_render(str(path), scene=scene)
    if not path.is_file() or not path.stat().st_size:
        raise RuntimeError(f'Missing render {path}')


def _sheet(report):
    cards = []
    saved = report['views'][0]['file']
    for i, v in enumerate(report['views']):
        caption = 'Saved' if not i else f'{i:02d}'
        name = v['file']
        label = f"{v['azimuth']:+.2f}° &nbsp; / &nbsp; {v['elevation']:+.2f}°"
        cards.append(f'<a href="{name}"><span><img src="{name}" alt="View {i}">'
                     f'<img class="ref" src="{saved}" alt="Saved"></span>'
                     f'<b>{caption}</b> {label}</a>')
    title = escape(report['light'])
    mode = 'Quick · ink off' if report['quick'] else 'Scene settings'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Light sweep · {title}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0 auto;padding:1.5rem;max-width:1550px;background:#13181f;
color:#edf1f5;font:15px/1.5 system-ui;font-variant-numeric:tabular-nums}}
h1{{font-size:1.4rem;margin:0}}p{{color:#c0cbd7;margin:.4rem 0 1rem}}
label,input{{cursor:pointer;accent-color:#7bdbbe}}main{{display:grid;gap:1rem;margin-top:1rem;
grid-template-columns:repeat(auto-fit,minmax(min(100%,285px),1fr))}}
a{{text-decoration:none;color:inherit}}b{{color:#85e1c8;margin-right:1em}}
span{{position:relative;display:block;background:#e9ebee;margin-bottom:.4rem}}
img{{display:block;width:100%}}.ref{{position:absolute;inset:0;visibility:hidden}}
input:checked~main img:first-child{{visibility:hidden}}input:checked~main .ref{{visibility:visible}}
a:hover span,a:focus span{{outline:2px solid #85e1c8}}
</style><h1>{title} · {escape(report['scene'])}</h1>
<p>Frame {report['frame']:g} · {mode} · World azimuth / elevation toward light.
Select a tile to inspect its render.</p>
<input id="swap" type="checkbox"> <label for="swap">Compare every tile with the saved light</label>
<main>{''.join(cards)}</main></html>"""


def sweep(light, out, *, directions=None, pivot=None, frame=None, quick=False):
    """Use the current scene and a named light. Return the saved JSON data.

    Output goes in a new or empty folder. Angles are absolute world degrees,
    e.g. directions=[(0, 61), (0, 68)]. Keep the PNGs with the HTML sheet.
    """
    scene = bpy.context.scene
    render = scene.render
    lamp = scene.objects.get(light)
    if not lamp or lamp.type != 'LIGHT' or not lamp.is_editable:
        raise ValueError('Name one editable light object in the active scene')
    if render.engine not in {'BLENDER_EEVEE', 'CYCLES'} or render.use_multiview:
        raise ValueError('Use a single-view EEVEE or Cycles scene')
    if render.use_sequencer and scene.sequence_editor and scene.sequence_editor.strips:
        raise ValueError('Disable the active video sequencer to render the camera')
    sun = lamp.data.type == 'SUN'
    if sun and pivot is not None:
        raise ValueError('A Sun rotates in place. Omit pivot.')
    if not sun and (pivot is None or len(pivot) != 3 or not all(map(math.isfinite, pivot))):
        raise ValueError('Local lights need a world-space pivot X Y Z')
    out = Path(out).expanduser().resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError(f'Use a fresh or empty output folder: {out}')
    previous = scene.frame_current + scene.frame_subframe
    try:
        if frame is not None:
            MOTION['set_time'](scene, frame)
        bpy.context.view_layer.update()
        if (lamp.hide_render or not _renderable(bpy.context.view_layer.layer_collection, lamp)
                or not bpy.context.view_layer.use):
            raise ValueError('Expose the key in a render-enabled collection and active view layer')
        camera = _camera(scene)
        lighting = _lighting(scene, lamp)
        saved = lamp.matrix_world.copy()
        origin = saved.translation.copy() if sun else Vector(pivot)
        def to_light(m):
            return m.to_3x3().col[2].copy() if sun else m.translation-origin
        start = _angles(to_light(saved))
        schedule = _schedule(start, directions)
        out.mkdir(parents=True, exist_ok=True)
        with _study(scene, lamp, quick) as samples:
            report = dict(scene=scene.name, camera=camera, light=light, type=lamp.data.type,
                          source=Path(bpy.data.filepath).name, lights=lighting,
                          pivot=list(origin) if not sun else None, quick=quick, samples=samples,
                          engine=render.engine, freestyle=render.use_freestyle,
                          resolution=[render.resolution_x, render.resolution_y],
                          percent=render.resolution_percentage, world=scene.world.name if scene.world else None,
                          transform=scene.view_settings.view_transform, views=[],
                          **MOTION['sample_time'](scene, frame))
            for i, pair in enumerate(schedule):
                wanted = saved if i == 0 else _orbit(saved, origin, start, pair)
                if i:
                    lamp.matrix_world = wanted
                _verify(scene, camera, lamp, wanted, lighting)
                path = out / ('00-saved.png' if i == 0 else f'{i:02d}.png')
                _render(scene, path)
                actual = _verify(scene, camera, lamp, wanted, lighting)
                v = to_light(actual).normalized()
                if (v-_direction(*pair)).length > 1.e-4:
                    raise ValueError('Unexpected evaluated direction. Inspect the lamp transform.')
                report['views'].append(dict(file=path.name, azimuth=pair[0], elevation=pair[1],
                                            toward=list(v), matrix=[list(row) for row in actual]))
        _verify(scene, camera, lamp, saved, lighting)
    finally:
        if frame is not None:
            MOTION['set_time'](scene, previous)
    (out/'sweep.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    (out/'sheet.html').write_text(_sheet(report), encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--light', required=True, help='Existing key object name')
    parser.add_argument('--out', type=Path, required=True, help='New or empty folder')
    parser.add_argument('--scene', help='Defaults to the active scene')
    parser.add_argument('--frame', type=float, help='One pose for every view, including the saved key')
    parser.add_argument('--direction', action='append', type=float, nargs=2, metavar=('AZ', 'EL'),
                        help='Repeat for specific angles. Omit for side, rear and height trials.')
    parser.add_argument('--pivot', type=float, nargs=3, metavar=('X', 'Y', 'Z'))
    parser.add_argument('--quick', action='store_true', help='Reduce size and samples and skip Freestyle')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('Use a saved scene in a disposable background Blender process')
    if args.scene:
        bpy.context.window.scene = bpy.data.scenes[args.scene]
    report = sweep(args.light, args.out, directions=args.direction, pivot=args.pivot,
                   frame=args.frame, quick=args.quick)
    print(f"{len(report['views'])} directions  |  {args.out.resolve() / 'sheet.html'}")


if __name__ == '__main__':
    main()
