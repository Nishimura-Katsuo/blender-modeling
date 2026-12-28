"""Signed principal curvature and fit diagnostics for world-space study meshes.

Uses only NumPy. Outward normals on a sphere of radius R give +1/R twice.
Only paint disposable meshes. Measurement itself does not modify Blender data.
"""

import numpy as np


PASSES = ("curvature-max", "curvature-min", "curvature-fit")
VARIATION_LIMIT = 6400.0  # inverse BU squared, independent of signed palette
DEFAULT_LIMIT = 80.0  # inverse Blender units, never inferred from the camera or subject
ERROR_LIMIT = 0.08
BLUE, ZERO, RED = (35, 92, 194), (245, 239, 211), (200, 44, 26)
GRAY = (110, 110, 110)
DARK, GOLD, INVALID = (20, 26, 47), (255, 192, 43), (194, 48, 170)


def _dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def _neighbors(edges, count):
    """Unique directed neighbors through one or two edges, in bounded source batches."""
    src, dst = np.concatenate((edges, edges[:, ::-1])).T
    order = src.argsort()
    src, dst = src[order], dst[order]
    degree = np.bincount(src, minlength=count)
    offsets = np.r_[0, degree.cumsum()]
    for start in range(0, count, 8192):
        stop = min(start + 8192, count)
        block = slice(offsets[start], offsets[stop])
        i, j = src[block], dst[block]
        if not len(i):
            continue
        # Do not expand a high-valence pole into a quadratic number of pairs.
        sizes = np.where(degree[j] <= 32, degree[j], 0)
        repeat = np.repeat(np.arange(len(i)), sizes)
        pos = np.arange(len(repeat)) + (offsets[j] - (sizes.cumsum() - sizes))[repeat]
        direct = i.astype(np.int64) * count + j
        second = i[repeat].astype(np.int64) * count + dst[pos]
        keys, first = np.unique(np.concatenate((direct, second)), return_index=True)
        a, b = np.divmod(keys, count)
        keep = a != b
        yield start, stop, a[keep], b[keep], np.where(first[keep] < len(i), 1., .25)


def estimate(points, normals, edges, blocked=None):
    """Fit the symmetric derivative of the geometric normal in each tangent plane.

    points and normals are N×3, edges are undirected vertex pairs. Exclude seam,
    boundary and suspect vertices with blocked. Check reliable before using k_max
    or k_min. The residual is in normal-vector units, independent of mesh scale.
    """
    p, n, edges = np.asarray(points, float), np.asarray(normals, float), np.asarray(edges)
    if p.ndim != 2 or p.shape[1] != 3 or n.shape != p.shape or not len(p):
        raise ValueError("Need matching nonempty N x 3 positions and normals")
    if not np.isfinite(p).all() or not np.isfinite(n).all():
        raise ValueError("Non-finite position or normal")
    size = len(p)
    if (edges.ndim != 2 or edges.shape[1] != 2 or edges.dtype.kind not in "iu"
            or np.any(edges < 0) or np.any(edges >= size)):
        raise ValueError("Edges must be valid integer vertex pairs")
    bad = np.zeros(size, bool) if blocked is None else np.array(blocked, bool, copy=True)
    if bad.shape != (size,):
        raise ValueError("Expected one exclusion flag per vertex")
    lengths = np.linalg.norm(n, axis=1)
    bad |= lengths < 1.e-10
    n = n / np.maximum(lengths[:, None], 1.e-10)
    # Avoid crossing open cuts and sharp reversals even on the second hop.
    i, j = edges.astype(np.int64, copy=False).T
    safe = ~(bad[i] | bad[j]) & (_dot(n[i], n[j]) > .55)
    x = np.cross(n, np.eye(3)[np.abs(n).argmin(axis=1)])
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1.e-10)
    y = np.cross(n, x)
    high, low, error = (np.full(size, np.nan) for _ in range(3))
    support, coverage = np.zeros(size, int), np.zeros(size)
    for start, stop, i, j, weight in _neighbors(edges[safe], size):
        dp, dn = p[j] - p[i], n[j] - n[i]
        u, v = _dot(dp, x[i]), _dot(dp, y[i])
        du, dv = _dot(dn, x[i]), _dot(dn, y[i])
        length2 = u*u + v*v
        good = (length2 > .45 * _dot(dp, dp)) & (_dot(n[i], n[j]) > .55)
        # Normalize by projected edge length so long edges cannot dominate.
        w = np.divide(weight, length2, out=np.zeros_like(weight), where=good)
        local = i - start

        def total(values):
            return np.bincount(local, weights=values, minlength=stop-start)

        # Least squares for [du,dv] = [[a,b],[b,c]] @ [u,v].
        A, B, D = total(w*u*u), total(w*u*v), total(w*v*v)
        zero = np.zeros_like(A)
        gram = np.array([[A, B, zero], [B, A+D, B], [zero, B, D]]).transpose(2, 0, 1)
        rhs = np.stack((total(w*u*du), total(w*(v*du + u*dv)), total(w*v*dv)), axis=1)
        fit = np.linalg.solve(gram + 1.e-12*np.eye(3), rhs[..., None])[..., 0]
        a, b, c = fit.T
        mean, half_gap = .5*(a+c), np.hypot(.5*(a-c), b)
        span = slice(start, stop)
        support[span] = total(good)
        coverage[span] = 4 * (A*D-B*B) / np.maximum((A+D)**2, 1.e-12)
        high[span], low[span] = mean + half_gap, mean - half_gap
        residual = (du - a[local]*u - b[local]*v)**2 + (dv - b[local]*u - c[local]*v)**2
        error[span] = np.sqrt(total(w*residual) / np.maximum(total(w), 1.e-30))
    # A line of samples cannot constrain the transverse curvature.
    usable = ~bad & (support >= 4) & (coverage >= .1)
    reliable = usable & (error <= ERROR_LIMIT)
    error[~usable] = np.nan
    high[~reliable] = low[~reliable] = np.nan
    return dict(k_max=high, k_min=low, error=error, reliable=reliable,
                support=support, coverage=coverage)


