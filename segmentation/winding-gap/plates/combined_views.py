"""Render three PHerc. 139 held-out surfaces from L0 CT samples. NumPy and OpenCV only."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
CASES = (26, 31, 41)
PITCH_UM = 9.362
SCAN = "20250728140407"
# Colours are RGB throughout, including OpenCV primitives. Convert once when writing.
INK = (19, 42, 63)
TEXT = (56, 76, 97)
TEAL = (9, 107, 111)
RULE = (192, 206, 214)
FIRST, LAST, CURRENT = (65, 228, 255), (255, 195, 59), (255, 100, 202)
DARK = (17, 26, 38)
WHITE = (255, 255, 255)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_samples(root, i):
    path = root / f"native-{i}.npz"
    raw = root / f"native-{i}.f32"
    with np.load(path, allow_pickle=False) as d:
        r, c, R, n = [int(d[k]) for k in ("r", "c", "R", "n")]
        xyz = d["xyz"].astype(int)
        g = d["g"].astype(np.float64)
    size = n // 20 + 1
    require(n > 0 and n % 40 == 0 and R > 0, "Invalid sampling dimensions")
    require(g.shape == (5, size, size, 3) and np.isfinite(g).all(), "Invalid XYZ grids")
    require(xyz.shape == (3,), "Wrong XYZ centre format")
    centre = g[[0, 4], size // 2, size // 2].mean(axis=0)
    require(
        np.array_equal(xyz, np.rint(centre)), "XY centre disagrees with input meshes"
    )
    ray = g[4] - g[0]
    width = np.linalg.norm(ray, axis=-1)
    require(width.min() > 0, "Degenerate input ray")
    axis = ray / width[..., None]
    for surface in g[1:4]:
        v = surface - g[0]
        depth = np.sum(axis * v, axis=-1)
        require(
            ((depth > 0) & (depth < width)).all(), "Estimate outside the input meshes"
        )
        require(
            np.max(np.abs(v - depth[..., None] * axis)) < 0.002,
            "Surface is off the input rays",
        )
    samples = np.fromfile(raw, dtype="<f4")
    side = R * 2 + 1
    require(raw.stat().st_size == 4 * (side**2 + 3 * n**2), "Wrong binary length")
    require(
        np.isfinite(samples).all() and 0 <= samples.min() < samples.max() <= 255,
        "Unexpected native intensity range",
    )
    xy = samples[: side**2].reshape(side, side)
    uv = samples[side**2 :].reshape(3, n, n)
    report = {
        "input_sha256": {p.name: sha(p) for p in (path, raw)},
        "grid_center_rc": [r, c],
        "grid_shape": [size, size],
        "xy_center_xyz": xyz.tolist(),
        "xy_radius_voxels": R,
        "surface_pixels_per_side": n,
        "source_min_max": [[float(a.min()), float(a.max())] for a in (xy, *uv)],
    }
    return r, c, xyz, g, xy, uv, report


def cut(surface, z):
    """Intersect triangles (NW,NE,SE) and (NW,SE,SW) with the actual Z plane."""
    nw, ne = surface[:-1, :-1], surface[:-1, 1:]
    sw, se = surface[1:, :-1], surface[1:, 1:]
    faces = np.stack([nw, ne, se, nw, se, sw], axis=2).reshape(-1, 3, 3)
    sides = faces[:, :, 2] - z
    require(not np.any((sides == 0).all(axis=1)), "Coplanar face has no unique cut")
    keep = (sides.min(axis=1) <= 0) & (sides.max(axis=1) >= 0)
    segments = []
    for tri, d in zip(faces[keep], sides[keep]):
        points = list(tri[d == 0, :2])
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if d[a] * d[b] < 0:
                t = d[a] / (d[a] - d[b])
                points.append((1 - t) * tri[a, :2] + t * tri[b, :2])
        if len(points) == 2:
            segments.append(points)
    return np.asarray(segments, dtype=float).reshape(-1, 2, 2)


def distance_metrics(g):
    results = {}
    high = []
    for j, name in ((1, "m7_smooth"), (2, "combined")):
        d = np.linalg.norm(g[j] - g[3], axis=2)
        high.append(d > 8)
        results[name] = {
            "n": int(d.size),
            "mean_voxels": float(d.mean()),
            "median_voxels": float(np.median(d)),
            "maximum_voxels": float(d.max()),
            "within_3": int((d <= 3).sum()),
            "over_8": int((d > 8).sum()),
        }
    results["new_over_8"] = int((~high[0] & high[1]).sum())
    results["removed_over_8"] = int((high[0] & ~high[1]).sum())
    return results


def full_results(path, i, metrics):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = [
            r
            for r in csv.DictReader(file)
            if int(r["index"]) == i and r["method"] in ("m7_smooth", "combined")
        ]
    require(
        len(rows) == 2 and len({r["method"] for r in rows}) == 2, "Missing full scores"
    )
    require(
        len({r["scored"] for r in rows}) == 1, "Inconsistent full score denominators"
    )
    report = {"sha256": sha(path), "scored": int(rows[0]["scored"])}
    for row in rows:
        method = row["method"]
        report[method] = int(row["over8"])
        require(
            0
            <= report[method] - metrics[method]["over_8"]
            <= report["scored"] - metrics[method]["n"],
            "The full counts are incompatible with this crop",
        )
    return report


def gray(a, zoom):
    # Round once, no contrast stretch or filtering. Keep each sample an integer pixel block.
    native = np.rint(a).astype(np.uint8)
    block = np.repeat(np.repeat(native, zoom, axis=0), zoom, axis=1)
    return np.repeat(block[..., None], 3, axis=2)


def text(canvas, x, y, label, h=22, color=TEXT, align="left", bold=False, limit=None):
    face = cv.FONT_HERSHEY_DUPLEX if bold else cv.FONT_HERSHEY_SIMPLEX
    stroke = max(2, round(h / (13 if bold else 14)))
    scale = cv.getFontScaleFromHeight(face, h, stroke)
    width = cv.getTextSize(label, face, scale, stroke)[0][0]
    if limit is not None and width > limit:
        scale *= (limit - 2) / width
        width = cv.getTextSize(label, face, scale, stroke)[0][0]
    left = int(x - {"left": 0, "right": width, "center": width / 2}[align])
    require(left >= 0 and left + width < canvas.shape[1], f"Oversize label {label!r}")
    cv.putText(canvas, label, (left, int(y)), face, scale, color, stroke, cv.LINE_AA)


def rule(im, a, b, color=RULE, width=2):
    cv.line(im, tuple(map(int, a)), tuple(map(int, b)), color, width, cv.LINE_AA)


def draw_section(base, parts, xy, zoom, current):
    """Draw only inside the sampled window, preserving subpixel positions of vertices."""
    im = base.copy()
    offset = np.asarray(xy[:2]) - (base.shape[0] // zoom - 1) / 2
    # Pixel centre of each replicated native pixel block, with 8-bit subpixel precision.
    for index, col in ((0, FIRST), (4, LAST), (current, CURRENT)):
        if index is None or not len(parts[index]):
            continue
        coords = np.rint(((parts[index] - offset) * zoom + (zoom - 1) * 0.5) * 256)
        paths = list(coords.astype(np.int32))
        lw = max(2, round(len(base) / 232))
        for ink, width in ((DARK, lw + max(2, lw // 2)), (col, lw)):
            cv.polylines(
                im, paths, False, ink, thickness=width, lineType=cv.LINE_AA, shift=8
            )
    return im


def render(root, out, i, scores=None):
    r, c, xyz, g, xy, uv, report = read_samples(root, i)
    X, Y, Z = map(int, xyz)
    R = len(xy) // 2
    size = g.shape[1]
    d = size // 2
    n = uv.shape[-1]
    sections = [cut(surface, Z) for surface in g]
    metrics = distance_metrics(g)
    whole = full_results(scores, i, metrics) if scores else None
    target = f"w{i + 1:03d}"
    labels = ["Smoothed m7", "CT model + m7", f"Reprojected {target}"]

    # Keep every sample on the full plate. Scale annotations with the widest panel.
    uv_zoom = max(1, int(np.ceil(608 / n)))
    flat_side = n * uv_zoom
    zoom = max(1, round(flat_side / len(xy)))
    xy_side = zoom * len(xy)
    side = max(flat_side, xy_side)
    unit = side / 640

    def px(v):
        return round(unit * v)

    margin, gap = px(44), px(33)
    left = [margin + j * (side + gap) for j in range(3)]
    centres = [x + side // 2 for x in left]
    W = 2 * margin + 3 * side + 2 * gap
    right = W - margin
    flat_y = px(247)
    flat_end = flat_y + flat_side
    xy_y = flat_end + px(303)
    end = xy_y + xy_side
    im = np.full((end + px(300 if whole else 246), W, 3), WHITE, dtype="u1")

    def label(
        x, y, string, height=26, color=TEXT, align="left", bold=False, limit=None
    ):
        text(im, x, y, string, px(height), color, align, bold, limit)

    def line(y):
        rule(im, (margin, y), (right, y), RULE, max(2, px(1.6)))

    def legend(x, y, name, color):
        rule(im, (x, y), (x + px(57), y), DARK, px(10))
        rule(im, (x, y), (x + px(57), y), color, px(6))
        label(x + px(78), y + px(10), name, 25, INK, bold=True)

    label(
        margin,
        px(65),
        f"PHerc. 139   /   Withheld winding {target}",
        43,
        INK,
        bold=True,
        limit=px(1190),
    )
    label(
        right,
        px(62),
        "Level 0 CT   /   9.362 micrometres per voxel",
        24,
        TEXT,
        "right",
        limit=px(763),
    )
    line(px(99))
    label(
        margin,
        px(153),
        "A    CT along the three surfaces",
        30,
        TEAL,
        bold=True,
        limit=px(940),
    )
    label(
        right,
        px(151),
        f"{n} x {n} samples   /   {size} x {size} vertices   /   original scale 0-255",
        25,
        TEXT,
        "right",
        limit=px(1020),
    )
    for j, title in enumerate(labels):
        x = left[j] + (side - flat_side) // 2
        label(
            centres[j], flat_y - px(31), title, 30, INK, "center", True, side - px(10)
        )
        im[flat_y:flat_end, x : x + flat_side] = gray(uv[j], uv_zoom)
        if j != 2:
            v = metrics[("m7_smooth", "combined")[j]]
            row1 = f"Mean error   {v['mean_voxels']:.2f} voxels"
            row2 = f"{v['over_8']:,} of {v['n']:,} over 8 voxels"
        else:
            row1 = "Withheld reference"
            row2 = f"Same {size**2:,} mesh vertices"
        label(centres[j], flat_end + px(49), row1, 26, INK, "center", True, side)
        label(centres[j], flat_end + px(96), row2, 25, TEXT, "center", False, side)
    line(flat_end + px(132))

    label(
        margin,
        flat_end + px(192),
        f"B    Same XY slice at z = {Z}",
        30,
        TEAL,
        bold=True,
        limit=px(850),
    )
    label(
        right,
        flat_end + px(190),
        f"x = {X - R} to {X + R} increases right    /    y = {Y - R} to {Y + R} increases down",
        24,
        TEXT,
        "right",
        limit=px(1110),
    )
    legend(margin + px(22), flat_end + px(252), f"Input w{i:03d}", FIRST)
    legend(margin + px(450), flat_end + px(252), f"Input w{i + 2:03d}", LAST)
    legend(margin + px(878), flat_end + px(252), "Surface above", CURRENT)
    target_mm = len(xy) * PITCH_UM * 0.22 / 1000
    bar_mm = max(
        (x for x in (0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0) if x <= target_mm),
        default=0.05,
    )
    bar_px = bar_mm * 1000 / PITCH_UM * zoom
    b = right - px(9)
    a = b - bar_px
    by = flat_end + px(252)
    label(a - px(28), by + px(10), f"{bar_mm:g} mm (XY)", 24, INK, "right")
    for x0, y0, x1, yy in [
        (a, by, b, by),
        (a, by - px(10), a, by + px(10)),
        (b, by - px(10), b, by + px(10)),
    ]:
        cv.line(
            im,
            (round(x0 * 256), round(y0 * 256)),
            (round(x1 * 256), round(yy * 256)),
            INK,
            px(4),
            cv.LINE_AA,
            8,
        )
    base = gray(xy, zoom)
    for j in range(3):
        x = left[j] + (side - xy_side) // 2
        im[xy_y:end, x : x + xy_side] = draw_section(base, sections, xyz, zoom, j + 1)
    line(end + px(34))
    label(
        margin,
        end + px(85),
        f"Local 3D distance to {target} at matching vertices    /    rows {r - d} to {r + d}    /    columns {c - d} to {c + d}",
        26,
        INK,
        bold=True,
        limit=right - margin,
    )
    shift = 0
    if whole:
        share = 100 * size**2 / whole["scored"]
        summary = (
            f"Crop covers {share:.1f}% of {whole['scored']:,} scored vertices. "
            f"Errors over 8 voxels in full test   /   Smoothed m7  {whole['m7_smooth']:,}    Combined  {whole['combined']:,}"
        )
        label(margin, end + px(140), summary, 25, TEAL, bold=True, limit=right - margin)
        report["full_test"] = whole
        shift = 54
    label(
        margin,
        end + px(143 + shift),
        "Each line follows a triangle intersection with the XY plane. Physical scale varies across the flat views.",
        25,
        TEXT,
        limit=right - margin,
    )
    label(
        margin,
        end + px(197 + shift),
        "Reference coverage determined the crop. Agreement with a trace cannot confirm sheet identity or ink.",
        25,
        TEXT,
        limit=right - margin,
    )

    path = out / f"{target}.png"
    preview = out / f"{target}-preview.png"
    bgr = cv.cvtColor(im, cv.COLOR_RGB2BGR)
    require(cv.imwrite(str(path), bgr), "Cannot write plate")
    small = cv.resize(
        bgr, (1320, round(bgr.shape[0] * 1320 / W)), interpolation=cv.INTER_AREA
    )
    require(cv.imwrite(str(preview), small), "Cannot write preview")
    report.update(
        scroll="139",
        volume=SCAN,
        withheld=target,
        pitch_um=PITCH_UM,
        xy_integer_zoom=zoom,
        flat_integer_zoom=uv_zoom,
        xy_bar_mm=bar_mm,
        xy_bar_pixels=bar_px,
        segments_before_clip=[len(s) for s in sections],
        flat_top_y=flat_y,
        flat_left_x=[x + (side - flat_side) // 2 for x in left],
        xy_top_y=xy_y,
        xy_left_x=[x + (side - xy_side) // 2 for x in left],
        local_grid_distance=metrics,
        plate_sha256=sha(path),
        preview_sha256=sha(preview),
    )
    return report


def detail_sheet(root, out, cases):
    """Unscaled central 16 x 16 mesh intervals in every case, chosen without inspecting intensity."""
    side, step, left, top = 320, 332, 87, 124
    image = np.full(
        (top + step * len(cases) + 52, left + 3 * step + 5, 3), WHITE, dtype="u1"
    )
    text(image, 19, 38, "PHerc. 139   /   Native CT detail", 24, INK, bold=True)
    text(
        image,
        image.shape[1] - 20,
        36,
        "320 x 320 samples per window",
        17,
        TEXT,
        "right",
    )
    rule(image, (18, 59), (image.shape[1] - 18, 59))
    for j, title in enumerate(("Smoothed m7", "CT model + m7", "Withheld trace")):
        text(image, left + j * step + side // 2, 101, title, 19, TEAL, "center", True)
    for row, i in enumerate(cases):
        y = top + row * step
        _, _, _, _, _, uv, _ = read_samples(root, i)
        p = (uv.shape[1] - side) // 2
        require(p >= 0, "Too few surface samples for the detail sheet")
        text(
            image, 10, y + side // 2 + 6, f"w{i + 1:03d}", 17, INK, bold=True, limit=68
        )
        for j in range(3):
            x = left + j * step
            image[y : y + side, x : x + side] = gray(
                uv[j, p : p + side, p : p + side], 1
            )
    text(
        image,
        19,
        image.shape[0] - 22,
        "Central 16 x 16 grid intervals   /   one pixel per sample   /   full CT scale 0-255",
        16,
        TEXT,
        limit=image.shape[1] - 38,
    )
    require(
        cv.imwrite(str(out / "fibres.png"), cv.cvtColor(image, cv.COLOR_RGB2BGR)),
        "Cannot write detail",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=HERE / "inputs")
    parser.add_argument("--out", type=Path, default=HERE)
    scores = HERE.parent / "reference" / "scores.csv"
    parser.add_argument(
        "--scores",
        type=Path,
        default=scores if scores.is_file() else None,
        help="Optional full test results (default ../reference/scores.csv if present)",
    )
    parser.add_argument("--cases", nargs="+", type=int, choices=CASES, default=CASES)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    cv.setNumThreads(1)
    data = [render(args.inputs, args.out, key, args.scores) for key in args.cases]
    if min(d["surface_pixels_per_side"] for d in data) >= 320:
        detail_sheet(args.inputs, args.out, args.cases)
    (args.out / "combined-views.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
