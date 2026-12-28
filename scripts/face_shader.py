"""Local, live EEVEE corrections before a cel ramp. Blender 5.2.

On a private shader tree, use a white Diffuse BSDF -> Shader to RGB ->
RGB to BW -> face Color Ramp. Keep the lamp hue and other branches separate.
Even a single-user material may share an inner group. Isolate each shared
level from the outside in, then take the sockets from the private tree.

    # Example inside a private material. Replace labels and landmarks.
    skin = material.node_tree.nodes['Live Skin']
    if skin.node_tree.users > 1:
        skin.node_tree = skin.node_tree.copy()
    ramp = skin.node_tree.nodes['Portrait light']
    # A bridge-only trial. Center and radii share the nose tip's coordinate frame.
    limit, _ = insert(ramp.inputs[0], nose=(0, -.135, 1.557),
        lip_z=1.527, chin_z=1.492, half_width=.08,
        region=((0, -.126, 1.572), (.022, .036, .040)))

For a face-wide trial on the untouched graph, use an independent scalar
weight output in that tree or 1.0 if all nearby surfaces are eligible.

    limit, chin = insert(ramp.inputs[0], nose=(0, -.135, 1.557),
        lip_z=1.527, chin_z=1.492, half_width=.08,
        chin_input=diffuse.inputs['Normal'], mask=skin_weight)
    limit.inputs['Strength'].default_value = .8
    chin.inputs['Turn'].default_value = .25

Use measured local landmarks, +Z up, nose toward -Y. Supply a head-following
Empty for a posed character. Helpers add native nodes only. Test the mask,
both profiles and eye/lip motion. A shadow from another surface still needs
a caster check. The extra diffuse evaluation costs shading time even at zero.
"""
from collections import defaultdict
from math import isfinite
from numbers import Real

import bpy


def _connect(tree, value, dest):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, dest)
    else:
        dest.default_value = value


class _Graph:
    def __init__(self, tree):
        self.tree = tree
        self.inputs = tree.nodes.new('NodeGroupInput').outputs

    def control(self, name, default, lo=0., hi=1., *, kind='Float', tip=''):
        socket = self.tree.interface.new_socket(name=name, in_out='INPUT',
                                                socket_type='NodeSocket' + kind)
        if kind == 'Float':
            socket.min_value, socket.max_value = lo, hi
        if default is not None:
            socket.default_value = default
        socket.description = tip
        return self.inputs[name]

    def node(self, kind, label, *values, **settings):
        n = self.tree.nodes.new('ShaderNode' + kind)
        n.name = n.label = label
        n.width = 186
        for k, v in settings.items():
            setattr(n, k, v)
        for i, v in enumerate(values):
            if v is not None:
                _connect(self.tree, v, n.inputs[i])
        return n

    def op(self, op, a, b=None, label=''):
        return self.node('Math', label or op.title(), a, b, operation=op).outputs[0]

    def product(self, *terms):
        value = terms[0]
        for factor in terms[1:]:
            value = self.op('MULTIPLY', value, factor)
        return value

    def fade(self, label, value, start, end):
        return self.node('MapRange', label, value, start, end, 0., 1.,
                         interpolation_type='SMOOTHSTEP', clamp=True).outputs[0]

    def vector(self, label, op, a, b=None):
        return self.node('VectorMath', label, a, b, operation=op).outputs[0]

    def world(self, local, head):
        if head is None:
            return self.node('VectorTransform', 'Object normal to world', local,
                             vector_type='NORMAL', convert_from='OBJECT', convert_to='WORLD').outputs[0]
        # Vector Transform's Object is always the shaded mesh. For a skinned
        # head, rotate by the SAME frame used to measure the current point.
        rotate = self.node('VectorRotate', 'Head to world', local, rotation_type='EULER_XYZ')
        for i, axis in enumerate('XYZ'):
            driver = rotate.inputs['Rotation'].driver_add('default_value', i).driver
            driver.type = 'AVERAGE'
            var = driver.variables.new()
            var.type = 'TRANSFORMS'
            t = var.targets[0]
            t.id, t.transform_space = head, 'WORLD_SPACE'
            t.transform_type, t.rotation_mode = 'ROT_' + axis, 'XYZ'
        return rotate.outputs['Vector']

    def finish(self, name, kind, result):
        self.tree.interface.new_socket(name=name, in_out='OUTPUT', socket_type='NodeSocket' + kind)
        out = self.tree.nodes.new('NodeGroupOutput')
        _connect(self.tree, result, out.inputs[0])
        # Arrange by longest path so edited groups stay readable in Blender.
        depths = {}
        pending = [(out, 0)]
        while pending:
            n, d = pending.pop()
            if d > depths.get(n, -1):
                depths[n] = d
                pending.extend((link.from_node, d + 1) for s in n.inputs for link in s.links)
        cols = defaultdict(list)
        for n, d in depths.items():
            cols[d].append(n)
        for d, nodes in cols.items():
            for i, n in enumerate(nodes):
                n.location = (-255*d, (len(nodes)-1-2*i)*190)


