"""Replay a complete public case with and without --original. No network unless --s3."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
if not __debug__: raise RuntimeError("Run without -O")
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("paired",type=Path,help="paired export directory")
p.add_argument("data",type=Path,help="parent of the extracted public archives")
p.add_argument("out",type=Path,help="fresh output directory")
p.add_argument("--s3",action="store_true",help="Run the tool on the two published S3 volumes")
p.add_argument("--local",type=Path,nargs=2,metavar=("PRED","CT"),help="Complete local volumes only")
args=p.parse_args()
assert not (args.s3 and args.local)
here=Path(__file__).resolve().parent
def read(f):return json.loads(f.read_text())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
choices=[]
for path in (args.data.resolve()/"vc-inpaint-trust-heldout-2026-12"/"data").glob("*/*/*/fill.tifxyz/second_opinion.json"):
    ref=read(path)
    if ref["alignment"]>=0.5 and ref["drift"]["checked_cells"]==ref["filled_cells"]:
        choices.append((ref["filled_cells"],ref["fingerprint"]["rows"]*ref["fingerprint"]["cols"],path))
n,grid,path=min(choices)
ref=read(path)
tag="-".join(path.parts[-5:-2])
assert tag=="runs-PHerc0800-20251028220955"
root=args.paired.resolve()/tag
print("Smallest aligned complete case:",tag,n,grid,ref["alignment"],flush=True)
for version in ("base","fixed"):
    f=root/version/"scored"
    for channel in ("x","y","z","inpaint_support"):
        assert sha(f/(channel+".tif"))==sha(root/"fixed/scored"/(channel+".tif"))
    assert ("inpaint_support" in read(f/"meta.json"))==(version=="fixed")
pred="s3://vesuvius-challenge-open-data/PHerc0800/representations/predictions/surfaces/20250521135224-surface-20260413222639-surface-m7-L0-th0.2.zarr"
ct="s3://vesuvius-challenge-open-data/PHerc0800/volumes/20250521135224-8.640um-1.2m-116keV-masked.zarr"
assert pred==ref["prediction"] and ct==ref["drift"]["ct"]
if args.local:
    pred,ct=(v.resolve(strict=True) for v in args.local)
    assert pred.is_dir() and ct.is_dir()
if not (args.s3 or args.local):
    print("Preflight only. Use --s3 or --local PRED CT for a full replay.")
    raise SystemExit(0)
out=args.out.resolve()
out.mkdir()
tmp=out/"tmp"
tmp.mkdir()
env=dict(os.environ,TMPDIR=str(tmp),HOME=str(tmp),VC3D_CONFIG_DIR=str(tmp),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
reports={}
files=["inpaint_"+s+".tif" for s in ("trust","risk","drift","drift_status")]
for name,version,original in [("before","base",False),("after","fixed",False),("after-original","fixed",True),("before-original","base",True)]:
    folder=out/name
    cmd=[here/"bin/vc_inpaint_second_opinion",root/version/"scored","--prediction",pred,"--ct",ct,"--out",folder]
    if original:cmd.extend(["--original",root/version/"punched"])
    print(name,flush=True)
    job=subprocess.run(cmd,cwd=out,env=env,capture_output=True,text=True,timeout=600)
    log=job.stdout+job.stderr
    (out/(name+".log")).write_text(log)
    print(log[-1200:],flush=True)
    if name=="before":
        assert job.returncode and "tracer support flags unverified" in log and "pass --original" in log and not folder.exists(),log[-500:]
        reports[name]={"exit":job.returncode,"status":"refused_unverified"}
        continue
    assert job.returncode==0
    d=read(folder/"second_opinion.json")
    assert d["fingerprint"]==ref["fingerprint"] and d["filled_cells"]==n
    status=d["tracer_support"]["status"]
    assert status==("used" if version=="fixed" else "unverified")
    stats={k:d[k] for k in ("alignment","trusted","check","do_not_read","filled_cells")}
    rasters={f:sha(folder/f)==sha(path.parent/f) for f in files}
    reports[name]=dict(stats,status=status,drift_checked=d["drift"]["checked_cells"],archive_TIFF_bytes_match=rasters)
    print(reports[name],flush=True)
    (out/"results.json").write_text(json.dumps(reports,indent=2)+"\n")
    assert d["alignment"]>=.5 and d["drift"]["checked_cells"]==n
for name in ("after","after-original"):
    assert all(reports[name][k]==ref[k] for k in ("alignment","trusted","check","do_not_read"))
assert all(sha(out/"after"/f)==sha(out/"after-original"/f) for f in files)
print("Matched published counts. Fixed outputs with and without --original have identical TIFFs.")
