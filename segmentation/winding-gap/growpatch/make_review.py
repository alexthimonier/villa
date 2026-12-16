"""Build a local, self-contained blinded review of the two patch initializers."""
import argparse, base64, json, csv, hashlib, re
from pathlib import Path
import numpy as np
import cv2 as cv
from grow import root, arms, cases, read
from scan import radius, deltas
from starts import pair


def encoded(a):
    assert a.dtype==np.uint8
    ok,png=cv.imencode('.png',a,[cv.IMWRITE_PNG_COMPRESSION,6])
    assert ok and np.array_equal(cv.imdecode(png,cv.IMREAD_UNCHANGED),a)
    return 'data:image/png;base64,'+base64.b64encode(png.tobytes()).decode()


def intersections(grid, xyz, level):
    # Split complete quads along the upper-left to lower-right diagonal.
    q=np.stack((grid[:-1,:-1],grid[:-1,1:],grid[1:,1:],grid[1:,:-1]),axis=2).reshape(-1,4,3).astype('f8')
    keep=(q>=0).all((1,2)) & (q[:,:,2].min(1)<=level) & (q[:,:,2].max(1)>level)
    q=q[keep]
    a=q[:,((0,1,2),(0,2,3)),:].reshape(-1,3,3)
    b=np.roll(a,-1,axis=1)
    crossing=(a[:,:,2]<=level)!=(b[:,:,2]<=level)
    assert np.isin(crossing.sum(1),[0,2]).all()
    lo=a[crossing];hi=b[crossing]
    xy=lo[:,:2]+(hi-lo)[:,:2]*((level-lo[:,2])/(hi[:,2]-lo[:,2]))[:,None]
    segs=(xy-xyz[:2]+radius+.5).reshape(-1,2,2)
    assert np.isfinite(segs).all()
    close=(segs.max(1)>=0).all(1)&(segs.min(1)<=2*radius+1).all(1)
    return np.round(segs[close].reshape(-1,4),2).tolist()


def build(case, reverse):
    site=case['tag']
    path=root/'review'/(site+'.npz')
    d=np.load(path)
    xyz=d['xyz']
    assert np.array_equal(d['offsets'],deltas)
    assert d['cuts'].shape==(5,311,311) and d['surfaces'].shape==(4,260,260)
    assert d['models'].shape==(4,14,14,3)
    records=[]
    for arm,j in zip(arms,range(len(arms))):
        geom=d['models'][j]
        curves=[intersections(geom,xyz,xyz[-1]+k) for k in deltas]
        records.append(dict(name=arm,texture=encoded(d['surfaces'][j]),curves=curves))
    # No held-out input or automatic score in this inspection file.
    return dict(id=site,xyz=xyz.tolist(),z=deltas,views=records,order=([3,2] if reverse else [2,3]),
                cuts=[encoded(i) for i in d['cuts']])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    rng=np.random.Generator(np.random.PCG64(20261216))
    order=rng.permutation(len(cases))
    swaps=rng.permutation([0,1]*10)
    data=[]
    for idx,rev in zip(order,swaps):
        case=cases[idx]
        if args.preview and not (root/'review'/(case['tag']+'.npz')).exists(): continue
        data.append(build(case,rev))
    if not data or (not args.preview and len(data)!=20):
        raise SystemExit('Missing complete sites')
    layout=(root/'review-template.html').read_text()
    assert layout.count('/*DATA*/null')==1
    raw=json.dumps(data,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    digest=hashlib.sha256(raw.encode()).hexdigest()
    result=layout.replace('/*DATA*/null',raw).replace('DATA_DIGEST',digest)
    path=root/('apercu/revue.html' if args.preview else 'revue-pherc139.html')
    path.parent.mkdir(exist_ok=True)
    path.write_text(result)
    print(path,len(data),digest,path.stat().st_size,sum(not v['curves'][2] for d in data for v in d['views']))
if __name__=='__main__':main()
