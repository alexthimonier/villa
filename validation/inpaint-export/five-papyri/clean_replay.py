"""Reproduce the held-out support checks using input channels only."""
import argparse, csv, hashlib, json, os, shutil, subprocess
from pathlib import Path

channels=['x','y','z','mask','generations','growth_exclusions','inpaint_support']
rasters=['inpaint_'+k+'.tif' for k in ('risk','trust','drift','drift_status')]
expected=['runs-PHerc0009B-20250919131642','runs-PHerc0139-20260302000001',
          'runs-PHerc0800-20251028220955','runs-PHerc1447-20250702235910',
          'runs-PHerc1447-20260928183143']


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_text())


def choose(root):
    aligned, controls={},[]
    reports=list((root/'data').glob('*/*/*/fill.tifxyz/second_opinion.json'))
    assert len(reports)==28
    for report in reports:
        d=read(report)
        if d['alignment'] < .5:
            controls.append(report)
        elif d['filled_cells']==d['drift']['checked_cells']:
            aligned.setdefault(report.parts[-4],[]).append((d['filled_cells'],
                d['fingerprint']['rows']*d['fingerprint']['cols'],report))
    return sorted([min(cases)[2] for cases in aligned.values()]+controls)


def prepare(src, dest, tag):
    meta=[]
    for version in ('base','fixed'):
        folder=src/tag/version/'scored'
        clean=dest/(version+'.tifxyz')
        clean.mkdir()
        assert {file.name for file in folder.glob('*.tif')}==set([k+'.tif' for k in channels]+rasters)
        for key in ['meta.json']+[k+'.tif' for k in channels]:
            shutil.copyfile(folder/key,clean/key)
            assert sha(folder/key)==sha(clean/key)
        meta.append(read(clean/'meta.json'))
    assert 'inpaint_support' not in meta[0] and meta[1].pop('inpaint_support')['status']=='scored'
    assert meta[0]==meta[1]
    for k in channels:
        assert sha(dest/'base.tifxyz'/(k+'.tif'))==sha(dest/'fixed.tifxyz'/(k+'.tif'))


def run(cli,folder,ref,variant):
    dest=folder/(variant+'-out')
    src=folder/(variant+'.tifxyz')
    assert set(p.name for p in src.iterdir())=={'meta.json',*[k+'.tif' for k in channels]}
    log=folder/(variant+'.log')
    pred,ct=ref['prediction'],ref['drift']['ct']
    for uri in (pred,ct):
        assert uri.startswith('s3://vesuvius-challenge-open-data/'+folder.name.split('-')[1]+'/')
    cmd=[cli,src,'--prediction',pred,'--ct',ct,'--out',dest]
    temp=folder/'tmp'
    temp.mkdir(exist_ok=True)
    env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',HOME=str(temp),
             TMPDIR=str(temp),VC3D_CONFIG_DIR=str(temp))
    before={f.name:sha(f) for f in src.iterdir()}
    with log.open('x') as out:
        p=subprocess.run(cmd,cwd=folder,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=900)
    assert before=={f.name:sha(f) for f in src.iterdir()}
    if variant=='base':
        note=log.read_text()
        assert p.returncode!=0 and 'tracer support flags unverified' in note and 'pass --original' in note and not dest.exists(),note[-600:]
    else:
        assert p.returncode==0,log.read_text()[-600:]


def verify(folder,ref,report):
    result=folder/'fixed-out'
    base=(folder/'base.log').read_text()
    assert 'tracer support flags unverified' in base and 'pass --original' in base
    assert not (folder/'base-out').exists()
    actual=read(result/'second_opinion.json')
    assert actual['tracer_support']['status']=='used'
    values={f:{'expected':sha(report.parent/f),'actual':sha(result/f)} for f in rasters}
    fields=['filled_cells','alignment','trusted','check','do_not_read','fingerprint','prediction']
    same=all(actual[k]==ref[k] for k in fields)
    drift=actual['drift']['checked_cells']==ref['drift']['checked_cells']
    row=dict(case=folder.name,base='refused',fixed='used',**{k:actual[k] for k in fields[:5]},
             drift_checked=actual['drift']['checked_cells'],report_matches=same and drift,
             identical=sum(v['expected']==v['actual'] for v in values.values()),
             input_bytes=sum(f.stat().st_size for f in (folder/'fixed.tifxyz').iterdir()))
    print(row,flush=True)
    return row,values


def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('heldout',type=Path)
    p.add_argument('paired',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--execute',type=Path,help='Path to vc_inpaint_second_opinion, reads public S3 volumes')
    p.add_argument('--check',action='store_true',help='Recheck an existing output without network access')
    a=p.parse_args()
    assert not (a.execute and a.check)
    h=a.heldout.resolve(strict=True)
    paired=a.paired.resolve(strict=True)
    out=a.out.resolve()
    reports=choose(h)
    tags=['-'.join(r.parts[-5:-2]) for r in reports]
    assert tags==expected,tags
    sums={str((h/rel).resolve()):value for value,rel in (line.split('  ',1) for line in (h/'SHA256SUMS').read_text().splitlines())}
    if not a.check:out.mkdir()
    rows=[];hashes={}
    for tag,report in zip(tags,reports):
        print(tag,flush=True)
        for path in [report,*[report.parent/k for k in rasters]]:
            assert sha(path)==sums[str(path)]
        ref=read(report)
        project=out/tag
        if not a.check:
            project.mkdir()
            prepare(paired,project,tag)
        for version in ('base','fixed'):
            src=project/(version+'.tifxyz')
            assert {f.name for f in src.iterdir()}=={'meta.json',*[k+'.tif' for k in channels]}
            for f in src.iterdir():assert sha(f)==sha(paired/tag/version/'scored'/f.name)
        if a.execute:
            cli=a.execute.resolve(strict=True)
            for version in ('base','fixed'):run(cli,project,ref,version)
        if a.execute or a.check:
            row,hashes[tag]=verify(project,ref,report)
            rows.append(row)
    if not rows:return
    if a.check:
        with (out/'results.csv').open() as stream:
            assert list(csv.DictReader(stream))==[{k:str(v) for k,v in row.items()} for row in rows]
        assert read(out/'output-hashes.json')==hashes
    else:
        with (out/'results.csv').open('x') as stream:
            w=csv.DictWriter(stream,fieldnames=rows[0],lineterminator='\n')
            w.writeheader();w.writerows(rows)
        (out/'output-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    assert all(r['report_matches'] and r['identical']==4 for r in rows)
    print(sum(r['filled_cells'] for r in rows),'cells on',len(rows),'exports')

if __name__=='__main__':main()
