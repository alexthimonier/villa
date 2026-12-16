"""Pack exact held-out depths and both m7 and CT estimates into a small portable viewer."""

import argparse
import csv
import json
from base64 import b64encode
from pathlib import Path

import numpy as np

from data import target


def pack(root, i):
    v = np.load(root / f"prediction-{i}/rays.npz")
    folder = root / f"pair-{i}"
    mask = v["sel"]
    t = target(folder, i, mask, v["width"])
    obs = np.isfinite(t)
    rr, cc = np.where(mask)
    top, left = int(rr.min()), int(cc.min())
    height, width = int(rr.max() - top + 1), int(cc.max() - left + 1)
    methods = ["midpoint", "m7_peak", "m7_smooth", "m7_learned", "ct", "combined"]
    table = np.column_stack([rr, cc, v["width"], t, *(v[k] for k in methods)])
    # Keep full precision in the reference scores. For hover, round depth to 0.01 voxel.
    # A separate byte records the exact tolerance class on the original rays.
    packed = np.rint(np.nan_to_num(table, nan=-1.0) * 100).astype("<i4")
    packed[:, :2] //= 100
    data = packed.astype("<u2")
    errors = abs(table[:, 4:] - t[:, None])
    category = np.select(
        [~obs[:, None], errors <= 3, errors <= 8], [0, 1, 2], 3
    ).astype("u1")
    with (root / "scores.csv").open() as stream:
        scores = [r for r in csv.DictReader(stream) if int(r["index"]) == i]
    stats = []
    for j, k in enumerate(methods):
        score = next(r for r in scores if r["method"] == k)
        if (
            int(score["hit3"]) != (category[:, j] == 1).sum()
            or int(score["over8"]) != (category[:, j] == 3).sum()
            or int(score["scored"]) != obs.sum()
        ):
            raise ValueError(f"Inconsistent reference for {k} on {i}")
        stats.append([float(score["mae"]), int(score["hit3"]), int(score["over8"])])
    cells = np.column_stack([data.view("u1"), category])
    return {
        "i": i,
        "top": top,
        "left": left,
        "h": height,
        "w": width,
        "n": len(t),
        "scored": int(obs.sum()),
        "stats": stats,
        "data": b64encode(cells.tobytes()).decode("ascii"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("final", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    template = Path(__file__).with_name("viewer.html.in").read_text()
    raw = json.dumps([pack(args.final, i) for i in [26, 31, 41]], allow_nan=False)
    args.destination.write_text(template.replace("/*DATA*/", raw))
