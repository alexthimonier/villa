"""Prepare a 4 by 4 Winding Gap patch and a GrowPatch command without starting growth."""

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import struct
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

import numpy as np


ENV = {
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "VECLIB_MAXIMUM_THREADS": "1",
    "VC_NORMAL_GRID_RANGE_READS": "1",
    "VC_NORMAL_GRID_RANGE_STATS": "1",
    "VC_NORMAL_GRID_RANGE_THREADS": "12",
}


def read_xyz(mesh, folder):
    raw = subprocess.check_output([mesh, "read", folder])
    if len(raw) < 8:
        raise ValueError("Missing mesh dimensions")
    h, w = struct.unpack_from("=ii", raw)
    if min(h, w) < 4 or len(raw) != 8 + h * w * 12:
        raise ValueError("Invalid or undersized guide")
    return np.frombuffer(raw, "=f4", offset=8).reshape(h, w, 3)


def positive(x):
    return type(x) in (float, int) and np.finfo("f4").tiny <= x <= np.finfo("f4").max


def spacing(folder):
    meta = json.loads((folder / "meta.json").read_text())
    scale = meta.get("scale") if isinstance(meta, dict) else None
    if not isinstance(scale, list) or len(scale) != 2 or not all(map(positive, scale)):
        raise ValueError("Need two positive, finite TIFXYZ scale values")
    steps = [1.0 / v for v in scale]
    if not all(map(positive, steps)) or not np.isclose(*steps, rtol=1e-6, atol=0):
        raise ValueError("GrowPatch requires a common step on both mesh axes")
    return steps[0]


def check_geometry(xyz, step):
    p = xyz.astype("f8")
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
    u, v = np.cross(b - a, c - a), np.cross(c - a, d - a)
    if np.any(np.linalg.norm(np.stack([u, v]), axis=-1) == 0):
        raise ValueError("Degenerate triangle in starting patch")
    warnings = []
    opposed = np.argwhere((u * v).sum(axis=-1) <= 0)
    if len(opposed):
        warnings.append(f"Opposing triangle normals at local row/col {opposed.tolist()}")
    edges = np.concatenate([np.diff(p, axis=k).reshape(-1, 3) for k in (0, 1)])
    lengths = np.linalg.norm(edges, axis=-1)
    if lengths.min() < 0.5 * step or lengths.max() > 2 * step:
        warnings.append("At least one grid edge is shorter than half or longer than twice the step")
    return warnings


def volume_arg(value, shape):
    if "://" in value:
        url = urlsplit(value)
        if url.scheme not in ("http", "https", "s3") or not url.netloc or not url.path:
            raise ValueError("Expected an HTTP(S) or S3 volume URL")
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("Use a public volume URL without credentials or query parameters")
        return value
    folder = Path(value).resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("Local prediction volume must be a Zarr directory")
    zarray = folder / "0" / ".zarray"
    if zarray.is_file():
        source = json.loads(zarray.read_text())
        if not isinstance(source, dict) or source.get("shape") != list(reversed(shape)):
            raise ValueError("Volume shape disagrees with local level-zero ZYX dimensions")
    return str(folder)


