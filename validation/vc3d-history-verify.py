"""Independently compare decoded TIFXYZ arrays for the PHerc. 814 VC3D probe."""
import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np


def read(folder, key):
    array = cv2.imread(str(folder / (key + ".tif")), cv2.IMREAD_UNCHANGED)
    if array is None:
        raise ValueError(f"Missing {key} in {folder}")
    return array


def meta(folder):
    return json.loads((folder / "meta.json").read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(folder, expected_flags, expect_summary):
    for channel, reference in samples.items():
        current = read(folder, channel)
        assert current.dtype == reference.dtype
        np.testing.assert_array_equal(current, reference)
    if (folder / "mask.tif").exists():
        np.testing.assert_array_equal(read(folder, "mask") != 0, valid)
    flags = read(folder, "inpaint_support")
    np.testing.assert_array_equal(flags, expected_flags)
    doc = meta(folder)
    if expect_summary:
        assert doc["inpaint_support"] == summary
    else:
        assert "inpaint_support" not in doc
    print(folder.name, "flags", np.count_nonzero(flags), "SHA-256", digest(flags.tobytes()))


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit("usage: python3 vc3d-history-verify.py FILL_TIFXYZ FIXED_OUTPUT [CONTROL_OUTPUT]")
    src, result = map(Path, sys.argv[1:3])
    samples = {key: read(src, key) for key in ("x", "y", "z", "generations")}
    xyz = np.stack([samples[k] for k in "xyz"], axis=-1)
    valid = np.isfinite(xyz).all(axis=2) & (xyz != -1).all(axis=2) & (xyz[:, :, 2] > 0)
    assert valid.sum() == 94277
    data = b"".join(a.astype("<u2" if k == "generations" else "<f4", copy=False).tobytes()
                    for k, a in samples.items())
    print("Valid vertices", valid.sum(), "XYZ + generations SHA-256", digest(data))
    summary = meta(src)["inpaint_support"]
    original = read(src, "inpaint_support")
    assert summary["filled_cells"] == np.count_nonzero(original) == 12506
    assert tuple(np.argwhere(original)[0]) == (30, 140)
    edited = original.copy()
    edited[30, 140] = 0
    for name in ("original", "original-after-edit", "original-after-undo"):
        check(result / name, original, True)
    for name in ("edited", "edited-after-undo"):
        check(result / name, edited, False)
    check(result / "undo", original, False)
    if len(sys.argv) == 4:
        print("Control without the fix")
        control = Path(sys.argv[3])
        check(control / "original", original, True)
        check(control / "edited", edited, True)
        old = meta(control / "edited")
        del old["inpaint_support"]
        assert old == meta(result / "edited")
        print("Only changed edited metadata field: inpaint_support")
    print("PASS")
