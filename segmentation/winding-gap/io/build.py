"""Build the two CLI programs against an existing Volume Cartographer build."""

import os
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("python3 build.py VILLA_BUILD_DIR")
root = Path(__file__).resolve().parent
build = Path(sys.argv[1]).resolve(strict=True)
cache = {
    line.split(":", 1)[0]: line.split("=", 1)[1]
    for line in (build / "CMakeCache.txt").read_text().splitlines()
    if "=" in line and not line.startswith(("#", "//"))
}
src = Path(cache["VC_READER_SOURCE"])
reader = build / "reader"
cc = cache["CMAKE_CXX_COMPILER"]
work = root / "tmp"
work.mkdir(exist_ok=True)
env = dict(os.environ, TMPDIR=str(work), CLANG_MODULE_CACHE_PATH=str(work / "module"))
includes = [
    src / "include",
    reader / "include",
    src / "third_party/volcomp",
    build / "_deps/vc_delta3d-src/include",
    Path(cache["SQLite3_INCLUDE_DIR"]),
    Path(cache["Boost_INCLUDE_DIR"]),
    Path(cache["concurrentqueue_DIR"]).parents[2] / "include/concurrentqueue",
    Path(cache["nlohmann_json_DIR"]).parents[2] / "include",
]
includes.extend(
    Path(p)
    for key in ("BLOSC", "BLOSC2", "LZ4", "ZSTD")
    for p in cache[key + "_INCLUDE_DIRS"].split(";")
    if p
)
deps = [
    cache["pkgcfg_lib_" + name.upper() + "_" + name]
    for name in ("blosc", "blosc2", "zstd", "lz4")
]
for target in ("mesh", "fast"):
    cmd = [
        cc,
        "-std=c++20",
        "-O2",
        "-include",
        "float.h",
        *("-I" + str(p) for p in includes),
        target + ".cpp",
        "-L" + str(reader),
        "-Wl,-rpath," + str(reader),
        "-lvc_reader_native",
        "-L" + str(reader / "third_party/volcomp"),
        "-lvc_reader_volcomp",
        *deps,
        "-lcurl",
        cache["SQLite3_LIBRARY"],
        "-lz",
        "-o",
        target,
    ]
    subprocess.run(cmd, check=True, cwd=root, env=env)
    print("Built", target, flush=True)
