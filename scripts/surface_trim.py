"""Live UV attachment of modeled trim to a deforming panel in Blender 5.2.

Run on a working copy. Author one (u, v, signed height) per trim vertex, in
the panel's lookup UV and trim-local Blender units. Supply the UV explicitly.
Keep the mapping distinct from artwork UVs that mirror or tile. Use applied
scale and an independent support. This builds ordinary Geometry Nodes and
optional simple drivers. No playback handler or external data is needed.
"""
from math import cos, radians
import bpy
import numpy as np


PATH = 'Trim | UV and height'
REST = 'Trim | rest'
FOLD = 'Trim | compression weight'
VALID = 'Trim | attached'


def _graph(tree, support, uv, exclude):
    tree.is_modifier = True
    for io in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket(name='Geometry', in_out=io, socket_type='NodeSocketGeometry')
    for label, initial, high in [('Relief', 1., 3.), ('Compression', 0., 1.), ('Bend influence', 1., 1.)]:
        sock = tree.interface.new_socket(name=label, in_out='INPUT', socket_type='NodeSocketFloat')
        sock.min_value, sock.max_value, sock.default_value = 0., high, initial

    def node(kind, title, x, y, inputs=(), **settings):
        n = tree.nodes.new(kind)
        n.label = n.name = title
        n.location = (x, y)
        n.width = 172
        for k, v in settings.items():
            setattr(n, k, v)
        for k, v in inputs:
            if isinstance(v, bpy.types.NodeSocket):
                tree.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n.outputs

    def attr(name, x, y, kind='FLOAT_VECTOR'):
        return node('GeometryNodeInputNamedAttribute', name, x, y, [('Name', name)],
                    data_type=kind)['Attribute']

    def op(label, mode, x, y, first, second, vector=False):
        return node('ShaderNodeVectorMath' if vector else 'ShaderNodeMath', label, x, y,
                    [(0, first), ('Scale' if mode == 'SCALE' else 1, second)], operation=mode)[0]

    # Read positions in the trim object's frame, after all support modifiers.
    x = -1650 - len(exclude)*228
    base = node('GeometryNodeObjectInfo', 'Deformed panel', x, 940,
                [('Object', support)], transform_space='RELATIVE')['Geometry']
    for name in exclude:
        x += 228
        drop = attr(name, x, 465, 'FLOAT')
        base = node('GeometryNodeDeleteGeometry', 'Omit '+name, x, 940,
                    [('Geometry', base), ('Selection', drop)], domain='POINT')[0]
    lookup = attr(uv, -1400, 390)
    path = attr(PATH, -1400, 100)
    position = node('GeometryNodeInputPosition', 'Position', -1400, 850)[0]
    normal = node('GeometryNodeInputNormal', 'Panel normal', -1400, 660)[0]

    def sample(label, value, y):
        return node('GeometryNodeSampleUVSurface', label, -1130, y,
                    [('Mesh', base), ('Value', value), ('UV Map', lookup), ('Sample UV', path)],
                    data_type='FLOAT_VECTOR')

    hit = sample('Surface point', position, 940)
    direction = sample('Interpolated normal', normal, 590)
    unit = node('ShaderNodeVectorMath', 'Unit normal', -870, 580,
                [(0, direction['Value'])], operation='NORMALIZE')[0]
    inputs = node('NodeGroupInput', 'Trim controls', -1140, -270)
    height = node('ShaderNodeSeparateXYZ', 'Signed height', -1130, 45, [(0, path)])['Z']
    positive = op('Raised part', 'MAXIMUM', -865, 50, height, 0.)
    weight = attr(FOLD, -1120, -560, 'FLOAT')
    bend = node('ShaderNodeValue', 'Bend amount', -1640, -775)[0]
    bend.default_value = 0.
    driven = op('Bend response', 'MULTIPLY', -1375, -790, inputs['Bend influence'], bend)
    amount = op('Manual or bend', 'MAXIMUM', -1130, -810, inputs['Compression'], driven)
    factor = op('Local squeeze', 'MULTIPLY', -865, -300, weight, amount)
    loss = op('Relief lost', 'MULTIPLY', -640, -105, positive, factor)
    relief = op('After compression', 'SUBTRACT', -410, 80, height, loss)
    distance = op('Height scale', 'MULTIPLY', -165, 70, relief, inputs['Relief'])
    lift = op('Normal offset', 'SCALE', 70, 480, unit, distance, vector=True)
    # Keep intentional object-space edits to the trim cage. UV and height are
    # the controls to use when an edit should turn with the panel instead.
    rest = attr(REST, -375, -420)
    delta = op('Local edits', 'SUBTRACT', 40, -210, position, rest, vector=True)
    offset = op('With edits', 'ADD', 310, 390, lift, delta, vector=True)
    trim = node('GeometryNodeSetPosition', 'Attach trim', 555, 930,
                [('Geometry', inputs['Geometry']), ('Selection', hit['Is Valid']),
                 ('Position', hit['Value']), ('Offset', offset)])[0]
    tagged = node('GeometryNodeStoreNamedAttribute', 'Attachment check', 810, 930,
                  [('Geometry', trim), ('Name', VALID), ('Value', hit['Is Valid'])],
                  domain='POINT', data_type='BOOLEAN')[0]
    node('NodeGroupOutput', 'Output', 1080, 930, [(0, tagged)])


