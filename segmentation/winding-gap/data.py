"""Read a prepared pair of windings. Only evaluation and training require a third mesh."""

from pathlib import Path

import numpy as np

from network import blur, centers, features, forward, mm

HERE = Path(__file__).resolve().parent


def read(root, i, j, mode):
    sel = np.load(root / f"rays-{i}-sel.npy")
    b = np.load(root / f"{i}-{j}.npy")[sel].astype("f4")
    p = np.fromfile(root / f"rays-{i}.f32", "f4").reshape(len(b), 5, 73)
    valid = np.isfinite(b) & (b >= 10) & (b <= 56) & (p.max(axis=(1, 2)) > 0)
    if not valid.any():
        raise ValueError(
            "No valid rays. Check surface order, normal direction, z bounds and overlap."
        )
    sig = None
    if mode == "surface":
        sig = np.fromfile(root / f"m7-{i}.out", "f4").reshape(len(b), 73)[valid]
        if not np.isfinite(sig).all():
            raise ValueError("Nonfinite m7")
    idx = sel.copy()
    idx[sel] = valid
    p, b = p[valid], b[valid]
    if not np.isfinite(p).all():
        raise ValueError("Nonfinite CT")
    return idx, b, features(idx, p, b, mode, sig), p, sig


def target(root, i, idx, b):
    t = np.load(root / f"{i}-{i + 1}.npy")[idx]
    return np.where((t > 0) & (t < b), t, np.nan)


def examples(root, i, mode):
    idx, b, x, *_ = read(root, i, i + 2, mode)
    t = target(root, i, idx, b)
    ok = np.isfinite(t)
    z = (b[ok, None] * centers[None, :] - t[ok, None]) / 1.65
    d = np.exp(-0.5 * z * z)
    lab = d / d.sum(1, keepdims=True)
    pair = np.column_stack([np.ones(ok.sum()), lab])
    _, _, x2, *_ = read(root, i, i + 1, mode)
    yy = np.concatenate([pair, np.zeros((len(x2), len(centers) + 1))])
    return np.vstack([x[ok], x2]), yy.astype("f4")


def models(mode, weights=HERE / "weights"):
    return [dict(np.load(weights / f"{mode}-{s}.npz")) for s in [3008, 3009, 3010]]


def infer(idx, b, x, group, smooth):
    logits = np.mean([forward(net, x) for net in group], 0)
    conf = blur(logits[:, :1], idx, 2.5)[:, 0]
    q = logits[:, 1:]
    if smooth:
        q = (1.0 - smooth) * q + smooth * blur(q, idx, 1.15)
    depth = b * mm(q, centers)
    if not np.isfinite(depth).all() or not ((depth > 0) & (depth < b)).all():
        raise ValueError("Estimate outside interval")
    return depth, conf, q


def peak(b, sig):
    offset = np.arange(-8, 65)[None, :]
    delta = np.abs(offset - b[:, None] / 2)
    v = np.where(delta <= b[:, None] * 0.4, sig, -np.inf)
    return np.where(v == v.max(1, keepdims=True), delta, np.inf).argmin(1) - 8
