"""Editable stylized hair for Blender. Load with runpy.run_path. No scene changes on import."""
from math import radians
from pathlib import Path
import runpy

import numpy as np

FLOW = "HairFlow"
MASK = "HairSurface"


def _rows(values, count, label):
    a = np.asarray(values, dtype=float)
    if a.ndim == 0:
        a = np.full(count, float(a))
    if a.shape != (count,) or not np.isfinite(a).all():
        raise ValueError(f"{label} needs one finite number or one per station")
    return a


def _points(values, label):
    a = np.asarray(values, dtype=float)
    if a.ndim != 2 or a.shape[1] != 3 or len(a) < 2 or not np.isfinite(a).all():
        raise ValueError(f"Supply at least two finite XYZ points for {label}")
    return a


def fit_edge(views, *, support=None, attach=0.0):
    """Fit one edge from corresponding points in registered level orthographic views.

    Each view is (azimuth_degrees, [(u,z), ...], weight). At front u=x, at +90 u=y.
    Measurements are in common model units, Z up. Use None for a hidden station.
    Supply nonnegative confidence per view or station. Keep a validation view out.
    Optional support[i] is an open polyline on the intended scalp arc, in XYZ.
    attach[i] blends the free point toward the best projected point on that arc.
    Return (N x 3 points, views x N reprojection distances) in the same units.
    Unobserved or zero-weight entries in the second array are NaN.
    """
    views = list(views)
    if len(views) < 2:
        raise ValueError("Supply at least two independent views")
    n = len(views[0][1])
    strength = _rows(attach, n, "attach")
    if n == 0 or np.any((strength < 0) | (strength > 1)):
        raise ValueError("Need stations and attachment in [0, 1]")
    if np.any(strength) and (support is None or len(support) != n):
        raise ValueError("Provide support at each attached station")
    axes, xy, weights = [], [], []
    for angle, trace, confidence in views:
        a = radians(angle)
        w = _rows(confidence, n, "weight").copy()
        if len(trace) != n or (w < 0).any() or not np.isfinite(a):
            raise ValueError("Match station counts, finite angles and nonnegative weights")
        positions = np.zeros((n, 2))
        for j, p in enumerate(trace):
            if p is None:
                w[j] = 0
            else:
                if np.shape(p) != (2,) or not np.isfinite(p).all():
                    raise ValueError("Supply (u, z) or None at every station")
                positions[j] = p
        axes.append(((np.cos(a), np.sin(a), 0.), (0., 0., 1.)))
        xy.append(positions)
        weights.append(w)
    axes, xy, weights = map(np.asarray, (axes, xy, weights))
    points = np.empty((n, 3))
    for i, weight in enumerate(weights.T):
        scale = np.sqrt(weight)[:, None]
        A = (axes * scale[:, :, None]).reshape(-1, 3)
        b = (xy[:, i] * scale).ravel()
        point, _, rank, s = np.linalg.lstsq(A, b, rcond=None)
        if rank < 3 or s[-1] < 0.01*s[0]:
            raise ValueError(f"Station {i} needs better separated, reliable views")
        if strength[i]:
            arc = _points(support[i], f"support at station {i}")
            delta = np.diff(arc, axis=0)
            v = delta @ A.T
            err = arc[:-1] @ A.T - b
            denom = (v*v).sum(1)
            if (denom <= 0).any():
                raise ValueError(f"Repeated support point at station {i}")
            t = np.clip(-(v*err).sum(1)/denom, 0., 1.)
            j = np.argmin(np.linalg.norm(err + t[:, None]*v, axis=1))
            point += strength[i]*(arc[j] + t[j]*delta[j] - point)
        points[i] = point
    error = np.linalg.norm(points @ axes.transpose(0, 2, 1) - xy, axis=2)
    error[weights == 0] = np.nan
    return points, error


