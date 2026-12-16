"""Measure geometry on withheld traces. Accuracy is only defined on single, inside intersections."""

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from data import target
from predict import estimate


def quad(m):
    return m[:-1, :-1] & m[:-1, 1:] & m[1:, 1:] & m[1:, :-1]


def cross(xyz):
    a, b, c, d = xyz[:-1, :-1], xyz[:-1, 1:], xyz[1:, 1:], xyz[1:, :-1]
    return np.cross(b - a, c - a), np.cross(c - a, d - a)


def metrics(x, n, idx, t, method, depth, proposed, um):
    good = np.isfinite(t)
    err = np.abs(depth - t)
    e = err[good]
    d = np.abs(proposed - t)[good]

    def lift(distance):
        a = np.full_like(x, np.nan)
        a[idx] = x[idx] + distance[:, None] * n[idx]
        return a

    ca, cb = cross(lift(t))
    area = (
        0.5
        * (np.linalg.norm(ca, axis=-1) + np.linalg.norm(cb, axis=-1))
        * (um / 1000.0) ** 2
    )
    near = np.zeros_like(idx)
    near[idx] = (err <= 3) & good
    keep = quad(near) & np.isfinite(area)
    label = cv.connectedComponents(keep.astype("u1"), connectivity=4)[1]
    totals = np.bincount(label[keep], weights=area[keep], minlength=2)
    a, b = cross(x)
    u, v = cross(lift(depth))
    flipped = ((a * u).sum(-1) <= 0) | ((b * v).sum(-1) <= 0) | ((u * v).sum(-1) <= 0)
    blocks = np.where(idx)[1][good] // 32
    low = sum(
        int(e[blocks == k].mean() > d[blocks == k].mean()) for k in np.unique(blocks)
    )
    return {
        "method": method,
        "eligible": len(t),
        "scored": len(e),
        "mae": e.mean(),
        "median": np.median(e),
        "p95": np.quantile(e, 0.95),
        "hit3": (e <= 3).sum(),
        "over8": (e > 8).sum(),
        "fixed_by_proposal": ((e > 8) & (d <= 8)).sum(),
        "added_by_proposal": ((e <= 8) & (d > 8)).sum(),
        "area3_mm2": totals.sum(),
        "largest3_mm2": totals.max(),
        "quads": quad(idx).sum(),
        "flips": (quad(idx) & flipped).sum(),
        "blocks": len(np.unique(blocks)),
        "lower_blocks": low,
    }


def measure(root, i, x, n, um=9.362, hybrid=True):
    idx, b, c, p = estimate(root, i, i + 2, hybrid)
    # No target read until every estimate has been made.
    t = target(root, i, idx, b)
    if not np.isfinite(t).any():
        raise ValueError("No unambiguous intersections on the withheld surface")
    y = p["combined" if hybrid else "ct"]
    results = [
        dict(index=i, **metrics(x, n, idx, t, k, v, y, um)) for k, v in p.items()
    ]
    controls = []
    for j in (i + 2, i + 1):
        if j == i + 1:
            _, b, c, _ = estimate(root, i, j, False)
        band = (b >= 20) & (b <= 40)
        controls.append(
            {
                "index": i,
                "second": j,
                "n": len(c),
                "kept": (c >= 0.9).sum(),
                "band_n": band.sum(),
                "band_kept": ((c >= 0.9) & band).sum(),
            }
        )
    return results, controls


def save(path, rows):
    with open(path, "w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ct-only", action="store_true")
    parser.add_argument("--microns", type=float, required=True)
    args = parser.parse_args()
    data = np.load(args.prepared / "origin.npz")
    scores, controls = measure(
        args.prepared,
        int(data["index"]),
        data["x"],
        data["n"],
        args.microns,
        not args.ct_only,
    )
    args.out.mkdir(parents=True, exist_ok=False)
    save(args.out / "scores.csv", scores)
    save(args.out / "controls.csv", controls)
