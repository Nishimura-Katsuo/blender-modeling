"""Read-only checks for separated front, oblique, side and back figures on one flat color.

Supply a second sheet for the opposite side only if front and back should stay
in the same positions. No image is saved. Run with regular Python, Pillow and NumPy.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def panels(path):
    with Image.open(path) as im:
        if ("A" in im.getbands() and im.getchannel("A").getextrema()[0] < 255) or "transparency" in im.info:
            raise ValueError("Use an opaque sheet with a uniform background")
        pixels = np.asarray(im.convert("RGB"))
    edge = np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])
    bg = np.median(edge, axis=0).astype(np.int16)
    # Ignore small JPEG fluctuations. The subject must contrast with the key.
    mask = np.abs(pixels - bg).max(axis=2) > 55
    if mask[[0, -1]].any() or mask[:, [0, -1]].any():
        raise ValueError(f"{path} has a cropped figure or uneven border")
    occupied = mask.sum(axis=0) >= 3
    spans = np.flatnonzero(np.diff(np.r_[False, occupied, False])).reshape(-1, 2)
    spans = [(int(a), int(b)) for a, b in spans if b - a >= 4]
    if len(spans) != 4:
        raise ValueError(f"{path} needs four separate figures with clear vertical gaps")
    figures = []
    for start, end in spans:
        part = mask[:, start:end]
        rows = np.flatnonzero(part.sum(axis=1) >= 3)
        if len(rows) < 4:
            raise ValueError(f"{path} has too little foreground for a reliable measurement")
        figures.append((start, end, int(rows[0]), int(rows[-1]) + 1, part))
    return pixels, figures


def profile_overlap(a, b):
    """Mirror the second mask for comparison. Only horizontal translation is fitted."""
    b = b[:, ::-1]
    area = np.count_nonzero(a) + np.count_nonzero(b)
    reach = round(max(a.shape[1], b.shape[1]) * .15)
    best = 0
    for dx in range(-reach, reach + 1):
        x, y = max(0, dx), max(0, -dx)
        w = min(a.shape[1] - x, b.shape[1] - y)
        if w > 0:
            best = max(best, np.count_nonzero(a[:, x:x+w] & b[:, y:y+w]))
    return best / (area - best)


def difference(first, second, panel_a, panel_b):
    """Find a patch of changed color within the two silhouettes at original coordinates."""
    x = max(panel_a[0], panel_b[0])
    end = min(panel_a[1], panel_b[1])
    if end <= x:
        raise ValueError("The repeated panels have moved apart. Check registration first")
    a, b = (p[4][:, x-p[0]:end-p[0]] for p in (panel_a, panel_b))
    common = a & b
    shared = np.count_nonzero(common)
    if not shared:
        raise ValueError("No shared foreground in the repeated panel")
    union = np.count_nonzero(panel_a[4]) + np.count_nonzero(panel_b[4]) - shared
    outline = f"outline overlap {shared / union:.2%} at original coordinates."
    delta = np.abs(first[:, x:end].astype(np.int16) - second[:, x:end]).max(axis=2)
    changed = (delta > 48) & common
    if not changed.any():
        return f"{outline} No shared pixel changed by >48/255 on a channel."
    side = min(64, max(4, (end - x) // 8), *changed.shape)
    sums = np.pad(changed.astype(np.int32), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    counts = sums[side:, side:] - sums[:-side, side:] - sums[side:, :-side] + sums[:-side, :-side]
    v, u = np.unravel_index(counts.argmax(), counts.shape)
    return (f"{outline} {changed.sum()} of {shared} shared pixels changed by >48/255 on a channel. "
            f"Densest {side} x {side} px from ({x + u}, {v}) has {counts[v, u]} changed pixels.")


def report(path, figures, a_pose):
    print(path)
    _, _, top, bottom, front = figures[0]
    height = bottom - top
    for name, (_, _, y0, y1, _) in zip(("front", "oblique", "side", "back"), figures):
        print(f"  {name:8} top {(y0-top)/height:+.1%}, bottom {(y1-bottom)/height:+.1%} relative to front")
    if a_pose:
        if height < 1.25 * front.shape[1]:
            raise ValueError("Estimate a turn only on full-body A-poses with visible hands")
        widths = []
        for _, _, y0, y1, mask in figures[:2]:
            band = mask[y0+int(.4*(y1-y0)):y0+int(.65*(y1-y0))]
            cols = np.flatnonzero(band.any(0))
            if len(cols) < 2:
                raise ValueError("Missing hand span")
            widths.append(np.ptp(cols))
        if widths[1] >= widths[0]:
            print("  No usable foreshortening. Check pose and hand visibility.")
        else:
            print(f"  Rough turn by hand span {np.degrees(np.arccos(widths[1]/widths[0])):.0f} degrees")


def check(path, other=None, a_pose=False):
    pixels, figs = panels(path)
    report(path, figs, a_pose)
    if other is None:
        return
    pixels2, figs2 = panels(other)
    if pixels.shape != pixels2.shape:
        raise ValueError("Both sheets need the same dimensions")
    report(other, figs2, a_pose)
    print(f"Profile overlap after mirroring and horizontal alignment {profile_overlap(figs[2][4], figs2[2][4]):.1%}")
    for i, name in ((0, "Front"), (3, "Back")):
        print(name, difference(pixels, pixels2, figs[i], figs2[i]))
    print("Check locations on the originals. A shift, lighting or line change can also trigger a difference.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("other", type=Path, nargs="?")
    parser.add_argument("--a-pose", action="store_true", help="Estimate a full-body turn by hand span")
    args = parser.parse_args()
    try:
        check(args.sheet, args.other, args.a_pose)
    except (ValueError, OSError) as error:
        parser.error(str(error))