def _read(items, name, width=1, dtype=np.int32):
    data = np.empty(len(items)*width, dtype)
    items.foreach_get(name, data)
    return data if width == 1 else data.reshape(-1, width)


def _split_fans(mesh, verts, loop_edges, blocked):
    """Find vertex-only joins even when every incident edge has two faces."""
    # Step from a corner across its outgoing edge to the next corner at that vertex.
    # Multiple cycles at one vertex mean different sheets share a single point.
    ids = np.arange(len(verts))
    starts = _read(mesh.polygons, "loop_start")
    following = ids + 1
    following[np.r_[starts[1:], len(ids)] - 1] = starts
    pairs = np.bincount(loop_edges, weights=ids).astype(np.int64)
    valid = ~blocked[verts]
    step = ids.copy()
    step[valid] = following[pairs[loop_edges[valid]] - ids[valid]]
    # Propagate the least corner index around each fan by doubling each step.
    least = ids
    for _ in range(len(verts).bit_length()):
        smaller = np.minimum(least, least[step])
        if np.array_equal(smaller, least):
            break
        least, step = smaller, step[step]
    return np.bincount(verts[least == ids], minlength=len(blocked)) > 1


def variation(points, edges, fields, *, normals=None):
    """Largest absolute change in either signed principal bend per incident edge length.
    Inverse BU squared. Sparse or short edges can bias this ranking. Not a surface invariant.
    """
    xyz = np.asarray(points, dtype=float)
    edges = np.asarray(edges)
    if (xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all()
            or edges.ndim != 2 or edges.shape[1] != 2 or edges.dtype.kind not in "iu"
            or (edges < 0).any() or (edges >= len(xyz)).any()):
        raise ValueError("Expected valid positions and edge indices")
    a, b = edges.T
    delta = xyz[b]-xyz[a]
    length = np.linalg.norm(delta, axis=1)
    scale = np.max(np.abs(xyz), axis=1)
    ok = fields["reliable"][a] & fields["reliable"][b]
    # Ignore repeated points and edges whose position changes are near float32 resolution.
    ok &= length > 8*np.finfo(np.float32).eps*np.maximum(scale[a], scale[b])
    if normals is not None:
        ok &= _dot(normals[a], normals[b]) > .55
    step = np.maximum(*(np.abs(fields[k][b]-fields[k][a]) for k in ("k_max", "k_min")))
    ok &= np.isfinite(step)
    values = np.full(len(xyz), np.nan)
    slope = step[ok]/length[ok]
    for ids in (a[ok], b[ok]):
        np.fmax.at(values, ids, slope)
    witness = None
    if len(slope):
        i = int(np.flatnonzero(ok)[slope.argmax()])
        witness = dict(edge=i, vertices=edges[i].tolist(), length=float(length[i]),
                       midpoint=((xyz[a[i]]+xyz[b[i]])*.5).tolist(), rate=float(slope.max()))
    return dict(variation=values, variation_peak=witness)


def visible_faces(mesh, fields, key="k_max"):
    """A whole polygon is usable only if every corner has a measurement."""
    v = _read(mesh.loops, "vertex_index")
    first = _read(mesh.polygons, "loop_start")
    return np.logical_and.reduceat(np.isfinite(fields[key][v]), first)


def compare_fit(mesh, standard, continuous):
    a, b = (visible_faces(mesh, fields) for fields in (standard, continuous))
    return dict(gained=int((~a & b).sum()), lost=int((a & ~b).sum()), still_masked=int((~a & ~b).sum()))


