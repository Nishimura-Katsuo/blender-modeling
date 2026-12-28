"""Build an editable, driver-free EEVEE hair material from actual scene lighting.

Use Blender 5.2, load with runpy.run_path. This creates no lamps or textures and
does not change the render engine. The shader needs a UV map with U along the hair.
"""
import bpy
import numpy as np


def _wire(tree, source, dest):
    if isinstance(source, bpy.types.NodeSocket):
        tree.links.new(source, dest)
    else:
        dest.default_value = source


def _node(tree, kind, label, x, y, **props):
    n = tree.nodes.new("ShaderNode"+kind)
    n.location = (x, y)
    n.name = n.label = label
    n.width = 170
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _response(tree):
    """Toon diffuse and a short fan of live glossy responses around the hair axis."""
    def control(name, default, lo=0., hi=1., kind='Float'):
        socket = tree.interface.new_socket(name=name, in_out='INPUT', socket_type="NodeSocket"+kind)
        if kind == 'Float':
            socket.min_value, socket.max_value = lo, hi
        if default is not None:
            socket.default_value = default

    control("Pigment", (.43, .088, .046, 1.), kind='Color')
    control("Shadow Tint", (.42, .28, .35, 1.), kind='Color')
    control("Highlight Tint", (1., .57, .34, 1.), kind='Color')
    control("Strength", .26, hi=3.)
    control("Roughness", .32, .3, .6)
    control("Threshold", 1.44, .001, 10.)
    control("Softness", .42, .01, 4.)
    control("Breakup", .56)
    control("Frequency", 11., 0., 1000.)
    control("Eligibility", 1.)
    control("Flow", None, kind='Vector')
    control("Across", 0., -1000., 1000.)
    tree.interface.new_socket(name="Shader", in_out='OUTPUT', socket_type="NodeSocketShader")
    inp = tree.nodes.new('NodeGroupInput')
    inp.location = (-1700, 125)
    inputs = inp.outputs

    def op(label, x, y, operation, a, b=None, *, vector=False):
        node = _node(tree, 'VectorMath' if vector else 'Math', label, x, y, operation=operation)
        _wire(tree, a, node.inputs[0])
        if b is not None:
            _wire(tree, b, node.inputs[3 if operation == 'SCALE' else 1])
        return node.outputs[1 if operation in {'LENGTH', 'DOT_PRODUCT'} else 0]

    def vec(label, x, y, operation, a, b=None):
        return op(label, x, y, operation, a, b, vector=True)

    def band(label, x, y, value, low, high):
        m = _node(tree, "MapRange", label, x, y, interpolation_type='SMOOTHSTEP', clamp=True)
        for src, dst in zip((value, low, high, 0., 1.), m.inputs):
            _wire(tree, src, dst)
        return m.outputs[0]

    def lit(label, x, y, shader):
        n = _node(tree, 'ShaderToRGB', label, x, y)
        _wire(tree, shader.outputs[0], n.inputs[0])
        return n.outputs[0]

    def level(label, x, y, rgb):
        # Equal white strength in and out. Remains responsive to saturated lights.
        return op(label, x+200, y, 'MULTIPLY', vec('RGB length', x, y, 'LENGTH', rgb), 3**-.5)

    # A two-tone palette preserves lamp chroma and falls to black at zero irradiance.
    white = (1., 1., 1., 1.)
    diffuse = _node(tree, 'BsdfDiffuse', 'Matte probe', -830, 1200)
    diffuse.inputs['Color'].default_value = white
    light = lit('Scene irradiance', -600, 1200, diffuse)
    brightness = level('Light level', -380, 1300, light)
    tone = band('Light / shadow', 50, 1300, brightness, .2, .46)
    palette = _node(tree, 'MixRGB', 'Shadow multiplier', 285, 1300)
    _wire(tree, tone, palette.inputs[0])
    _wire(tree, inputs['Shadow Tint'], palette.inputs[1])
    palette.inputs[2].default_value = white
    divisor = op('Dark falloff', 50, 1000, 'MAXIMUM', brightness, .17)
    gain = op('Diffuse gain', 285, 1000, 'DIVIDE', 1., divisor)
    hue = vec('Incident color', 520, 1000, 'SCALE', light, gain)
    pigment = vec('Local color', 520, 1300, 'MULTIPLY', palette.outputs[0], inputs['Pigment'])
    base = vec('Lit hair', 770, 1210, 'MULTIPLY', hue, pigment)

    # The UV tangent follows deformed strands. A family of reflection normals
    # perpendicular to it broadens the response across the locks in EEVEE.
    normal = _node(tree, 'NewGeometry', 'Shading frame', -1450, 640).outputs['Normal']
    side = vec('Across flow', -1190, 520, 'CROSS_PRODUCT', inputs['Flow'], normal)
    side = vec('Unit side', -970, 520, 'NORMALIZE', side)
    middle = vec('Perpendicular', -750, 540, 'CROSS_PRODUCT', side, inputs['Flow'])
    responses = []
    for i, offset in enumerate((-.45, -.29, -.14, 0., .14, .29, .45)):
        y = 620-285*i
        slope = vec('Across offset', -525, y, 'SCALE', side, offset)
        direction = vec('Tilt', -305, y, 'ADD', middle, slope)
        direction = vec('Unit normal', -85, y, 'NORMALIZE', direction)
        bsdf = _node(tree, "BsdfAnisotropic", f'Gloss {i+1}', 135, y)
        bsdf.inputs['Color'].default_value = white
        _wire(tree, direction, bsdf.inputs['Normal'])
        _wire(tree, inputs['Roughness'], bsdf.inputs['Roughness'])
        responses.append(lit(f'Reflection {i+1}', 360, y, bsdf))

    gloss = responses[0]
    for i, sample in enumerate(responses[1:]):
        gloss = vec('Sum reflections', 580+215*i, 380-240*i, 'ADD', gloss, sample)
    shine = level('Specular level', 1910, -830, gloss)

    # Variation only changes the response threshold across the fibers. No UV
    # value, object height, or painted mark can place a highlight on its own.
    noise = _node(tree, 'TexNoise', 'Across the lock', -975, -1510, noise_dimensions='1D')
    _wire(tree, inputs['Across'], noise.inputs['W'])
    _wire(tree, inputs['Frequency'], noise.inputs['Scale'])
    noise.inputs['Detail'].default_value = .45
    signed = op('Center noise', -745, -1510, 'SUBTRACT', noise.outputs['Fac'], .5)
    variation = op('Strand variation', -510, -1510, 'MULTIPLY', inputs['Breakup'], signed)
    amplitude = op('Threshold range', -280, -1510, 'MULTIPLY', variation, 4.)
    factor = op('Relative cutoff', -50, -1510, 'ADD', 1., amplitude)
    factor = op('Minimum cutoff', 185, -1510, 'MAXIMUM', .14, factor)
    start = op('Band cutoff', 420, -1510, 'MULTIPLY', factor, inputs['Threshold'])
    stop = op('Feather', 655, -1510, 'ADD', start, inputs['Softness'])
    area = op('Width compensation', 1910, -1140, 'MULTIPLY', inputs['Roughness'], inputs['Roughness'])
    adjusted = op('Band response', 2330, -1050, 'MULTIPLY', shine, area)
    weight = band('Live band', 2550, -1140, adjusted, start, stop)
    limit = op('Safe normalization', 2330, -615, 'MAXIMUM', shine, .001)
    amount = op('Band intensity', 2770, -1080, 'MULTIPLY', weight, inputs['Strength'])
    amount = op('Surface response', 2990, -1080, 'MULTIPLY', amount, inputs['Eligibility'])
    scale = op('Specular gain', 3200, -700, 'DIVIDE', amount, limit)
    reflection = vec('Live reflection', 3420, -110, 'SCALE', gloss, scale)
    reflection = vec('Tint', 3640, -110, 'MULTIPLY', reflection, inputs['Highlight Tint'])
    result = vec('Base and shine', 3860, 240, 'ADD', base, reflection)
    display = _node(tree, 'Emission', 'Display lit result', 4080, 240)
    _wire(tree, result, display.inputs['Color'])
    out = tree.nodes.new("NodeGroupOutput")
    out.location = (4320, 240)
    _wire(tree, display.outputs[0], out.inputs[0])


