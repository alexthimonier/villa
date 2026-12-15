"""Generate quantitative CT comparison figures from the sampled arrays."""
from pathlib import Path
import cv2 as cv
import numpy as np
def ink(h):
    return tuple(bytes.fromhex(h)[::-1])
navy,muted,rule=map(ink,['112D3E','456172','D8E3E9'])
swatches=list(map(ink,['83D5FF','FFAD58','38E4C1']))
def runs(mesh,z):
    for i,j in np.ndindex(18,18):
        a,b,c,d=mesh[i,j],mesh[i,j+1],mesh[i+1,j+1],mesh[i+1,j]
        for tri in ((a,b,c),(a,c,d)):
            pairs=[]
            for q,r in zip(tri,tri[1:]+tri[:1]):
                if (q[2] <= z) != (r[2] <= z):
                    pairs.append((q+(r-q)*((z-q[2])/(r[2]-q[2])))[:2])
            if len(pairs)==2:
                yield np.array(pairs)
def render(prefix,title,id_,low,high):
    protect=prefix.startswith('hold')
    grid=np.load(prefix+'.npy')
    x,y,z=np.rint(grid[0,9,9]).astype(int)
    raw=np.fromfile(prefix+'.f32',np.float32).reshape(4,361,361)
    assert np.isfinite(raw).all() and (raw>=0).all() and (raw<=255.001).all()
    if prefix=='w045':
        assert np.array_equal(grid[1],grid[2]) and np.array_equal(raw[2],raw[3])
    imgs=np.clip(np.rint((raw-low)*(255/(high-low))),0,255).astype('uint8')
    if protect:
        proof=np.load('protected.npz')
        pins=np.array([[7,9],[11,9],[9,7],[9,11]])
        distance=proof[prefix+'_distance']
        shift=np.linalg.norm((grid[:,pins[:,1],pins[:,0]]-grid[0,pins[:,1],pins[:,0]]),axis=-1)
        assert np.all(shift[2]==0)
        print(prefix,'pin movement',shift[1])
    dr,dc=np.gradient(grid[0],axis=(0,1))
    normal=np.cross(dr,dc)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    err=np.abs(((grid-grid[0])*normal).sum(-1))[:,3:16,3:16]
    shifts=np.linalg.norm(grid[2]-grid[1],axis=2)
    assert protect or (shifts>0).sum()==(shifts[3:16,3:16]>0).sum()
    if not protect: print(prefix,z,err.mean((1,2)),(err>8).sum((1,2)),(shifts>0).sum(),shifts.max())
    pad,space,w=48,24,448
    width=pad*2+w*3+2*space
    bg=np.full((1315,width,3),255,'uint8')
    def label(x,y,t,k=.68,col=navy,thick=1):
        assert cv.getTextSize(t,cv.FONT_HERSHEY_SIMPLEX,k,thick)[0][0]+x < width-15,t
        cv.putText(bg,t,(x,y),cv.FONT_HERSHEY_SIMPLEX,k,col,thick,cv.LINE_AA)
    label(pad,57,title,1.15,navy,3)
    label(pad,99,('Point correction   /   ' if protect else '13 x 13 hole   /   ')+'Scan '+id_+'   /   Level 0   /   m7   /   Seed 42   /   One thread',.76,muted,2)
    cv.line(bg,(pad,124),(width-pad,124),rule,2)
    captions=['Original trace','Free correction','Protected correction'] if protect else ['Original trace','Default Inpaint','Rim consensus']
    for k,(g,cap) in enumerate(zip(grid,captions)):
        left=pad+k*(w+space)
        label(left,165,cap,.86,navy,2)
        report='Trace before removing 169 cells' if not k else f'Mean {err[k].mean():.3f} vx   /   {(err[k]>8).sum()} above 8 vx'
        if protect: report=f'Target distance    {distance[k]:.3f} voxels'
        label(left,201,report,.655,muted,1)
        def panel(a): return cv.cvtColor(cv.resize(a,(w,w),interpolation=cv.INTER_LINEAR),cv.COLOR_GRAY2BGR)
        view=panel(imgs[k+1])
        bg[220:220+w,left:left+w]=view
        # Short ticks at the four corners mark outermost removed cell centres.
        if protect:
            for u,v in pins:
                p=np.rint((np.array([u,v])*20+.5)*w/361-.5).astype(int)
                cv.circle(view,p,8,(20,20,20),4,cv.LINE_AA)
                cv.circle(view,p,8,swatches[k],2,cv.LINE_AA)
        for u,v in ([] if protect else [(3,3),(3,15),(15,3),(15,15)]):
            p=np.rint((np.array([u,v])*20+.5)*w/361-.5).astype(int)
            sign=np.sign(p-w/2).astype(int)
            for vec in [[1,0],[0,1]]:
                end=p+sign*vec*13
                cv.line(view,p,end,(30,30,30),3,cv.LINE_AA)
                cv.line(view,p,end,swatches[k],2,cv.LINE_AA)
        bg[220:220+w,left:left+w]=view
        cross=panel(imgs[0])
        overlay=cross.copy()
        for line in runs(g,z):
            pts=np.rint(((line-[x,y]+180.5)*w/361-.5)*16).astype('int32')
            cv.line(overlay,*pts,swatches[k],2,cv.LINE_AA,4)
        bg[746:746+w,left:left+w]=cv.addWeighted(cross,.22,overlay,.78,0)
    label(pad,703,'Top    CT sampled on each mesh. Circles mark the same four grid indices after correcting for output padding.' if protect else 'Top    CT sampled on each mesh. Corners mark the removed patch. Errors use the original trace normal.',.71,muted,1)
    label(pad,735,f'XY     Same slice at z = {z}, centred on ({x}, {y}). Each coloured line intersects the mesh with the scan plane.',.71,muted,1)
    label(pad,1241,f'Largest movement at the four marked vertices    /    Free {shift[1].max():.3f} vx    /    Protected 0 vx' if protect else f'{(shifts>0).sum()} of 169 filled vertices moved relative to default. Largest displacement {shifts.max():.3f} voxels.',.77,navy,2)
    label(pad,1284,f'Vesuvius Challenge open data    /    361 x 361 CT voxels in XY    /    Intensity window {low} to {high}    /    No anatomical labels',.63,muted,1)
    assert cv.imwrite('section-'+prefix+'.png',bg)
for p,title,vol,lo,hi in [('hold800','PHerc. 800    /    Keep four vertices fixed','20250521135224',35,165),('hold139','PHerc. 139    /    Keep four vertices fixed','20250728140407',20,180),('ph800','PHerc. 800    /    Inpaint on a GrowPatch trace','20250521135224',35,165),('w045','PHerc. 139    /    Inpaint on w045','20250728140407',20,180),('w047','PHerc. 139    /    Inpaint on w047','20250728140407',20,180)]:
    render(p,title,vol,lo,hi)