def from_mesh(mesh, *, respect_uv_seams=True, with_variation=False):
    """Use a world-space evaluated mesh. A second seam-agnostic reading keeps all other cuts."""
    if not mesh.polygons:
        raise ValueError("Curvature needs a mesh with faces")
    p = _read(mesh.vertices, "co", 3, np.float32)
    n = _read(mesh.vertex_normals, "vector", 3, np.float32)
    edges = _read(mesh.edges, "vertices", 2)
    loop_edges = _read(mesh.loops, "edge_index")
    verts = _read(mesh.loops, "vertex_index")
    counts = np.bincount(loop_edges, minlength=len(edges))
    forward = edges[loop_edges, 0] == verts
    opposite = np.bincount(loop_edges[forward], minlength=len(edges)) == 1
    cut = (counts != 2) | ~opposite
    cut |= _read(mesh.edges, "use_edge_sharp", dtype=bool)
    if respect_uv_seams:
        cut |= _read(mesh.edges, "use_seam", dtype=bool)
    blocked = np.zeros(len(p), bool)
    blocked[edges[cut]] = True
    blocked |= _split_fans(mesh, verts, loop_edges, blocked)
    fields = estimate(p, n, edges, blocked)
    if with_variation:
        fields.update(variation(p, edges, fields, normals=n))
    return fields


def _ramp(values, first, last):
    return np.asarray(first) + values[:, None] * np.subtract(last, first)


def paint(mesh, fields, names, limit, *, variation_limit=None):
    """Write signed and fit colors, optionally variation. Mask whole unreliable faces."""
    if not np.isfinite(limit) or limit <= 0:
        raise ValueError("Curvature limit must be finite and positive")
    keys = ["k_max", "k_min", "error"]
    if variation_limit is not None:
        if not np.isfinite(variation_limit) or variation_limit <= 0 or "variation" not in fields:
            raise ValueError("Variation requires samples and a positive finite limit")
        keys.append("variation")
    if len(names) != len(keys) or len(set(names)) != len(keys) or any(n in mesh.attributes for n in names):
        raise ValueError("Use one new color attribute name per field")
    verts = _read(mesh.loops, "vertex_index")
    starts = _read(mesh.polygons, "loop_start")
    sizes = np.diff(np.r_[starts, len(verts)])
    rgba = np.ones((len(verts), 4), np.float32)
    for name, field in zip(names, keys):
        k = fields[field]
        valid = np.isfinite(k)
        ok = np.logical_and.reduceat(valid[verts], starts)
        value = np.where(valid, k, 0.)
        if field == "error":
            rgb = _ramp(np.clip(value / ERROR_LIMIT, 0, 1), DARK, GOLD)
            mask = INVALID
        elif field == "variation":
            rgb = _ramp(np.clip(value / variation_limit, 0, 1), DARK, GOLD)
            mask = GRAY
        else:
            value = np.clip(value / limit, -1, 1)
            rgb = _ramp(np.maximum(0., value), ZERO, RED)
            rgb[value < 0] = _ramp(-value[value < 0], ZERO, BLUE)
            masked_faces = int((~ok).sum())
            mask = GRAY
        rgba[:, :3] = rgb[verts] / 255.
        rgba[~np.repeat(ok, sizes), :3] = np.asarray(mask) / 255.
        layer = mesh.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
        if layer.name != name:
            raise ValueError(f"Color attribute name collision on {mesh.name}: {name}")
        layer.data.foreach_set("color_srgb", rgba.ravel())
    mesh.update()
    return masked_faces


def summary(fields, limit, variation_limit=None):
    """Small report for tuning a common range without silently rescaling each object."""
    ok = fields["reliable"]
    out = dict(vertices=len(ok), reliable=int(ok.sum()),
               unsupported=int(np.isnan(fields["error"]).sum()))
    for key in ("k_max", "k_min"):
        v = fields[key][ok]
        out[key] = dict(clipped=int(np.sum(np.abs(v) > limit)),
                        p05_p50_p95=np.percentile(v, [5, 50, 95]).tolist() if len(v) else None)
    if variation_limit is not None:
        v = fields["variation"][np.isfinite(fields["variation"])]
        out["variation"] = dict(reliable=len(v), clipped=int((v > variation_limit).sum()),
                                p05_p50_p95=np.percentile(v, [5, 50, 95]).tolist() if len(v) else None,
                                peak=fields["variation_peak"])
    return out


def legend(limit, variation_limit=None):
    out = dict(units="inverse Blender units", curvature_limit=limit,
                order="algebraic maximum and minimum, convex positive for outward normals",
                curvature_srgb=dict(negative_limit=BLUE, zero=ZERO, positive_limit=RED, masked=GRAY),
                fit="weighted RMS change in tangent normal components unexplained by the fit",
                error_limit=ERROR_LIMIT, fit_srgb=dict(zero=DARK, error_limit=GOLD, unsupported=INVALID),
                mask="Any corner unsupported or over the error limit masks the face in both maps")
    if variation_limit is not None:
        out.update(variation_limit=variation_limit, variation_units="inverse BU squared",
                   variation="Peak absolute change of either signed curvature per reliable incident edge length",
                   variation_srgb=dict(zero=DARK, limit=GOLD, masked=GRAY))
    return out
