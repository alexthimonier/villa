"""Measure independent, output-free surface handoffs for the 29 paired exports."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import zlib

META = "meta.json"
GRID = {META, "x.tif", "y.tif", "z.tif"}
RESULTS = {"inpaint_" + s + ".tif" for s in ("trust", "risk", "drift", "drift_status")}
COMMON = GRID | {"generations.tif", "inpaint_support.tif"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_files(folder, allowed):
    require(folder.is_dir() and not folder.is_symlink(), str(folder))
    files = list(folder.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in files), str(folder))
    require({p.name for p in files} == allowed, f"Unexpected inventory in {folder}")
    return {p.name: p.read_bytes() for p in files if p.name not in RESULTS}


def zip_size(fill, original=None):
    """Measure an actual ZIP in memory, using constant names, dates, order and method."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for folder, files in (("fill.tifxyz", fill), ("original.tifxyz", original or {})):
            for name in sorted(files):
                info = zipfile.ZipInfo(folder + "/" + name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    return data.tell()


def validate(binary, out, before, after, original, compact, row, negative):
    # Work only on private copies. The native loader may recover pending writes.
    with tempfile.TemporaryDirectory(dir=out) as name:
        work = Path(name).resolve()
        env = dict(os.environ, HOME=name, TMPDIR=name, VC3D_CONFIG_DIR=name, OMP_NUM_THREADS="1")
        for label, files in (("base", before), ("fixed", after), ("original", original), ("compact", compact)):
            folder = work / label
            folder.mkdir()
            for filename, data in files.items():
                (folder / filename).write_bytes(data)
        for label, status in (("base", "unverified"), ("fixed", "used")):
            reports = []
            for prefix in ("original", "compact"):
                cmd = [binary, work / label, work / prefix]
                result = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=60, check=True)
                data = json.loads(result.stdout.splitlines()[-1])
                require(data["plain"] == data["original"] == status, row["case"])
                require(data["added"] == int(row["cells"]), row["case"])
                require(data["fingerprint"]["hash"] == row["fingerprint"], row["case"])
                reports.append(data)
            require(reports[0] == reports[1], "Metadata pruning changed probe output")
        if negative:
            for removed in sorted(GRID):
                path = work / "original" / removed
                path.unlink()
                check = subprocess.run([binary, work / "fixed", path.parent], cwd=work, env=env,
                                       capture_output=True, timeout=60)
                require(check.returncode == 1, f"Expected a loader error without {removed}")
                path.write_bytes(original[removed])


def measure(root, row, args, negative):
    case = row["case"]
    require(Path(case).name == case and case.count("-") == 2, "Bad case name")
    _, papyrus, segment = case.split("-")
    folder = root / case
    archive = row["scope"] == "archive"
    inventory = COMMON | ({"growth_exclusions.tif", "mask.tif"} | RESULTS if archive else set())
    before = read_files(folder / "base/scored", inventory)
    after = read_files(folder / "fixed/scored", inventory)
    original = read_files(folder / "base/punched", GRID)
    require(original == read_files(folder / "fixed/punched", GRID), "Different pre-fill inputs")
    require(all(before[k] == after[k] for k in before if k != META), "Different TIFF bytes")
    metadata = json.loads(after[META])
    summary = metadata.pop("inpaint_support")
    require(metadata == json.loads(before[META]), "Other metadata differences")
    require(summary["filled_cells"] == int(row["cells"]), "Wrong reported cell count")
    scale = json.loads(original[META])["scale"]
    compact = dict(original)
    compact[META] = json.dumps({"scale": scale}, separators=(",", ":")).encode()
    if args.probe:
        validate(args.probe, args.out, before, after, original, compact, row, negative)
    values = dict(papyrus=papyrus, segment=segment, case=case, deliveries=1, filled_positions=int(row["cells"]),
                  before_files=len(before)+len(original), after_files=len(after),
                  before_fill_bytes=sum(map(len, before.values())), prefill_bytes=sum(map(len, original.values())),
                  after_bytes=sum(map(len, after.values())), compact_prefill_bytes=sum(map(len, compact.values())),
                  before_fill_zip_bytes=zip_size(before), before_zip_bytes=zip_size(before, original),
                  after_zip_bytes=zip_size(after), compact_before_zip_bytes=zip_size(before, compact))
    return values


def detail(row):
    d = dict(row)
    d["before_bytes"] = d["before_fill_bytes"] + d["prefill_bytes"]
    d["compact_before_bytes"] = d["before_fill_bytes"] + d["compact_prefill_bytes"]
    for suffix in ("bytes", "zip_bytes"):
        d["added_summary_" + suffix] = d["after_" + suffix] - d["before_fill_" + suffix]
        for prefix in ("", "compact_"):
            total = d[prefix + "before_" + suffix]
            reduction = total - d["after_" + suffix]
            d[prefix + "fewer_" + suffix] = reduction
            d[prefix + "reduction_pct_" + suffix] = f"{100 * reduction / total:.4f}"
    return d


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired", type=Path, help="directory with paired.csv and the 29 native export pairs")
    parser.add_argument("--out", type=Path, required=True, help="new report directory")
    parser.add_argument("--probe", type=Path, help="optional native probe executable from the replay package")
    args = parser.parse_args()
    root = args.paired.resolve(strict=True)
    args.out = args.out.resolve()
    require(not args.out.is_relative_to(root), "Keep output outside the paired exports")
    if args.probe:
        args.probe = args.probe.resolve(strict=True)
    manifest = root / "paired.csv"
    with manifest.open(newline="") as f:
        items = list(csv.DictReader(f))
    require(len(items) == len({row["case"] for row in items}) == 29, "Expected 29 distinct trials")
    args.out.mkdir(parents=True, exist_ok=False)
    rows = [measure(root, row, args, i == 0) for i, row in enumerate(items)]
    require(len({row["papyrus"] for row in rows}) == 5, "Expected five papyri")
    summary = []
    for key in sorted({r["papyrus"] for r in rows}) + ["Total"]:
        part = [r for r in rows if key in (r["papyrus"], "Total")]
        counts = {k: sum(row[k] for row in part) for k, v in rows[0].items() if isinstance(v, int)}
        summary.append(detail(dict(papyrus=key, distinct_segments=len({r["segment"] for r in part}), **counts)))
    write_csv(args.out / "cases.csv", [detail(r) for r in rows])
    write_csv(args.out / "summary.csv", summary)
    print("Python", sys.version.split()[0], "zlib", zlib.ZLIB_RUNTIME_VERSION)
    print("Manifest SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest())
    print("Native probe", "116 checks and four omission controls passed" if args.probe else "skipped")
    print(json.dumps(summary[-1], indent=2))


if __name__ == "__main__":
    main()
