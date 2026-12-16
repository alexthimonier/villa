"""Check an exported Inpaint revision, optionally running the public CLI on S3."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
CASES=('800','9B','139','1447','1447-low','814')
KEYS=('filled_cells','alignment','trusted','check','do_not_read')


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def need(cond,message):
    if not cond:
        raise ValueError(message)


def preflight(key):
    folder=ROOT/'cases'/key
    info=json.loads((folder/'case.json').read_text())
    for line in (folder/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ',1)
        file=folder/name
        need(file.resolve().is_relative_to(folder) and sha(file)==h, 'Input mismatch: '+name)
    surface=folder/'fixed.tifxyz'
    inputs={'x.tif','y.tif','z.tif','generations.tif','meta.json','inpaint_support.tif'}
    if key!='814':
        inputs.update(['mask.tif','growth_exclusions.tif'])
    need({p.name for p in surface.iterdir()}==inputs,'Unexpected channel or missing input')
    native=json.loads((surface/'meta.json').read_text())
    support=native.pop('inpaint_support')
    need(native==json.loads((folder/'base-meta.json').read_text()),'Unexpected changes in native metadata')
    if key=='814':
        need('status' not in support,'The legacy worked example has no status key')
    else:
        need(support['status']=='scored','Expected a scored summary')
    n=sum(support[k+'_cells'] for k in ('supported','weak','unsupported'))
    need(n==support['filled_cells']==info['filled_cells'],'Wrong summary')
    uri='s3://vesuvius-challenge-open-data/'+info['scroll']+'/'
    need(all(info[k].startswith(uri) for k in ('prediction','ct')),'Unexpected S3 location')
    print(key,info['segment'],info['filled_cells'],'filled cells,',len(inputs)-1,'input TIFFs, zero output TIFFs')
    return info,surface


def compare(info,result):
    doc=json.loads((result/'second_opinion.json').read_text())
    need(doc['tracer_support']['status']=='used','Support channel was not used')
    for key in KEYS:
        need(doc[key]==info[key],f"Different {key}: {doc[key]} vs {info[key]}")
    need(doc['drift']['checked_cells']==info['drift_checked'],'Different drift coverage')
    need(doc['prediction']==info['prediction'] and doc['drift']['ct']==info['ct'],'Different inputs')
    if 'fingerprint' in info:
        need(doc['fingerprint']==info['fingerprint'],'Different scored geometry')
    changed=[name for name,h in info['outputs'].items() if sha(result/name)!=h]
    need(not changed,'Different byte hashes: '+', '.join(changed))
    print('Four output SHA-256 digests match.',doc['trusted'],'trusted,',doc['check'],
          'check,',doc['do_not_read'],'do not read.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=CASES+('all',))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--run',type=Path,metavar='NEW_DIRECTORY',help='Read the public volumes via the CLI')
    mode.add_argument('--check',type=Path,metavar='OUTPUT',help='Read existing CLI outputs offline')
    parser.add_argument('--cli',default='vc_inpaint_second_opinion')
    args=parser.parse_args()
    if args.case=='all' and (args.run or args.check):
        parser.error('Choose one case for a full replay')
    if args.case=='all':
        for key in CASES:
            preflight(key)
        return
    info,surface=preflight(args.case)
    if args.check:
        compare(info,args.check)
    if not args.run:
        return
    cli=shutil.which(args.cli)
    need(cli is not None,'Install the public CLI or provide --cli PATH')
    destination=args.run.resolve()
    destination.mkdir()
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        base=Path(tmp)/'base.tifxyz'
        shutil.copytree(surface,base)
        shutil.copyfile(surface.parent/'base-meta.json',base/'meta.json')
        env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
        for src,tag in [(base,'before'),(surface,'after')]:
            out=destination/tag
            cmd=[str(Path(cli).resolve()),src,'--prediction',info['prediction'],'--ct',info['ct'],'--out',out]
            log=destination/(tag+'.log')
            with log.open('x') as stream:
                job=subprocess.run(cmd,cwd=destination,env=env,stdout=stream,stderr=subprocess.STDOUT)
            if tag=='before':
                text=log.read_text()
                need(job.returncode and 'tracer support flags unverified' in text and 'pass --original' in text and not out.exists(),
                     'Base behavior changed. Inspect before.log')
                print('Base export refused without the original trace.')
            else:
                need(job.returncode==0,'Check after.log')
                compare(info,out)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError) as err:
        print(str(err),file=sys.stderr)
        raise SystemExit(1)
