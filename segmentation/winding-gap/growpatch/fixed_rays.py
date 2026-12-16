"""Measure reference coverage away from the starting fragment, on identical rays."""
from pathlib import Path
import numpy as np
import ctypes as ct
import sys
lib=ct.CDLL(str(Path(__file__).with_name('longrays'+('.dylib' if sys.platform=='darwin' else '.so'))))
lib.intersect.argtypes=[ct.c_int,ct.c_int,ct.c_void_p,ct.c_int,ct.c_void_p,ct.c_void_p,ct.c_void_p]
lib.intersect.restype=ct.c_int

def project(grid, origins, dirs):
    points=np.ascontiguousarray(origins,dtype='f8')
    normals=np.ascontiguousarray(dirs,dtype='f8')
    xyz=np.ascontiguousarray(grid,dtype='f8')
    h=np.zeros((len(points),2,5),'f8')
    out=lib.intersect(*xyz.shape[:2],xyz.ctypes.data,len(points),points.ctypes.data,normals.ctypes.data,h.ctypes.data)
    if out<0:raise ValueError('coordinates out of range')
    ok=(h[:,:,4]==1).all(1)&(h[:,:,1]>.8).all(1)&(abs(h[:,0,0]-h[:,1,0])<=2.)
    return np.where(ok,h[:,:,0].mean(1),np.nan)

def fixed(tag,patches,target,v,n,width,central):
    t=project(target,v,n)
    good=(t>0)&(t<width)
    d={k:project(g,v,n) for k,g in patches.items()}
    result=[]
    for group,source in [('all',np.ones(len(t),bool)),('outer',~central)]:
        eligible=source&good
        shared=eligible&np.logical_and.reduce([np.isfinite(u) for u in d.values()])
        for name,u in d.items():
            present=eligible&np.isfinite(u)
            e=abs(u-t)
            hit=present&(e<=3)
            outside=hit&((u<=0)|(u>=width))
            nearer_end=hit&(np.minimum(abs(u),abs(u-width))<e)
            result.append(dict(site=tag,arm=name,group=group,origins=100 if group=='all' else 84,guide_eligible=int(source.sum()),scorable=int(eligible.sum()),hits=int(present.sum()),within3=int(((e<=3)&present).sum()),over8=int(((e>8)&present).sum()),shared=int(shared.sum()),sum_shared=float(e[shared].sum()),above8_shared=int(((e>8)&shared).sum()),
                               hit3_outside=int(outside.sum()),hit3_closer_endpoint=int(nearer_end.sum())))
    return result
