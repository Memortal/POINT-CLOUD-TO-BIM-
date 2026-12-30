"""Build 5 cm spatial evidence in native coordinates using a streaming XYZ reader."""
from scipy import ndimage as nd
import numpy as np

def accumulate(batches,base,expected,origin,shape):
    grid=np.zeros((9,*shape),np.uint32)
    n=0
    for xyz in batches:
        x,y,z=xyz.T
        a=np.floor((x-origin[0])*20).astype(int)
        b=np.floor((y-origin[1])*20).astype(int)
        if a.min()<0 or b.min()<0 or a.max()>=shape[1] or b.max()>=shape[0]:
            raise ValueError('Grid does not cover input')
        band=np.searchsorted([-.1,.1,.4,.85,1.3,1.75,2.2,2.55],z-base)
        np.add.at(grid,(band,b,a),1)
        n+=len(xyz)
    if n!=expected or int(grid.sum())!=expected:
        raise ValueError('Record count mismatch')
    return grid

def divide(limits,vertical,horizontal_runs,vertical_runs,max_gap=39):
    """Separate observed dividers from inferred closures and label free components."""
    from scipy import ndimage as nd
    def close(mask,size):
        return nd.minimum_filter(nd.maximum_filter(mask,size,mode='constant'),size,mode='constant')
    barrier=close(close(horizontal_runs,(1,max_gap))|close(vertical_runs,(max_gap,1)),3)&limits
    barrier|=vertical&limits
    core=nd.maximum_filter(nd.minimum_filter(limits&~barrier,9),9)&limits&~barrier
    labels,_=nd.label(core)
    return labels,barrier&~vertical,limits&~barrier&~core
def close(a,size):
    return nd.minimum_filter(nd.maximum_filter(a,size,mode='constant'),size,mode='constant')

def prune(a,n):
    lab,_=nd.label(a)
    return (lab>0)&(np.bincount(lab.ravel())[lab]>=n)

def layers(g):
    hit=g.sum(axis=0)
    floor=g[1]>1
    persist=(g[3:7]>=3).sum(axis=0)
    wall=(persist>=3)&(g[3:7].sum(axis=0)>=32)
    # Retain coherent vertical runs in either orthogonal direction.
    runs=[]
    for s in [(1,9),(9,1)]:
        strip=close(wall,s)
        runs.append(nd.maximum_filter(nd.minimum_filter(strip,s),s))
    strong=runs[0]|runs[1]
    limits=prune(close(hit>=2,11),800)
    limits=~prune(~limits,400)
    return limits,strong,floor,runs

