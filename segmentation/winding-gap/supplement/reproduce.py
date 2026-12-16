"""Reproduce the two new Winding Gap comparisons from the original release."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np


HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    subprocess.run([sys.executable, "-B", *args], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("extension", "followup"))
    parser.add_argument("out", type=Path, help="New directory for all outputs")
    parser.add_argument("--code", type=Path, default=HERE.parent)
    parser.add_argument("--bin", type=Path, help="Folder containing mesh, fast, and longrays")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="Allow remote data reads")
    args = parser.parse_args()
    code = args.code.resolve()
    tools = args.bin.resolve() if args.bin else code / "io"
    sys.path.insert(0, str(code))
    from replay import SOURCES, get
    from data import target
    from evaluate import measure, metrics, save

    extras = json.loads((HERE / "extra-sources.json").read_text())
    for item in extras:
        i = str(int(Path(item["file"]).parent.name[1:]))
        SOURCES["meshes"].setdefault(i, []).append(item)

    older = args.stage == "extension"
    ids = (56, 57) if older else (26, 31, 41, 56, 57)
    band = ("3200", "5000") if older else ("7500", "8150")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def mesh(j):
        for row in SOURCES["meshes"][str(j)]:
            get(args.data, row, args.download)
        return args.data / f"w{j:03d}"

    def prepare(i, folder, scoring=False):
        options = ["--offline"] if scoring or not args.download else []
        if scoring:
            options.extend(["--target", mesh(i + 1)])
        run(
            code / "io" / "prepare.py", "--first", mesh(i), "--second", mesh(i + 2),
            "--ct", SOURCES["ct"], "--m7", SOURCES["m7"], "--z", *band,
            "--index", str(i), "--cache", args.cache, "--bin", tools, "--out", folder,
            *options,
        )

    for i in ids:
        pair = out / f"pair-{i}"
        dest = out / f"guide-{i}"
        prepare(i, pair)
        cmd = [code / "predict.py"] if older else [HERE / "propose.py", code]
        run(*cmd, pair, dest, "--step", "20", "--mesh", tools / "mesh")
    inputs = {f: sha(f) for f in out.rglob("*") if f.is_file()}
    (out / "frozen.sha256").write_text("".join(
        f"{v}  {f.relative_to(out)}\n" for f, v in sorted(inputs.items())
    ))

    rows, controls = [], []
    for i in ids:
        pair = out / f"pair-{i}"
        data = np.load(pair / "origin.npz")
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            scoring = Path(tmp) / "scoring"
            prepare(i, scoring, True)
            if any(sha(scoring / f.name) != inputs[f] for f in pair.iterdir()):
                raise ValueError(f"Inference inputs changed for {i}")
            if older:
                results, c = measure(scoring, i, data["x"], data["n"])
                rows.extend(results)
                controls.extend(c)
            else:
                f = np.load(out / f"guide-{i}" / "rays.npz")
                ref = target(scoring, i, f["sel"], f["width"])
                for method in ("m7_smooth", "m7_learned", "combined", "halfway"):
                    m = metrics(data["x"], data["n"], f["sel"], ref, method,
                                f[method], f["halfway"], 9.362)
                    rows.append(dict(hidden=f"w{i + 1:03d}", **m))
    if any(sha(f) != v for f, v in inputs.items()):
        raise ValueError("A blind input or output changed during scoring")
    tables = {args.stage: rows}
    if controls:
        tables["adjacent"] = controls
    for name, results in tables.items():
        dest = out / (name + ".csv")
        save(dest, results)
        expected = HERE / dest.name
        print(name, "same bytes as local reference", sha(dest) == sha(expected))


if __name__ == "__main__":
    main()
