"""No external Python packages or network. Run from a writable directory."""

import argparse
import array
import hashlib
import math
import os
import struct
import subprocess
import tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O so assertions are active")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--bin", type=Path, default=Path(__file__).resolve().parent)
parser.add_argument("--mesh", type=Path, help="additional local TIFXYZ to round-trip")
parser.add_argument(
    "--step", type=float, default=20, help="spacing of the additional grid"
)
parser.add_argument(
    "--ct",
    nargs=4,
    metavar=("URL", "LEVEL", "CACHE", "PREFIX"),
    help="compare cached CT against PREFIX.xyz and PREFIX.f32",
)
args = parser.parse_args()
mesh = args.bin.resolve() / "mesh"
fast = args.bin.resolve() / "fast"


def sha(data):
    return hashlib.sha256(data).hexdigest()


with tempfile.TemporaryDirectory(prefix="winding test ", dir=Path.cwd()) as temp:
    root = Path(temp).resolve()
    env = dict(os.environ, HOME=temp, TMPDIR=temp, VC3D_CONFIG_DIR=temp, OFFLINE_CT="1")

    def run(*cmd, data=b"", reject=False):
        result = subprocess.run(
            cmd,
            cwd=root,
            env=env,
            input=data,
            capture_output=True,
            timeout=420,
            check=False,
        )
        if reject:
            assert result.returncode > 0, cmd
        elif result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace")[-800:])
        return result.stdout

    def check(grid, step, name):
        rows, cols = struct.unpack_from("=ii", grid)
        assert len(grid) == 8 + rows * cols * 12
        dest = root / name
        cmd = [mesh, "write", dest, str(rows), str(cols), str(step)]
        run(*cmd, data=grid[8:])
        assert grid == run(mesh, "read", dest)
        run(*cmd, data=grid[8:], reject=True)  # no overwrite
        assert grid == run(mesh, "read", dest)
        print(name, rows, cols, "identical grid", sha(grid), flush=True)

    data = b"".join(
        struct.pack(
            "=fff",
            *((-1, -1, -1) if n == 6 else (40 + 2 * (n % 4), 80 + 2 * (n // 4), 36.25)),
        )
        for n in range(12)
    )
    check(struct.pack("=ii", 3, 4) + data, 2, "small")
    for step, blob in [("2", data[:-4]), ("2", data + b"x"), ("0", data)]:
        run(mesh, "write", root / "bad", "3", "4", step, data=blob, reject=True)
        assert not (root / "bad").exists()
    if args.mesh:
        source = args.mesh.resolve(strict=True)
        assert source.is_dir()
        check(run(mesh, "read", source), args.step, "surface")
    if args.ct:
        url, level, cache, source = args.ct
        source = Path(source).resolve()
        xyz = Path(str(source) + ".xyz")
        ref = Path(str(source) + ".f32")
        size = xyz.stat().st_size
        assert size > 0 and size % 12 == 0 and size == ref.stat().st_size * 3
        prefix = root / "samples"
        # Symlink only the read-only request file. All outputs stay in the temporary directory.
        Path(str(prefix) + ".xyz").symlink_to(xyz)
        jobs = root / "jobs"
        jobs.write_text(str(prefix) + "\n")
        empty = root / "empty"
        empty.mkdir()
        run(fast, url, level, empty, jobs, ".missing", reject=True)
        run(fast, url, level, Path(cache).resolve(strict=True), jobs, ".out")
        actual = Path(str(prefix) + ".out").read_bytes()
        assert actual == ref.read_bytes()
        values = array.array("f", actual)
        assert len(values) == size // 12 and all(
            math.isfinite(x) and 0 <= x <= 255 for x in values
        )
        print(
            "CT offline",
            len(values),
            "samples, range",
            min(values),
            max(values),
            "identical",
            sha(actual),
        )
        print("Empty-cache control refused")
