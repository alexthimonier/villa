"""Prepare one pair of winding surfaces for inference. No middle trace is required."""

import argparse
import ctypes as ct
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
EXT = ".dylib" if sys.platform == "darwin" else ".so"


def read_surface(tools, path):
    path = path.resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"Expected a local TIFXYZ directory: {path}")
    raw = subprocess.check_output([tools / "mesh", "read", path])
    rows, cols = struct.unpack_from("=ii", raw)
    if min(rows, cols) < 2 or rows * cols > 2**31 - 1:
        raise ValueError("Invalid grid dimensions")
    return np.frombuffer(raw, dtype="f4", offset=8).reshape(rows, cols, 3).astype("f8")


def unit(v, minimum=1e-10):
    return v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), minimum)


def frame(x):
    ok = (x >= 0).all(2)
    valid = (
        cv.erode(
            ok.astype("u1"),
            np.ones((3, 3), "u1"),
            borderType=cv.BORDER_CONSTANT,
            borderValue=0,
        )
        > 0
    )
    dr, dc = np.gradient(x, axis=(0, 1))
    v = unit(np.cross(dc, dr), 1e-14)
    v[~valid] = 0
    n = unit(cv.GaussianBlur(v, (5, 5), 0.95))
    u = unit(dc - (dc * n).sum(2, keepdims=True) * n)
    valid &= ((n * v).sum(2) > 0.93) & (np.linalg.norm(u, axis=2) > 0.99)
    return valid, n, u


def project(lib, x, n, valid, grid):
    """Signed depth on the full first grid, independent of the requested z band."""
    origins = np.ascontiguousarray(x[valid], dtype="f8")
    dirs = np.ascontiguousarray(n[valid], dtype="f8")
    grid = np.ascontiguousarray(grid, dtype="f8")
    hits = np.zeros((len(origins), 2, 5), dtype="f8")
    count = lib.intersect(
        *grid.shape[:2],
        grid.ctypes.data,
        len(origins),
        origins.ctypes.data,
        dirs.ctypes.data,
        hits.ctypes.data,
    )
    if count < 0:
        raise ValueError("Ray coordinates must not exceed 64,000 voxels")
    ok = (hits[:, :, 4] == 1).all(1) & (hits[:, :, 1] > 0.8).all(1)
    ok &= abs(hits[:, 0, 0] - hits[:, 1, 0]) <= 2.0
    result = np.full(valid.shape, np.nan)
    result[valid] = np.where(ok, hits[:, :, 0].mean(1), np.nan)
    return result


def write_requests(x, n, u, sel, ct_prefix, m7_prefix):
    x, n, u = x[sel], n[sel], u[sel]
    b = np.cross(n, u)
    offsets = np.stack((np.zeros_like(u), u, -u, b, -b), axis=1) * 3.0
    centers = x[:, None] + offsets
    depths = np.arange(-8, 65)[None, None, :, None]
    with open(str(ct_prefix) + ".xyz", "wb") as stream:
        for j in range(0, len(x), 128):
            coords = centers[j : j + 128, :, None] + n[j : j + 128, None, None] * depths
            coords.astype("f4").tofile(stream)
    if m7_prefix:
        rays = np.memmap(
            str(ct_prefix) + ".xyz", mode="r", dtype="f4", shape=(len(x), 5, 73, 3)
        )
        rays[:, 0].tofile(str(m7_prefix) + ".xyz")


def sample(args, directory, source, level, prefix, suffix, count):
    jobs = directory / "jobs.txt"
    jobs.write_text(prefix.name + "\n")
    env = os.environ.copy()
    if args.offline:
        env["OFFLINE_CT"] = "1"
    if "://" not in source:
        source = str(Path(source).resolve(strict=True))
    subprocess.run(
        [
            args.bin / "fast",
            source,
            str(level),
            args.cache.resolve(),
            jobs.name,
            suffix,
        ],
        cwd=directory,
        check=True,
        env=env,
    )
    values = np.memmap(str(prefix) + suffix, mode="r", dtype="f4")
    if (
        len(values) != count
        or not np.isfinite(values).all()
        or values.min() < 0
        or values.max() > 255
    ):
        raise ValueError(f"Invalid CT or m7 sample stream for {prefix.name}")
    jobs.unlink()
    if not args.keep_xyz:
        Path(str(prefix) + ".xyz").unlink()


