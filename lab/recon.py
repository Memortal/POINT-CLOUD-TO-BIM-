"""MEMO RECON: scan-only candidate refinement and evidence audit.
Run from lab: python recon.py [survey.xyz ...] --iterations 3
No reference IFC is loaded by this module. Single-storey orthogonal authoring.
"""
import argparse, glob, json, time
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.signal import find_peaks
from build import prepare, reconstruct, write

def walls(model):
    return [x for x in model["nodes"] if x["category"]=="Wall"]

def residual(points, model):
    """Distance to finite vertical wall faces in metres, ignoring openings.
    Fixed input sample across hypotheses prevents cherry-picking.
    """
    best=np.full(len(points),np.inf)
    z0=model["source"]["floor"]
    for w in walls(model):
        a,b=np.asarray(w["start"]),np.asarray(w["end"])
        d=b-a; length=np.linalg.norm(d)
        if length<1e-8: continue
        u=d/length; v=np.array([-u[1],u[0]])
        q=points[:,:2]-a
        along=q@u; side=q@v
        dx=np.maximum(np.maximum(-along,along-length),0)
        dz=np.maximum(np.maximum(z0-points[:,2],points[:,2]-z0-w["height"]),0)
        dy=np.abs(np.abs(side)-w["thickness"]/2)
        best=np.minimum(best,np.sqrt(dx*dx+dy*dy+dz*dz))
    return best

