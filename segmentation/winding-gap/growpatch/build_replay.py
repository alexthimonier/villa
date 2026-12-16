"""Build both offline measurement libraries using a local C++17 compiler."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parent
ext='.dylib' if sys.platform=='darwin' else '.so'
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for lib in ('mesh_nearest','longrays'):
            output=Path(tmp)/(lib+ext)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-Wall','-Wextra',
                '-O3','-fPIC','-shared',root/(lib+'.cpp'),'-o',output],check=True,
                env=dict(os.environ,TMPDIR=tmp))
            output.replace(root/output.name)