def _positions(mesh):
    p = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get('co', p.ravel())
    return p


def check_attachment(trim, deps=None):
    """Count evaluated points and return invalid indices. Check the cage too."""
    for name, kind in ((PATH, 'FLOAT_VECTOR'), (REST, 'FLOAT_VECTOR'), (FOLD, 'FLOAT')):
        source = trim.data.attributes.get(name)
        if source is None or source.domain != 'POINT' or source.data_type != kind:
            raise ValueError(f"Missing or altered attachment input {name!r} on {trim.name!r}")
    deps = deps if deps is not None else bpy.context.evaluated_depsgraph_get()
    data = trim.evaluated_get(deps).data
    layer = data.attributes.get(VALID)
    if (layer is None or layer.domain != 'POINT' or layer.data_type != 'BOOLEAN'
            or not len(data.vertices)):
        raise ValueError(f"No attachment results on {trim.name!r}")
    valid = np.empty(len(data.vertices), bool)
    layer.data.foreach_get('value', valid)
    return dict(points=len(valid), invalid=np.flatnonzero(~valid).tolist())


def bind(trim, support, samples, *, uv, exclude=(), compression=None, max_shift=None):
    """Bind an unmodified private trim cage. Return its new Nodes modifier.

    samples holds (u, v, height) rows in vertex order. exclude names point
    groups on the support marking generated walls to omit. compression holds
    per-vertex fractions to lose at full flexion. max_shift optionally limits
    displacement from an already fitted cage at bind time, in local units.
    """
    if trim == support or any(o.type != 'MESH' or o.mode != 'OBJECT' for o in (trim, support)):
        raise ValueError("Use two distinct object-mode meshes")
    if trim.data.users != 1 or trim.modifiers or trim.data.shape_keys:
        raise ValueError("Bind a private unmodified trim cage before subdivision or keys")
    if any(k in trim.data.attributes or k in trim.vertex_groups for k in (PATH, REST, FOLD, VALID)):
        raise ValueError("Trim has existing attachment attributes")
    if isinstance(exclude, str):
        raise ValueError("Pass a sequence of shell group names")
    exclude = tuple(exclude)
    deps = bpy.context.evaluated_depsgraph_get()
    target = support.evaluated_get(deps)
    if not isinstance(uv, str) or not uv or uv not in target.data.uv_layers or not target.data.polygons:
        raise ValueError("Choose an existing UV map on a panel with faces")
    if any(not isinstance(name, str) or name not in target.vertex_groups for name in exclude):
        raise ValueError("Missing shell exclusion group")
    n = len(trim.data.vertices)
    path = np.asarray(samples, dtype=np.float32)
    weights = np.zeros(n, np.float32) if compression is None else np.asarray(compression, dtype=np.float32)
    if not n or path.shape != (n, 3) or not np.isfinite(path).all():
        raise ValueError("Supply one finite (u, v, height) per vertex")
    if weights.shape != (n,) or not ((weights >= 0) & (weights <= 1)).all():
        raise ValueError("Use one compression fraction in [0, 1] per vertex")
    if max_shift is not None and not (np.isfinite(max_shift) and max_shift >= 0.):
        raise ValueError("Use a finite nonnegative shift limit")
    rest = _positions(trim.data)
    tree = bpy.data.node_groups.new('Trim on '+support.name, 'GeometryNodeTree')
    mod = None
    try:
        _graph(tree, support, uv, exclude)
        for name, array, kind, field in [(PATH, path, 'FLOAT_VECTOR', 'vector'),
                                          (REST, rest, 'FLOAT_VECTOR', 'vector'),
                                          (FOLD, weights, 'FLOAT', 'value')]:
            a = trim.data.attributes.new(name, kind, 'POINT')
            a.data.foreach_set(field, array.ravel())
        trim.data.update()
        mod = trim.modifiers.new('Follow panel', 'NODES')
        mod.node_group = tree
        bpy.context.view_layer.update()
        result = check_attachment(trim)
        if result['invalid']:
            raise ValueError(f"Missing or ambiguous UV samples at {result['invalid'][:10]}")
        observed = _positions(trim.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
        shift = np.linalg.norm(observed-rest, axis=1).max()
        if not np.isfinite(shift) or (max_shift is not None and shift > max_shift):
            raise ValueError(f"Unexpected trim movement at bind time ({shift:g})")
        return mod
    except Exception:
        if mod is not None:
            trim.modifiers.remove(mod)
        bpy.data.node_groups.remove(tree)
        for name in (PATH, REST, FOLD):
            if name in trim.data.attributes:
                trim.data.attributes.remove(trim.data.attributes[name])
        trim.data.update()
        raise


def drive_compression(mod, rig, heads, start, full):
    """Use three bone heads along a limb. Flexion angles in degrees from straight.

    The response is clamped and linear in the cosine of the included angle.
    Keep scale uniform and use distinct pivots without telescoping segments.
    """
    heads = tuple(heads)
    if (rig.type != 'ARMATURE' or len(heads) != 3 or len(set(heads)) != 3
            or any(h not in rig.pose.bones for h in heads) or not 0 <= start < full <= 180):
        raise ValueError("Choose three different bone heads and 0 <= start < full <= 180")
    low, high = (-cos(radians(x)) for x in (start, full))
    if high <= low:
        raise ValueError("Choose distinct flexion thresholds")
    # Drive a Value inside the tree. The modifier's interface value can update
    # without reevaluating a stationary trim mesh when only the rig changes.
    owner = mod.node_group
    if owner.users != 1:
        raise ValueError("Use a private trim node group for a joint driver")
    socket = owner.nodes['Bend amount'].outputs[0]
    path = socket.path_from_id('default_value')
    anim = owner.animation_data
    if anim and anim.drivers.find(path):
        raise ValueError("Compression already has a driver")
    driver = socket.driver_add('default_value').driver
    driver.type = 'SCRIPTED'
    for letter, i, j in (('a', 0, 1), ('b', 1, 2), ('c', 0, 2)):
        var = driver.variables.new()
        var.name, var.type = letter, 'LOC_DIFF'
        for t, index in zip(var.targets, (i, j)):
            t.id = rig
            t.bone_target = heads[index]
            t.transform_space = 'WORLD_SPACE'
    driver.expression = (f"min(1,max(0,((a*a+b*b-c*c)/(2*a*b)-({low!r}))/{high-low!r}))"
                         " if a*b>0 else 0")
    owner.update_tag()
    return driver