def evidence_points(data, model):
    p,n,_,meta=data
    z=p[:,2]-meta["floor"]
    mask=(np.abs(n[:,2])<.22)&(z>.2)&(z<meta["ceiling"]-meta["floor"]-.2)
    q=p[mask]
    q=q[residual(q,model)<.30]
    if len(q)<100: raise ValueError("Insufficient wall evidence")
    return q[::max(1,len(q)//25000)]

def wall_support(points, model):
    """Model-to-scan proximity, not a visibility or completeness measurement."""
    tree=cKDTree(points); values=[]
    z0=model["source"]["floor"]
    for w in walls(model):
        a,b=np.asarray(w["start"]),np.asarray(w["end"])
        d=b-a; length=np.linalg.norm(d)
        if length<.01: continue
        v=np.array([-d[1],d[0]])/length
        t=np.linspace(.05,.95,max(3,int(length/.15)))
        z=np.linspace(.25,w["height"]-.25,6)
        xy=(a[None,:]+t[:,None]*d)
        faces=[]
        for sign in (-1,1):
            face=xy+sign*v*w["thickness"]/2
            samples=np.column_stack((np.repeat(face,len(z),axis=0),np.tile(z+z0,len(face))))
            faces.append(float(np.mean(tree.query(samples)[0]<.12)))
        # Only the better-observed side is required: no scanner poses available.
        values.append((length,max(faces)))
    return sum(a*b for a,b in values)/max(1e-9,sum(a for a,b in values))

def objective(q, model, baseline):
    r=residual(q,model)
    support=wall_support(q,model)
    drift=abs(model["metrics"]["gross"]-baseline["metrics"]["gross"])/baseline["metrics"]["gross"]
    loss=float(np.mean(np.minimum(r,.30)))+.035*(1-support)+.15*drift
    return dict(loss=loss,mean=float(r.mean()),median=float(np.median(r)),p95=float(np.quantile(r,.95)),proximity=support,areaDrift=drift,points=len(q))

def proposals(model):
    # Move shared coordinate lines, never move a single wall independently.
    # A paired face midpoint is direct evidence; a single face is ambiguous.
    group={}
    for w in walls(model):
        a,b=np.asarray(w["start"]),np.asarray(w["end"])
        d=b-a; L=np.linalg.norm(d)
        if L<.5: continue
        axis=int(np.argmin(np.abs(d)))
        if abs(d[axis])>1e-7: continue
        v=np.array([-d[1],d[0]])/L
        faces=w.get("faces",[])
        pairs=[(abs(x+y), (x+y)/2) for x in faces for y in faces if x<0<y and .07<y-x<.35]
        if not pairs: continue
        shift=min(pairs)[1]*v[axis]
        if abs(shift)<.005: continue
        group.setdefault((axis,float(a[axis])),[]).append((L,shift))
    moves=[]
    for (axis,x),votes in group.items():
        shift=float(np.clip(np.average([v for _,v in votes],weights=[w for w,_ in votes]),-.06,.06))
        if abs(shift)>=.005:
            moves.append((sum(w for w,_ in votes)*abs(shift),dict(op="move",axis=axis,from_=x,to=round(x+shift,6))))
    for _,move in sorted(moves,key=lambda a:-a[0]):
        move["from"]=move.pop("from_")
        yield move

def optimize(data, iterations=3, step=.1, gap=.4):
    base=reconstruct(data,True,step,gap)
    fixed=evidence_points(data,base)
    current=base; score=objective(fixed,base,base); initial=score
    events=[]; history=[]
    for iteration in range(iterations):
        best=None
        for edit in list(proposals(current))[:6]:
            trial_history=history+[edit]
            try:
                candidate=reconstruct(data,True,step,gap,{"history":trial_history})
                test=objective(fixed,candidate,base)
                if test["areaDrift"]>.025: raise ValueError("Gross area drift >2.5%")
                if len([n for n in candidate["nodes"] if n["category"]=="Room"])!=len([n for n in base["nodes"] if n["category"]=="Room"]): raise ValueError("Room count changed")
                events.append(dict(iteration=iteration,edit=edit,score=test,accepted=False))
                if test["loss"]<score["loss"]-0.0002 and (best is None or test["loss"]<best[0]["loss"]):
                    best=(test,candidate,trial_history,len(events)-1)
            except (ValueError,AssertionError) as e:
                events.append(dict(iteration=iteration,edit=edit,rejected=str(e),accepted=False))
        if best is None: break
        score,current,history,idx=best; events[idx]["accepted"]=True
    return current,dict(initial=initial,final=score,events=events,accepted=len(history),
       limitation="In-sample geometric residual, fixed baseline-near vertical returns; not independent accuracy. Proximity ignores visibility and openings.")

def audit_graph(model):
    nodes=model["nodes"]; by={n["id"]:n for n in nodes}; issues=[]
    if len(by)!=len(nodes): issues.append("Duplicate IDs")
    for n in nodes:
        for key in ("parent","host","level"):
            if n.get(key) and n[key] not in by: issues.append(n["id"]+": missing "+key)
        for key in ("rooms","connected"):
            for value in n.get(key,[]):
                if value not in by: issues.append(n["id"]+": dangling "+key+" "+value)
        if n["category"] in ("Door","Window"):
            host=by.get(n.get("host"),{})
            if host.get("category")!="Wall": issues.append(n["id"]+": invalid opening host")
            elif n["offset"]-n["width"]/2<-.001 or n["offset"]+n["width"]/2>host["length"]+.001 or n["head"]>host["height"]+.001: issues.append(n["id"]+": opening outside host")
        seen={n["id"]}; parent=n.get("parent")
        while parent in by:
            if parent in seen: issues.append(n["id"]+": parent cycle"); break
            seen.add(parent); parent=by[parent].get("parent")
    m=model["metrics"]
    if max(abs(m[k]) for k in ("gap","overlap","outside"))>1e-8: issues.append("Partition not exclusive")
    return dict(passed=not issues,issues=issues,categories={k:sum(n["category"]==k for n in nodes) for k in sorted({n["category"] for n in nodes})})

def horizontal_modes(data):
    p,n,_,_=data; z=p[np.abs(n[:,2])>.94,2]
    if len(z)<50:return []
    bins=np.arange(z.min()-.04,z.max()+.08,.04)
    counts,edges=np.histogram(z,bins)
    peaks=find_peaks(counts,distance=8,prominence=max(15,len(z)*.008))[0]
    return [dict(elevation=float((edges[i]+edges[i+1])/2),points=int(counts[i]),status="horizontal surface hypothesis") for i in peaks]

def primitive_hypotheses(data):
    """Fit exploratory circle (XY) and sphere on elevated points.
    Global fits are diagnostic only; no automatic structural/dome classification.
    """
    p,n,_,meta=data
    q=p[(p[:,2]>meta["floor"]+.5)&(p[:,2]<meta["ceiling"]-.05)]
    if len(q)<100:return []
    q=q[::max(1,len(q)//12000)]
    out=[]
    for dim,kind in [(2,"circle / cylindrical cross-section"),(3,"sphere / dome")]:
        x=q[:,:dim]; train=x[::2]; test=x[1::2]
        origin=train.mean(0); t=train-origin
        A=np.column_stack((2*t,np.ones(len(t))))
        coef,_,rank,_=np.linalg.lstsq(A,np.sum(t*t,axis=1),rcond=None)
        radius2=coef[-1]+coef[:-1]@coef[:-1]
        if rank<dim+1 or radius2<=0:continue
        center=coef[:-1]+origin; radius=np.sqrt(radius2)
        r=np.abs(np.linalg.norm(test-center,axis=1)-radius)
        out.append(dict(category=kind,center=center.tolist(),radius=float(radius),median=float(np.median(r)),p95=float(np.quantile(r,.95)),status="review only",sampleCount=len(test)))
    return out

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("files",nargs="*");cli.add_argument("--scale",type=float,default=1)
    cli.add_argument("--iterations",type=int,default=3);cli.add_argument("--out",default="recon-result")
    cli.add_argument("--step",type=float,default=.1);cli.add_argument("--gap",type=float,default=.4)
    a=cli.parse_args()
    if not 0<=a.iterations<=10:cli.error("iterations must be 0..10")
    start=time.monotonic()
    data=prepare(a.files or sorted(glob.glob("../real/hl2-c-*/scan.xyz")),a.scale)
    model,optimization=optimize(data,a.iterations,a.step,a.gap)
    report=dict(schema="memo.recon/0.1",source=model["source"],optimization=optimization,topology=audit_graph(model),
       horizontalSurfaces=horizontal_modes(data),primitiveHypotheses=primitive_hypotheses(data),
       elapsedSeconds=time.monotonic()-start,referenceUsed=False,
       nativeRvt="unverified; requires Revit runtime",scope="single-storey orthogonal reconstruction; other geometry is diagnostic")
    write(a.out+".json",model);write(a.out+"-report.json",report)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
