"""Generate level-0 sampling locations without moving the meshes to match the CT."""
import numpy as np
def patches(original,off,on,center):
    r,c=center
    ys,xs=slice(r-9,r+10),slice(c-9,c+10)
    data=np.array([original,off,on])[:,ys,xs]
    assert data.shape==(3,19,19,3) and np.all(data>0)
    orig=data[0,9,9]
    x,y,z=np.rint(orig).astype(int)
    # Shared 361-pixel square centred on the rounded reference vertex.
    v,u=np.mgrid[-180:181,-180:181]
    xy=np.stack([x+u,y+v,z+np.zeros_like(u)],-1)
    # Use the same triangle diagonal for rendering and for the XY intersection.
    i,j=np.minimum((v+180)//20,17),np.minimum((u+180)//20,17)
    f,g=((v+180)/20-i)[...,None],((u+180)/20-j)[...,None]
    xyz=(data[:,i,j]*(1-np.maximum(f,g))+data[:,i+1,j+1]*np.minimum(f,g)
         +data[:,i+1,j]*np.maximum(f-g,0)+data[:,i,j+1]*np.maximum(g-f,0))
    assert np.allclose(xyz[:,::20,::20],data)
    return data,np.concatenate((xy[None],xyz),axis=0).astype('float32')
