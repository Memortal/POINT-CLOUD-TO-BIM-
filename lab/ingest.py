"""Metric, levelled inputs. Preserve the original files and record frame."""
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

def read(path):
    ext=Path(path).suffix.lower()
    from undet import layout,read_binary,read_archive
    if ext in ('.7z','.zip'):
        return read_archive(path)
    if layout(path):
        return read_binary(path)
    if ext=='.coordpts':
        raise ValueError('Unknown coordinate database layout; expected GridSkelet.coordpts')
    if ext=='.ply':
        from plyfile import PlyData
        d=PlyData.read(str(path))['vertex']
        return np.column_stack([d[k] for k in 'xyz'])
    if ext in ('.las','.laz'):
        import laspy
        return laspy.read(path).xyz
    if ext=='.e57':
        import pye57
        f=pye57.E57(str(path))
        return np.vstack([np.column_stack([d['cartesian'+k] for k in 'XYZ'])
                          for d in (f.read_scan(i,ignore_missing_fields=True) for i in range(f.scan_count))])
    with open(path) as f:
        skip=int(len(f.readline().split())==1)
    return np.loadtxt(path,usecols=(0,1,2),skiprows=skip)

def prepare(files,scale=1):
    blocks=[read(f)*scale for f in files]
    raw=np.vstack(blocks)
    ids=np.repeat(np.arange(len(files)),list(map(len,blocks)))
    ok=np.isfinite(raw).all(1)
    p=raw[ok]
    spacing=cKDTree(p).query(p,k=[2,7])[0]
    voxel=np.clip(np.median(spacing[:,0])*1.6,.015,.075)
    keep=spacing[:,1]<max(.12,5*np.median(spacing[:,1]))
    idx=np.flatnonzero(keep)
    idx=idx[np.unique(np.floor(p[idx]/voxel),axis=0,return_index=True)[1]]
    q=p[idx]
    tree=cKDTree(q)
    normals=[]
    for chunk in np.array_split(q,1+len(q)//20000):
        near=q[tree.query(chunk,k=16)[1]]
        near-=near.mean(1,keepdims=True)
        normals.append(np.linalg.eigh(near.transpose(0,2,1)@near)[1][:,:,0])
    n=np.vstack(normals)
    vertical=abs(n[:,2])<.18
    yaw=np.angle(np.mean((n[vertical,0]+1j*n[vertical,1])**4))/4
    R=np.array([[np.cos(yaw),-np.sin(yaw),0],[np.sin(yaw),np.cos(yaw),0],[0,0,1]])
    q=q@R
    n=n@R
    z=q[abs(n[:,2])>.95,2]
    def peak(v):
        h,x=np.histogram(v,bins=np.arange(min(v),max(v)+.04,.04))
        return np.median(v[abs(v-x[h.argmax()]-.02)<.06])
    floor=peak(z[z<np.quantile(z,.35)])
    top=peak(z[z>np.quantile(z,.65)])
    meta=dict(files=[str(f) for f in files],raw=len(raw),outliers=int(len(raw)-keep.sum()),
              retained=len(q),voxel=voxel,scale=scale,sourceToLocal=R.tolist(),yawDegrees=np.degrees(yaw),
              floor=floor,ceiling=top,vertical=int(vertical.sum()))
    return q,n,ids[ok][idx],meta
