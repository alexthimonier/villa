"""Sample level-zero CT for the three inspection plates after replay.py final."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
CASES = (26, 31, 41)


def select(final, i):
    """First largest scoreable square in row-major order. No error threshold."""
    pair = final / f"pair-{i}"
    with np.load(pair / "origin.npz") as origin:
        x, normal = origin["x"], origin["n"]
    with np.load(final / f"prediction-{i}/rays.npz") as rays:
        sel, width = rays["sel"], rays["width"]
        target = np.load(pair / f"{i}-{i + 1}.npy")[sel]
        valid = sel.copy()
        valid[sel] = np.isfinite(target) & (target > 0) & (target < width)
        extent = cv.distanceTransform(valid.astype("u1"), cv.DIST_C, 3)
        r, c = map(int, np.unravel_index(extent.argmax(), sel.shape))
        radius = int(extent[r, c]) - 1
        window = np.s_[r - radius : r + radius + 1, c - radius : c + radius + 1]
        if radius < 2 or not valid[window].all():
            raise ValueError(f"No sufficiently large scoreable square in pair {i}")
        grids = []
        for depth in (0, rays["m7_smooth"], rays["combined"], target, width):
            grid = np.full(x.shape, np.nan)
            grid[sel] = x[sel] + normal[sel] * np.asarray(depth)[..., None]
            grids.append(grid[window].copy())
    g = np.array(grids)
    xyz = np.rint(0.5 * (g[0, radius, radius] + g[-1, radius, radius])).astype(int)
    return {"g": g, "r": r, "c": c, "xyz": xyz, "R": 170, "n": 2 * radius * 20}


def requests(path, g, xyz, R, n, **_):
    """Axial image, then m7, combined and reference. Same quad diagonal as area."""
    x, y, z = xyz
    rows, cols = np.mgrid[-R : R + 1, -R : R + 1]
    with path.open("wb") as stream:
        np.stack([x + cols, y + rows, z + rows * 0], axis=2).astype("f4").tofile(stream)
        for surface in g[1:-1]:
            for start in range(0, n, 128):
                a, b = np.mgrid[start : min(n, start + 128), :n]
                v, u = (a % 20 / 20)[..., None], (b % 20 / 20)[..., None]
                h, k = a // 20, b // 20
                pts = (
                    surface[h, k] * (1 - np.maximum(u, v))
                    + surface[h + 1, k + 1] * np.minimum(u, v)
                    + surface[h, k + 1] * np.maximum(u - v, 0)
                    + surface[h + 1, k] * np.maximum(v - u, 0)
                )
                pts.astype("f4").tofile(stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("final", "cache", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--bin", type=Path, default=HERE / "io")
    parser.add_argument(
        "--offline", action="store_true", help="Require a populated level-0 cache"
    )
    parser.add_argument("--cases", nargs="+", type=int, choices=CASES, default=CASES)
    args = parser.parse_args()
    ct = json.loads((HERE / "reference/sources.json").read_text())["ct"]
    env = os.environ.copy()
    if args.offline:
        env["OFFLINE_CT"] = "1"
    if args.out.exists() or args.out.is_symlink():
        parser.error("Choose a new output directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=args.out.parent.resolve(), prefix=".plates-"
    ) as tmp:
        out = Path(tmp)
        for i in dict.fromkeys(args.cases):
            spec = select(args.final, i)
            base = f"native-{i}"
            np.savez(out / (base + ".npz"), **spec)
            with tempfile.TemporaryDirectory(dir=out) as work:
                requests(Path(work) / (base + ".xyz"), **spec)
                (Path(work) / "jobs").write_text(base + "\n")
                subprocess.run(
                    [
                        args.bin.resolve() / "fast",
                        ct,
                        "0",
                        args.cache.resolve(),
                        "jobs",
                        ".f32",
                    ],
                    cwd=work,
                    env=env,
                    check=True,
                )
                f = Path(work) / (base + ".f32")
                values = np.fromfile(f, dtype="f4")
                count = (2 * spec["R"] + 1) ** 2 + 3 * spec["n"] ** 2
                if (
                    f.stat().st_size != count * 4
                    or not 0 <= values.min() < values.max() <= 255
                ):
                    raise ValueError(f"Invalid CT sample stream for pair {i}")
                f.rename(out / f.name)
                print(base, spec["xyz"], count, "samples", flush=True)
        out.rename(args.out)


if __name__ == "__main__":
    main()
