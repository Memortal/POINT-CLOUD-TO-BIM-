"""Build 02: scan-only topology alternatives and opening diagnostics.
No reference IFC is imported. Uses the existing canonical model graph.
"""
import argparse,glob,json,time,hashlib
import numpy as np
import shapely as s
from shapely.errors import GEOSException
from build import prepare,reconstruct,write
from recon import optimize,evidence_points,objective,audit_graph,horizontal_modes,primitive_hypotheses

def merge_proposals(model,data):
    """Test only adjacent zones with little observed vertical barrier.
    A lack of returns is not proof of free space; all accepted edits remain inferred.
    """
    p,n,_,meta=data
    rooms=[r for r in model["nodes"] if r["category"]=="Room"]
    index={r["id"]:i for i,r in enumerate(rooms)}
    polys=[s.Polygon(r["loops"][0],r["loops"][1:]) for r in rooms]
    candidates=[]
    for i,r in enumerate(rooms):
        for name in r["connected"]:
            j=index[name]
            if j<=i:continue
            shared=polys[i].boundary.intersection(polys[j].boundary)
            if shared.length<.55:continue
            merged=polys[i].union(polys[j])
            if merged.geom_type!="Polygon" or not merged.is_valid:continue
            mid=(abs(n[:,2])<.25)&(p[:,2]>meta["floor"]+.3)&(p[:,2]<meta["ceiling"]-.25)
            q=p[mid]; normals=n[mid]
            hits=0; count=0
            for line in s.get_parts(shared):
                if line.geom_type!="LineString" or line.length<.15:continue
                a,b=np.array(line.coords)[[0,-1]]
                d=b-a; length=np.linalg.norm(d)
                u=d/length; v=np.array([-u[1],u[0]])
                t=(q[:,:2]-a)@u; dist=(q[:,:2]-a)@v
                good=(abs(dist)<.23)&(t>=0)&(t<=length)&(abs(normals[:,:2]@v)>.8)
                cols=max(3,round(length/.15))
                occ=np.histogram2d(t[good],q[good,2],bins=(cols,8),range=((0,length),(meta["floor"]+.3,meta["ceiling"]-.25)))[0]>0
                hits+=int(occ.sum());count+=occ.size
            if not count:continue
            barrier=hits/count
            if barrier<.32:
                candidates.append(dict(edit={"op":"merge","indices":[i,j]},rooms=[r["id"],name],barrierOccupancy=barrier,sharedLength=shared.length))
    return sorted(candidates,key=lambda x:x["barrierOccupancy"])

def topology_loss(q,model,base):
    score=objective(q,model,base)
    count=sum(n["category"]=="Room" for n in model["nodes"])
    score["roomCount"]=count
    score["topologyLoss"]=score["loss"]+.0015*count
    return score

def refine_topology(data,model,iterations=2):
    base=model; fixed=evidence_points(data,model)
    score=topology_loss(fixed,model,base); initial=score
    events=[]; current=model
    for _ in range(iterations):
        best=None
        for candidate in merge_proposals(current,data)[:5]:
            history=current["history"]+[candidate["edit"]]
            event={**candidate,"accepted":False};events.append(event)
            try:
                trial=reconstruct(data,True,current["step"],current["gap"],{"history":history})
                test=topology_loss(fixed,trial,base);event["score"]=test
                if test["areaDrift"]>1e-8 or test["roomCount"]!=score["roomCount"]-1 or not audit_graph(trial)["passed"]:
                    event["rejected"]="partition or graph guard";continue
                # Preserve observed wall evidence even if fewer rooms reduces complexity.
                if test["mean"]>score["mean"]+.002:
                    event["rejected"]="scan residual increased";continue
                if test["topologyLoss"]<score["topologyLoss"]-.0002 and (best is None or test["topologyLoss"]<best[0]["topologyLoss"]):
                    best=(test,trial,event)
            except (ValueError,AssertionError,GEOSException,IndexError) as e:event["rejected"]=str(e)
        if best is None:break
        score,current,event=best;event["accepted"]=True
    return current,dict(initial=initial,final=score,events=events,accepted=sum(e["accepted"] for e in events),
        limitation="Inferred topology alternatives; sparse barrier returns cannot distinguish occlusion from open space.")

