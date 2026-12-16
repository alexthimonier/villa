"""Build the native nearest-triangle library without installing any dependencies."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
suffix = ".dylib" if sys.platform == "darwin" else ".so"
if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        output = Path(tmp) / ("mesh_nearest" + suffix)
        subprocess.run(
            [os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra", "-O3",
             "-fPIC", "-shared", here / "mesh_nearest.cpp", "-o", output],
            check=True, env=dict(os.environ, TMPDIR=tmp)
        )
        output.replace(here / output.name)
