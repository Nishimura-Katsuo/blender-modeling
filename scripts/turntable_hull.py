"""Carve a rough shape from the outlines in a turntable video or image set.

Run with Blender's Python. Masks are boolean arrays with the top row first and
True on the subject. Turns are degrees. At 0 the subject faces the camera, and
positive turns move its front toward screen right. Lengths are pixels at the
turning axis. The model faces -Y with Z up.
"""
import numpy as np


def load_mask(path, background, tolerance=.15):
    """Read an image. True where any channel differs from the 0-1 background color."""
    import bpy
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        image.colorspace_settings.name = "Non-Color"
        pixels = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(pixels)
        pixels = pixels.reshape(image.size[1], image.size[0], -1)[::-1]
    finally:
        bpy.data.images.remove(image)
    return np.abs(pixels[..., :3] - np.array(background[:3])).max(-1) > tolerance


def _check(masks, turns, view, step, minimum=2):
    if len(masks) < minimum or np.shape(turns) != (len(masks),) or not np.isfinite(turns).all():
        raise ValueError(f"Give one finite angle for each of at least {minimum} masks")
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Use a positive voxel step")
    if (np.shape(view.get("center")) != (2,) or not np.isfinite(view["center"]).all()
            or not np.isfinite(view.get("tilt", 0)) or not np.isfinite(view.get("distance", 0))
            or view.get("distance", 0) <= 0):
        raise ValueError("Supply a finite center and tilt, and a positive camera distance")
    for i, m in enumerate(masks):
        if (not isinstance(m, np.ndarray) or m.dtype != bool or m.ndim != 2
                or m.shape != masks[0].shape or not m.any()):
            raise ValueError(f"Mask {i} must be a matching 2D boolean array with a subject")
        if m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any():
            raise ValueError(f"Mask {i} touches the image border. Check for cropping or background")


def _project(points, turn, view):
    x, y, z = points.T
    a, t = np.radians(turn), np.radians(view.get("tilt", 0))
    right, away = x*np.cos(a) - y*np.sin(a), x*np.sin(a) + y*np.cos(a)
    depth = view["distance"] + away*np.cos(t) - z*np.sin(t)
    if (depth <= 0).any():
        raise ValueError("Move the camera outside the search volume")
    scale = view["distance"] / depth
    return (view["center"][0] + right*scale,
            view["center"][1] - (z*np.cos(t) + away*np.sin(t))*scale)


def carve(masks, turns, view, size, step=4, misses=0):
    """Keep every point that at most `misses` outlines reject.

    view: dict(center=(column, row) of the turning axis at mid-height,
               distance=camera distance, tilt=degrees the camera looks down).
    size: width, depth and height to search. Returns a 3D array of 0 and 1.
    """
    _check(masks, turns, view, step)
    if not isinstance(misses, (int, np.integer)) or not 0 <= misses <= len(masks) - 2:
        raise ValueError("Use a nonnegative integer allowance leaving at least two supporting views")
    if np.shape(size) != (3,) or not np.isfinite(size).all() or min(size) <= 0:
        raise ValueError("Give positive search width, depth and height")
    shape = np.ceil(np.asarray(size) / step).astype(int)
    axes = [(np.arange(n, dtype=np.float32) - (n - 1)/2)*step for n in shape]
    points = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    kept, missed = np.arange(len(points)), np.zeros(len(points), int)
    for mask, turn in zip(masks, turns):
        col, row = (np.rint(v).astype(int) for v in _project(points[kept], turn, view))
        inside = (row >= 0) & (row < mask.shape[0]) & (col >= 0) & (col < mask.shape[1])
        inside[inside] = mask[row[inside], col[inside]]
        missed[kept] += ~inside
        kept = kept[missed[kept] <= misses]
    solid = np.zeros(len(points), np.float32)
    solid[kept] = 1
    return solid.reshape([len(a) for a in axes])


def _compare(points, mask, turn, view, cell):
    """Fractions of the outline left uncovered by the shape, and overshot by it."""
    cell = max(1, int(np.ceil(cell)))
    offset = cell // 2
    small = mask[offset::cell, offset::cell]
    if not small.any():
        raise ValueError("The sampling grid misses the subject. Reduce the voxel step")
    seen = np.zeros((small.shape[0] + 2, small.shape[1] + 2), bool)
    # Round to the nearest sampled pixel center, just as carve does at step 1.
    # The extra row and column on each side are for closing small gaps below.
    col, row = (np.rint((v - offset) / cell).astype(int) + 1
                for v in _project(points, turn, view))
    ok = (row > 0) & (row <= small.shape[0]) & (col > 0) & (col <= small.shape[1])
    seen[row[ok], col[ok]] = True
    grown = seen.copy()  # Close pinholes between projected samples.
    for axis in (0, 1):
        grown |= np.roll(grown, 1, axis) | np.roll(grown, -1, axis)
    for axis in (0, 1):
        grown &= np.roll(grown, 1, axis) & np.roll(grown, -1, axis)
    seen = (seen | grown)[1:-1, 1:-1]
    return (small & ~seen).sum()/small.sum(), (seen & ~small).sum()/small.sum()


