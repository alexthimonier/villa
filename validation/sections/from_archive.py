"""Reconstruct all three sets of scan coordinates from published validation arrays."""
import io
import zipfile
import numpy as np
from inputs import patches

def save(key,ref,off,on,k):
    grid,coords=patches(ref.astype(float),off.astype(float),on.astype(float),(k,k))
    coords.tofile(key+'.xyz')
    np.save(key+'.npy',grid)

with zipfile.ZipFile("PHerc0139-validation.zip") as z:
    def arrays(name):
        return np.load(io.BytesIO(z.read("PHerc0139-validation/"+name+".npz")),allow_pickle=False)
    m=arrays('PHerc0800')
    before,after=m['trace'].copy(),m['trace'].copy()
    mask=m['punch3'].astype(bool)
    assert mask.sum()==169 and mask[12:25,12:25].all()
    before[mask]=m['off3']
    after[mask]=m['on3']
    save('ph800',m['trace'],before,after,18)
    m=arrays('evidence')
    for prefix in ['w045','w047']:
        save(prefix,m[prefix],m[prefix+'-13-off'],m[prefix+'-13-on'],15)

with np.load('protected.npz',allow_pickle=False) as p:
    for prefix in ['hold139','hold800']:
        save(prefix,*p[prefix],9)
