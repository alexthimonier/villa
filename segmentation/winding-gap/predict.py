"""Estimate a known missing winding. The target mesh is never an input to prediction."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from data import HERE, infer, models, peak, read
from network import blur, centers, interp, maxima, mm


def estimate(root, i, j, hybrid=True, weights=HERE / "weights"):
    idx, b, x, p, _ = read(root, i, j, "ct")
    _, confidence, ct = infer(idx, b, x, models("ct", weights), 0.0)

    def smooth(signal, fraction=0.55):
        return (1 - fraction) * signal + fraction * blur(signal, idx, 1.15)

    ct_depth = b * mm(smooth(ct), centers)
    answers = {"midpoint": b / 2, "ct_peak": maxima(p, b), "ct": ct_depth}
    if hybrid:
        idx2, b2, z, _, sig = read(root, i, j, "surface")
        if not (np.array_equal(idx2, idx) and np.array_equal(b2, b)):
            raise ValueError("Different CT and m7 coverage")
        _, _, surface = infer(idx, b, z, models("surface", weights), 0.0)
        local = interp(sig, b[:, None] * centers[None, :]) / 255.0
        evidence = smooth(local.astype("f4")) + 0.05

        def combine(prior):
            scores = smooth(prior) * evidence
            posterior = scores / scores.sum(1, keepdims=True)
            return b * mm(posterior, centers)

        m = peak(b, sig)
        answers.update(
            m7_peak=m,
            m7_smooth=b * smooth((m / b)[:, None], 0.90)[:, 0],
            m7_learned=combine(surface),
            combined=combine(0.5 * (ct + surface)),
        )
    for k, depth in answers.items():
        if not np.isfinite(depth).all() or not ((depth > 0) & (depth < b)).all():
            raise ValueError(f"Invalid prediction from {k}")
    return idx, b, confidence, answers


def grid(x, n, idx, depth, keep):
    out = np.full(x.shape, -1, dtype="f4")
    candidate = x[idx] + n[idx] * depth[:, None]
    if not np.isfinite(candidate).all() or np.any(candidate < 0):
        raise ValueError("Invalid spatial coordinates")
    out[idx] = np.where(keep[:, None], candidate, -1.0)
    return out


def export(mesh, folder, xyz, step):
    h, w = xyz.shape[:2]
    buf = xyz.astype("f4").tobytes()
    subprocess.run(
        [mesh, "write", folder, str(h), str(w), str(step)], input=buf, check=True
    )
    raw = subprocess.check_output([mesh, "read", folder])
    if tuple(np.frombuffer(raw, "i4", 2)) != (h, w) or buf != raw[8:]:
        raise OSError("TIFXYZ read-back mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--method",
        choices=("combined", "m7_learned", "m7_smooth", "ct"),
        default="combined",
    )
    parser.add_argument("--weights", type=Path, default=HERE / "weights")
    parser.add_argument(
        "--step",
        type=float,
        required=True,
        help="spacing on first mesh in level-zero voxels",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.0,
        help="optional presence score filter, not an accuracy guarantee",
    )
    parser.add_argument("--mesh", type=Path, default=HERE / "io/mesh")
    a = parser.parse_args()
    if a.output.exists() or not (
        np.isfinite(a.step) and a.step > 0 and 0 <= a.threshold <= 1
    ):
        parser.error("Choose a new output directory, positive step and valid threshold")
    inputs = np.load(a.inputs / "origin.npz")
    i = int(inputs["index"])
    idx, b, conf, answers = estimate(a.inputs, i, i + 2, a.method != "ct", a.weights)
    keep = conf >= a.threshold
    if not keep.any():
        raise RuntimeError("No selected positions")
    result = grid(inputs["x"], inputs["n"], idx, answers[a.method], keep)
    # A complete TIFXYZ is read back before writing the companion scores.
    a.output.mkdir(parents=True)
    export(a.mesh.resolve(), a.output / "guide.tifxyz", result, a.step)
    np.savez_compressed(
        a.output / "rays.npz", sel=idx, keep=keep, width=b, presence=conf, **answers
    )
    info = {
        "method": a.method,
        "step": a.step,
        "threshold": a.threshold,
        "eligible": int(idx.sum()),
        "retained": int(keep.sum()),
        "orientation": int(inputs["orientation"]),
        "status": "Research guide for visual inspection only. Surface and recto unverified.",
    }
    (a.output / "summary.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
