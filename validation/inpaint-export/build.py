"""Rebuild paired native export objects and the upstream consumer. No Git operations."""
from pathlib import Path
import hashlib, json, os, shlex, subprocess

HERE=Path(__file__).resolve().parent
BUILD=Path(os.environ["VILLA_BUILD"]).resolve(strict=True)
UPSTREAM=Path(os.environ["TRUST_SRC"]).resolve(strict=True)
BIN=HERE/"bin"
BIN.mkdir(exist_ok=True)
TMP=HERE/"tmp"
TMP.mkdir(exist_ok=True)
env=dict(os.environ,TMPDIR=str(TMP),HOME=str(TMP),CLANG_MODULE_CACHE_PATH=str(TMP/"module"))
for line in (HERE/"sources.sha").read_text().splitlines():
    blob, filename=line.split("  ",1)
    raw=(UPSTREAM/filename).read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
    if actual!=blob:
        raise ValueError(f"{filename} {actual} != {blob}")
for rel,d in json.loads((HERE/"delta.json").read_text()).items():
    raw=(HERE/"base"/rel).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=d["base"]: raise ValueError("base "+rel)
    lines=raw.decode().splitlines(True)
    for pos, additions in reversed(d["insert"]): lines[pos:pos]=additions
    result="".join(lines).encode()
    if hashlib.sha256(result).hexdigest()!=d["fixed"]: raise ValueError("fixed "+rel)
    path=TMP/"fixed"/rel
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(result)
print("Verified upstream blobs and all eight exporter source hashes",flush=True)
cache={s.split(":",1)[0]:s.split("=",1)[1] for s in (BUILD/"CMakeCache.txt").read_text().splitlines() if "=" in s and not s.startswith(("#","//"))}
t1,t2="test_inpaint_surface","test_json_boundaries"
commands={t:subprocess.check_output(["ninja","-t","commands",t],cwd=BUILD,text=True,env=env).splitlines() for t in (t1,t2)}
def flags(target,anchor):
    command=shlex.split(next(s for s in commands[target] if anchor+".cpp.o -c" in s))
    return command[:command.index("-MD")]
def linker(target):
    raw=shlex.split(commands[target][-1])
    if raw[:2]==[":","&&"]: raw=raw[2:]
    if "&&" in raw: raw=raw[:raw.index("&&")]
    return raw
def run(args):subprocess.run(args,cwd=BUILD,env=env,check=True)
def object_file(src,target=t1,anchor=t1,extra=(),subdir=None):
    target_dir=BIN/subdir if subdir else BIN
    target_dir.mkdir(exist_ok=True)
    obj=target_dir/(src.name+".o")
    print("Compiling",subdir or "",src.name,flush=True)
    cc,*opts=flags(target,anchor)
    run([cc,*extra,*opts,"-c",src,"-o",obj])
    return obj
def link(target,objects,name,extra=()):
    args=linker(target)
    head=args[:next(i for i,s in enumerate(args) if s.endswith(".o"))]
    tail=args[args.index("-o")+2:]
    run([*head,*objects,"-o",BIN/name,*tail,*extra])
    print("Linked",name,flush=True)
opencv=os.environ.get("OPENCV_INCLUDE") or next(s for s in flags(t1,t1) if s.endswith("/opencv4"))
imgcodecs=os.environ.get("OPENCV_IMGCODECS") or next(s.replace("libopencv_core.","libopencv_imgcodecs.") for s in linker(t1) if Path(s).name.startswith("libopencv_core."))
eigen=Path(os.environ["EIGEN_INCLUDE"]) if "EIGEN_INCLUDE" in os.environ else Path(cache["Eigen3_DIR"]).parents[2]/"include/eigen3"
for p in (eigen/"Eigen/Core",Path(imgcodecs),Path(opencv)/"opencv2/core.hpp"):
    if not p.is_file():raise FileNotFoundError(p)
# Explicit .o files precede the Villa static archives so both variants use
# the selected definitions, with no modification of the user's build.
save=object_file(HERE/"save.cpp",t2,t2,["-I"+opencv])
for subdir,tree in (("base",HERE/"base"),("fixed",TMP/"fixed")):
    pair=[object_file(tree/rel,t2,Path(rel).stem,["-I"+str(tree/"include")],subdir) for rel in ("src/SurfaceCreate.cpp","src/geometry/SourceMetadata.cpp")]
    link(t2,[save,*pair],"save-"+subdir)
inc=["-I"+str(UPSTREAM/"src/include"),"-I"+str(eigen)]
lib=[object_file(UPSTREAM/"src/lib"/(s+".cpp"),extra=inc) for s in ("InpaintSecondOpinion","InpaintSecondOpinionOutput")]
for src in (UPSTREAM/"src/apps/vc_inpaint_second_opinion.cpp",UPSTREAM/"tests/test_inpaint_second_opinion.cpp",HERE/"probe.cpp",HERE/"rasters.cpp",HERE/"truth.cpp"):
    link(t1,[*lib,object_file(src,extra=inc)],src.stem,[imgcodecs])
