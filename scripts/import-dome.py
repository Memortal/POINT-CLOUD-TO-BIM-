"""Temple of Diana: checksum-verified real scan, held-out spherical fit, observed surface mesh."""
import pathlib, hashlib, urllib.request, urllib.parse, json, re
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import Delaunay
P=pathlib.Path("real/diana-dome"); P.mkdir(parents=True,exist_ok=True)
URL="https://zenodo.org/records/8206735/files/"+urllib.parse.quote("Nuvola sollo intonaco volta.txt")+"?download=1"
MD5="cd2af7e955fade92d2fe781cbf124aea"
req=urllib.request.Request(URL,headers={"User-Agent":"MEMO research scan importer"})
raw=pathlib.Path("/tmp/diana-scan.txt")
digest=hashlib.md5()
with urllib.request.urlopen(req,timeout=180) as src,raw.open("wb") as dst:
    while True:
        chunk=src.read(1024*1024)
        if not chunk:break
        digest.update(chunk);dst.write(chunk)
assert digest.hexdigest()==MD5,"Original checksum mismatch"
# Uniform deterministic reservoir of actual XYZ rows; no synthetic points in the scan.
rng=np.random.default_rng(420)
xyz=[]; total=0
with raw.open("r",encoding="utf-8-sig",errors="replace") as f:
    for line in f:
        fields=re.split(r"[\s;]+",line.strip())
        if len(fields)<3:continue
        try: v=[float(x.replace(",",".")) for x in fields[:3]]
        except ValueError:continue
        if not np.isfinite(v).all():continue
        total+=1
        if len(xyz)<100000:xyz.append(v)
        else:
            k=int(rng.integers(total))
            if k<len(xyz):xyz[k]=v
