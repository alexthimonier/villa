"""Reproduce the two training strips and three final runs, starting from the public meshes."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

from evaluate import measure, save

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "reference/sources.json").read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(folder, row, download):
    file = folder / row["file"]
    if not file.exists() and download:
        file.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(row["source"], timeout=60) as req:
            buf = req.read(8388609)
        if len(buf) > 8388608 or hashlib.sha256(buf).hexdigest() != row["sha256"]:
            raise ValueError(f"Size or digest mismatch for {file}")
        with file.open("xb") as f:
            f.write(buf)
    if not file.exists() or sha(file) != row["sha256"]:
        raise ValueError(f"Missing or changed local mesh file {file}")


def run(*args):
    subprocess.run([sys.executable, "-B", *args], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["training", "final", "demo"])
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--data", type=Path, required=True, help="directory containing w026, w027, etc."
    )
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--bin", type=Path, default=HERE / "io")
    parser.add_argument(
        "--download",
        action="store_true",
        help="allow public mesh downloads and remote volume reads",
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    all_scores, all_controls = [], []
    training = args.stage == "training"
    ids = {"training": [37, 48], "demo": [31], "final": [26, 31, 41]}[args.stage]

    def winding(j):
        return args.data / f"w{j:03d}"

    for i in ids:
        for j in [i, i + 2] + ([] if args.stage == "demo" else [i + 1]):
            for row in SOURCES["meshes"][str(j)]:
                get(args.data, row, args.download)
        folder = args.out / f"pair-{i}"
        options = [] if args.download else ["--offline"]
        if args.stage != "demo":
            options.extend(["--target", winding(i + 1)])
        z = ("5300", "6200") if training else ("3200", "5000")
        run(
            HERE / "io/prepare.py",
            "--first",
            winding(i),
            "--second",
            winding(i + 2),
            "--z",
            *z,
            "--index",
            str(i),
            "--out",
            folder,
            "--ct",
            SOURCES["ct"],
            "--m7",
            SOURCES["m7"],
            "--bin",
            args.bin,
            "--cache",
            args.cache,
            *options,
        )
        if training:
            shared = args.out / "combined-inputs"
            shared.mkdir(exist_ok=True)
            for file in folder.iterdir():
                if file.name != "origin.npz":
                    shutil.copy2(file, shared / file.name)
            continue
        run(
            HERE / "predict.py",
            folder,
            args.out / f"prediction-{i}",
            "--step",
            "20",
            "--mesh",
            args.bin / "mesh",
        )
        if args.stage == "demo":
            continue
        origin = np.load(folder / "origin.npz")
        batch, controls = measure(folder, i, origin["x"], origin["n"])
        all_scores += batch
        all_controls += controls
    if training:
        run(
            HERE / "train.py",
            args.out / "combined-inputs",
            args.out / "weights",
            "--modes",
            "ct",
            "surface",
        )
        for path in (args.out / "weights").glob("*.npz"):
            old, new = np.load(HERE / "weights" / path.name), np.load(path)
            print(
                "Maximum absolute parameter difference",
                path.name,
                max(float(np.max(abs(old[k] - new[k]))) for k in old),
            )
    if all_scores:
        for name, rows in [("scores", all_scores), ("controls", all_controls)]:
            file = args.out / (name + ".csv")
            save(file, rows)
            print(
                name,
                "identical to reference:",
                sha(file) == sha(HERE / "reference" / file.name),
            )


if __name__ == "__main__":
    main()
