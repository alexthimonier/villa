"""Independent check of the one 197-cell hole using the held-out scorer's definition."""
from pathlib import Path
import ast,json,os,struct,subprocess,sys
if not __debug__: raise RuntimeError("Run without -O")
here=Path(__file__).resolve().parent
data=Path(sys.argv[1]).resolve()/"vc-inpaint-trust-heldout-2026-12/data"
target=Path("PHerc0800/20251028220955")
source=data/"runs"/target
truth=data/"seg"/target/"unpunched.tifxyz"
raw=(source/"holes.npy").read_bytes()
assert raw[:8]==b"\x93NUMPY\x01\x00"
offset=10+int.from_bytes(raw[8:10],"little")
spec=ast.literal_eval(raw[10:offset].decode("ascii").strip())
assert spec==dict(descr="<i8",fortran_order=False,shape=(90,84))
mask={divmod(i,84) for i,v in enumerate(struct.unpack("<7560q",raw[offset:])) if v>0}
assert len(mask)==197
env=dict(os.environ,TMPDIR=str(here/"tmp"),HOME=str(here/"tmp"),VC3D_CONFIG_DIR=str(here/"tmp"),OMP_NUM_THREADS="1")
reports={}
for name in sys.argv[2:]:
    output=Path(name).resolve()
    values=json.loads(subprocess.check_output([here/"bin/truth",truth,source/"fill.tifxyz",output],env=env,text=True).splitlines()[-1])
    assert len(values)==197 and {(y,x) for y,x,c,e in values}==mask
    groups={}
    for i,group in enumerate(["all","trusted","check","do_not_read"]):
        errors=[e for y,x,c,e in values if i==0 or c==i]
        groups[group]=dict(cells=len(errors),over_4=sum(e>4 for e in errors),over_8=sum(e>8 for e in errors),max_error_vx=max(errors,default=None))
    reports[output.name]=groups
print(json.dumps(reports,indent=2))