assert total>1000,"No numeric XYZ coordinates found"
p=np.asarray(xyz); origin=np.median(p,axis=0); p-=origin
span=np.ptp(p,axis=0)
# Source text unit assumption explicitly recorded; don't invent metric units if range implausible.
scale=1.0
if max(span)>1000:scale=.001
p*=scale
assert .5<max(np.ptp(p,axis=0))<150,"Unexpected source units or range; inspect source before publishing"
# Uniform held-out split; no independent BIM reference supplied.
perm=rng.permutation(len(p)); train=p[perm[:int(.8*len(p))]]; test=p[perm[int(.8*len(p)):]]
a=np.column_stack((2*train,np.ones(len(train))))
b=(train**2).sum(axis=1)
x=np.linalg.lstsq(a,b,rcond=None)[0]; c=x[:3]; r=np.sqrt(max(.01,x[3]+c@c))
def residual(x,pts):return np.linalg.norm(pts-x[:3],axis=1)-x[3]
fit=least_squares(residual,np.r_[c,r],args=(train,),loss="soft_l1",f_scale=.10,max_nfev=120,bounds=([-200]*3+[.05],[200]*4)).x
c,r=fit[:3],fit[3]
err=residual(fit,test)
rmse=float(np.sqrt(np.mean(err**2)))
# Observed-domain mesh: project measured directions onto fitted sphere. Angular triangulation
# uses a local tangent chart and rejects long edges to avoid spanning unsurveyed areas.
u=train-c;u/=np.linalg.norm(u,axis=1)[:,None]
axis=np.mean(u,axis=0);axis/=np.linalg.norm(axis)
helper=np.array([0.,0.,1.]) if abs(axis[2])<.9 else np.array([1.,0.,0.])
ex=np.cross(helper,axis);ex/=np.linalg.norm(ex);ey=np.cross(axis,ex)
good=u@axis>.05;u=u[good]
assert len(u)>100,"Insufficient observed dome angular coverage"
# azimuthal equidistant local projection
dot=np.clip(u@axis,-1,1);theta=np.arccos(dot);factor=theta/np.maximum(np.sin(theta),1e-8)
uv=np.column_stack((u@ex,u@ey))*factor[:,None]
# bin angular samples, select real directions, not fabricated geometry
_,idx=np.unique(np.floor(uv/.035).astype(int),axis=0,return_index=True)
uv=uv[idx];u=u[idx]
v=c+r*u
tri=Delaunay(uv).simplices
keep=np.max(np.linalg.norm(uv[tri]-uv[np.roll(tri,-1,axis=1)],axis=2),axis=1)<.14
tri=tri[keep]
assert len(tri)>10,"Insufficient fitted surface connectivity"
# Orient outward relative to sphere centre
flip=np.einsum("ij,ij->i",np.cross(v[tri[:,1]]-v[tri[:,0]],v[tri[:,2]]-v[tri[:,0]]),v[tri[:,0]]-c)<0
tri[flip]=tri[flip][:,[0,2,1]]
np.savetxt(P/"scan.xyz",p,fmt="%.5f")
m={"units":"m","center":c.tolist(),"radius":float(r),"vertices":v.tolist(),"triangles":tri.tolist(),"scanPoints":len(p),"sourceRows":total,"heldOutPoints":len(test),"heldOutRMSEmm":rmse*1000,"heldOutMAEmm":float(np.mean(np.abs(err))*1000),"within50mm":float(np.mean(np.abs(err)<=.05)),"sourceOrigin":origin.tolist(),"sourceScaleAssumed":scale,"referenceScore":None,"method":"Robust sphere fit; observed angular patch only; held-out scan residuals, not independent BIM accuracy."}
(P/"model.json").write_text(json.dumps(m,separators=(",",":")))
# IFC4 semantic roof surface: no invented thickness, no watertight solid claim.
L=[]
def add(s):L.append(f"#{len(L)+1}={s};");return f"#{len(L)}"
def guid(n):return "'"+str(n).zfill(22)+"'"
def pt(q):return add("IFCCARTESIANPOINT(("+",".join(f"{x:.7f}" for x in q)+"))")
ax=add(f"IFCAXIS2PLACEMENT3D({pt([0,0,0])},$,$)")
ctx=add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,0.00001,{ax},$)")
unit=add("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)")
units=add(f"IFCUNITASSIGNMENT(({unit}))")
proj=add(f"IFCPROJECT({guid(1)},$,'Diana dome',$,$,$,$,({ctx}),{units})")
pl=add(f"IFCLOCALPLACEMENT($,{ax})")
site=add(f"IFCSITE({guid(2)},$,'Baia',$,$,{pl},$,$,.ELEMENT.,$,$,$,$,$)")
building=add(f"IFCBUILDING({guid(3)},$,'Temple of Diana',$,$,{pl},$,$,.ELEMENT.,$,$,$)")
add(f"IFCRELAGGREGATES({guid(4)},$,$,$,{proj},({site}))")
add(f"IFCRELAGGREGATES({guid(5)},$,$,$,{site},({building}))")
coords=add("IFCCARTESIANPOINTLIST3D(("+",".join("("+",".join(f"{x:.7f}" for x in q)+")" for q in v)+"))")
faces=add(f"IFCTRIANGULATEDFACESET({coords},$,.F.,("+",".join("("+",".join(str(int(i)+1) for i in t)+")" for t in tri)+"),$)")
rep=add(f"IFCSHAPEREPRESENTATION({ctx},'Body','Tessellation',({faces}))")
shape=add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
roof=add(f"IFCROOF({guid(6)},$,'Fitted dome intrados',$,$,{pl},{shape},'DOME-01',.DOME_ROOF.)")
add(f"IFCRELCONTAINEDINSPATIALSTRUCTURE({guid(7)},$,$,$,({roof}),{building})")
(P/"dome.ifc").write_text("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [ReferenceView]'),'2;1');\nFILE_NAME('dome.ifc','2026-12-12T00:00:00',('MEMO'),('MEMO'),'MEMO','MEMO','');\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"+"\n".join(L)+"\nENDSEC;\nEND-ISO-10303-21;\n")
(P/"provenance.json").write_text(json.dumps({"author":"Graziano Mario Valenti","title":"Intrados of the dome of the Temple of Diana in Baia","doi":"10.5281/zenodo.8206735","license":"CC BY 4.0","source":URL,"md5":MD5,"processing":"Uniform reservoir sample, local origin, robust sphere fit, angular triangulation; no independent reference BIM."},indent=2))
print(json.dumps({k:v for k,v in m.items() if k not in ("vertices","triangles")},indent=2))
