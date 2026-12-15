"""Build the standalone probe with an existing Ninja build of test_surface_catalog."""
from pathlib import Path
import shlex
import subprocess
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: python3 vc3d-history-build.py BUILD_DIRECTORY")
build = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
commands = subprocess.check_output(
    ["ninja", "-t", "commands", "test_surface_catalog"], cwd=build, text=True
).splitlines()
compile_cmd = shlex.split(next(cmd for cmd in commands if "test_surface_catalog.cpp.o -c" in cmd))
link = shlex.split(commands[-1])
obj = here / "vc3d-history.o"
binary = here / "vc3d-history"
subprocess.run(compile_cmd[:compile_cmd.index("-MD")] +
               ["-c", here / "vc3d-history.cpp", "-o", obj], cwd=build, check=True)
# Reuse SurfaceCatalog, SurfaceStoreEdit and the other VC3D objects, replacing only main().
link[link.index("-o") + 1] = str(binary)
link[link.index(compile_cmd[compile_cmd.index("-o") + 1])] = str(obj)
if link[:2] == [":", "&&"]:
    link = link[2:]
if "&&" in link:
    link = link[:link.index("&&")]
subprocess.run(link, cwd=build, check=True)