def lock(collection, name, left, right, *, depth, outward, underside=.35,
         surface_weight=1., material=None, parent=None, origin=None):
    """Make a closed lens between two root-to-tip rails in parent-local units.

    depth is the outer rise above the chord per section. underside is a ratio.
    outward selects the outer face at the root. The frame follows subsequent bends.
    Use coincident final points with zero final rise for a single pointed tip.
    HairFlow U follows the length. HairSurface is specular eligibility, never light.
    Optionally fade at a root or tip using surface_weight, one value per row in [0,1].
    The origin defaults to the root center. Validate clearances after subdivision.
    """
    a, b = _points(left, "left"), _points(right, "right")
    if a.shape != b.shape:
        raise ValueError("Pair both edge samples at every section")
    n = len(a)
    rise = _rows(depth, n, "depth")
    back = _rows(underside, n, "underside")
    weights = _rows(surface_weight, n, "surface_weight")
    if ((weights < 0.) | (weights > 1.)).any():
        raise ValueError("Surface weights must be in [0, 1]")
    center, chord = (a+b)/2, b-a
    span = np.linalg.norm(chord, axis=1)
    steps = np.diff(center, axis=0)
    length = np.linalg.norm(steps, axis=1)
    tol = max(span.max(), length.max())*1e-6
    pole = span[-1] == 0.
    end = n - int(pole)
    if (end < 2 or np.any(length <= tol) or np.any(span[:end] <= tol)
            or np.any(rise[:end] <= tol) or np.any(back <= 0)
            or (pole and rise[-1] != 0.)):
        raise ValueError("Separate rows and give them width and depth. Only a final point may collapse")
    travel = steps / length[:, None]
    direction = np.vstack((travel[0], travel[:-1]+travel[1:], travel[-1]))[:end]
    across = chord[:end] / span[:end, None]
    normals = np.cross(direction, across)
    size = np.linalg.norm(normals, axis=1)
    if (size < 1e-3).any() or (np.sum(across[:-1]*across[1:], axis=1) <= 0).any():
        raise ValueError("Check rail order, section direction and sharp turns")
    normals /= size[:, None]
    hint = np.asarray(outward, dtype=float)
    if (hint.shape != (3,) or not np.isfinite(hint).all()
            or abs(hint @ normals[0]) <= 1e-5*np.linalg.norm(hint)):
        raise ValueError("Point outward across the front surface at the root")
    normals *= np.sign(hint @ normals[0])
    if (np.sum(normals[1:]*normals[:-1], axis=1) <= 0).any():
        raise ValueError("Outward frame flips. Add intermediate sections")

    # A parabolic front and a shallower return share the two margin vertices.
    # Corresponding vertex indices are stable even when the loft reverses winding.
    x = np.array([-1., -.7, -.28, .28, .7, 1., .55, -.55])
    height = np.broadcast_to((1.-x*x)/(1.-.28**2), (end, len(x))).copy()
    height[:, 6:] = -back[:end, None]
    rings = (center[:end, None] + .5*x[None, :, None]*chord[:end, None]
             + (height*rise[:end, None])[:, :, None]*normals[:, None])
    if np.any(((rings[1:]-rings[:-1])*travel[:end-1, None]).sum(2) <= tol):
        raise ValueError("A section doubles back along the sweep. Check depth, twist and rail spacing")
    if pole and np.any((center[-1]-rings[-1]) @ travel[-1] <= tol):
        raise ValueError("Narrow and align the last section before the point")
    # Quad caps keep Blender's CPU tangent calculation available on the cage.
    vertices = list(rings.reshape(-1, 3))
    faces = []
    for i in range(end - 1):
        for j in range(8):
            here, nxt = 8*i+j, 8*i+(j+1)%8
            faces.append((here, nxt, nxt+8, here+8))
    caps = [(0, 1, 2, 7), (2, 3, 6, 7), (3, 4, 5, 6)]
    faces.extend(caps)
    last = 8*(end-1)
    if pole:
        vertices.append(center[-1])
        faces.extend((last+j, last+(j+1)%8, last+8) for j in range(8))
    else:
        faces.extend(tuple(last+j for j in face) for face in caps)
    surface = runpy.run_path(str(Path(__file__).with_name("geometry.py")))["surface"]
    obj = surface(collection, name, vertices, faces, parent=parent, material=material,
                  origin=center[0] if origin is None else origin)
    mesh = obj.data
    uv = mesh.uv_layers.new(name=FLOW)
    mask = mesh.attributes.new(MASK, 'FLOAT', 'CORNER')
    u = .88*np.r_[0., np.cumsum(length)]/length.sum()
    for p in mesh.polygons:
        corners = [divmod(int(v), len(x)) for v in p.vertices]
        p.use_smooth = len({i for i, j in corners}) > 1
        if not p.use_smooth:
            # Give the planar root and optional blunt end separate UV islands.
            for loop, (i, j) in zip(p.loop_indices, corners):
                uv.data[loop].uv = (.94+.05*x[j], (.25 if i == 0 else .75)
                                    + .2*height[i, j]/max(1., back[i]))
            continue
        underside_face = any(j > 5 for i, j in corners)
        # A shared UV at the point twists tangents after subdivision. Keep the
        # same mesh vertex but center each tip triangle over its own UV span.
        if len(corners) == 3:
            tip_x = .5*sum(x[j] for i, j in corners if i != end)
        for loop, (i, j) in zip(p.loop_indices, corners):
            tip = i == end
            v = .25*(1.+(tip_x if tip else x[j]))
            uv.data[loop].uv = (u[i], 1.-v if underside_face else v)
            if not underside_face and not tip:
                mask.data[loop].value = weights[i]*(.35 if j in (0, 5) else 1.)
    for edge in mesh.edges:
        (i, j), (k, other) = (divmod(int(v), len(x)) for v in edge.vertices)
        if i != k and ((j == other and j in (0, 5)) or
                       (max(i, k) == end and (j if i < k else other) in (0, 5))):
            edge.use_edge_sharp = True
    mesh.update()
    return obj


def live_lock(collection, name, left, right, *, depth, outward, surface_weight=1.,
              material=None, base=(.50, .066, .037), levels=2, **options):
    """Create and check one EEVEE lock on a lit study scene. No lamps or renderer changes.
    Pass the returned material on the next call to share lighting controls.

    Example parent-local input for a pointed fringe:
        left  = [(-.16, 0, 1), (-.32, -.3, .62), (-.31, -.43, 0), (-.12, -.35, -.55), (.18, -.2, -.86)]
        right = [( .16, 0, 1), ( .34, -.3, .62), ( .29, -.43, 0), ( .28, -.35, -.55), (.18, -.2, -.86)]
        obj, mat, checks = live_lock(collection, "Fringe", left, right,
            depth=[.05, .10, .10, .06, 0], outward=(0,-1,.4), surface_weight=[.5,1,1,.25,0])
        mat.node_tree.nodes["Live hair"].inputs["Strength"].default_value = .26
    """
    import bpy
    shader = runpy.run_path(str(Path(__file__).with_name("hair_shader.py")))
    if material is None:
        material = shader["material"](name, base=base)
    obj = lock(collection, name, left, right, depth=depth, outward=outward,
               surface_weight=surface_weight, material=material, **options)
    mod = obj.modifiers.new("Smooth", "SUBSURF")
    mod.levels = mod.render_levels = levels
    mod.uv_smooth = 'PRESERVE_BOUNDARIES'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return obj, material, dict(reflective=shader["check_flow"](obj, material),
                               tangent=shader["tangent_report"](obj, material, dg))
