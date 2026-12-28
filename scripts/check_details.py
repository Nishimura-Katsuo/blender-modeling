"""Run in a factory-startup background Blender process with no project loaded."""
from contextlib import ExitStack
import json
from math import isclose, radians
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent


def check(ok, label):
    if not ok:
        raise AssertionError(label)
    print('PASS', label, flush=True)


def rejects(label, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        check(True, label)
        return
    raise AssertionError(label)


def mesh(name, vertices, faces, parent=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    (parent or bpy.context.scene.collection).objects.link(obj)
    return obj


def contact():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    motion = runpy.run_path(str(HERE / 'inspect_motion.py'))
    scene = bpy.context.scene
    asset = bpy.data.collections.new('Asset')
    scene.collection.children.link(asset)
    for side in ('Arm', 'Curl'):
        asset.children.link(bpy.data.collections.new(side))
    # Loose point on the stationary patch must not count as a moving surface.
    tip = mesh('Hand', [(-.2, 0, -.1), (.2, 0, -.1), (0, 0, .3), (0, 0, 0),
                        (3, 0, .7), (4, 0, .7), (3, 0, .8)],
               [(0, 1, 2), (4, 5, 6)], asset.children['Arm'])
    mesh('Strand', [(-2, -2, 0), (2, -2, 0), (0, 3, 0)], [(0, 1, 2)], asset.children['Curl'])
    tip.vertex_groups.new(name='Pad').add([0, 1, 2], 1., 'REPLACE')
    tip.vertex_groups.new(name='Empty').add([0, 1], 1., 'REPLACE')
    for f, z in ((1, -.6), (2, .6)):
        tip.location.z = z
        tip.keyframe_insert(data_path='location', frame=f)
    scene.frame_set(3, subframe=.25)
    probe = motion['sample']
    times = motion['frame_range']
    check(list(times(-.1, .15, .1)) == [-.1, 0., .1, .15], "decimal steps include a short last interval")
    rejects("reject zero interval", list, times(0, 2, 0))
    opts = dict(pair=('Arm', 'Curl'), nearest=True, region_a='Pad')
    report = probe(bpy.context, 'Asset', times(1, 2, .5), **opts)
    partial = probe(bpy.context, 'Asset', [1.4], **opts)['samples'][0]
    check(partial['frame'] == 1.4 and abs(partial.get('evaluated_frame', 1.4)-1.4) < 1.e-6,
          'preserve decimal sample labels across reports')
    rows = report['samples']
    check([r['frame'] for r in rows] == [1, 1.5, 2] and
          [len(r['intersections']) for r in rows] == [0, 1, 0],
          "subframe catches a crossing between clear keys")
    first = rows[0]['nearest'][0]
    check(isclose(first['a_to_b']['distance'], .3, abs_tol=1e-5) and
          first['b_to_a']['distance'] > 1. and
          abs(first['a_to_b']['surface'][2]) < 1.e-6, "world-space distance and witnesses both ways")
    check(rows[1]['nearest'][0]['a_to_b']['distance'] > .05,
          "positive vertex gap never cancels a triangle crossing")
    opts['region_a'] = 'Empty'
    rejects("reject a region with no faces", probe, bpy.context, 'Asset', [1.5], **opts)
    opts['region_a'] = 'Missing'
    rejects("reject a lost group", probe, bpy.context, 'Asset', [1.5], **opts)
    rejects("require explicit pair for probes", probe, bpy.context, 'Asset', [1], nearest=True)
    check((scene.frame_current, scene.frame_subframe) == (3, .25), "restore time on success and error")
    scene.frame_set(-2, subframe=.5)
    rejects("reject a time Blender would clamp", probe, bpy.context, 'Asset', [2, 2000000])
    check(scene.frame_current + scene.frame_subframe == -1.5, "restore negative subframe on failure")


def joints():
    arm = bpy.data.armatures.new('Rig')
    rig = bpy.data.objects.new('Test rig', arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    chain = ('Upper', 'Lower', 'Hand')
    parent = None
    for i, name in enumerate(chain):
        b = arm.edit_bones.new(name)
        b.head, b.tail = (0., i, 0.), (0., i+1, 0.)
        b.parent = parent
        parent = b
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig, chain


def points(obj):
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([tuple(ev.matrix_world @ v.co) for v in ev.data.vertices])


def binding():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tools = runpy.run_path(str(HERE / 'surface_trim.py'))
    bind, drive, status = (tools[k] for k in ('bind', 'drive_compression', 'check_attachment'))
    square = [(0, 0), (1, 0), (1, 1), (0, 1)]
    # Two stacked UV islands mimic an outer wall and a return.
    sleeve = mesh('Sleeve', [(x, y, z) for z in (0., -.3) for x, y in square],
                  [(0, 1, 2, 3), (4, 5, 6, 7)])
    sleeve.data.uv_layers.new(name='Artwork')
    lookup = sleeve.data.uv_layers.new(name='Seat')
    lookup.uv.foreach_set('vector', np.array(square*2, np.float32).ravel())
    sleeve.data.uv_layers.active_index = 0
    sleeve.vertex_groups.new(name='Return').add([4, 5, 6, 7], 1., 'REPLACE')
    sleeve.data.update()
    samples = np.array([[.21, .35, .1], [.33, .25, -.05], [.76, .45, .1]])
    trim = mesh('Stitches', samples-(.17, 0, 0), [(0, 1, 2)])
    trim.location.x = .17
    args = dict(uv='Seat', exclude=['Return'], compression=[.8, 1., 0.])
    base = list(trim.data.attributes.keys())
    rejects('reject duplicate panel', bind, trim, sleeve, samples, uv='Seat')
    rejects('reject off-panel UV', bind, trim, sleeve, samples+(.5, 0, 0), **args)
    rejects('reject wrong placement', bind, trim, sleeve, samples+(.1, 0, 0), max_shift=.01, **args)
    check(not trim.modifiers and list(trim.data.attributes.keys()) == base and
          not bpy.data.node_groups, 'roll back invalid attachment')
    mod = bind(trim, sleeve, samples, max_shift=.0001, **args)
    check(np.allclose(points(trim), samples, atol=1.e-5) and not status(trim)['invalid']
          and sleeve.data.uv_layers.active.name == 'Artwork', 'signed lift, object frames, artwork preserved')
    rejects('guard existing binding', bind, trim, sleeve, samples, **args)
    rig, bones = joints()
    rejects('reject indistinguishable bend thresholds', drive, mod, rig, bones, 0., 1.e-10)
    driver = drive(mod, rig, bones, 60., 120.)
    rejects('preserve existing driver', drive, mod, rig, bones, 10., 90.)
    bend = rig.pose.bones['Lower']
    bend.rotation_mode = 'XYZ'
    gain = mod.node_group.interface.items_tree['Bend influence'].identifier
    for angle, expected in [(0., .1), (90., .06), (130., .02), (0., .1)]:
        bend.rotation_euler.x = radians(angle)
        p = points(trim)
        check(driver.is_valid and np.allclose(p[:, 2], [expected, -.05, .1], atol=1.e-5),
              f'{angle:g} degree bend compresses only raised, weighted stitches')
        if angle == 130.:
            mod.properties.inputs[gain]['value'] = 0.
            trim.update_tag()
            check(np.allclose(points(trim), samples, atol=1.e-5), 'bypass compression without unbending')
            mod.properties.inputs[gain]['value'] = 1.
            trim.update_tag()
            check(np.allclose(points(trim), p, atol=1.e-5), 'restore the same bent result')
    bend.rotation_euler.y = radians(83)
    check(np.allclose(points(trim), samples, atol=1.e-5), 'axial roll leaves relief unchanged')
    sleeve.rotation_euler.x = radians(90.)
    for vert in list(sleeve.data.vertices)[:4]:
        vert.co.z += .12
    sleeve.data.update()
    p = points(trim)
    check(np.allclose(p, np.stack([samples[:, 0], -samples[:, 2]-.12, samples[:, 1]], axis=1),
                      atol=1.e-5), 'edit and rotate support with signed normal offset')
    trim.data.vertices[0].co.x += .043
    trim.data.update()
    check(isclose(points(trim)[0, 0]-p[0, 0], .043, abs_tol=1.e-5), 'trim cage edits stay live')
    trim.data.attributes[tools['PATH']].data[0].vector.x = 3.
    trim.data.update()
    bpy.context.view_layer.update()
    check(status(trim)['invalid'] == [0], 'catch lost registration after editing')
    trim.data.attributes.remove(trim.data.attributes[tools['PATH']])
    trim.data.update()
    rejects('reject lost trim coordinates even if the UV origin is valid', status, trim)


def posed_cage():
    """The trim cage must read its posed, evaluated support in a combined preview."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    studio = runpy.run_path(str(HERE / 'preview_studio.py'))
    trim = runpy.run_path(str(HERE / 'surface_trim.py'))
    quad = [(0, 1, 2, 3)]
    sheet = [(0, 0), (1, 0), (1, 1), (0, 1)]
    sleeve = mesh('Panel', [(x, y, 0.) for x, y in sheet], quad)
    lookup = sleeve.data.uv_layers.new(name='Seat')
    lookup.uv.foreach_set('vector', np.array(sheet, np.float32).ravel())
    sleeve.data.update()
    # Only the solidified support has this wall and the duplicate UVs.
    sleeve.vertex_groups.new(name='Inner')
    shell = sleeve.modifiers.new('Thickness', 'SOLIDIFY')
    shell.offset, shell.thickness, shell.shell_vertex_group = 0., .2, 'Inner'
    uvh = [(.2+.6*x, .2+.6*y, .05) for x, y in sheet]
    braid = mesh('Thread', uvh, quad)
    mod = trim['bind'](braid, sleeve, uvh, uv='Seat', exclude=['Inner'])
    smooth = braid.modifiers.new('Smooth', 'SUBSURF')
    smooth.levels, smooth.render_levels = 0, 1
    for vertex in sleeve.data.vertices:
        vertex.co.z += .5
    sleeve.data.update()
    p = points(braid)
    check(studio['_point_deformer'](mod) and np.allclose(p[:, 2], .65),
          'point deformation can sample generated support geometry')
    with ExitStack() as clean:
        clay = bpy.data.materials.new('Study')
        clean.callback(bpy.data.materials.remove, clay)
        for cage, expected in ((False, 9), (True, 4)):
            parts = studio['_snapshot']([sleeve, braid], clay, set(), cage, clean)
            thread = next(o for o in parts if o['study_source'] == braid.name)
            actual = points(thread)
            check(len(actual) == expected and np.allclose(actual[:, 2], p[0, 2]),
                  f'attachment holds at the right mesh stage, cage={cage}')
    check(mod.show_viewport and smooth.show_viewport and shell.show_viewport and smooth.levels == 0,
          'cage pass restores the support and trim modifiers')
    shell.show_viewport = False
    with ExitStack() as clean:
        clay = bpy.data.materials.new('Trim alone')
        clean.callback(bpy.data.materials.remove, clay)
        for cage, expected in ((False, 9), (True, 4)):
            thread, = studio['_snapshot']([braid], clay, set(), cage, clean)
            actual = points(thread)
            check(len(actual) == expected and np.allclose(actual[:, 2], p[0, 2])
                  and not shell.show_viewport, f'isolated trim uses render-only panel, cage={cage}')
    with studio['_study_modifiers']([braid], 'render'):
        low, high = studio['bounds']([braid])
        check(np.allclose([low[2], high[2]], .65), 'trim framing uses the same evaluated support')
    check(not shell.show_viewport, 'restore hidden support modifier after framing')
    # A generated geometry branch must not appear as editable control edges.
    tree = mod.node_group
    output = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT')
    extra = tree.nodes.new('GeometryNodeExtrudeMesh')
    tree.links.new(output.inputs[0].links[0].from_socket, extra.inputs['Mesh'])
    tree.links.new(extra.outputs['Mesh'], output.inputs[0])
    check(not studio['_point_deformer'](mod), 'exclude topology-changing node trees from cage')


def tapers():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    combine = runpy.run_path(str(HERE / 'geometry.py'))['outline_taper']
    obj = mesh('Skin', [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)])
    obj.vertex_groups.new(name='Elbow').add([1, 2], 1., 'REPLACE')
    obj.vertex_groups.new(name='Nose').add([0, 2], .75, 'REPLACE')
    outline = obj.modifiers.new('Line', 'SOLIDIFY')
    outline.thickness, outline.offset = 1., -1.
    outline.vertex_group = 'Elbow'
    outline.invert_vertex_group = True
    outline.thickness_vertex_group = .65
    before = points(obj)
    rejects('preserve an unlisted outline region', combine, outline, {'Nose': .2})
    widths = {'Elbow': .65, 'Nose': .2}
    outline.driver_add('thickness_vertex_group')
    rejects('protect a live outline driver', combine, outline, widths)
    outline.driver_remove('thickness_vertex_group')
    outline.thickness_vertex_group = .65
    outline.keyframe_insert(data_path='thickness_vertex_group', frame=1)
    rejects('protect a keyed mask', combine, outline, widths)
    anim = obj.animation_data
    action = anim.action
    anim.action = None
    track = anim.nla_tracks.new()
    track.strips.new('Hold line', 1, action)
    rejects('protect a mask in an NLA strip', combine, outline, widths)
    anim.nla_tracks.remove(track)
    obj.keyframe_insert(data_path='location', frame=1)
    g = combine(outline, widths)
    after = points(obj)
    check(outline.vertex_group == g.name and np.allclose(after[4:, 2], [-.4, -.65, -.4, -1.])
          and np.allclose(before[[5, 7]], after[[5, 7]]),
          'combined line weights preserve existing and untouched regions on evaluated walls')
    count = len(obj.vertex_groups)
    outline.name = 'Ink'
    obj.vertex_groups['Nose'].add([0], .25, 'REPLACE')
    obj.vertex_groups['Nose'].remove([2])
    rejects('reject feeding old result into the next taper', combine, outline, {**widths, g.name: 0.})
    rejects('reject losing the elbow', combine, outline, {'Nose': .2})
    g.lock_weight = True
    rejects('respect a locked output', combine, outline, widths)
    g.lock_weight = False
    check(combine(outline, widths) == g and len(obj.vertex_groups) == count
          and np.allclose(points(obj)[4:, 2], [-.8, -.65, -.65, -1.]),
          'weaker or removed source weights release old reductions in place')
    obj.vertex_groups['Nose'].remove([0])
    combine(outline, widths)
    check(np.allclose(points(obj)[4:, 2], [-1., -.65, -.65, -1.]), 'cleared region returns to full width')
    del obj[f"_outline_taper_{outline.persistent_uid}"]
    rejects('protect unrecognized group', combine, outline, widths)
    check(combine(outline, widths, rebuild=True) == g, 'adopt an older derived taper explicitly')


def comparisons(folder):
    """Two preview runs with different head extents, the same face and a moving hand."""
    preview = runpy.run_path(str(HERE / 'preview_studio.py'))['preview']
    setup = Path(folder) / 'framing.json'

    def render(stem, top, **options):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.frame_set(-1, subframe=.5)
        quad = [(0, 1, 2, 3)]
        face = mesh('Head', [(-.6, 0, -1), (.6, 0, -1), (.6, 0, 1), (-.6, 0, 1)], quad)
        hair = mesh('Locks', [(-.55, -.03, .85), (.55, -.03, .85), (0, -.03, top)], [(0, 1, 2)])
        hand = mesh('Hand', [(x*.15, -.2, y*.15) for x, y in [(-1,-1),(1,-1),(1,1),(-1,1)]], quad)
        for f in (-1, 1):
            hand.location.x = .4*f
            hand.keyframe_insert(data_path='location', frame=f)
        scene.frame_set(-1, subframe=.5)
        shots = []

        def capture(sc, *args):
            poses = np.array(sc.camera.matrix_world)
            x = hand.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.x
            sun, = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
            aim = np.array(sun.matrix_world)[:3, 2]
            floor = any(o.type == 'MESH' and not o.hide_render and o.active_material
                        and o.active_material.name == 'Studio floor' for o in sc.objects)
            shots.append((sc.frame_current+sc.frame_subframe, x, poses, sc.camera.data.ortho_scale, aim, floor))

        bpy.app.handlers.render_post.append(capture)
        try:
            outputs = preview([face, hair, hand], Path(folder)/(stem+'.png'), samples=1, **options)
        finally:
            bpy.app.handlers.render_post.remove(capture)
        return shots, outputs

    a, _ = render('initial', 1, angles=(0,), elevation=0., resolution=80, engine='eevee',
                  lights='key', save_framing=setup)
    b, paths = render('revision', 1.2, match=setup, frames=[-.5, .5, 1.])
    check(a[0][0] == -.5 and [r[0] for r in b] == [-.5, .5, 1] and
          abs(a[0][1]-b[0][1]) < 1.e-6 and -.4 < b[0][1] < 0. < b[1][1] < b[2][1],
          'render evaluates the saved negative subframe and explicit fractional poses')
    check(all(np.allclose(s[2], a[0][2]) and s[3] == a[0][3] for s in b)
          and paths[1].name == 'revision-02-f0.5-az0.png' and paths[2].name.endswith('-f1-az0.png'),
          'new hair height preserves wide camera matrix and scale with matched framing')
    rejects('prevent mismatched angle overrides', render, 'invalid', 1., match=setup, angles=(45,))
    bad = Path(folder) / 'bad.json'
    config = json.loads(setup.read_text(encoding='utf-8'))
    old_aim = np.array([np.sin(radians(-35)), -np.cos(radians(-35)), .75]) / 1.25
    check(all(np.allclose(s[4], old_aim, atol=1e-6) and s[5] for s in a + b),
          'default and matched key preserve the original sun direction and floor')
    legacy = Path(folder) / 'legacy.json'
    previous = dict(config, key_angle=None)
    del previous['key_elevation']
    legacy.write_text(json.dumps(previous), encoding='utf-8')
    old, _ = render('legacy', 1., match=legacy)
    tilted = Path(folder) / 'tilted.json'
    high, _ = render('high', 1., match=setup, key_angle=90., key_elevation=60., save_framing=tilted)
    replay, _ = render('repeat', 1., match=tilted)
    low, _ = render('low', 1., match=tilted, key_elevation=-30.)
    around, _ = render('side', 1., match=tilted, key_angle=0.)
    check(np.allclose(old[0][4], old_aim, atol=1e-6)
          and all(np.allclose(s[4], [.5, 0, np.sqrt(.75)], atol=1e-6) for s in high + replay)
          and np.allclose(low[0][4], [np.sqrt(.75), 0, -.5], atol=1e-6) and not low[0][5]
          and np.allclose(around[0][4], [0, -.5, np.sqrt(.75)], atol=1e-6)
          and all(np.allclose(s[2], a[0][2]) and s[3] == a[0][3] for s in old + high + replay + low + around),
          'key elevation and azimuth replay independently with fixed camera and unobstructed underlighting')
    for v in (90.1, -91., float('nan'), float('inf')):
        rejects('reject invalid key elevation', render, 'invalid', 1., key_elevation=v)
    for lights in ('scene', 'studio'):
        rejects('reject key override on other lights', render, 'invalid', 1., lights=lights, key_elevation=0.)
    config['width'] = 0
    bad.write_text(json.dumps(config), encoding='utf-8')
    rejects('reject unusable matched framing', render, 'invalid', 1., match=bad)


def eyes(folder):
    """An iris follows a common center. Compare actual EEVEE pixels in linear light."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = 4
    sc.render.resolution_x = sc.render.resolution_y = 160
    sc.render.resolution_percentage = 100
    sc.render.dither_intensity = 0.
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'Standard'
    sc.render.film_transparent = True
    sc.world = None
    create = bpy.data.objects.new
    cam = create('Camera', bpy.data.cameras.new('Camera'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.
    cam.location.z = 6.
    lamp = create('Key', bpy.data.lights.new('Key', 'SUN'))
    sc.collection.objects.link(lamp)
    lamp.data.angle = radians(5.)
    lamp.data.energy = 3.
    lamp.rotation_euler.y = radians(38.)
    plane = mesh('Eye', [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)])
    uv = plane.data.uv_layers.new(name='Iris')
    uv.uv.foreach_set('vector', np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32))
    mat = bpy.data.materials.new('Ink')
    plane.data.materials.append(mat)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    node, link = tree.nodes.new, tree.links.new
    coord = node('ShaderNodeUVMap')
    coord.uv_map = 'Iris'
    center = node('ShaderNodeCombineXYZ')
    center.inputs[0].default_value = center.inputs[1].default_value = .5
    radius = node('ShaderNodeVectorMath')
    radius.operation = 'DISTANCE'
    link(coord.outputs[0], radius.inputs[0])
    link(center.outputs[0], radius.inputs[1])
    mask = node('ShaderNodeMath')
    mask.operation = 'LESS_THAN'
    mask.inputs[1].default_value = .32
    link(radius.outputs['Value'], mask.inputs[0])
    pigment = node('ShaderNodeValToRGB')
    link(radius.outputs['Value'], pigment.inputs[0])
    ramp = pigment.color_ramp
    ramp.interpolation = 'CONSTANT'
    ramp.elements[0].color = (.01, .003, .01, 1)
    ramp.elements[1].position = .32
    ramp.elements[1].color = (.36, .31, .27, 1)
    ramp.elements.new(.116).color = (.13, .046, .014, 1)
    diffuse = node('ShaderNodeBsdfDiffuse')
    link(pigment.outputs[0], diffuse.inputs[0])
    base = node('ShaderNodeShaderToRGB')
    link(diffuse.outputs[0], base.inputs[0])
    display = node('ShaderNodeEmission')
    target = display.inputs['Color']
    link(base.outputs[0], target)
    link(display.outputs[0], node('ShaderNodeOutputMaterial').inputs[0])

    def render(name):
        sc.render.filepath = str(Path(folder).resolve() / (name+'.png'))
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(sc.render.filepath, check_existing=False)
        try:
            pix = np.empty(len(image.pixels), np.float32)
            image.pixels.foreach_get(pix)
            return pix.reshape(160, 160, 4)[:, :, :3].copy()
        finally:
            bpy.data.images.remove(image)

    original = render('base')
    insert = runpy.run_path(str(HERE / 'eye_shader.py'))['insert']
    layer = insert(target, mask=mask.outputs[0], uv='Iris', center=center.outputs[0])
    rejects('guard duplicate eye layer', insert, target)
    strength = layer.inputs['Strength']
    strength.default_value = 0.
    check(np.max(abs(render('bypass')-original)) < .005, 'zero strength preserves the lit iris')

    def glint(label):
        strength.default_value = 0.
        off = render(label+'-off')
        strength.default_value = .96
        diff = np.maximum(render(label)-off, 0.)
        yy, xx = np.indices(diff.shape[:2])
        energy = diff.sum(axis=2)
        check(energy.sum() > 10., 'visible reflection at '+label)
        return float(np.average(xx, weights=energy)), diff

    right, delta = glint('right')
    lamp.rotation_euler.y *= -1.
    left, _ = glint('left')
    check(right-left > 24., 'lamp moves the reflection across the fixed pupil')
    mask.inputs[1].default_value = .105
    gated = render('outside')
    strength.default_value = 0.
    check(abs(gated-render('outside-off')).sum() < .01*delta.sum(), 'iris mask clips the reflection')
    mask.inputs[1].default_value = .32
    center.inputs[0].default_value = .61
    shifted, _ = glint('gaze')
    check(abs(shifted-left-17.6) < 2., 'optical center follows the same gaze input as pigment')
    center.inputs[0].default_value = .5
    cam.rotation_euler.y = radians(20.)
    cam.location = cam.rotation_euler.to_matrix() @ cam.location
    viewed, _ = glint('view')
    check(viewed-left > 8., 'reflection responds to camera alone')
    cam.location = (0., 0., 6.)
    cam.rotation_euler.y = 0.
    lamp.data.color = (.08, .21, 1.)
    _, blue = glint('blue')
    check(blue[:, :, 2].sum() > 3*blue[:, :, 0].sum(), 'colored light reaches the coat')
    lamp.data.color = (1., 1., 1.)
    # A blocker outside the camera frustum shields the complete eye patch.
    bpy.ops.mesh.primitive_cube_add(size=1., location=(-3.15, 0., 4.))
    flag = bpy.context.object
    flag.scale = (3.4, 3.4, .12)
    check(render('blocked').max() < .005, 'opaque blocker extinguishes eye and reflection')
    flag.hide_render = True
    lamp.data.energy = 0.
    check(render('dark').max() < .005, 'no light leaves no catchlight')
    # The same coat also works on a real cornea with no UV lens.
    plane.hide_render = True
    lamp.data.energy = 3.
    link(base.outputs[0], target)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=.88)
    sphere = bpy.context.object
    sphere.data.materials.append(mat)
    for poly in sphere.data.polygons:
        poly.use_smooth = True
    layer = insert(target, name='Modeled lens')
    strength = layer.inputs['Strength']
    left, _ = glint('sphere-left')
    lamp.rotation_euler.y *= -1.
    right, _ = glint('sphere-right')
    check(right-left > 20., 'modeled cornea needs no optical UV')


if __name__ == '__main__':
    if not bpy.app.background or bpy.data.filepath or '--factory-startup' not in sys.argv:
        raise RuntimeError('Use blender -b --factory-startup without a project file')
    contact()
    binding()
    posed_cage()
    tapers()
    with TemporaryDirectory(prefix='detail-test-') as temp:
        comparisons(temp)
        eyes(temp)