def opening_evidence(data,model):
    """Audit every opening with explicit jamb/lintel/sill evidence.
    No ray origins: void cells are absence of returns, never verified free space.
    """
    p,n,_,meta=data
    hosts={w["id"]:w for w in model["nodes"] if w["category"]=="Wall"}
    result=[]
    for o in model["nodes"]:
        if o["category"] not in ("Door","Window"):continue
        w=hosts[o["host"]]; a=np.asarray(w["start"]);u=np.asarray(w["end"])-a
        L=np.linalg.norm(u);u/=L;v=np.array([-u[1],u[0]])
        d=p[:,:2]-a;t=d@u;side=d@v;z=p[:,2]-meta["floor"]
        keep=(abs(side)<max(.16,w["thickness"]/2+.07))&(t>=0)&(t<=L)&(z>=0)&(z<=w["height"])
        t,z=t[keep],z[keep]
        lo,hi=o["offset"]-o["width"]/2,o["offset"]+o["width"]/2
        bottom,top=o["sill"],o["head"]
        def occupancy(x0,x1,z0,z1):
            x0=max(0,x0);x1=min(L,x1);z0=max(0,z0);z1=min(w["height"],z1)
            if x1-x0<.06 or z1-z0<.06:return None
            h=np.histogram2d(t,z,bins=(max(1,round((x1-x0)/.08)),max(1,round((z1-z0)/.08))),range=((x0,x1),(z0,z1)))[0]
            return float(np.mean(h>0))
        void=occupancy(lo+.05,hi-.05,bottom+.08,top-.08)
        jamb1=occupancy(lo-.24,lo,bottom+.08,top-.08)
        jamb2=occupancy(hi,hi+.24,bottom+.08,top-.08)
        lintel=occupancy(lo,hi,top,top+.24)
        sill=occupancy(lo,hi,bottom-.24,bottom) if o["category"]=="Window" else None
        required=[jamb1,jamb2,lintel]+([sill] if o["category"]=="Window" else [])
        strength=(1-void)*min(required) if void is not None and all(x is not None for x in required) else None
        row=dict(id=o["id"],host=o["host"],category=o["category"],interiorOccupancy=void,jambLeft=jamb1,jambRight=jamb2,lintel=lintel,sill=sill,
            evidenceScore=strength,status="review only",reason="no scanner ray visibility / no automatic cut")
        o["openingEvidence"]=row
        result.append(row)
    return result

def main():
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("files",nargs="*")
    cli.add_argument("--scale",type=float,default=1);cli.add_argument("--iterations",type=int,default=3)
    cli.add_argument("--topology-iterations",type=int,default=2);cli.add_argument("--out",default="recon-v2")
    a=cli.parse_args()
    if not 0<=a.iterations<=10 or not 0<=a.topology_iterations<=5:cli.error("iteration limits exceeded")
    start=time.monotonic();data=prepare(a.files or sorted(glob.glob("../real/hl2-c-*/scan.xyz")),a.scale)
    model,geometry=optimize(data,a.iterations)
    model,topology=refine_topology(data,model,a.topology_iterations)
    openings=opening_evidence(data,model)
    report=dict(schema="memo.recon/0.1",source=model["source"],optimization=geometry,topology=audit_graph(model),
        topologyOptimization=topology,openingEvidence=openings,horizontalSurfaces=horizontal_modes(data),
        primitiveHypotheses=primitive_hypotheses(data),referenceUsed=False,nativeRvt="unverified",elapsedSeconds=time.monotonic()-start)
    write(a.out+".json",model)
    with open(a.out+".json","rb") as f:report["graphSha256"]=hashlib.sha256(f.read()).hexdigest()
    write(a.out+"-report.json",report);print(json.dumps(report,indent=2))
if __name__=="__main__":main()