def _build(tree, nose, lip_z, chin_z, radius, head, region, *, chin, linked):
    g = _Graph(tree)
    if chin:
        normal = (g.control('Normal', None, kind='Vector') if linked else
                  g.node('NewGeometry', 'Surface').outputs['Normal'])
        turn = g.control('Turn', .28, 0., 1., tip='Downward bias under the lip. Zero restores input.')
        start = g.control('Start', -.39, -1., 1., tip='Fraction of the mouth to chin distance.')
        end = g.control('End', .71, 0., 1.5, tip='Full turn. Keep greater than Start.')
        arc = g.control('Arc', .135, -.5, .7)
    else:
        detail = g.control('Diffuse', None, 0., 1.e6)
        strength = g.control('Strength', 1., tip='Zero passes the detailed illumination through.')
        allowance = g.control('Allowance', .006, 0., 2., tip='Permitted excess before banding.')
        slope = g.control('Down slope', .30, -1., 1.)
        side = g.control('Side curve', 1.6, 0., 5.)
        rise = g.control('Rise', .09, -2., 2.)
    mask = g.control('Mask', 1., tip='Additional eligibility. Use zero to protect other surfaces.')
    mask = g.node('Clamp', 'Local weight', mask, 0., 1.).outputs[0]
    pos = g.node('TexCoord', 'Head coordinates', object=head).outputs['Object']
    if region is not None:
        center = g.control('Region center', region[0], kind='Vector')
        radii = g.control('Region radii', region[1], kind='Vector', tip='Positive local half-axes.')
        tree.interface.items_tree['Region radii'].min_value = 1.e-8
        offset = g.vector('From center', 'SUBTRACT', pos, center)
        local = g.vector('Relative position', 'DIVIDE', offset, radii)
        distance = g.node('VectorMath', 'Ellipsoid radius', local, operation='LENGTH').outputs['Value']
        mask = g.product(mask, g.fade('Soft border', distance, 1., .6))
    rel = g.vector('From nose tip', 'SUBTRACT', pos, nose)
    xyz = g.vector('In cheek radii', 'MULTIPLY', rel, (1./radius,)*3)
    x, y, z = g.node('SeparateXYZ', 'Axes', xyz).outputs
    width = g.op('ABSOLUTE', x)
    above = g.op('ADD', z, (nose[2]-chin_z)/radius, 'Above chin')
    if chin:
        drop = g.op('SUBTRACT', (lip_z-nose[2])/radius, z)
        u = g.product(drop, radius/(lip_z-chin_z))
        # Arc is the advance in mouth-to-chin units a little past half span.
        u = g.op('ADD', u, g.product(arc, x, x, 1./.5625**2), 'Curve toward jaw')
        amount = g.product(turn, mask, g.fade('Lip to chin', u, start, end),
                           g.fade('Fade toward ear', width, .79, .24),
                           g.fade('Front only', y, 1.30, .80),
                           g.fade('Leave throat', above, -.025, .0625))
        down = g.world((0., 0., -1.), head)
        shift = g.node('VectorMath', 'Tilt down', down, operation='SCALE')
        _connect(tree, amount, shift.inputs['Scale'])
        bent = g.vector('Turn under mouth', 'ADD', normal, shift.outputs[0])
        bent = g.vector('Unit normal', 'NORMALIZE', bent)
        # Leave even a non-unit upstream vector unchanged at zero influence.
        pick = g.node('Mix', 'Preserve outside', data_type='VECTOR')
        _connect(tree, g.op('GREATER_THAN', amount, 0.), pick.inputs[0])
        _connect(tree, normal, pick.inputs[4])
        _connect(tree, bent, pick.inputs[5])
        g.finish('Normal', 'Vector', pick.outputs[1])
    else:
        height = g.op('SUBTRACT', g.product(z, rise), slope)
        plane = g.node('CombineXYZ', 'Broad cheek', g.product(x, side), -1., height).outputs[0]
        n = g.world(g.vector('Unit normal', 'NORMALIZE', plane), head)
        white = g.node('BsdfDiffuse', 'Broad white diffuse', (1., 1., 1., 1.), 0.)
        _connect(tree, n, white.inputs['Normal'])
        live = g.node('ShaderToRGB', 'Same lamps and blockers', white.outputs[0]).outputs['Color']
        broad = g.node('RGBToBW', 'Broad illumination', live).outputs[0]
        excess = g.op('MAXIMUM', 0., g.op('SUBTRACT', detail, g.op('ADD', broad, allowance)),
                      'Excess light only')
        strength = g.node('Clamp', 'Limit strength', strength, 0., 1.).outputs[0]
        trim = g.product(excess, strength, mask, g.fade('Temple fade', width, 1.04, .725),
                         g.fade('Above neck', above, -.025, .0875),
                         g.fade('Forehead fade', z, 1.225, .725),
                         g.fade('Front only', y, 1.15, .65))
        g.finish('Diffuse', 'Float', g.op('SUBTRACT', detail, trim, 'Before cel bands'))


