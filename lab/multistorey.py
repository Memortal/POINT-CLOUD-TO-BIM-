"""MEMO multistorey research pipeline, explicit reviewed floor/roof elevations.

All storeys use one scan-to-local rotation. Interior coverage is mandatory for
room inference. Results include one aggregate graph plus individually validated
IFCs for successful storeys. The aggregate is not a native Revit authoring input.
"""
import argparse,json,math
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from build import prepare,reconstruct,write
from undet import read_binary,read_archive
from recon import audit_graph
from export_ifc import export

def merge_levels(records,source):
    """Namespace every element and preserve a single project/site/building."""
    roots={"Project","Site","Building"}
    nodes=[dict(id="Project",category="Project",parent=None),
           dict(id="Site",category="Site",parent="Project"),
           dict(id="Building",category="Building",parent="Site")]
    unresolved=[]
    for index,r in enumerate(records,1):
        prefix=f"L{index:02d}"
        model=r.get("model")
        if model is None:
            nodes.append(dict(id=prefix,category="Level",parent="Building",
                elevation=r["floor"],height=r["ceiling"]-r["floor"],status="unresolved"))
            unresolved.append(dict(level=prefix,error=r["error"]))
            continue
        ids={n["id"]:(prefix if n["category"]=="Level" else f"{prefix}/{n['id']}") for n in model["nodes"] if n["id"] not in roots}
        ids.update({k:k for k in roots})
        for n in model["nodes"]:
            if n["id"] in roots:continue
            item=dict(n)
            for k in ("id","parent","host","level"):
                if item.get(k):item[k]=ids[item[k]]
            for k in ("rooms","connected"):
                if k in item:item[k]=[ids[v] for v in item[k]]
            nodes.append(item)
    keys={n["id"] for n in nodes}
    if len(keys)!=len(nodes):raise ValueError("Duplicate aggregate IDs")
    for n in nodes:
        for k in ("parent","host","level"):
            if n.get(k) and n[k] not in keys:raise ValueError("Dangling "+k)
        for k in ("rooms","connected"):
            if any(v not in keys for v in n.get(k,[])):raise ValueError("Dangling "+k)
    return dict(schema="memo.recon.multistorey/1",units="m",source=source,nodes=nodes,unresolved=unresolved,
        limitations=["Explicit reviewed level elevations; no automatic floor confirmation","No verified inter-storey stairs or connections","No combined native RVT or aggregate IFC"])

def run(path,crop,levels,scale,out,cap):
    if not math.isfinite(scale) or scale<=0:raise ValueError("Invalid scale")
    b=np.asarray(crop,float);z=np.asarray(levels,float)
    if not np.isfinite(b).all() or np.any(b[3:]<=b[:3]) or max(b[3:]-b[:3])>150:raise ValueError("Invalid or excessive crop")
    if len(z)<2 or len(z)>31 or not np.isfinite(z).all() or np.any(np.diff(z)<2) or np.any(np.diff(z)>6):raise ValueError("Review level intervals: 2–6 m, maximum 30 storeys")
    if z[0]<b[2] or z[-1]>b[5]:raise ValueError("Levels outside crop")
    if not 20000<=cap<=1000000:raise ValueError("Sample cap must be 20,000–1,000,000")
    read=read_archive if Path(path).suffix.lower() in (".zip",".7z") else read_binary
    q=read(path,cap,b/scale)*scale
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as tmp:
        xyz=Path(tmp)/"crop.xyz";np.savetxt(xyz,q,fmt="%.6f")
        p,n,labels,meta=prepare([str(xyz)])
    meta.update(files=[Path(path).name],cropMetres=b.tolist(),sourceScale=scale,reviewedElevations=z.tolist())
    records=[]
    for i,(floor,ceiling) in enumerate(zip(z,z[1:]),1):
        folder=out/f"L{i:02d}";folder.mkdir()
        r=dict(floor=float(floor),ceiling=float(ceiling))
        m=(p[:,2]>=floor-.06)&(p[:,2]<=ceiling+.06)
        try:
            if m.sum()<1000:raise ValueError("Insufficient points")
            local=dict(meta,floor=float(floor),ceiling=float(ceiling),retained=int(m.sum()))
            graph=reconstruct((p[m],n[m],labels[m],local),auto=True)
            audit=audit_graph(graph)
            if not audit["passed"]:raise ValueError(str(audit["issues"]))
            write(folder/"model.json",graph)
            # Distinct filename stems keep element GUIDs distinct across storeys.
            products=export(graph,folder/f"L{i:02d}.ifc")
            r.update(model=graph,ifcGeometryCount=products)
        except Exception as e:r["error"]=str(e)
        records.append(r)
    aggregate=merge_levels(records,meta)
    write(out/"building-graph.json",aggregate)
    write(out/"storey-report.json",dict(storeys=[{k:v for k,v in r.items() if k!="model"} for r in records],unresolved=aggregate["unresolved"]))
    print("Completed",len(records)-len(aggregate["unresolved"]),"of",len(records),"storeys; inspect",out)
    return aggregate

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("file")
    p.add_argument("--crop",nargs=6,type=float,required=True,help="Metric xmin ymin zmin xmax ymax zmax")
    p.add_argument("--levels",nargs="+",type=float,required=True,help="Reviewed floor elevations and final ceiling/roof")
    p.add_argument("--scale",type=float,default=1);p.add_argument("--cap",type=int,default=500000)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--interior-confirmed",action="store_true")
    a=p.parse_args()
    if not a.interior_confirmed:p.error("Confirm interior survey coverage before inferring rooms; exterior scans are insufficient")
    run(a.file,a.crop,a.levels,a.scale,a.out,a.cap)
if __name__=="__main__":main()
