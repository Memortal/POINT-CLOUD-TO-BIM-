"""Independent rigid registration. No reference access in build.py."""
import json
import numpy as np
import shapely as s
from shapely.affinity import affine_transform
from scipy.optimize import linear_sum_assignment,minimize
from scipy.spatial import cKDTree
import ifcopenshell as ifc
import ifcopenshell.geom as geom
from build import write,rings

def extract(path):
    f=ifc.open(path)
    st=geom.settings()
    st.set(st.USE_WORLD_COORDS,True)
    out=[]
    for cat in ['Space','Wall','Door','Window','Column','Beam']:
        for obj in f.by_type('Ifc'+cat):
            if cat in ("Door","Window") and obj.FillsVoids:obj=obj.FillsVoids[0].RelatingOpeningElement
            if not obj.Representation:continue
            shape=geom.create_shape(st,obj)
            q=np.array(shape.geometry.verts).reshape(-1,3)
            faces=np.array(shape.geometry.faces).reshape(-1,3)
            proj=s.polygons(q[faces,:2])
            poly=s.union_all(proj[s.area(proj)>1e-10]).buffer(0).simplify(.002)
            if poly.is_empty:raise ValueError(obj)
            out.append((cat,obj.LongName if cat=='Space' else obj.GlobalId,poly,float(q[:,2].min()),float(q[:,2].max())))
    return out

def samples(poly):
    return np.vstack([s.get_coordinates(s.segmentize(a.exterior,.04)) for a in s.get_parts(poly)])

def register(src,dst):
    a,b=samples(src),samples(dst)
    ca,cb=a.mean(0),b.mean(0)
    tree=cKDTree(b)
    def matrix(x):
        c,t=np.cos(x[0]),np.sin(x[0])
        R=np.array([[c,-t],[t,c]])
        return R,cb+np.array(x[1:])-R@ca
    def loss(x):
        R,v=matrix(x)
        d=tree.query(a@R.T+v)[0]
        return np.mean(np.minimum(d,.7)**2)
    solutions=[minimize(loss,[i*np.pi/2,0,0],method='Powell') for i in range(4)]
    best=min(solutions,key=lambda k:k.fun)
    R,v=matrix(best.x)
    return [*R.ravel(),*v],sorted(float(k.fun)**.5 for k in solutions)

def stats(d):
    if not len(d):return None
    d=np.abs(d)
    return dict(mae=d.mean(),median=np.median(d),p95=np.quantile(d,.95),rmse=np.sqrt(np.mean(d**2)))

def score(A,B,match):
    n=len(match)
    return dict(reconstructed=A,reference=B,matched=n,falsePositive=A-n,missing=B-n,
                precision=n/A if A else None,recall=n/B if B else None,f1=2*n/(A+B) if A+B else None)

def compare(model, fixed_transform=None, reference_path='../real/apartmentC_HL2_reference.ifc'):
    def group(k):return [a for a in model['nodes'] if a['category']==k]
    ref=extract(reference_path)
    def original(cat):return [a[2] for a in ref if a[0]==cat]
    rooms=group('Room')
    gross=[s.Polygon(a['loops'][0],a['loops'][1:]) for a in rooms]
    walls=group('Wall')
    lines=[s.LineString([a['start'],a['end']]) for a in walls]
    band=s.union_all([l.buffer(a['thickness']/2,cap_style='square') for l,a in zip(lines,walls)])
    net=[a.difference(band) for a in gross]
    src=s.union_all(original('Space'))
    dst=s.union_all(net)
    matrix,loss=register(src,dst) if fixed_transform is None else (fixed_transform, None)
    ref=[(cat,name,affine_transform(p,matrix),z,t) for cat,name,p,z,t in ref]
    base=min(z for c,_,_,z,t in ref if c=='Space')
    mapped=[dict(category=c,name=name,loops=[rings(r) for r in s.get_parts(p)],bottom=z-base,top=t-base) for c,name,p,z,t in ref]
    refs=original('Space')
    def iou(a,b):return a.intersection(b).area/a.union(b).area
    def pair(a,b,fn,limit):
        if not a or not b:return []
        cost=np.array([[fn(x,y) for y in b] for x in a])
        return [(int(i),int(j),float(cost[i,j])) for i,j in zip(*linear_sum_assignment(cost+(cost>limit)*1e3)) if cost[i,j]<=limit]
    pairs=pair(net,refs,lambda a,b:1-iou(a,b),.75)
    details=[dict(id=rooms[i]['id'],reference=[a[1] for a in ref if a[0]=='Space'][j],net=net[i].area,
                  referenceNet=refs[j].area,iou=1-cost) for i,j,cost in pairs]
    def box(p):
        a=np.array(p.minimum_rotated_rectangle.exterior.coords)
        d=np.linalg.norm(np.diff(a,axis=0),axis=1)
        k=d.argmin()
        return s.LineString([(a[k]+a[k+1])/2,(a[(k+2)%4]+a[(k+3)%4])/2]),d.min()
    rw=[box(a) for a in original('Wall')]
    wp=pair(lines,[x[0] for x in rw],lambda a,b:a.hausdorff_distance(b),.35)
    holes=group('Door')+group('Window')
    rh=[a for a in ref if a[0] in ('Door','Window')]
    op=pair(holes,rh,lambda a,b:s.Point(a['position']).distance(b[2].centroid) if a['category']==b[0] else 999,.5)
    shell=s.union_all(gross)
    envelope=s.union_all(refs+original('Wall'))
    def outer(a):return s.union_all([s.Polygon(x.exterior) for x in s.get_parts(a)])
    a,b=outer(shell),outer(envelope)
    dist=np.r_[s.distance(s.points(samples(a)),b.boundary),s.distance(s.points(samples(b)),a.boundary)]
    topology=model['metrics']['coverage']/100
    sem=score(len(holes),len(rh),op)
    wallscore=score(len(lines),len(rw),wp)
    completeness=(len(pairs)+len(wp)+len(op))/(len(refs)+len(rw)+len(rh))
    intelligence=np.mean([v['parent'] in {t['id'] for t in model['nodes']} for v in model['nodes'][1:]])
    scores=dict(coverage=topology,envelopeIoU=iou(a,b),openingCandidateF1=sem['f1'],elementRecall=completeness,parentIntegrity=intelligence)
    weights=[.15,.35,.2,.25,.05]
    return dict(transform=matrix,registrationResiduals=loss,referenceNet=src.area,netIoU=iou(s.union_all(refs),dst),
        roomMatches=details,roomAreaError=stats([a['net']-a['referenceNet'] for a in details]),
        boundaryDistance=stats(dist),walls=wallscore,wallHausdorff=stats([c for i,j,c in wp]),
        thicknessError=stats([walls[i]['thickness']-rw[j][1] for i,j,c in wp]),
        lengthError=stats([lines[i].length-rw[j][0].length for i,j,c in wp]),
        openingCandidates=sem,openingCenterError=stats([c for i,j,c in op]),
        openingWidthError=stats([holes[i]['width']-box(rh[j][2])[0].length for i,j,c in op]),
        openingHeightError=stats([holes[i]['head']-holes[i]['sill']-rh[j][4]+rh[j][3] for i,j,c in op]),
        structuralAccuracy=None,objectAccuracy=None,scores=scores,weights=dict(zip(scores,weights)),
        composite=sum(x*y for x,y in zip(scores.values(),weights))),mapped

if __name__=='__main__':
    for suffix in ('','-auto'):
        result,ref=compare(json.load(open('model'+suffix+'.json')))
        write('report'+suffix+'.json',result)
        write('reference'+suffix+'.json',ref)
        print(result)
