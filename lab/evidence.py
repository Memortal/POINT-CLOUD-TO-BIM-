import numpy as np
import shapely as s
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
from scipy.signal import find_peaks

def wall(p,n,a,b,base,h,interior):
    u=np.subtract(b,a)
    L=np.linalg.norm(u)
    u=u/L
    v=np.array([-u[1],u[0]])
    xy=p[:,:2]-a
    t=xy@u
    d=xy@v
    z=p[:,2]-base
    near=(t>=0)&(t<L)&(abs(d)<.29)&(z>.09)&(z<h-.09)
    good=near&(abs(n[:,:2]@v)>.88)
    hist,edges=np.histogram(d[good],bins=np.linspace(-.3,.3,61))
    peaks=find_peaks(np.convolve(hist,[1,2,1],mode='same'),distance=7,prominence=max(12,L*6))[0]
    faces=[]
    for i in peaks:
        x=edges[i]+.005
        m=good&(abs(d-x)<.035)
        cov=(np.histogram2d(t[m],z[m],bins=(max(2,round(L/.25)),6),range=((0,L),(0,h)))[0]>0).mean()
        if cov>.32:faces.append((cov,x))
    pairs=[(c+C,abs(x-y)) for c,x in faces for C,y in faces if x<0<y and .07<y-x<.35 and abs(x+y)<.11]
    width=round(max(pairs)[1],2) if pairs else (.12 if interior else .2)
    sample=np.linspace(0,L,int(L/.05)+2)
    delta=cKDTree(t[good,None]).query(sample[:,None])[0] if good.any() else np.full_like(sample,np.inf)
    support=(delta<.08).mean()
    info=dict(length=L,thickness=width,method='paired peaks' if pairs else 'assumed width',
              points=int(good.sum()),confidence=support,faces=[round(x,3) for c,x in faces],
              deviation=np.median(abs(abs(d[good])-width/2)) if good.any() else None)
    # Wall elevation occupancy including nonplanar returns to penalize occlusion.
    m=near&(abs(d)<max(.16,width/2+.06))
    N=max(1,round(L/.1))
    occ=np.histogram2d(t[m],z[m],bins=(N,round(h/.1)),range=((0,L),(0,h)))[0]>0
    candidates=[]
    for i in range(2,N-7):
        for j in range(i+6,min(i+18,N-1)):
            for kind,low in [('Door',1),('Window',8)]:
                for high in (19,21,23):
                    if high+2>occ.shape[1]:continue
                    void=occ[i:j,low:high].mean()
                    sides=min(occ[i-2:i,low:high].mean(),occ[j:j+2,low:high].mean())
                    lintel=occ[i:j,high:high+3].mean()
                    sill=occ[i:j,low-3:low].mean() if low>1 else 1.
                    score=(1-void)*min(sides,lintel,sill)
                    if void<.27 and score>.32:
                        candidates.append((score,i,j,kind,low,high,void))
    used=set()
    result=[]
    for score,i,j,kind,low,high,void in sorted(candidates,reverse=True):
        if used.intersection(range(i,j)):continue
        used.update(range(i-1,j+1))
        result.append(dict(category=kind,offset=(i+j)*L/(2*N),width=(j-i)*L/N,
            sill=0 if low==1 else low*h/occ.shape[1],head=high*h/occ.shape[1],
            confidence=score,occupancy=void,position=(a+u*(i+j)*L/(2*N)).tolist(),direction=u.tolist()))
    return info,result

def clusters(p,poly,z,h):
    mask=s.contains_xy(poly.buffer(-.13),*p[:,:2].T)&(p[:,2]>z+.12)&(p[:,2]<z+h-.12)
    q=p[mask]
    if len(q)<30:return
    tree=cKDTree(q)
    num,lab=connected_components(tree.sparse_distance_matrix(tree,.115,output_type='coo_matrix'),directed=False)
    for i in np.flatnonzero(np.bincount(lab)>=45):
        obj=q[lab==i]
        low=obj.min(0)
        high=obj.max(0)
        size=high-low
        center=obj.mean(0)
        _,axes=np.linalg.eigh(np.cov(obj.T))
        local=(obj-center)@axes
        extent=np.ptp(local,axis=0)
        length=extent[-1]
        if length<.23:continue
        radius=np.linalg.norm(local[:,:2],axis=1)
        error=np.std(radius)/max(.001,radius.mean())
        kind='Cluster'
        if size[2]>.78*h and max(size[:2])<.8 and min(size[:2])>.12:
            kind='Column'
        elif length>max(.8,5*extent[1]) and extent[1]<.45:
            if error<.25 and extent[0]>.6*extent[1]:kind='Pipe'
            elif low[2]>z+.68*h:kind='Beam / duct'
        yield dict(category=kind,points=len(obj),min=low.tolist(),max=high.tolist(),size=size.tolist(),
                   axis=axes[:,-1].tolist(),profileCV=error,center=center.tolist(),extent=extent.tolist(),
                   endpoints=[(center+axes[:,-1]*k).tolist() for k in (local[:,2].min(),local[:,2].max())])