def _source(socket):
    if len(socket.links) != 1:
        raise ValueError('Supply a single linked input')
    link = socket.links[0]
    if not link.is_valid or link.is_muted or link.from_node.mute:
        raise ValueError('Use a live link')
    return link.from_socket


def _white_diffuse(socket):
    source = _source(socket)
    if source.node.type == 'RGBTOBW':
        source = _source(source.node.inputs[0])
    if source.node.type != 'SHADERTORGB' or source.type != 'RGBA':
        raise ValueError('Use Shader to RGB color, optionally through RGB to BW, before the bands')
    probe = _source(source.node.inputs[0]).node
    if (probe.type != 'BSDF_DIFFUSE' or probe.inputs['Color'].is_linked
            or tuple(probe.inputs['Color'].default_value)[:3] != (1., 1., 1.)
            or probe.inputs['Roughness'].is_linked or probe.inputs['Roughness'].default_value != 0):
        raise ValueError('Use an untinted white Diffuse BSDF at zero roughness for comparable light')
    return probe


def _upstream(node):
    seen, todo = set(), [node]
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo.extend(link.from_node for s in n.inputs for link in s.links)
    return seen


def insert(target, *, nose, lip_z, chin_z, half_width, mask=1., region=None, head=None,
           chin_input=None, name='Broad light'):
    """Return (limit, chin or None). Use a linked scalar input before cel banding.

    nose is XYZ at the tip, lip_z the closed seam, chin_z the lowest chin,
    half_width the distance from center to outer cheek. Use object coordinates
    or the local space of a uniformly scaled, head-following Empty. Give mask
    as a scalar or separate float output in the same tree. Optional region is
    (center_xyz, radii_xyz) in the same local frame. It multiplies the mask
    on both branches, fading from full at 60% radius to zero at the edge.
    To also turn the chin, pass the white diffuse Normal input or a linked
    world-space normal input upstream of it. That affects ALL its consumers.
    Set both Strength and Turn to 0 to bypass. Never edits geometry or casters.
    """
    if not isinstance(target, bpy.types.NodeSocket) or target.is_output or target.type != 'VALUE':
        raise ValueError('Use the linked scalar input to the face ramp')
    tree = target.id_data
    if tree.type != 'SHADER' or not tree.is_editable:
        raise ValueError('Use an editable, private shader tree')
    nose = tuple(nose)
    if (len(nose) != 3 or not all(isinstance(v, Real) and isfinite(v)
                                 for v in (*nose, lip_z, chin_z, half_width))
            or half_width <= 0 or not chin_z < lip_z < nose[2]):
        raise ValueError('Use a positive cheek radius and tip above lip above chin in local +Z')
    if region is not None:
        center, radii = map(tuple, region)
        if (len(center) != 3 or len(radii) != 3 or not all(isinstance(v, Real) and isfinite(v)
                for v in center+radii) or min(radii) < 1.e-8):
            raise ValueError('Use a finite region center and three positive radii')
        region = center, radii
    if head is not None:
        if not isinstance(head, bpy.types.Object) or head.type != 'EMPTY':
            raise ValueError('Use an Empty following the head, or omit head for object coordinates')
        bpy.context.view_layer.update()
        frame = head.matrix_world.to_3x3()
        scale = frame.to_scale()
        if (not frame.is_orthogonal_axis_vectors or min(scale) <= 0. or max(scale) > min(scale)*1.0001
                or frame.determinant() <= 0.):
            raise ValueError('Use positive uniform scale and no shear on the head frame')
    diffuse = _white_diffuse(target)
    jobs = [(target, name)]
    if chin_input is not None:
        if (not isinstance(chin_input, bpy.types.NodeSocket) or chin_input.is_output
                or chin_input.type != 'VECTOR' or chin_input.id_data != tree
                or (chin_input != diffuse.inputs['Normal'] and
                    (not chin_input.is_linked or chin_input.node not in _upstream(diffuse)))):
            raise ValueError('Use the same diffuse Normal input or a linked upstream normal input')
        jobs.append((chin_input, name + ' | chin'))
    if not name or any(label in tree.nodes for _, label in jobs):
        raise ValueError('Choose a new name for both corrections')
    if isinstance(mask, bpy.types.NodeSocket):
        if (not mask.is_output or mask.type != 'VALUE' or mask.id_data != tree
                or any(s.node in _upstream(mask.node) for s, _ in jobs)):
            raise ValueError('Use an independent scalar mask output in this tree')
    elif not isinstance(mask, Real) or not 0. <= mask <= 1.:
        raise ValueError('Mask must be between zero and one')
    original = [_source(s) if s.is_linked else None for s, _ in jobs]
    groups, nodes = [], []
    try:
        for (socket, label), source in zip(jobs, original):
            group = bpy.data.node_groups.new(label + ' | EEVEE', 'ShaderNodeTree')
            groups.append(group)
            _build(group, nose, lip_z, chin_z, half_width, head, region,
                   chin=socket == chin_input, linked=source is not None)
            layer = tree.nodes.new('ShaderNodeGroup')
            nodes.append(layer)
            layer.node_tree = group
            layer.name = layer.label = label
            layer.parent = socket.node.parent
            layer.width = 214
            layer.location = (socket.node.location.x-266, socket.node.location.y-345)
            if source is not None:
                _connect(tree, source, layer.inputs[0])
            _connect(tree, mask, layer.inputs['Mask'])
        for (socket, _), layer in zip(jobs, nodes):
            _connect(tree, layer.outputs[0], socket)
        return nodes[0], nodes[1] if chin_input is not None else None
    except Exception:
        for node in nodes:
            tree.nodes.remove(node)
        for group in groups:
            bpy.data.node_groups.remove(group)
        for (socket, _), source in zip(jobs, original):
            if source is not None and not socket.is_linked:
                _connect(tree, source, socket)
        raise