def material(name="Live hair", *, uv="HairFlow", mask="HairSurface", base=None):
    """Return a new EEVEE material. Use mask=None for a uniform outer surface.

    Pass linear RGB for base. Set controls at mat.node_tree.nodes["Live hair"].inputs.
    For an existing mesh supply the correct flow UV name. Call check_flow before use.
    """
    if not isinstance(uv, str) or not uv or (mask is not None and (not isinstance(mask, str) or not mask)):
        raise ValueError("Name a flow UV map and a surface attribute or use mask=None")
    group = bpy.data.node_groups.new("Live hair | EEVEE", "ShaderNodeTree")
    mat = None
    try:
        _response(group)
        mat = bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.clear()
        live = _node(tree, 'Group', 'Live hair', 0, 280, node_tree=group)
        live.width = 245
        if base is not None:
            live.inputs['Pigment'].default_value = (*base, 1.)
        mat.diffuse_color = live.inputs['Pigment'].default_value
        tangent = _node(tree, 'Tangent', 'Root to tip', -265, 200, direction_type='UV_MAP', uv_map=uv)
        _wire(tree, tangent.outputs[0], live.inputs['Flow'])
        coord = _node(tree, 'UVMap', 'Strand UV', -495, -40, uv_map=uv)
        xyz = _node(tree, 'SeparateXYZ', 'Width', -265, -40)
        _wire(tree, coord.outputs[0], xyz.inputs[0])
        _wire(tree, xyz.outputs['Y'], live.inputs['Across'])
        if mask is not None:
            gate = _node(tree, 'Attribute', 'Surface mask', -265, 500, attribute_name=mask)
            _wire(tree, gate.outputs['Fac'], live.inputs['Eligibility'])
        out = _node(tree, 'OutputMaterial', 'EEVEE surface', 335, 280, target='EEVEE')
        _wire(tree, live.outputs[0], out.inputs['Surface'])
        tree.nodes.active = live
        return mat
    except Exception:
        if mat is not None:
            bpy.data.materials.remove(mat)
        bpy.data.node_groups.remove(group)
        raise


