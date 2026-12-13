from build import glob,prepare,write,np
from ingest import read
files=sorted(glob.glob('../real/hl2-c-*/scan.xyz'))
p,n,_,meta=prepare(files)
raw=np.vstack([read(f) for f in files])@meta['sourceToLocal']
def grid(q):
    return np.histogram2d(*q[:,:2].T,bins=72,range=((0,12.5),(0,12.5)))[0].astype(int).tolist()
write('layers.json',{'Input density':grid(raw),'Voxel samples':grid(p),
    'Horizontal normals':grid(p[abs(n[:,2])>.95]),'Vertical normals':grid(p[abs(n[:,2])<.18]),
    'Floor support':grid(p[abs(p[:,2]-meta['floor'])<.06]),'Ceiling support':grid(p[abs(p[:,2]-meta['ceiling'])<.06])})
