"""Insert a live EEVEE clear coat into a lit eye color in Blender 5.2.

Pass the linked Color input of the display Emission in a private material.
The incoming image must already be lit and free of glints. Supply a float
iris mask or use a separate eye surface. Use the real cornea normal by
default. A shallow patch can supply UVs and a moving iris center instead.
"""
import bpy


def _coat(group, uv):
    def control(name, default, kind='Float', lo=0., hi=1.):
        slot = group.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket'+kind)
        if kind == 'Float':
            slot.min_value, slot.max_value = lo, hi
        slot.default_value = default

    control('Lit color', (0., 0., 0., 1.), 'Color')
    control('Mask', 1.)
    control('Strength', .96)
    control('Roughness', .12, lo=.025, hi=.6)
    control('Threshold', 1.8, lo=.001, hi=300.)
    control('Softness', 2.6, lo=.001, hi=300.)
    if uv:
        control('Iris center', (.5, .5, 0.), 'Vector')
        control('Dome', 1.6, hi=30.)
    group.interface.new_socket(name='Color', in_out='OUTPUT', socket_type='NodeSocketColor')

    def node(kind, name, x, y, inputs=(), **settings):
        n = group.nodes.new(kind)
        n.name = n.label = name
        n.location = (x, y)
        n.width = 172
        for k, v in settings.items():
            setattr(n, k, v)
        for k, v in inputs:
            _connect(group, v, n.inputs[k])
        return n.outputs

    def vec(name, operation, x, y, a, b=None):
        links = [(0, a)]
        if b is not None:
            links.append(('Scale' if operation == 'SCALE' else 1, b))
        out = node('ShaderNodeVectorMath', name, x, y, links, operation=operation)
        return out['Value'] if operation == 'LENGTH' else out['Vector']

    def scalar(name, operation, x, y, a, b):
        return node('ShaderNodeMath', name, x, y, [(0, a), (1, b)], operation=operation)[0]

    inputs = node('NodeGroupInput', 'Controls', -1660 if uv else -400, 100)
    probe = [('Roughness', inputs['Roughness']), ('Color', (1., 1., 1., 1.))]
    if uv:
        # Only this clear layer uses the lens. The tangent frame follows the
        # posed patch. Its XY origin should follow the same control as the iris.
        coords = node('ShaderNodeUVMap', 'Iris UV', -1660, 520, uv_map=uv)[0]
        delta = vec('From pupil', 'SUBTRACT', -1430, 550, coords, inputs['Iris center'])
        xy = vec('In plane', 'MULTIPLY', -1210, 550, delta, (1., 1., 0.))
        xy = vec('Optical slope', 'SCALE', -985, 495, xy, inputs['Dome'])
        n = vec('Dome normal', 'ADD', -760, 550, xy, (0., 0., 1.))
        n = vec('Unit vector', 'NORMALIZE', -535, 550, n)
        n = vec('Half normal', 'SCALE', -310, 550, n, .5)
        n = vec('Encode', 'ADD', -85, 550, n, (.5, .5, .5))
        normal = node('ShaderNodeNormalMap', 'Posed lens', 140, 550,
                      [('Color', n)], space='TANGENT', uv_map=uv)[0]
        probe.append(('Normal', normal))
    x = 375 if uv else -140
    coat = node('ShaderNodeBsdfAnisotropic', 'Cornea', x, 510, probe)[0]
    lit = node('ShaderNodeShaderToRGB', 'Current reflection', x+230, 510, [(0, coat)])[0]
    norm = vec('Reflected energy', 'LENGTH', x+460, 520, lit)
    level = scalar('White level', 'MULTIPLY', x+685, 515, norm, 3**-.5)
    safe = scalar('Dark limit', 'MAXIMUM', x+910, 640, level, .001)
    hue = vec('Reflected color', 'SCALE', x+1370, 650, lit,
              scalar('Gain', 'DIVIDE', x+1140, 635, 1., safe))
    high = scalar('Full glint', 'ADD', x+685, 0, inputs['Threshold'], inputs['Softness'])
    weight = node('ShaderNodeMapRange', 'Feather', x+915, 265,
                  [(0, level), (1, inputs['Threshold']), (2, high), (3, 0.), (4, 1.)],
                  interpolation_type='SMOOTHSTEP', clamp=True)[0]
    eligible = scalar('Iris only', 'MULTIPLY', x+1140, 240, inputs['Mask'], weight)
    amount = scalar('Glint opacity', 'MULTIPLY', x+1370, 205, inputs['Strength'], eligible)
    result = node('ShaderNodeMixRGB', 'Live reflection', x+1600, 425,
                  [(0, amount), (1, inputs['Lit color']), (2, hue)])[0]
    node('NodeGroupOutput', 'Result', x+1840, 425, [(0, result)])


def _connect(tree, value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        if value.id_data != tree or not value.is_output:
            raise ValueError("Connect an output in the same shader tree")
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def insert(target, *, mask=1., uv=None, center=(.5, .5, 0.), name='Live catchlight'):
    """Return an editable group node. Set Strength to zero for an exact bypass.

    target is a linked color input. mask is a [0, 1] factor or output socket.
    uv names a noncollapsed UV map with +U right and +V up in the eye frame.
    When using uv, center is an (u, v, 0) vector or a Vector output socket.
    """
    tree = target.id_data
    if (tree.type != 'SHADER' or target.is_output or target.type != 'RGBA'
            or len(target.links) != 1 or not name or name in tree.nodes):
        raise ValueError("Use a linked color input and a new node name")
    if uv is not None and (not isinstance(uv, str) or not uv):
        raise ValueError("Supply a UV map name or use the modeled eye normal")
    source = target.links[0].from_socket
    group = bpy.data.node_groups.new('Live catchlight | EEVEE', 'ShaderNodeTree')
    layer = None
    try:
        _coat(group, uv)
        layer = tree.nodes.new('ShaderNodeGroup')
        layer.node_tree = group
        layer.name = layer.label = name
        layer.width = 225
        layer.location = (target.node.location.x-285, target.node.location.y-315)
        _connect(tree, source, layer.inputs['Lit color'])
        _connect(tree, mask, layer.inputs['Mask'])
        if uv:
            _connect(tree, center, layer.inputs['Iris center'])
        tree.links.new(layer.outputs['Color'], target)
        return layer
    except Exception:
        if layer is not None:
            tree.nodes.remove(layer)
        bpy.data.node_groups.remove(group)
        if not target.links:
            tree.links.new(source, target)
        raise
