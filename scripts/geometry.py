"""Small Blender mesh constructors. Coordinates are parent-local Blender units.

Load with runpy.run_path. Nothing is added until a constructor is called.
All rotations are in radians. The caller chooses the collection and shading.
"""
import json
from math import cos, sin, tau, isfinite
from numbers import Real
from mathutils import Vector
import bmesh
import bpy


def surface(collection, name, vertices, faces, *, parent=None, origin=(0, 0, 0),
            material=None, smooth=None, orient=True):
    """Place the edit origin without moving the shape. Use orient=False for authored normals."""
    origin = Vector(origin)
    data = bpy.data.meshes.new(name)
    try:
        data.from_pydata([Vector(p) - origin for p in vertices], [], list(faces))
        if not data.polygons or data.validate(verbose=False):
            raise ValueError(f"Invalid or empty mesh for {name}")
        if orient:
            bm = bmesh.new()
            try:
                bm.from_mesh(data)
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                bm.to_mesh(data)
            finally:
                bm.free()
        if smooth is not None:
            data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
            data.set_sharp_from_angle(angle=smooth)
        if material is not None:
            data.materials.append(material)
        data.update()
    except Exception:
        bpy.data.meshes.remove(data)
        raise
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.parent = parent
    obj.location = origin
    return obj


def extend_ring(vertices, faces, rim, points):
    """Bridge one existing open rim to a fresh row, returning new indices in rim order."""
    rim, points = list(rim), list(points)
    n = len(rim)
    if n < 3 or len(points) != n or len(set(rim)) != n:
        raise ValueError("Match unique rim indices to one row of points")
    if min(rim) < 0 or max(rim) >= len(vertices):
        raise ValueError("Rim must already exist")
    row = list(range(len(vertices), len(vertices) + n))
    vertices.extend(points)
    for i in range(n):
        j = (i + 1) % n
        faces.append((rim[i], rim[j], row[j], row[i]))
    return row


def loft(collection, name, rings, *, loop=False, caps=True, **options):
    """Join ordered rings with quads. Align first samples and winding across all rings.

    Use a single point for a pole at either end of an open sequence.
    Caps are planar n-gons. Supply your own grid caps for deforming patches.
    """
    rings = [list(r) for r in rings]
    if len(rings) < (3 if loop else 2):
        raise ValueError("Too few rings")
    n = max(map(len, rings))
    if n < 3:
        raise ValueError("A ring needs at least three points")
    coords, rows, faces = [], [], []
    for i, ring in enumerate(rings):
        pole = len(ring) == 1 and not loop and i in (0, len(rings) - 1)
        if not pole and len(ring) != n:
            raise ValueError("Ring sizes must agree except for endpoint poles")
        rows.append(list(range(len(coords), len(coords) + len(ring))))
        coords.extend(ring)
    for a, b in zip(rows, rows[1:] + (rows[:1] if loop else [])):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                faces.append((a[0], b[j], b[i]))
            elif len(b) == 1:
                faces.append((a[i], a[j], b[0]))
            else:
                faces.append((a[i], a[j], b[j], b[i]))
    if not loop and caps:
        if len(rows[0]) > 1:
            faces.append(rows[0][::-1])
        if len(rows[-1]) > 1:
            faces.append(rows[-1])
    return surface(collection, name, coords, faces, **options)


def revolve(collection, name, profile, *, segments=48, center=(0, 0, 0),
            axis=(0, 0, 1), loop=False, **options):
    """Spin (radius, axial distance) pairs. Use loop=True for a hollow section.

    Do not repeat the first profile point to close. Zero radius creates a pole.
    """
    center, axis = Vector(center), Vector(axis)
    if segments < 3 or not axis.length:
        raise ValueError("Need three or more segments and a nonzero axis")
    z = axis.normalized()
    rot = Vector((0, 0, 1)).rotation_difference(z)
    unit = [rot @ Vector((cos(tau*i/segments), sin(tau*i/segments), 0))
            for i in range(segments)]
    rings = []
    for radius, distance in profile:
        radius, distance = float(radius), float(distance)
        if not isfinite(radius) or not isfinite(distance) or radius < 0:
            raise ValueError("Use nonnegative radii")
        p = center + z * distance
        rings.append([p + radius*u for u in unit] if radius else [p])
    options.setdefault('origin', center)
    return loft(collection, name, rings, loop=loop, **options)


def sweep(collection, name, path, radii, *, segments=10, **options):
    """Tube along a sampled open path with minimal frame rotation between sections.

    Radii may be a number or one per point. Check tight inside bends for overlap.
    """
    points = [Vector(p) for p in path]
    if isinstance(radii, Real):
        radii = [float(radii)] * len(points)
    else:
        radii = [float(r) for r in radii]
    if len(points) < 2 or len(points) != len(radii) or segments < 3:
        raise ValueError("Check path length, radius count and circle segments")
    dirs = [(b-a).normalized() for a, b in zip(points, points[1:])]
    if any(not v.length for v in dirs) or any(r < 0 or not isfinite(r) for r in radii):
        raise ValueError("Duplicate path point or negative radius")
    tangents = [dirs[0]] + [(a+b).normalized() for a, b in zip(dirs, dirs[1:])] + [dirs[-1]]
    prev = tangents[0]
    u = prev.orthogonal().normalized()
    rings = []
    for p, t, r in zip(points, tangents, radii):
        if not t.length or prev.dot(t) < -0.99999:
            raise ValueError("Split the path at a reversal")
        u = prev.rotation_difference(t) @ u
        v = t.cross(u).normalized()
        u = v.cross(t).normalized()
        rings.append([p + r*(cos(tau*i/segments)*u + sin(tau*i/segments)*v)
                      for i in range(segments)] if r else [p])
        prev = t
    options.setdefault('origin', points[0])
    return loft(collection, name, rings, **options)


