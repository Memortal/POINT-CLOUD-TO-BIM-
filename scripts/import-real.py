#!/usr/bin/env python3
"""Download attributed HoloLens 2 captures, remove labels, and voxel downsample.
Original IFC references are kept separately; no registration is implied."""
import hashlib,json,pathlib,urllib.request,zipfile,io,re,shutil
import numpy as np
from plyfile import PlyData
ROOT=pathlib.Path("real")
ROOT.mkdir(exist_ok=True)
BASE="https://zenodo.org/records/24345251/files/"
SPECS={
"C":("948f9b0dfa9cc73870a62dcdd183152d","5730d02351ebfda8d02db14e3c880880"),
"D":("a2c3059c3bd8443a49c9e031730908f0","7c2d8533eaefd7c61f5c338a07c658df")}
def download(name,expected):
    req=urllib.request.Request(BASE+name+"?download=1",headers={"User-Agent":"MEMO-Scan-to-BIM research importer/1.0"})
    with urllib.request.urlopen(req,timeout=120) as f: data=f.read(60_000_000)
    if hashlib.md5(data).hexdigest()!=expected: raise ValueError("Checksum mismatch: "+name)
    return data
catalog=[]
for apt,(zh,ih) in SPECS.items():
    prefix=f"apartment{apt}_HL2_"
    raw=download(prefix+"labelled.zip",zh)
    reference=download(prefix+"reference.ifc",ih)
    refpath=ROOT/(prefix+"reference.ifc")
    refpath.write_bytes(reference)
    archive=zipfile.ZipFile(io.BytesIO(raw))
    members=sorted(x for x in archive.namelist() if x.lower().endswith(".ply") and not x.startswith("__MACOSX"))
    for i,member in enumerate(members,1):
        vertices=PlyData.read(io.BytesIO(archive.read(member)))["vertex"].data
        p=np.column_stack([vertices[k] for k in ("x","y","z")]).astype(float)
        p=p[np.isfinite(p).all(axis=1)]
        original=len(p)
        if original<100: continue
        # Average points per occupied 3 cm voxel; deterministic and label-free.
        key=np.floor(p/.03).astype(np.int64)
        _,inv=np.unique(key,axis=0,return_inverse=True)
        count=np.bincount(inv)
        p=np.column_stack([np.bincount(inv,weights=p[:,k])/count for k in range(3)])
        if len(p)>40000:
            rng=np.random.default_rng(101+i)
            p=p[np.sort(rng.choice(len(p),40000,replace=False))]
        if len(p)<100: continue
        stem=pathlib.PurePosixPath(member).stem
        ident=f"hl2-{apt.lower()}-{i:02d}"
        path=ROOT/ident;path.mkdir(exist_ok=True)
        np.savetxt(path/"scan.xyz",p,fmt="%.5f")
        provenance={"source":"HoloLens 2 apartment dataset for Scan-to-BIM","doi":"10.5281/zenodo.24345251","creators":["Alejandro Fernández Copóns","Juan Carlos Navares Vázquez","Pedro Arias","Jesus Balado Frias"],"license":"CC BY 4.0","licenseUrl":"https://creativecommons.org/licenses/by/4.0/","sourceArchive":BASE+prefix+"labelled.zip","archiveMD5":zh,"member":member,"sourcePoints":original,"points":len(p),"processing":"Discarded semantic labels; finite XYZ only; 3 cm voxel means; deterministic cap 40000 points.","capture":"Real headset-captured meshes sampled by the source authors; not raw laser returns.","coordinateFrame":"Source levelled Z-up metres; IFC independent unregistered frame in millimetres.","score":None}
        (path/"provenance.json").write_text(json.dumps(provenance,indent=2,ensure_ascii=False))
        catalog.append({"id":ident,"name":f"Apartment {apt} / {stem}","path":str(path),"reference":str(refpath),"points":len(p),"elements":0,"score":None})
if not catalog: raise RuntimeError("No rooms imported")
(ROOT/"catalog.json").write_text(json.dumps(catalog,indent=2))
print(f"Imported {len(catalog)} captured rooms")
