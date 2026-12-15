"""Recompute the target distances, 3D pin motion and local normal counts."""
import numpy as np
def dot(u,v):
    return np.einsum('ij,ij->i',u,v)


def distance(mesh, target):
    pts = np.asarray(mesh,dtype=np.float64)
    def triangles(*verts):
        t = np.stack(verts,axis=2).reshape(-1,3,3)
        ok = np.isfinite(t).all(axis=(1,2)) & (t!=-1).all(axis=(1,2)) & (t[:,:,2]>0).all(axis=1)
        return t[ok]
    a,b,c,d=pts[:-1,:-1], pts[:-1,1:], pts[1:,1:], pts[1:,:-1]
    t = np.concatenate((triangles(a,b,c), triangles(a,c,d)))
    a,b,c = t.transpose(1,0,2)
    # Plane projection inside each triangle, then clipped projections to edges.
    u,v,w=b-a,c-a,target-a
    n=np.cross(u,v)
    norm2=dot(n,n)
    i,j = dot(np.cross(w,v),n), dot(np.cross(u,w),n)
    inside = (i>=0) & (j>=0) & (i+j<=norm2) & (norm2>0)
    choices=[(np.abs(dot(w,n)[inside]) / np.sqrt(norm2[inside])).min(initial=np.inf)]
    for p,q in ((a,b),(b,c),(c,a)):
        u,v=q-p,target-p
        norm2=dot(u,u)
        coef=np.divide(dot(u,v),norm2,out=np.zeros_like(norm2),where=norm2>0).clip(0,1)
        choices.append(np.linalg.norm(v-u*coef[:,None],axis=1).min())
    return float(min(choices))

with np.load('protected.npz',allow_pickle=False) as p:
    for key in ['hold139','hold800']:
        m=p[key].astype(float)
        distances=[distance(g,p[key+'_target']) for g in m]
        np.testing.assert_allclose(distances,p[key+'_distance'],rtol=0,atol=1.e-9)
        pins=m[:,[9,9,7,11],[7,11,9,9]]
        drift=np.linalg.norm(pins-pins[0],axis=2)
        assert not drift[2].any()
        print(key,'target distances',np.round(distances,6),'max 3D pin drift',drift.max(axis=1))
for key in ['hold800','hold139','ph800','w045','w047']:
    m=np.load(key+'.npy',allow_pickle=False)
    a,b,c,d=m[:,:-1,:-1],m[:,:-1,1:],m[:,1:,1:],m[:,1:,:-1]
    n1,n2=np.cross(b-a,c-a),np.cross(c-a,d-a)
    assert np.all(np.linalg.norm(n1,axis=-1)>0) and np.all(np.linalg.norm(n2,axis=-1)>0)
    opposed=(n1*n2).sum(axis=-1)<0
    print(key,'quads with opposing triangle normals',opposed.sum(axis=(1,2)))