def bevel(obj, width, *, segments=2, angle=0.523599, weighted=True):
    """Append a local-width bevel to a hard-surface part. Returns the modifier."""
    if width <= 0 or segments < 1:
        raise ValueError("Invalid bevel width or segment count")
    be = obj.modifiers.new('Edge radius', 'BEVEL')
    be.width, be.segments, be.angle_limit = width, segments, angle
    be.limit_method = 'ANGLE'
    be.use_clamp_overlap = True
    be.harden_normals = weighted
    if weighted:
        obj.modifiers.new('Face weighting', 'WEIGHTED_NORMAL').keep_sharp = True
    return be


def _animated_mask(anim, paths):
    """Check drivers plus the assigned slots of the active and stashed Actions."""
    if any(curve.data_path in paths for curve in anim.drivers):
        return True
    bindings = [anim]
    strips = [s for track in anim.nla_tracks for s in track.strips]
    while strips:
        strip = strips.pop()
        if strip.type == 'META':
            strips.extend(strip.strips)
        elif strip.type == 'CLIP':
            bindings.append(strip)
    for binding in bindings:
        if binding.action and binding.action_slot:
            for layer in binding.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        if (bag.slot_handle == binding.action_slot_handle and
                                any(curve.data_path in paths for curve in bag.fcurves)):
                            return True
    return False


def outline_taper(outline, widths, *, name="Combined line taper", rebuild=False):
    """Combine static cage masks for one Solidify outline on a working copy.

    widths maps each source group to the fraction of full thickness left at
    weight one. The strongest reduction wins at a vertex. Keep animated masks
    live upstream instead. Repeat with the original sources after weight edits.
    Use rebuild=True only to adopt a known output from an older version.
    """
    obj = outline.id_data
    if (outline.type != 'SOLIDIFY' or obj.type != 'MESH' or obj.mode != 'OBJECT'
            or obj.data.users != 1 or not name):
        raise ValueError("Use a private object-mode mesh, its Solidify outline and a group name")
    if not widths or any(g not in obj.vertex_groups or not 0 <= w <= 1 for g, w in widths.items()):
        raise ValueError("Name existing masks and supply a remaining width between zero and one")
    old = outline.vertex_group
    # The modifier UID survives renames and reopening. Only update this modifier's
    # own output, never another mask that happens to have the requested name.
    key = f"_outline_taper_{outline.persistent_uid}"
    saved = json.loads(obj.get(key, "null"))
    known = saved is not None and old == saved[0]
    group = obj.vertex_groups.get(name)
    if known or rebuild:
        if (name != old or group is None or group.lock_weight or name in widths
                or not outline.invert_vertex_group or abs(outline.thickness_vertex_group) > 1.e-6):
            raise ValueError("Rebuild the active unlocked taper from the source masks alone")
        if known and not set(saved[1:]).issubset(widths):
            raise ValueError("Include every original mask. Use width one to release a region")
    elif group is not None:
        raise ValueError("Choose a fresh output name, or adopt a known older taper with rebuild=True")
    elif old and (old not in widths or not outline.invert_vertex_group or
                  abs(widths[old]-outline.thickness_vertex_group) > 1.e-6):
        raise ValueError("Include the current inverted mask at its original width")
    anim = obj.animation_data
    if anim:
        paths = {outline.path_from_id(k) for k in ('invert_vertex_group', 'thickness_vertex_group')}
        if _animated_mask(anim, paths):
            raise ValueError("Keep the animated outline mask live")
    reductions = {obj.vertex_groups[g].index: 1.-w for g, w in widths.items()}
    weights, seen, previous = {}, set(), {}
    for v in obj.data.vertices:
        for entry in v.groups:
            if group is not None and entry.group == group.index:
                previous[v.index] = entry.weight
            if entry.group in reductions and entry.weight > 0.:
                seen.add(entry.group)
                value = reductions[entry.group]*entry.weight
                if value > weights.get(v.index, 0.):
                    weights[v.index] = value
    if group is None and (not weights or seen != set(reductions)):
        raise ValueError("Check for empty source masks or no taper")
    fresh = group is None
    if fresh:
        group = obj.vertex_groups.new(name=name)
    try:
        if group.name != name:
            raise ValueError("Use a shorter, unique group name")
        if previous:
            group.remove(list(previous))
        for index, weight in weights.items():
            group.add([index], weight, 'REPLACE')
        obj[key] = json.dumps([name, *widths])
    except Exception:
        if fresh:
            obj.vertex_groups.remove(group)
        else:
            if weights:
                group.remove(list(weights))
            for index, weight in previous.items():
                group.add([index], weight, 'REPLACE')
        raise
    outline.vertex_group = group.name
    outline.invert_vertex_group = True
    outline.thickness_vertex_group = 0.
    return group
