"""Offline checks for start_patch.py. The GrowPatch binary is never executed."""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from start_patch import read_xyz, check_geometry

HERE = Path(__file__).resolve().parent
SHAPE = [6621, 6621, 20974]
VOLUME = ("https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"
          "PHerc0139/representations/predictions/surfaces/"
          "20250728140407-surface-20260413222639-surface-m7-L0-th0.2.zarr")


class TestStart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="patch test ' ", dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.guide = self.folder / "source.tifxyz"
        self.out = self.folder / "output"
        self.grids = self.folder / "grids"
        self.grids.mkdir()
        (self.grids / "metadata.json").write_text('{"input-level":0,"spiral-step":20}')
        r, c = np.mgrid[:7, :9]
        self.xyz = np.stack((100 + 20*c, 300 + 20*r, 555 + r + c), axis=-1).astype("f4")
        subprocess.run([MESH, "write", self.guide, "7", "9", "20"],
                       input=self.xyz.tobytes(), check=True)

    def invoke(self, row=1, col=3, extra=(), error=None):
        cmd = [sys.executable, "-B", HERE / "start_patch.py", self.guide, self.out,
               "--row", str(row), "--col", str(col), "--mesh", MESH,
               "--volume", VOLUME, "--normal-grids", self.grids,
               "--microns", "9.362", "--shape-xyz", *map(str, SHAPE),
               "--growpatch", self.folder / "nonexistent CLI", *extra]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if error is not None:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((self.out / "result").exists())
        cfg = json.loads((self.out / "params.json").read_text())
        self.assertEqual(cfg, dict(mode="seed", min_area_cm=0, step_size=20, thread_limit=1,
                                   voxelsize=9.362, normal_grid_path=str(self.grids), grow_steps=5))
        argv = json.loads((self.out / "invocation.json").read_text())
        self.assertEqual(argv, [str(self.folder / "nonexistent CLI"), "-v", VOLUME,
                                "-p", str(self.out / "params.json"), "--resume",
                                str(self.out / "patch.tifxyz"), "--resume-opt", "global",
                                "--rng-seed", "42", "-t", str(self.out / "result"),
                                "--segment-name", "result"])
        script = self.out / "command.sh"
        subprocess.run(["sh", "-n", script], check=True)
        self.assertEqual(shlex.split(script.read_text().splitlines()[-1])[-len(argv):], argv)
        return read_xyz(MESH, self.out / "patch.tifxyz")

    def test_exact_crop_and_refuse_overwrite(self):
        self.assertEqual(self.invoke().tobytes(), self.xyz[1:5, 3:7].tobytes())
        self.invoke(error="new output")
        patch = read_xyz(MESH, self.out / "patch.tifxyz")
        self.assertEqual(patch.tobytes(), self.xyz[1:5, 3:7].tobytes())

    def test_shape_and_bounds(self):
        self.invoke(row=-1, error="outside")
        self.invoke(col=6, error="outside")
        self.invoke(extra=["--shape-xyz", "110", "6621", "20974"], error="out-of-volume")
        self.invoke(extra=["--microns", "nan"], error="voxel size")
        self.assertFalse(self.out.exists())

    def test_masked_vertex(self):
        self.guide = self.folder / "masked.tifxyz"
        self.xyz[1, 3] = -1
        subprocess.run([MESH, "write", self.guide, "7", "9", "20"],
                       input=self.xyz.tobytes(), check=True)
        self.invoke(error="missing")
        self.assertFalse(self.out.exists())

    def test_scale_and_grids(self):
        meta = self.guide / "meta.json"
        m = json.loads(meta.read_text())
        for s, msg in [([0, 0], "positive"), ([0.05, 0.1], "common step"),
                       ([0.1, 0.1], "disagree")]:
            meta.write_text(json.dumps(dict(m, scale=s)))
            self.invoke(error=msg)
        self.assertFalse(self.out.exists())

    def test_geometry(self):
        p = self.xyz[:4, :4].copy()
        self.assertEqual(check_geometry(p, 20), [])
        p[0, 1] = p[1, 0] + np.array([1, 1, 2])
        self.assertIn("Opposing", check_geometry(p, 20)[0])
        p[0, 0] = [1000, 1000, 500]
        self.assertIn("edge", check_geometry(p, 20)[-1])
        p[0, 0] = p[0, 1]
        with self.assertRaises(ValueError):
            check_geometry(p, 20)

    def test_band_b(self):
        if not CASES:
            self.skipTest("Pass --cases and --guides for the ten native replay checks")
        records = [r for r in json.loads((CASES / "cases.json").read_text()) if r["tag"].startswith("B-")]
        expected = {f"B-w{j:03d}-{side}" for j in (27, 32, 42, 57, 58) for side in "LR"}
        self.assertEqual(len(records), 10)
        self.assertEqual({r["tag"] for r in records}, expected)
        for rec in records:
            with self.subTest(tag=rec["tag"]):
                self.guide = GUIDES / f"blind-{rec['first']}" / "guide.tifxyz"
                self.out = self.folder / rec["tag"]
                result = self.invoke(rec["row"], rec["col"])
                original = read_xyz(MESH, CASES / rec["tag"] / "half.tifxyz")
                self.assertEqual(result.shape, (4, 4, 3))
                self.assertEqual(result.tobytes(), original.tobytes())
                print(rec["tag"], "all 16 XYZ triples match", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", type=Path, required=True)
    parser.add_argument("--cases", type=Path, help="starts directory with cases.json and B-*/half.tifxyz")
    parser.add_argument("--guides", type=Path, help="Directory with blind-*/guide.tifxyz")
    args = parser.parse_args()
    MESH, CASES, GUIDES = args.mesh.resolve(strict=True), args.cases, args.guides
    if bool(CASES) != bool(GUIDES):
        parser.error("--cases and --guides must be given together")
    unittest.main(argv=[sys.argv[0]], verbosity=2)
