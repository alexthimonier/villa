"""Paired native exports, independently evaluated by vc-inpaint-trust v0.1.0."""
from pathlib import Path
import csv, json, os, sys, subprocess, hashlib
HERE=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError("Run without -O so validation is enabled")
DATA=Path(os.environ["INPAINT_DATA"]).resolve()
HELD=DATA/"vc-inpaint-trust-heldout-2026-12"
EX=DATA/"vc-inpaint-trust-example-PHerc0814"
BIN=HERE/"bin"
OUT=HERE/sys.argv[1]
if OUT.resolve().parent!=HERE: raise ValueError("use a new folder name in this directory")
OUT.mkdir()
TMP=HERE/"tmp"
TMP.mkdir(exist_ok=True)
env=dict(os.environ,TMPDIR=str(TMP),HOME=str(TMP),OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",VC3D_CONFIG_DIR=str(TMP))
def call(*args):
    p=subprocess.run(args,cwd=OUT,env=env,capture_output=True,text=True,timeout=90)
    if p.returncode:raise RuntimeError(f"{args} returned {p.returncode}: {p.stderr[-800:]}")
    return p.stdout
def probe(fill,original):return json.loads(call(BIN/"probe",fill,original).splitlines()[-1])
def meta(path):return json.loads((path/"meta.json").read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def tifs(path):return {p.name:sha(p) for p in path.glob("*.tif")}
def row(tag,source,scope):
    first=source/"punched.tifxyz"
    fill=source/"fill.tifxyz"
    truth=probe(fill,first)
    assert truth["plain"]==truth["original"]=="used",truth
    volume=meta(fill)["target_volume"].split("-")[0]
    scale="0.25" if "PHerc0009B" in tag else "1"
    if scope=="archive":
        reference=json.loads((fill/"second_opinion.json").read_text())
        assert truth["fingerprint"]==reference["fingerprint"],[truth,reference["fingerprint"]]
    result={}
    for version in ("base","fixed"):
        out=OUT/tag/version
        call(BIN/("save-"+version),first,fill,volume,scale,out)
        scored=probe(out/"scored",first)
        retained=probe(out/"retained",first)
        cleared=probe(out/"cleared",first)
        assert scored==retained
        assert tifs(out/"scored")==tifs(out/"retained")==tifs(out/"cleared")
        assert tifs(out/"punched")==tifs(out/"original")
        original=meta(out/"original")
        assert original==meta(out/"punched")
        assert meta(out/"scored")==meta(out/"retained")
        for stage,src in (("original",first),("scored",fill),("cleared",fill)):
            doc=meta(out/stage)
            run=meta(src)
            assert doc["name"]==run.get("name",src.stem)
            for key in ("max_gen","elapsed_time_s"):
                assert doc.get(key)==run.get(key),(tag,stage,key)
            assert doc["uuid"]==original["uuid"] and doc["coordinates"]==original["coordinates"]
            if src==fill:
                assert "inpaint_trust" not in doc and "vc_gsfs_params" not in doc
        assert "inpaint_support" not in meta(out/"cleared")
        assert "inpaint_support" not in meta(out/"original")
        assert cleared["plain"]==cleared["original"]=="unverified"
        assert scored["fingerprint"]==truth["fingerprint"]==cleared["fingerprint"]
        assert scored["added"]==truth["added"]
        assert scored["plain"]==scored["original"]==("used" if version=="fixed" else "unverified")
        if version=="fixed":assert scored==truth
        result[version]=scored["plain"]
    paired=tifs(OUT/tag/"fixed/scored")
    assert paired==tifs(OUT/tag/"base/scored")
    assert {**meta(OUT/tag/"base/scored"),'inpaint_support':meta(fill)['inpaint_support']}==meta(OUT/tag/"fixed/scored")
    return dict(case=tag,scope=scope,cells=truth["added"],before=result["base"],after=result["fixed"],cleared="unverified",retained="used",tiffs=len(paired),fingerprint=truth["fingerprint"]["hash"])
checks=0
for line in (HELD/"SHA256SUMS").read_text().splitlines():
    expected,rel=line.split("  ",1)
    if any(x in rel for x in ("fill.tifxyz","punched.tifxyz","MANIFEST.tsv")):
        path=(HELD/rel).resolve()
        assert path.is_relative_to(HELD) and sha(path)==expected,rel
        checks+=1
assert checks==569
for line in (HERE/"example.sha256").read_text().splitlines():
    expected,rel=line.split("  ",1)
    assert sha(EX/rel)==expected,rel
print(checks,"package checks passed",flush=True)
cases=[]
for r in csv.DictReader((HELD/"MANIFEST.tsv").open(),delimiter="\t"):
    if r["status"]=="NO_HOLES":continue
    assert r['status']=='ok'
    key="/".join([r["set"],r["scroll"],r["segment"]])
    cases.append((key.replace("/","-"),HELD/"data"/key,"archive"))
assert len(cases)==28
cases.append(("example-PHerc0814-20250925161630",EX,"example"))
rows=[]
for item in cases:
    record=row(*item)
    print(record,flush=True)
    rows.append(record)
    with (OUT/"paired.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=record,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
for data in [rows[:-1],rows]:
    print(len(data),"pairs",sum(r["cells"] for r in data),"fill positions",sum(r["tiffs"] for r in data),"identical TIFF pairs",flush=True)
