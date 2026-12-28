"""Check face shading and scene-light sweeps in a fresh Blender 5.2 background process."""
import json
from math import radians
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
insert = runpy.run_path(str(HERE/'face_shader.py'))['insert']
sweep = runpy.run_path(str(HERE/'light_sweep.py'))['sweep']


def check(result, label):
    if not result:
        raise AssertionError(label)
    print('PASS', label, flush=True)


def rejects(label, fn, *args, exc=ValueError, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc:
        check(True, label)
        return
    raise AssertionError(label)


def obj(name, data=None):
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    return item


def stage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x = sc.render.resolution_y = 96
    sc.render.resolution_percentage = 100
    sc.eevee.taa_render_samples = 4
    cam = sc.camera = obj('Camera', bpy.data.cameras.new('Camera'))
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 2.
    cam.location.y, cam.rotation_euler.x = -5., radians(90)
    sun = obj('Key & test', bpy.data.lights.new('Key', 'SUN'))
    sun.rotation_euler.x, sun.data.energy = radians(40), 2.5
    sun.data.angle = radians(1.)
    data = bpy.data.meshes.new('Plane')
    data.from_pydata([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [], [(0, 1, 2, 3)])
    data.update()
    plane = obj('Face', data)
    mat = bpy.data.materials.new('Skin')
    plane.data.materials.append(mat)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    new, link = tree.nodes.new, tree.links.new
    diffuse = new('ShaderNodeBsdfDiffuse')
    diffuse.inputs[0].default_value = (1., 1., 1., 1.)
    lit, gray = new('ShaderNodeShaderToRGB'), new('ShaderNodeRGBToBW')
    ramp, display = new('ShaderNodeValToRGB'), new('ShaderNodeEmission')
    link(diffuse.outputs[0], lit.inputs[0])
    link(lit.outputs[0], gray.inputs[0])
    link(gray.outputs[0], ramp.inputs[0])
    link(ramp.outputs[0], display.inputs['Color'])
    link(display.outputs[0], new('ShaderNodeOutputMaterial').inputs[0])
    bpy.context.view_layer.update()
    return sc, sun, plane, tree, diffuse, gray, ramp


def pixels(f):
    image = bpy.data.images.load(str(f), check_existing=False)
    try:
        pix = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(pix)
        return pix.reshape((image.size[1], image.size[0], 4))[:, :, 0]
    finally:
        bpy.data.images.remove(image)


def draw(folder):
    path = folder/'test.png'
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=False)
    bpy.data.images['Render Result'].save_render(str(path), scene=bpy.context.scene)
    return pixels(path)


def lighting(folder):
    sc, sun, plane, tree, probe, gray, ramp = stage()
    original = draw(folder)
    target = ramp.inputs[0]
    normal = probe.inputs['Normal']
    opts = dict(nose=(0, 0, .25), lip_z=-.15, chin_z=-.7, half_width=1.)
    spare = tree.nodes.new('ShaderNodeValToRGB')
    tree.links.new(gray.outputs[0], spare.inputs[0])
    head = obj('Head')
    head.scale.x = 2.
    rejects('reject distorted head frame', insert, target, **opts, head=head)
    head.scale = (2., 2., 2.)
    smaller = dict(nose=(0., 0., .125), lip_z=-.075, chin_z=-.35, half_width=.5)
    rejects('reject invalid landmarks', insert, target, **dict(opts, chin_z=.1))
    rejects('reject a collapsed region', insert, target, **opts, region=((0, 0, 0), (1, 0, 1)))
    rejects('reject downstream mask', insert, target, **opts, mask=ramp.outputs['Alpha'])
    rejects('reject a mask that would feed back through the chin', insert, target,
            **opts, chin_input=normal, mask=gray.outputs[0])
    rejects('reject incorrect tap', insert, gray.inputs[0], **opts)
    probe.inputs[0].default_value[0] = .5
    rejects('reject pigment in illumination measurement', insert, target, **opts)
    probe.inputs[0].default_value[0] = 1.
    check(not bpy.data.node_groups and target.links[0].from_node == gray, 'no graph changes on rejection')
    weight = tree.nodes.new('ShaderNodeValue').outputs[0]
    weight.default_value = 1.
    limit, chin = insert(target, **smaller, mask=weight, chin_input=normal, head=head)
    check(spare.inputs[0].links[0].from_node == gray, 'keep other ramps connected')
    rejects('do not stack corrections', insert, target, **opts)
    strength, turn = limit.inputs['Strength'], chin.inputs['Turn']
    strength.default_value = turn.default_value = 0.
    check(np.array_equal(draw(folder), original), 'zero controls restore the input image')
    strength.default_value = 1.
    limited = draw(folder)
    check(limited[48, 48] < original[48, 48]-.05 and np.max(limited-original) < .005,
          'only reduce excess diffuse light before banding')
    check(np.allclose(limited[:6], original[:6]), 'leave skin below the chin unchanged')
    limit.inputs['Allowance'].default_value = 2.
    check(np.array_equal(draw(folder), original), 'retain permitted relief')
    limit.inputs['Allowance'].default_value = .006
    strength.default_value = 0.
    turn.default_value = .36
    turned = draw(folder)
    check(turned[25, 48] < original[25, 48]-.06 and np.array_equal(turned[:, :8], original[:, :8])
          and np.array_equal(turned[80:], original[80:]), 'chin eases out toward ears and brow')
    strength.default_value = 1.
    weight.default_value = -1.
    check(np.array_equal(draw(folder), original), 'clamp exclusion mask on both branches')
    weight.default_value = 1.
    both = draw(folder)
    check(np.max(np.abs(both-turned)) > .03, 'independent live controls')
    sun.rotation_euler.x = radians(155)
    low = draw(folder)
    weight.default_value = 0.
    low_base = draw(folder)
    check(abs(low[57, 48]-low_base[57, 48]) < .005, 'broad light never fills a darker patch')
    weight.default_value = 1.
    sun.rotation_euler.x = radians(40)
    sun.data.energy = 0.
    check(draw(folder).max() < .005, 'both reads go dark without incident light')
    sun.data.energy = 2.5
    bpy.ops.mesh.primitive_cube_add(size=1., location=(0., -2.5, 2.98))
    blocker = bpy.context.object
    blocker.scale = (3., .16, 2.9)
    check(draw(folder)[12:-12, 12:-12].max() < .01, 'an off-camera opaque blocker still works')
    blocker.hide_render = True
    # Pose geometry inside a stationary mesh object. Camera, key and the
    # head frame travel with it. A world- or object-fixed gradient will slip.
    root = obj('Rig')
    for child in (head, sun, sc.camera):
        child.parent = root
    root.rotation_euler = Euler((.34, -.23, .76))
    root.location = (.7, -.21, .12)
    bpy.context.view_layer.update()
    plane.data.transform(root.matrix_world)
    plane.data.update()
    f = folder/'reopen.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(f))
    bpy.ops.wm.open_mainfile(filepath=str(f), load_ui=False, use_scripts=False)
    posed = draw(folder)
    error = abs(posed[4:-4, 4:-4]-both[4:-4, 4:-4])
    check(error.max() < .012 and error.mean() < .001, 'reopened shader follows a separate posed head')
    sc, sun, plane, tree, probe, gray, ramp = stage()
    geom = tree.nodes.new('ShaderNodeNewGeometry')
    tree.links.new(geom.outputs['Normal'], probe.inputs['Normal'])
    limit, chin = insert(ramp.inputs[0], **opts)
    check(chin is None and probe.inputs['Normal'].links[0].from_node == geom
          and np.max(abs(draw(folder)-limited)) < .005, 'object-space limit without chin correction')
    sc, sun, plane, tree, probe, gray, ramp = stage()
    region = ((0., 0., 0.), (.5, .25, .5))
    limit, chin = insert(ramp.inputs[0], **opts, region=region, chin_input=probe.inputs['Normal'])
    confined = draw(folder)
    check(np.array_equal(confined[:21], original[:21]) and
          np.array_equal(confined[:, :21], original[:, :21]) and
          abs(confined[48, 48]-both[48, 48]) < .005, 'confine both corrections to one region')
    check(limited[48, 67] < confined[48, 67]-.005 < original[48, 67]-.01,
          'ellipsoid boundary tapers gradually')
    for layer in (limit, chin):
        layer.inputs['Mask'].default_value = 0.
    check(np.array_equal(draw(folder), original), 'art mask still protects a local region')


def sweeps(folder):
    sc, sun, plane, *_ = stage()
    sc.render.use_freestyle = True
    sc.render.filepath = str(folder/'untouched.png')
    sc.eevee.taa_render_samples = 21
    fmt = sc.render.image_settings
    fmt.file_format, fmt.color_mode, fmt.color_depth = 'OPEN_EXR', 'RGB', '32'
    rig = obj('Shared orbit')
    sun.parent = sc.camera.parent = rig
    sun.location = (1., 2., 3.)
    sun.rotation_euler.x += radians(360.)
    for frame, degrees in [(-2, -12), (3, 35)]:
        rig.rotation_euler.z = radians(degrees)
        rig.keyframe_insert('rotation_euler', frame=frame)
    sc.frame_set(-2, subframe=.25)
    fill = obj('Fill', bpy.data.lights.new('Other', 'POINT'))
    fill.location = (2., -5., 3.)
    fill.data.energy = 2.
    bpy.context.view_layer.update()

    def snapshot():
        return (sc.frame_current, sc.frame_subframe, sc.render.resolution_percentage,
                sc.render.use_freestyle, sc.render.filepath, sc.eevee.taa_render_samples,
                fmt.file_format, fmt.color_mode, fmt.color_depth, sc.camera,
                tuple((tuple(o.location), tuple(o.rotation_euler), tuple(o.scale),
                       tuple(map(tuple, o.matrix_world))) for o in (rig, sun, sc.camera, fill)))

    before = snapshot()
    out = folder/'sun'
    rejects('unknown lamp', sweep, 'Absent', out)
    rejects('Sun needs no pivot', sweep, sun.name, out, pivot=(0., 0., 0.))
    rejects('out of range elevation', sweep, sun.name, out, frame=2, directions=[(0., 91.)])
    rejects('nonfinite azimuth', sweep, sun.name, out, directions=[(float('nan'), 10.)])
    check(not out.exists() and snapshot() == before, 'reject invalid input before rendering')
    nested = bpy.data.collections.new('Off for render')
    sc.collection.children.link(nested)
    nested.objects.link(sun)
    sc.collection.objects.unlink(sun)
    nested.hide_render = True
    rejects('reject a render-disabled light collection', sweep, sun.name, out)
    nested.hide_render = False
    sun.hide_set(True)
    report = sweep(sun.name, out, frame=1.5, directions=[(-56., 23.), (0., 90.), (61., 90.),
                                                        (75., -28.), (435., -28.)], quick=True)
    views = report['views']
    check(len(views) == 4 and views[0]['file'] == '00-saved.png',
          'saved baseline and distinct directions, including poles and wraparound')
    check(np.allclose(views[2]['toward'], (0., 0., 1.), atol=1.e-5) and
          np.allclose(views[3]['toward'][2], np.sin(radians(-28.)), atol=1.e-5)
          and all(np.allclose(np.array(v['matrix'])[:3, 3], np.array(views[0]['matrix'])[:3, 3])
                  for v in views), 'parented Sun points at world directions without translating')
    check(not report['freestyle'] and report['samples'] == 16 and report['percent'] == 50
          and report['frame'] == 1.5, 'quick settings and fractional pose')
    images = [pixels(out/v['file']) for v in views]
    check(all(im.shape == (48, 48) for im in images) and np.ptp([im.mean() for im in images]) > .1,
          'actual renders respond to the lamp')
    html = (out/'sheet.html').read_text(encoding='utf-8')
    check('Key &amp; test' in html and all('href="' + v['file'] + '"' in html for v in views)
          and json.loads((out/'sweep.json').read_text(encoding='utf-8')) == report,
          'offline sheet and replay data agree')
    check(snapshot() == before and not (folder/'untouched.png').exists(),
          'restore parent, Euler turns, camera, fill, frame, ink, samples, format and path')
    rejects('never overwrite prior renders', sweep, sun.name, out, exc=FileExistsError)

    # Abort after a successful baseline. State must be restored on this path too.
    scope = sweep.__globals__
    saved_render = scope['_render']
    def abort(scene, path):
        if path.name == '00-saved.png':
            return
        raise RuntimeError('Injected render failure')
    try:
        scope['_render'] = abort
        rejects('propagate render failure', sweep, sun.name, folder/'fail', frame=3, quick=True,
                exc=RuntimeError)
        check(snapshot() == before and not (folder/'fail'/'sheet.html').exists(),
              'failed sweep restores all settings and cannot publish a sheet')
        sc.camera.parent = sun
        rejects('reject a camera following the key', sweep, sun.name, folder/'moving')
        sc.camera.parent = rig
        fill.parent = sun
        rejects('reject a second light following the key', sweep, sun.name, folder/'coupled')
        fill.parent = None
    finally:
        scope['_render'] = saved_render

    sc, sun, *_ = stage()
    sun.data.energy = 0.
    sc.render.resolution_percentage = 40
    pivot = (.17, 0., -.13)
    for kind, mode in [('AREA', 'QUATERNION'), ('POINT', 'XYZ'), ('SPOT', 'AXIS_ANGLE')]:
        lamp = obj(kind, bpy.data.lights.new(kind, kind))
        lamp.rotation_mode = mode
        lamp.matrix_world = Euler((radians(90), .14, 0.)).to_matrix().to_4x4()
        lamp.location = Vector(pivot) + Vector((0., -3., 0.))
        lamp.data.energy = 40.
        path = folder/kind
        bpy.context.view_layer.update()
        mat = lamp.matrix_world.copy()
        rejects(f'{kind} requires pivot', sweep, kind, path)
        rejects(f'{kind} cannot orbit its center', sweep, kind, path, pivot=tuple(lamp.location))
        report = sweep(kind, path, pivot=pivot, directions=[(60., 30.)])
        a, b = report['views']
        target = np.array(b['matrix'])
        delta = target[:3, 3]-pivot
        check(np.allclose(delta, np.array((.75, -np.sqrt(3)/4, .5))*3, atol=2.e-5)
              and np.allclose(mat, lamp.matrix_world) and np.isclose(
                  np.dot(target[:3, 2], delta/3), np.dot(np.array(a['matrix'])[:3, 2], [0., -1., 0.])),
              f'{kind} preserves distance, off-axis aim and {mode} rotation')
        check(report['samples'] == 4 and report['percent'] == 40 and not report['quick']
              and np.max(abs(pixels(path/a['file'])-pixels(path/b['file']))) > .01,
              f'{kind} uses the original scene and produces different images')
        lamp.hide_render = True

    # Cycles uses a native diffuse material. No EEVEE shader conversion.
    sc, sun, _, tree, probe, *_ = stage()
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising = 1, False
    tree.links.new(probe.outputs[0], tree.get_output_node('CYCLES').inputs[0])
    comp = bpy.data.node_groups.new('Compositor', 'CompositorNodeTree')
    sc.compositing_node_group = comp
    sc.render.use_compositing = True
    comp.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    image = comp.nodes.new('CompositorNodeRLayers').outputs[0]
    file_out = comp.nodes.new('CompositorNodeOutputFile')
    file_out.directory = str(folder/'production')
    comp.links.new(image, file_out.inputs[0])
    comp.links.new(image, comp.nodes.new('NodeGroupOutput').inputs[0])
    out = folder/'cycles'
    report = sweep(sun.name, out, directions=[(-100., 20.)], quick=True)
    bright, dark = (pixels(out/v['file']) for v in report['views'])
    check(bright.mean() > dark.mean()+.4, 'Cycles lamp sweep with compositing')
    check(not (folder/'production').exists() and not file_out.mute,
          'protect compositor delivery paths and restore File Outputs')


if __name__ == '__main__':
    if not bpy.app.background or bpy.data.filepath or '--factory-startup' not in sys.argv:
        raise RuntimeError('Use blender -b --factory-startup without a project file')
    with TemporaryDirectory(prefix='lighting-check-') as tmp:
        lighting(Path(tmp))
        sweeps(Path(tmp))