def prepare(args):
    mesh = args.mesh.resolve(strict=True)
    guide = args.guide.resolve(strict=True)
    grids = args.normal_grids.resolve(strict=True)
    out = args.output.absolute()
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new output directory")
    out = out.resolve()
    if guide in out.parents or grids in out.parents:
        raise ValueError("Choose an output outside the input guide and normal grids")
    if min(args.shape_xyz) < 1 or not positive(args.microns):
        raise ValueError("Supply positive volume dimensions and a positive finite voxel size")
    volume = volume_arg(args.volume, args.shape_xyz)
    if "://" not in volume and Path(volume) in out.parents:
        raise ValueError("Choose an output outside the input volume")
    step = spacing(guide)
    grid_meta = json.loads((grids / "metadata.json").read_text())
    if not isinstance(grid_meta, dict) or grid_meta.get("input-level", 0) != 0:
        raise ValueError("Use a matching level-zero normal grid")
    grid_step = grid_meta.get("spiral-step", 20.0)
    if not positive(grid_step) or abs(float(np.float32(step)) - float(np.float32(grid_step))) > 1e-6:
        raise ValueError("Guide scale and normal-grid spiral step disagree")
    r, c = args.row, args.col
    full = read_xyz(mesh, guide)
    if min(r, c) < 0 or r + 4 > full.shape[0] or c + 4 > full.shape[1]:
        raise ValueError(f"4 by 4 patch outside the {full.shape[0]} by {full.shape[1]} guide")
    patch = np.ascontiguousarray(full[r:r+4, c:c+4])
    if not np.isfinite(patch).all() or (patch < 0).any() or (patch >= args.shape_xyz).any():
        raise ValueError("Patch contains a missing, masked, nonfinite or out-of-volume vertex")
    warnings = check_geometry(patch, step)
    cfg = dict(mode="seed", min_area_cm=0, step_size=step, thread_limit=1,
               voxelsize=args.microns, normal_grid_path=str(grids), grow_steps=5)
    program = str(Path(args.growpatch).resolve()) if "/" in args.growpatch else args.growpatch
    if not program or program.startswith("-"):
        raise ValueError("Supply a GrowPatch executable path or name")
    command = [program, "-v", volume, "-p", str(out / "params.json"), "--resume",
               str(out / "patch.tifxyz"), "--resume-opt", "global", "--rng-seed", "42",
               "-t", str(out / "result"), "--segment-name", "result"]
    report = dict(guide=str(guide), row=r, col=c, shape_xyz=args.shape_xyz,
                  step=step, xyz_sha256=hashlib.sha256(patch.tobytes()).hexdigest(),
                  warnings=warnings)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "prepared"
        stage.mkdir()
        native = stage / "patch.tifxyz"
        subprocess.run([mesh, "write", native, "4", "4", str(step)],
                       input=patch.tobytes(), check=True)
        if (read_xyz(mesh, native).tobytes() != patch.tobytes()
                or not np.isclose(spacing(native), step, rtol=1e-6, atol=0)):
            raise ValueError("Native patch failed the coordinate or spacing round trip")
        for file, value in (("params", cfg), ("invocation", command), ("report", report)):
            (stage / (file + ".json")).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
        env = [f"{k}={v}" for k, v in ENV.items()]
        shell = shlex.join(["env", *env, *command])
        result = shlex.quote(str(out / "result"))
        guard = f'if [ -e {result} ] || [ -L {result} ]; then echo "Result already exists" >&2; exit 1; fi'
        (stage / "command.sh").write_text(f"#!/bin/sh\nset -eu\n{guard}\n{shell}\n")
        out.mkdir()
        for file in stage.iterdir():
            file.rename(out / file.name)
    for warning in warnings:
        print("Warning:", warning, file=sys.stderr)
    print("Prepared 16 points. Check the patch against CT before running GrowPatch.")
    print(shlex.join(["sh", str(out / "command.sh")]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guide", type=Path, help="Local guide.tifxyz directory")
    parser.add_argument("output", type=Path, help="Fresh output directory")
    parser.add_argument("--mesh", type=Path, required=True, help="Winding Gap mesh executable")
    parser.add_argument("--row", type=int, required=True, help="Zero-based top row")
    parser.add_argument("--col", type=int, required=True, help="Zero-based left column")
    parser.add_argument("--volume", required=True, help="Prediction Zarr path or public URL")
    parser.add_argument("--normal-grids", type=Path, required=True, help="Local normal-grid directory")
    parser.add_argument("--microns", type=float, required=True, help="Microns per level-zero voxel")
    parser.add_argument("--shape-xyz", type=int, nargs=3, required=True, metavar=("X", "Y", "Z"))
    parser.add_argument("--growpatch", default="vc_grow_seg_from_seed", help="Executable for later use")
    try:
        prepare(parser.parse_args())
    except (OSError, ValueError, OverflowError, subprocess.CalledProcessError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