def _surface(solid, step):
    """Outer points only. Every line of sight through the shape crosses them."""
    full = np.pad(solid > 0, 1)
    core = full.copy()
    for axis in range(3):
        core &= np.roll(full, 1, axis) & np.roll(full, -1, axis)
    return ((np.argwhere(full & ~core) - 1 - (np.array(solid.shape)-1)/2)*step).astype(np.float32)


def coverage(solid, step, masks, turns, view):
    """Reproject one existing carve. Columns are missed and extra area / reference area.

    Give the original voxel step. Results use a coarse sampling grid and close small
    gaps between projected points. Use the same step when comparing candidates.
    """
    _check(masks, turns, view, step, minimum=1)
    if np.ndim(solid) != 3:
        raise ValueError("Use the 3D volume returned by carve")
    points = _surface(solid, step)
    return np.asarray([_compare(points, m, t, view, step) for m, t in zip(masks, turns)])


def uncovered(masks, turns, view, size, step=6):
    """Mean share of each outline that a strict carve cannot fill. Lower is better.

    Compare camera distances, tilts and centers with it. It cannot reliably tell
    a reversed turn, which carves a front-to-back mirror image, and it ignores a
    wrong choice of front.
    """
    solid = carve(masks, turns, view, size, step)
    return float(coverage(solid, step, masks, turns, view)[:, 0].mean())


def fit_turns(masks, turns, view, size, step=6, reach=(8, 6, 4, 3, 2, 1), closed=True):
    """Correct uneven turning. Returns the turns and their uncovered score.

    Each pass tries small turns either way for every view and looks for the best
    overlap with the carved shape. A pass is kept only if the score improves.
    The first view stays fixed. Use closed=False for less than a full circle.
    Smooth, round subjects barely constrain the angles even at a low score.
    """
    turns = np.array(turns, float)
    score = uncovered(masks, turns, view, size, step)
    allowance = min(len(masks) - 2, max(2, len(masks)//8))
    for r in reach:
        points = _surface(carve(masks, turns, view, size, step, allowance), step)
        offsets = np.linspace(-r, r, 9)
        move = np.array([offsets[np.argmin([sum(_compare(points, m, t + o, view, step)) + 1e-4*abs(o)
                                            for o in offsets])] for m, t in zip(masks, turns)])
        ends = (move[-1:], move[:1]) if closed else (move[:1], move[-1:])
        smooth = np.convolve(np.concatenate([ends[0], move, ends[1]]), (.25, .5, .25), "valid")
        for change in (smooth, move):
            trial = turns + change - change[0]
            result = uncovered(masks, trial, view, size, step)
            if result < score:
                turns, score = trial, result
                break
    return turns, score


def to_mesh(solid, step, name="Turntable hull"):
    """Return an unlinked mesh object. Inspect the resulting topology before use."""
    import bpy
    import openvdb
    if np.ndim(solid) != 3 or not solid.any() or not np.isfinite(step) or step <= 0:
        raise ValueError("Give a nonempty carved volume and its positive voxel step")
    volume = openvdb.FloatGrid()
    volume.copyFromArray(solid)
    points, triangles, quads = volume.convertToPolygons(isovalue=.5)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(((points - (np.array(solid.shape)-1)/2)*step).tolist(), [],
                     triangles.tolist() + quads[:, ::-1].tolist())
    return bpy.data.objects.new(name, mesh)


def fit_hull(masks, view, size, *, turns=None, closed=True, step=4, fit_step=6,
             reach=(8, 6, 4, 3, 2, 1), misses=0, trials=()):
    """Fit an ordered set in pixel units and return (volume, angles, view, uncovered fraction).
    Default input order is one full positive revolution with no duplicate final mask.
    For a partial or reversed turn provide angles explicitly. Validate on withheld views.
    """
    if turns is None:
        if not closed:
            raise ValueError("Supply the estimated angles for a partial turn")
        turns = np.linspace(0., 360., len(masks), endpoint=False)
    fitted, score = fit_turns(masks, turns, view, size, step=fit_step, reach=reach, closed=closed)
    if trials:
        view = min([view, *trials], key=lambda v: uncovered(masks, fitted, v, size, step=fit_step))
        fitted, score = fit_turns(masks, fitted, view, size, step=fit_step, reach=(4, 2, 1), closed=closed)
    return carve(masks, fitted, view, size, step=step, misses=misses), fitted, view, score
