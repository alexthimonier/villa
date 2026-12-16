"""Run a 32 by 32 PHerc.139 crop offline, or make it from a prepared pair-31."""

import argparse
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
CROP = np.s_[104:136, 64:96]
SHAPE = (32, 32)
INPUTS = {"rays-31-sel.npy", "31-33.npy", "rays-31.f32", "m7-31.out"}
WEIGHTS = {
    f"{kind}-{seed}.npz" for kind in ("ct", "surface") for seed in range(3008, 3011)
}
# Use numerical checks instead of bitwise identity across BLAS/OpenCV implementations.
ATOL = 2e-4
# MAE, 95th percentile, <=3 count, >8 count, position-weighted depth checksum.
EXPECTED = {
    "m7_smooth": (2.88889359581, 8.32672589646, 658, 62, 523212.5864896014),
    "combined": (2.61394174837, 7.49038667325, 666, 35, 525266.0081717968),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def crop_inputs(source):
    active = np.load(source / "rays-31-sel.npy", allow_pickle=False)
    require(active.ndim == 2 and active.dtype == bool, "Invalid source ray mask")
    region = np.zeros_like(active)
    region[CROP] = True
    take = region[active]
    n = int(active.sum())

    def profiles(filename, shape):
        raw = np.memmap(source / filename, dtype="f4", mode="r")
        return raw.reshape(n, *shape)[take].copy()

    width = np.load(source / "31-33.npy", mmap_mode="r", allow_pickle=False)
    return {
        "selected": active[CROP].copy(),
        "width": width[CROP].copy(),
        "ct": profiles("rays-31.f32", (5, 73)),
        "m7": profiles("m7-31.out", (73,)),
    }


def demo_inputs(path):
    # NPZ members are lazy. Never access the evaluation members in this phase.
    with np.load(path, allow_pickle=False) as arrays:
        return {key: arrays[key] for key in ("selected", "width", "ct", "m7")}


def run_estimate(inputs, code):
    sys.path.insert(0, str(code))
    from predict import estimate

    mask = inputs["selected"]
    n = int(mask.sum())
    require(mask.shape == SHAPE and mask.dtype == bool and n == 1024, "Wrong crop")
    require(inputs["width"].shape == SHAPE, "Wrong endpoint array")
    require(inputs["ct"].shape == (n, 5, 73), "Wrong CT profiles")
    require(inputs["m7"].shape == (n, 73), "Wrong m7 profiles")
    with tempfile.TemporaryDirectory(prefix="winding-crop-") as directory:
        root = Path(directory).resolve()
        np.save(root / "rays-31-sel.npy", mask, allow_pickle=False)
        np.save(root / "31-33.npy", inputs["width"], allow_pickle=False)
        inputs["ct"].astype("f4").tofile(root / "rays-31.f32")
        inputs["m7"].astype("f4").tofile(root / "m7-31.out")
        require({p.name for p in root.iterdir()} == INPUTS, "Unexpected inference file")
        require(
            not (root / "31-32.npy").exists(), "Scoring target present at inference"
        )

        # Refuse accidental reads of demo.npz, the middle mesh, or other NumPy data.
        allowed = {root / name for name in INPUTS}
        allowed.update((code / "weights" / name).resolve() for name in WEIGHTS)

        def guard(reader):
            def checked(filename, *args, **kwargs):
                path = filename.name if hasattr(filename, "read") else filename
                require(
                    Path(path).resolve() in allowed,
                    "Unexpected file read during estimate",
                )
                return reader(filename, *args, **kwargs)

            return checked

        with (
            patch.object(np, "load", guard(np.load)),
            patch.object(np, "fromfile", guard(np.fromfile)),
        ):
            idx, width, _, answers = estimate(
                root, 31, 33, hybrid=True, weights=code / "weights"
            )

        require(not (root / "31-32.npy").exists(), "Unexpected scoring file")
        require(np.array_equal(idx, mask), "Eligibility changed")
        return idx, width, {k: answers[k].astype("f8") for k in EXPECTED}


def score(idx, width, depths, truth, reference):
    t = truth[idx]
    valid = np.isfinite(t) & (t > 0) & (t < width)
    require(int(valid.sum()) == 1024, "Unexpected number of scoreable rays")
    print("Integration test only. Cropping changes the smoothing boundaries.")
    print("PHerc.139 w031 to w033, 1024 eligible rays, 1024 scored against w032")
    print("method          MAE       p95    <=3    >8     depth checksum")
    errors = {}
    for method, expected in EXPECTED.items():
        depth = depths[method]
        weights = 1 + np.arange(depth.size) % 97
        checksum = float(np.sum(depth * weights, dtype="f8"))
        require(
            abs(checksum - expected[4]) <= ATOL * weights.sum(),
            "Depth checksum mismatch",
        )
        if reference is not None:
            np.testing.assert_allclose(
                depth, reference[method], atol=ATOL, rtol=0, equal_nan=False
            )
        e = np.abs(depth[valid] - t[valid])
        errors[method] = e
        mae, p95 = float(e.mean()), float(np.quantile(e, 0.95))
        hit3, over8 = int((e <= 3).sum()), int((e > 8).sum())
        np.testing.assert_allclose([mae, p95], expected[:2], atol=ATOL, rtol=0)
        require((hit3, over8) == expected[2:4], "Threshold count mismatch")
        print(
            f"{method:12s} {mae:8.5f}  {p95:8.5f}  {hit3:5d}  {over8:4d}  {checksum:16.5f}"
        )

    old, new = errors["m7_smooth"] > 8, errors["combined"] > 8
    fixed, added = int((old & ~new).sum()), int((~old & new).sum())
    require((fixed, added) == (43, 16), "Paired threshold counts changed")
    print(
        f"Over 8 voxels, {fixed} resolved and {added} newly introduced. Checks passed."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--make",
        type=Path,
        metavar="PAIR_31",
        help="Build from a prepared pair including 31-32.npy",
    )
    parser.add_argument(
        "--code",
        type=Path,
        default=HERE,
        help="Directory containing predict.py and weights/",
    )
    parser.add_argument(
        "--file", type=Path, default=HERE / "demo.npz", help="Demo archive location"
    )
    args = parser.parse_args()
    require(args.file.suffix == ".npz", "Use an .npz archive")
    if args.make:
        require(not args.file.exists(), "Use a fresh --file path for regeneration")
    inputs = crop_inputs(args.make) if args.make else demo_inputs(args.file)
    idx, width, depths = run_estimate(inputs, args.code.resolve())

    # Only now open the withheld winding, after the temporary predictor inputs are gone.
    if args.make:
        source = np.load(args.make / "31-32.npy", mmap_mode="r", allow_pickle=False)
        truth = source[CROP].copy()
        score(idx, width, depths, truth, None)
        with args.file.open("xb") as stream:
            np.savez_compressed(stream, **inputs, truth=truth, **depths)
    else:
        with np.load(args.file, allow_pickle=False) as arrays:
            truth = arrays["truth"]
            reference = {k: arrays[k] for k in EXPECTED}
        score(idx, width, depths, truth, reference)


if __name__ == "__main__":
    main()