def prepare(args, directory):
    cv.setNumThreads(1)
    lib = ct.CDLL(str(args.bin / ("longrays" + EXT)))
    lib.intersect.argtypes = [
        ct.c_int,
        ct.c_int,
        ct.c_void_p,
        ct.c_int,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
    ]
    lib.intersect.restype = ct.c_int
    i = args.index
    x = read_surface(args.bin, args.first)
    valid, n, u = frame(x)
    lo, hi = args.z
    sel = valid & (x[:, :, 2] >= lo) & (x[:, :, 2] < hi)
    count = int(sel.sum())
    if not count:
        raise ValueError("No valid origins in the requested z band")
    gap = project(lib, x, n, valid, read_surface(args.bin, args.second))
    if args.orientation == "auto":
        band = gap[sel & np.isfinite(gap)]
        if not len(band) or np.median(band) == 0:
            raise ValueError(
                "No unambiguous orientation in this band. Choose --orientation 1 or -1"
            )
        sign = 1 if np.median(band) > 0 else -1
    else:
        sign = int(args.orientation)
    if sign < 0:
        n = -n
        gap[np.isfinite(gap)] *= -1
    np.savez(directory / "origin.npz", x=x, n=n, orientation=sign, index=i)
    np.save(directory / f"{i}-{i + 2}.npy", gap)
    np.save(directory / f"rays-{i}-sel.npy", sel)
    prefix = directory / f"rays-{i}"
    m7 = directory / f"m7-{i}" if args.m7 else None
    write_requests(x, n, u, sel, prefix, m7)
    sample(args, directory, args.ct, 1, prefix, ".f32", count * 5 * 73)
    if m7:
        sample(args, directory, args.m7, 0, m7, ".out", count * 73)
    # The optional reference cannot affect selection, direction or either sample stream.
    if args.target:
        labels = project(lib, x, n, valid, read_surface(args.bin, args.target))
        np.save(directory / f"{i}-{i + 1}.npy", labels)
    print(
        f"index={i} orientation={sign:+d} rays={count} positive_hits={(gap[sel] > 0).sum()}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("first", "second", "cache", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--ct", required=True, help="uint8 Zarr pyramid, sampled at level 1"
    )
    parser.add_argument("--m7", help="optional uint8 prediction pyramid at level 0")
    parser.add_argument("--z", nargs=2, required=True, type=float, metavar=("LO", "HI"))
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument(
        "--target", type=Path, help="optional middle grid for evaluation or training"
    )
    parser.add_argument("--orientation", choices=["auto", "1", "-1"], default="auto")
    parser.add_argument("--offline", action="store_true", help="cache-only CT and m7")
    parser.add_argument(
        "--keep-xyz",
        action="store_true",
        help="retain float32 requests for verification",
    )
    parser.add_argument(
        "--bin", type=Path, default=HERE, help="directory with mesh, fast and longrays"
    )
    args = parser.parse_args()
    args.bin = args.bin.resolve()
    if not np.isfinite(args.z).all() or args.z[0] >= args.z[1] or args.index < 0:
        parser.error("Use a finite increasing z interval and a nonnegative index")
    if args.out.exists() or args.out.is_symlink():
        parser.error("Choose a new output directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=args.out.parent.resolve(), prefix=".profiles-"
    ) as tmp:
        directory = Path(tmp)
        prepare(args, directory)
        directory.rename(args.out)


if __name__ == "__main__":
    main()
