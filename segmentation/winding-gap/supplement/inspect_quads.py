"""List local orientation warnings on exported guides in zero-based mesh and CT coordinates."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="Output of reproduce.py followup")
    parser.add_argument("--code", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--mesh", type=Path)
    args = parser.parse_args()
    mesh = args.mesh or args.code / "io" / "mesh"
    sys.path.insert(0, str(args.code.resolve()))
    from evaluate import cross, quad

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["hidden", "row", "col", "x", "y", "z",
                     "first_reversed", "second_reversed", "normals_oppose"])
    for i in (26, 31, 41, 56, 57):
        x = np.load(args.work / f"pair-{i}" / "origin.npz")["x"]
        folder = args.work / f"guide-{i}" / "guide.tifxyz"
        raw = subprocess.check_output([mesh, "read", folder])
        if tuple(np.frombuffer(raw, "i4", 2)) != x.shape[:2]:
            raise ValueError(f"Shape mismatch for {i}")
        y = np.frombuffer(raw, "f4", offset=8).reshape(x.shape).astype("f8")
        valid = quad((y >= 0).all(axis=2))
        a, b = cross(x)
        u, v = cross(y)
        flags = np.stack([(a*u).sum(-1) <= 0, (b*v).sum(-1) <= 0, (u*v).sum(-1) <= 0], -1)
        for row, col in zip(*np.where(valid & flags.any(axis=2))):
            midpoint = y[row:row+2, col:col+2].mean(axis=(0, 1))
            writer.writerow([f"w{i+1:03d}", row, col, *[f"{k:.2f}" for k in midpoint],
                             *flags[row, col].astype(int)])


if __name__ == "__main__":
    main()