def check_flow(obj, mat):
    """Check authored flow data. Return the count of eligible triangles.

    Checks the current base mesh. If the material has no slot yet, consider all faces.
    Direction, seam continuity and the evaluated surface still need visual inspection.
    """
    if obj.type != 'MESH':
        raise ValueError("Inspect a mesh")
    return len(_flow_data(obj, mat, obj.data)[1])


def _flow_data(obj, mat, mesh):
    nodes = mat.node_tree.nodes
    uv = nodes["Root to tip"].uv_map
    if not mesh.uv_layers.get(uv):
        raise ValueError(f"{obj.name} needs a flow UV called {uv!r} with U along the strand")
    if nodes["Strand UV"].uv_map != uv:
        raise ValueError("Use the same UV map for tangent and width")
    slots = {i for i, slot in enumerate(obj.material_slots) if slot.material == mat}
    values = np.ones(len(mesh.loops), dtype=np.float32)
    if "Surface mask" in nodes:
        name = nodes["Surface mask"].attribute_name
        attr = mesh.attributes.get(name)
        if attr is None or attr.data_type != 'FLOAT' or attr.domain not in {'POINT', 'CORNER'}:
            raise ValueError(f"{obj.name} needs float point/corner data {name!r} or use mask=None")
        values = np.empty(len(attr.data), dtype=np.float32)
        attr.data.foreach_get("value", values)
        if not np.isfinite(values).all() or ((values < 0.) | (values > 1.)).any():
            raise ValueError("Surface weights must be finite and in [0, 1]")
        if attr.domain == 'POINT':
            vi = np.empty(len(mesh.loops), dtype=np.int32)
            mesh.loops.foreach_get("vertex_index", vi)
            values = values[vi]
    coords = np.empty(2*len(mesh.loops), dtype=np.float32)
    mesh.uv_layers[uv].data.foreach_get("uv", coords)
    triangles = np.array([tuple(t.loops) for t in mesh.loop_triangles
                          if not slots or mesh.polygons[t.polygon_index].material_index in slots], dtype=np.int32)
    if not len(triangles):
        raise ValueError(f"{obj.name} has no faces for this material")
    active = triangles[(values[triangles] > 0.).any(axis=1)]
    p = coords.reshape(-1, 2)[active].astype(float)
    a, b = p[:, 1]-p[:, 0], p[:, 2]-p[:, 0]
    area = np.abs(a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0])
    if not np.isfinite(p).all() or (area <= 1e-14).any():
        raise ValueError(f"{obj.name} has collapsed or invalid {uv} on reflective triangles")
    return uv, active, values


def tangent_report(obj, mat, deps, *, min_weight=.15):
    """Locate the largest U-direction turn along a reflective face edge after evaluation.

    Uses Blender's tangent calculation on a private snapshot. This samples adjacent
    corners within faces. Inspect across seams separately. It cannot judge the style.
    """
    if obj.type != 'MESH' or not 0. <= min_weight < 1.:
        raise ValueError("Inspect a mesh with min_weight in [0, 1)")
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh(preserve_all_data_layers=True, depsgraph=deps)
    try:
        if any(p.loop_total > 4 for p in mesh.polygons):
            raise ValueError("Triangulate n-gons on a study copy before checking tangents")
        uv, active, weights = _flow_data(ev, mat, mesh)
        mesh.calc_tangents(uvmap=uv)
        following = np.arange(len(mesh.loops)) + 1
        for p in mesh.polygons:
            following[p.loop_start+p.loop_total-1] = p.loop_start
        ids = np.unique(active)
        ids = ids[(weights[ids] > min_weight) & (weights[following[ids]] > min_weight)]
        if not len(ids):
            raise ValueError("No reflective edges above the weight cutoff")
        t = np.empty(3*len(mesh.loops), dtype=np.float32)
        mesh.loops.foreach_get("tangent", t)
        t = t.reshape(-1, 3)
        dots = (t[ids]*t[following[ids]]).sum(axis=1)
        if not np.isfinite(dots).all():
            raise ValueError("Nonfinite tangents")
        j = int(np.argmin(dots))
        edge = (int(ids[j]), int(following[ids[j]]))
        points = [mesh.vertices[mesh.loops[i].vertex_index].co for i in edge]
        return dict(edges_checked=len(ids), min_dot=float(np.clip(dots[j], -1., 1.)),
                    world_midpoint=tuple(ev.matrix_world @ ((points[0]+points[1])*.5)))
    finally:
        ev.to_mesh_clear()
