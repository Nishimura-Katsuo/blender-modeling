"""Use regular Python with NumPy for fitting, or factory-startup Blender for all checks."""
from math import cos, pi, radians, sin
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
hair = runpy.run_path(str(HERE / "hair.py"))


def check(condition, label):
    if not condition:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def rejects(label, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        check(True, label)
        return
    raise AssertionError(label)


def analytic():
    fit = hair["fit_edge"]
    points = np.array([[-.30, -.5, .4], [-.32, -.65, .5], [-.17, -.8, -.1], [.2, -.55, -.3]])

    def trace(degrees, xyz=points):
        a = radians(degrees)
        return xyz @ np.array([[cos(a), 0.], [sin(a), 0.], [0., 1.]])

    front, side, turn = trace(0), trace(90), trace(-38).tolist()
    turn[1] = None
    fit_points, errors = fit([(0, front, 1.), (90, side, .6), (-38, turn, .25)])
    check(np.allclose(fit_points, points) and np.nanmax(errors) < 1e-10
          and np.isnan(errors[2, 1]), "repeated heights and hidden samples")
    check(np.allclose(trace(53, fit_points), trace(53)), "independent oblique projection")
    turn[2][0] += .07
    noisy = [(0, front, 1.), (90, side, 1.), (-38, turn, [.7, 1., .03, .4])]
    p, error = fit(noisy)
    check(np.linalg.norm(p[2]-points[2]) < .003 and error[2, 2] > .06,
          "weak observation retains its visible residual")
    arcs = [[(-.7, -.59, .4), (-.35, -.52, .4), (.1, -.52, .4)],
            [(-.5, -.71, .5), (0., -.71, .5)], None, None]
    p, error = fit([(0, front, 1.), (90, side, .6)], support=arcs, attach=[1., .5, 0., 0.])
    check(np.allclose(p[:2, 1], [-.52, -.68]) and np.allclose(p[2:], points[2:])
          and np.allclose(error[1], [.02, .03, 0., 0.]), "scalp arc, partial and free rows")
    for angle in [0., .001, 180.]:
        rejects(f"reject ambiguous depth at {angle} degrees", fit, [(0, front, 1), (angle, side, 1)])
    rejects("reject underconstrained station", fit, [(0, front, 1), (35, turn, 1)])
    rejects("reject unpaired traces", fit, [(0, front, 1), (90, side[:-1], 1)])
    rejects("reject negative confidence", fit, [(0, front, 1), (90, side, -1)])
    rejects("reject absent scalp", fit, noisy, attach=.5)
    rejects("reject nonfinite input", fit, [(0, front, 1), (90, side*np.nan, 1)])


def setup():
    import bpy
    from mathutils import Vector
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use blender -b --factory-startup without a project file")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.view_settings.view_transform = 'Standard'
    scene.world = bpy.data.worlds.new("Black world")
    scene.world.color = (0., 0., 0.)
    if scene.world.node_tree:
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.
    scene.render.resolution_x = scene.render.resolution_y = 176
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = 8
    scene.render.image_settings.file_format = 'PNG'
    scene.render.dither_intensity = 0
    col = scene.collection
    cam = scene.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    col.objects.link(cam)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.3
    cam.location, cam.rotation_euler = (0, -6, 0), (pi/2, 0, 0)
    key = bpy.data.objects.new("Key", bpy.data.lights.new("Key", 'SUN'))
    col.objects.link(key)
    key.data.energy = pi
    key.data.angle = .04
    key.rotation_euler = (pi/4, 0, 0)
    key.location = (0, -3, 3)

    s = runpy.run_path(str(HERE / "hair_shader.py"))
    mat = s["material"](base=(.22, .055, .028))
    t = np.linspace(0., 1., 11)
    center = np.c_[0.*t, .54*(2.*t-1.)**2-.46, 1.-2.*t]
    half = np.c_[np.interp(t, [0., .4, .75, .9, 1.], [.24, .44, .39, .24, 0.]), 0.*t, 0.*t]
    left, right = center-half, center+half
    depth = half[:, 0]*.22

    def make(a=left, b=right, d=depth, hint=(0., -1., .3), **extra):
        return hair["lock"](col, "Lock", a, b, depth=d, outward=hint, material=mat, **extra)

    obj = make()
    check(s["check_flow"](obj, mat) > 0, "reflective triangles have flow data")
    report = runpy.run_path(str(HERE / "mesh_review.py"))["review"]
    uv_report = runpy.run_path(str(HERE / "surface_tools.py"))["uv_report"]

    def assess(o, label, deps=None):
        r = report(o, deps, self_crossings=True)
        check(not any(r[k] for k in ("open_boundary", "inconsistent_winding", "short_edges",
              "overused", "ngons", "small_faces", "isolated", "wires"))
              and r["self_crossings"]["pair_count"] == 0, label)

    assess(obj, "pointed closed mesh")
    other = make(right[:-1], left[:-1], depth[:-1], surface_weight=np.linspace(1., 0., len(t)-1))
    assess(other, "reversed rails and closed blunt tip")
    gated = other.data.attributes["HairSurface"].data
    check(np.allclose([gated[i].value for i in other.data.polygons[2].loop_indices],
                      [1.-(other.data.loops[i].vertex_index//8)/9
                       for i in other.data.polygons[2].loop_indices]), "surface weight follows the row")
    check(obj.data.polygons[2].normal.y < -.3 and other.data.polygons[2].normal.y < -.3,
          "outward hint selects the domed side for either rail order")
    other.hide_render = True
    me = obj.data
    vertices = np.asarray([v.co + obj.location for v in me.vertices])
    check(np.allclose(vertices[:-1:8], left[:-1]) and np.allclose(vertices[5:-1:8], right[:-1])
          and np.allclose(vertices[-1], center[-1]), "exact cage margins and point")
    check(np.isclose(center[5, 1] - vertices[42, 1], depth[5])
          and np.isclose(vertices[46, 1] - center[5, 1], .35*depth[5]), "lens section depths")
    uv = uv_report(obj)
    check(uv['empty_triangles'] == uv['outside_tile'] == 0, "usable UV areas")
    me.calc_tangents(uvmap="HairFlow")
    check(all(me.loops[j].tangent.dot(Vector((0, 0, -1))) > .5
              for j in me.polygons[42].loop_indices), "U tangent points toward tip")
    me.free_tangents()
    mask = me.attributes["HairSurface"].data
    check(all(mask[j].value == target for i, target in ((42, 1.), (46, 0.), (72, 0.))
              for j in me.polygons[i].loop_indices), "front, underside and cap eligibility")
    count = len(bpy.data.objects), len(bpy.data.meshes)
    rejects("reject pinched row", make, left, left)
    rejects("reject positive depth at zero width", make, left, right, .1)
    rejects("reject unclear outward hint", make, left, right, depth, (1., 0., 0.))
    wrong = right.copy()
    wrong[4] = left[4] - [.5, 0., 0.]
    rejects("reject flipped rails", make, left, wrong)
    rejects("reject folded inner bend", make, left, right, depth*40)
    rejects("reject out-of-range surface response", hair["lock"], col, "Bad weight",
            left, right, depth=depth, outward=(0., -1., 0.), surface_weight=1.2)
    check(count == (len(bpy.data.objects), len(bpy.data.meshes)), "no rejected geometry linked")
    other.data.uv_layers[0].name = "Not flow"
    rejects("reject missing flow map", s["check_flow"], other, mat)
    other.data.uv_layers[0].name = "HairFlow"
    other.data.attributes.remove(other.data.attributes["HairSurface"])
    rejects("reject missing mask", s["check_flow"], other, mat)
    uniform = s["material"]("No mask", mask=None)
    check(s["check_flow"](other, uniform) > 0, "unmasked preflight on other geometry")
    for corner in other.data.uv_layers[0].data:
        corner.uv = (0., 0.)
    rejects("reject collapsed flow UV", s["check_flow"], other, uniform)
    m = obj.modifiers.new("Smooth", 'SUBSURF')
    m.levels = m.render_levels = 2
    m.uv_smooth = 'PRESERVE_BOUNDARIES'
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    assess(obj, "subdivided lock", deps)
    flow = s["tangent_report"](obj, mat, deps)
    check(flow['min_dot'] > .9 and flow['edges_checked'] > 100,
          "smooth tangent flow through evaluated tip")
    # Simulate a collapsed UV fan on the same pole without changing its 3D mesh.
    apex = [c.index for c in me.loops if c.vertex_index == len(me.vertices)-1]
    saved = [me.uv_layers[0].data[i].uv.y for i in apex]
    for i, v in zip(apex, saved):
        me.uv_layers[0].data[i].uv.y = .25 if v < .5 else .75
    me.update()
    bpy.context.view_layer.update()
    worst = s["tangent_report"](obj, mat, deps)
    check(worst['min_dot'] < flow['min_dot']-.25, "detect twisted flow at shared UV point")
    for i, v in zip(apex, saved):
        me.uv_layers[0].data[i].uv.y = v
    me.update()
    bpy.context.view_layer.update()
    check(s["tangent_report"](obj, mat, deps)['min_dot'] > .9, "restored per-corner flow")
    return scene, key, obj, mat.node_tree.nodes["Live hair"].inputs


def lighting(scene, key, obj, controls):
    import bpy
    from mathutils import Vector
    cam = scene.camera
    strength = controls['Strength'].default_value

    def render(amount):
        controls['Strength'].default_value = amount
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(scene.render.filepath, check_existing=False)
        try:
            pixels = np.empty(len(image.pixels), np.float32)
            image.pixels.foreach_get(pixels)
            return pixels.reshape(image.size[1], image.size[0], 4)[:, :, :3]
        finally:
            bpy.data.images.remove(image)

    def highlight():
        change = np.maximum(0., render(strength) - render(0.))
        energy = change.sum(axis=2)
        check(energy.sum() > 20., "highlight switch changes visible pixels")
        # A turn can move an unchanging decal across the screen. Measure actual
        # surface hits in the lock's space, excluding antialiasing at the fringe.
        ob = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        frame = ob.matrix_world.inverted() @ cam.matrix_world
        direction = frame.to_3x3() @ Vector((0., 0., -1.))
        pixel = cam.data.ortho_scale / len(energy)
        origin = (len(energy)-1)*.5
        z, w = [], []
        for y, x in np.argwhere(energy > .02):
            ray = frame @ Vector(((x-origin)*pixel, (y-origin)*pixel, 0.))
            hit, p, _, _ = ob.ray_cast(ray, direction)
            if hit:
                z.append(p.z)
                w.append(energy[y, x])
        check(sum(w) > .9*energy.sum(), "reflection localized on evaluated surface")
        return np.average(z, weights=w), change

    def view(deg):
        a = radians(deg)
        cam.location = (0., -6.*cos(a), 6.*sin(a))
        cam.rotation_euler = (pi/2-a, 0., 0.)

    with TemporaryDirectory(prefix="hair-check-") as folder:
        scene.render.filepath = str(Path(folder) / "probe.png")
        above, response = highlight()
        key.rotation_euler.x = 3*pi/4
        below, _ = highlight()
        check(above > below+.45, f"lamp moves reflection {above-below:.3f} BU along hair")
        key.rotation_euler.x = pi/4
        view(-28.)
        lower, _ = highlight()
        check(above > lower+.1, f"camera moves reflection {above-lower:.3f} BU along hair")
        view(0.)
        # Distinguish an actual directional response from a generic bright spot.
        # Disable width variation so only the tangent can affect this comparison.
        breakup = controls['Breakup'].default_value
        controls['Breakup'].default_value = 0.
        flat = render(0.)
        normal_band = render(strength) - flat

        def swap_uv():
            for corner in obj.data.uv_layers['HairFlow'].data:
                corner.uv = (corner.uv.y, corner.uv.x)
            obj.data.update()

        def aspect(band):
            weights = np.maximum(0., band).sum(2)
            y, x = np.indices(weights.shape)
            if weights.sum() < 1.:
                raise AssertionError("No highlight to measure")
            def variance(p):
                return np.average((p-np.average(p, weights=weights))**2, weights=weights)
            return variance(x)/max(1.e-6, variance(y))

        swap_uv()
        rotated = render(0.)
        rotated_band = render(strength) - rotated
        check(np.mean(np.abs(rotated-flat)) < .001, "flow rotation preserves diffuse")
        check(aspect(normal_band) > 2. and aspect(rotated_band) < .5,
              "reflection follows rotated fiber direction")
        swap_uv()
        obj.shape_key_add(name="Basis")
        bend = obj.shape_key_add(name="Bend")
        for v in bend.data:
            v.co.y += .12*v.co.z**2
        bend.value = 1.
        bent = render(strength) - render(0.)
        check(np.abs(bent-normal_band).sum() > .3*normal_band.sum(), "reflection responds to bend")
        bend.value = 0.
        recovered = render(strength) - render(0.)
        check(np.abs(recovered-normal_band).sum() < .03*normal_band.sum(), "restored flow and shape")
        controls['Breakup'].default_value = breakup
        key.data.color = (.05, .22, 1.)
        _, blue = highlight()
        check(blue[:, :, 2].sum() > 3.*blue[:, :, 0].sum(), "reflection takes lamp color")
        key.data.color = (1., 1., 1.)
        key.data.energy = 0.
        check(render(strength).max() < .01, "lights and world off gives black")
        key.data.energy = pi
        bpy.ops.mesh.primitive_cube_add(location=(0., -4., 3.7))
        blocker = bpy.context.object
        blocker.scale = (2., .16, 2.15)
        hidden = render(strength)
        check(hidden.max() < .03, "off-camera occluder blocks diffuse and shine")
        blocker.hide_render = True
        cam.location = (0., 6., 0.)
        cam.rotation_euler = Vector((0., -1., 0.)).to_track_quat('-Z', 'Y').to_euler()
        key.rotation_euler = (pi/2, 0., pi)
        back = render(strength)
        check(back.max() > .2 and np.abs(back-render(0.)).sum() < response.sum()*.02,
              "underside stays lit without the band")


if __name__ == "__main__":
    analytic()
    if "bpy" in sys.modules:
        lighting(*setup())
    else:
        print("Fitting only. Run in factory-startup Blender for geometry and EEVEE checks.")
