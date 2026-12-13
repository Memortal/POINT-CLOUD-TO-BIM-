import numpy as np
import shapely as s
from scipy import ndimage as nd
from scipy.cluster.hierarchy import fclusterdata

def partition(p,n,labels,meta,step=.1,gap=.4,auto=False):
    """Build occupancy first. Regularize the planar arrangement before assigning parcels."""
    lo=np.floor(p[:,:2].min(0)/step).astype(int)-10
    ij=np.floor(p[:,:2]/step).astype(int)-lo
    shape=ij.max(0)+11
    if np.prod(shape)>20000000: raise ValueError('Crop or tile this scan first')
    def raster(mask):
        return np.histogramdd(ij[mask],bins=shape,range=[(0,k) for k in shape])[0]
    density=raster(slice(None))
    k=max(1,round(gap/step))
    mask=nd.binary_closing(density>=2,np.ones((k,k)))
    mask=nd.binary_opening(mask,np.ones((3,3)))
    mid=(abs(n[:,2])<.22)&(p[:,2]>meta['floor']+.25)&(p[:,2]<meta['ceiling']-.22)
    barriers=raster(mid)
    if auto:
        layers=sum(nd.maximum_filter(raster(mid&(abs(p[:,2]-meta["floor"]-h)<.18)),size=2)>0 for h in np.linspace(.45,2.1,6))
        core=mask&(layers<5)
        core=nd.binary_erosion(core,iterations=max(1,round(.30/step)))
        lab,num=nd.label(core)
        seeds=[lab==i for i in range(1,num+1) if (lab==i).sum()*step**2>.16]
    else:
        seeds=[nd.binary_opening(nd.binary_closing(raster(labels==i)>0,np.ones((3,3))),np.ones((3,3))) for i in np.unique(labels)]
    seeds=[a for a in seeds if a.any()]
    if not seeds: raise ValueError('No usable room cores')
    dist=np.array([nd.distance_transform_edt(~a)-nd.distance_transform_edt(a) for a in seeds])
    owners=np.where(mask,1+dist.argmin(0),0)
    # Long edge votes combine small scan misalignments into one coordinate.
    def axes(field):
        cuts=[]
        for axis in range(2):
            votes=np.count_nonzero(np.diff(field,axis=axis),axis=1-axis)
            loc=np.flatnonzero(votes>=max(2,.35/step))+1
            loc=np.unique(np.r_[loc,np.flatnonzero(votes)[[0,-1]]+1])
            groups=fclusterdata(loc[:,None],.32/step,criterion='distance',method='complete')
            cuts.append(sorted(round(np.average(loc[groups==i],weights=votes[loc[groups==i]-1])) for i in set(groups)))
        return cuts
    outer=axes(mask.astype(int))
    cuts=[sorted(set(a+[x for x in b if min(abs(x-y) for y in a)>1])) for a,b in zip(outer,axes(owners))]
    coarse=np.zeros_like(mask)
    for x,X in zip(outer[0],outer[0][1:]):
        for y,Y in zip(outer[1],outer[1][1:]):
            coarse[x:X,y:Y]=mask[x:X,y:Y].mean()>=.5
    cells=[]
    for x,X in zip(cuts[0],cuts[0][1:]):
        for y,Y in zip(cuts[1],cuts[1][1:]):
            a=owners[x:X,y:Y]
            if not coarse[x,y]: continue
            if not a.any(): a=dist[:,x:X,y:Y].argmin(0)+1
            b=np.round((np.array([x,y,X,Y])+np.tile(lo,2))*step,6)
            cells.append((s.box(*b),np.bincount(a.ravel())[1:].argmax()))
    def fuse(parts):return s.coverage_union_all(parts).simplify(0)
    shell=fuse([b for b,i in cells])
    zones=[]
    for i in sorted(set(i for _,i in cells)):
        for poly in s.get_parts(fuse([b for b,j in cells if i==j])):
            zones.append((poly,int(i)))
    return shell,zones

def audit(shell,polys):
    if not shell.is_valid or not all(a.is_valid and a.geom_type=='Polygon' and a.area>0 for a in polys):
        raise ValueError('Invalid spatial geometry')
    union=s.union_all(polys)
    gap=shell.difference(union).area
    outside=union.difference(shell).area
    overlap=sum(a.area for a in polys)-union.area
    if max(gap,outside,abs(overlap))>1e-8:raise ValueError('Non-exclusive partition')
    return dict(gross=shell.area,zoneSum=sum(a.area for a in polys),gap=gap,outside=outside,
                overlap=round(overlap,10),coverage=100*shell.intersection(union).area/shell.area,
                perimeter=shell.length,components=len(s.get_parts(shell)),vertices=s.get_num_coordinates(shell)-len(s.get_parts(shell)))

def segments(polys):
    network=s.node(s.MultiLineString([r for a in polys for r in s.get_rings(a)]))
    for line in s.get_parts(s.line_merge(network)):
        pts=list(line.simplify(0).coords)
        for a,b in zip(pts,pts[1:]):
            owners=[i for i,r in enumerate(polys) if r.boundary.covers(s.LineString([a,b]))]
            assert 1<=len(owners)<=2
            yield a,b,owners
