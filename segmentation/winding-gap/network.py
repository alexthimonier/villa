"""Small dual-head MLP. A presence score and a depth distribution per ray."""

import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def interp(p, y):
    # Profiles already sampled in XYZ by vc_reader, at integer depths -8 to 64.
    rr = np.arange(len(p))[:, None]
    t = np.clip(y + 8, 0, 71.999)
    a = t.astype("i4")
    return p[rr, a] + (p[rr, a + 1] - p[rr, a]) * (t - a)


def blur(x, idx, sigma):
    n = np.zeros((*idx.shape, x.shape[-1]), "f4")
    n[idx] = x
    y = cv.GaussianBlur(n, (0, 0), sigma)
    if y.ndim == 2:
        y = y[..., None]
    return y[idx] / cv.GaussianBlur(idx.astype("f4"), (0, 0), sigma)[idx, None]


def maxima(p, b):
    x = p.mean(1)
    z = np.arange(-8, 65, dtype=np.float32)[None, :]
    return (
        np.where(
            (abs(z - b[:, None] / 2) <= 4) & (z >= 2) & (z <= b[:, None] - 2),
            x,
            -np.inf,
        ).argmax(1)
        - 8
    )


def mm(x, w):
    # Some Accelerate SGEMM kernels leave floating flags set even for finite
    # products. Check every return and compare inference with float64 separately.
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        v = np.matmul(x, w)
    if not np.isfinite(v).all():
        raise FloatingPointError("nonfinite product")
    return v


N = 41
centers = np.linspace(0.10, 0.90, N, dtype=np.float32)


def features(idx, p, b, mode, m7=None):
    # First estimate uses cell and surrounding rays at in-plane +/- 3 voxels.
    m = p.mean(axis=1)
    y = b[:, None] * centers[None, :]
    mean = interp(m, y).astype("f4")
    slope = (interp(m, y + 1.6) - interp(m, y - 1.6)).astype("f4")
    sd = interp(np.std(p, axis=1), y).astype("f4")

    def rel(q):
        return q - q.mean(1, keepdims=True)

    b0 = b[:, None] / 20.0
    b1 = blur(b0, idx, 1.8)
    b2 = blur(b0, idx, 5.0)
    g = [b0, b1, b2, b0 - b1, b1 - b2]
    raw = [rel(mean[:, ::2]), slope[:, ::2], sd[:, ::4]]
    feats = g
    if mode == "ct":
        for v in raw:
            feats.extend([v, blur(v, idx, 1.15), blur(v, idx, 3.8)])
        feats.extend(
            [mean.mean(axis=1, keepdims=True), mean.std(axis=1, keepdims=True)]
        )
    if mode == "surface":
        if m7 is None:
            raise ValueError("This estimator requires the m7 profile")
        resampled = interp(m7, y).astype("f4") / 255.0
        for sig in (0, 1.15, 3.8):
            feats.append(blur(resampled, idx, sig) if sig else resampled)
    return np.concatenate(feats, axis=1).astype("f4")


def dist(x):
    p = x[:, 1:] - x[:, 1:].max(1, keepdims=True)
    p = np.exp(p)
    p /= p.sum(1, keepdims=True)
    z = 1.0 / (1.0 + np.exp(-np.clip(x[:, 0], -45, 45)))
    return np.column_stack([z, p])


def train(data, epochs=22, seed=3008):
    rng = np.random.default_rng(seed)
    x = np.concatenate([d[0] for d in data])
    y = np.concatenate([d[1] for d in data])
    mean = x.mean(axis=0, dtype=np.float64).astype("f4")
    sigma = np.maximum(x.std(axis=0, dtype=np.float64).astype("f4"), 1e-4)
    x = np.clip((x - mean) / sigma, -6, 6)
    params = []

    def pair(a, b):
        params.extend(
            [
                (rng.standard_normal((a, b)) * np.sqrt(2 / a)).astype("f4"),
                np.zeros((1, b), "f4"),
            ]
        )

    pair(x.shape[1], 96)
    pair(96, 64)
    pair(64, N + 1)
    first, second = (
        [np.zeros_like(p) for p in params],
        [np.zeros_like(p) for p in params],
    )
    tick = 0
    for epoch in range(epochs):
        order = rng.permutation(len(x))
        for start in range(0, len(order), 384):
            ii = order[start : start + 384]
            lab = y[ii]
            a = x[ii]
            w0, b0, w1, b1, w2, b2 = params
            h = np.maximum(0, mm(a, w0) + b0)
            k = np.maximum(0, mm(h, w1) + b1)
            p = dist(mm(k, w2) + b2)
            v = (p - lab) / len(ii)
            v[:, 1:] *= lab[:, :1]
            u = (mm(v, w2.T)) * (k > 0)
            t = (mm(u, w1.T)) * (h > 0)
            tick += 1
            lr = (
                (0.002 if epoch < 0.7 * epochs else 0.0005)
                * ((1 - 0.999**tick) ** 0.5)
                / (1 - 0.9**tick)
            )
            for s, (w, d) in enumerate(
                zip(
                    params,
                    [mm(a.T, t), t.sum(0), mm(h.T, u), u.sum(0), mm(k.T, v), v.sum(0)],
                )
            ):
                first[s] *= 0.9
                first[s] += 0.1 * d
                second[s] *= 0.999
                second[s] += 0.001 * d * d
                w -= lr * first[s] / (np.sqrt(second[s]) + 1.0e-8)
    return dict(mean=mean, sigma=sigma, **{f"p{i}": p for i, p in enumerate(params)})


def forward(m, x):
    w0, b0, w1, b1, w2, b2 = [m[f"p{s}"] for s in range(6)]
    a = np.clip((x - m["mean"]) / m["sigma"], -6, 6)
    h = np.maximum(0, mm(a, w0) + b0)
    k = np.maximum(0, mm(h, w1) + b1)
    return dist(mm(k, w2) + b2)
