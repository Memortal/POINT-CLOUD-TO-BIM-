"""Experimental Undet coordinate reader, verified on Office building.7z.
Coordinates only: unknown attribute bytes are intentionally not interpreted.
"""
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import math, zipfile
import numpy as np

LAYOUT={"grid.pts":24,"gridskelet.coordpts":12}

def layout(path):
    p=Path(path);name=p.name.lower()
    if name not in LAYOUT:return None
    stride=LAYOUT[name]
    if p.stat().st_size<stride or p.stat().st_size%stride:return None
    # A standard text Grid.pts must remain on the text reader path.
    with p.open("rb") as f: head=f.read(4096)
    if name=="grid.pts" and all(b in b"0123456789.eE+- \t\r\n" for b in head):return None
    return stride

def read_binary(path,limit=500000,crop=None):
    stride=layout(path)
    if stride is None:raise ValueError("Unsupported Undet coordinate layout")
    rows=np.memmap(path,mode="r",dtype="<f4").reshape(-1,stride//4)[:,:3]
    # Scan every coordinate for validity, then sample evenly across selected records.
    lo,hi=(np.asarray(crop,dtype=float).reshape(2,3) if crop is not None else (None,None))
    if lo is not None and (not np.isfinite([lo,hi]).all() or np.any(lo>=hi)):raise ValueError("Invalid crop")
    def chunk_iter():
        for start in range(0,len(rows),250000):
            q=np.asarray(rows[start:start+250000])
            if not np.isfinite(q).all() or np.max(np.abs(q))>1e7:
                raise ValueError("Invalid coordinates; unsupported binary variant or coordinate range")
            if lo is not None:q=q[np.all((q>=lo)&(q<=hi),axis=1)]
            yield q
    total=0;minimum=np.full(3,np.inf);maximum=-minimum
    for q in chunk_iter():
        if len(q):
            total+=len(q);minimum=np.minimum(minimum,q.min(0));maximum=np.maximum(maximum,q.max(0))
    if total<20 or np.count_nonzero(maximum-minimum>.001)<2:raise ValueError("Too few points or degenerate geometry")
    step=max(1,math.ceil(total/limit)) if limit else 1
    selected=[];offset=0
    for q in chunk_iter():
        selected.append(q[(-offset)%step::step].copy());offset+=len(q)
    return np.concatenate(selected).astype(np.float64)

def archive_member(names):
    choices=[]
    for name in names:
        p=PurePosixPath(name.replace("\\","/"))
        if p.is_absolute() or ".." in p.parts or ":" in name:continue
        if p.name.lower() in LAYOUT:choices.append((0 if p.name.lower()=="grid.pts" else 1,name))
    if not choices:raise ValueError("No supported Undet coordinate file in archive")
    choices.sort()
    if sum(priority==choices[0][0] for priority,_ in choices)>1:raise ValueError("Multiple coordinate grids; extract the desired project first")
    return choices[0][1]

def read_archive(path,limit=500000,crop=None):
    # Extract only the selected coordinate file into temporary storage.
    with TemporaryDirectory(prefix="memo-undet-") as tmp:
        if Path(path).suffix.lower()==".zip":
            with zipfile.ZipFile(path) as z:
                name=archive_member(z.namelist());info=z.getinfo(name)
                if info.file_size>2_000_000_000:raise ValueError("Coordinate file exceeds 2 GB import limit")
                target=Path(tmp)/PurePosixPath(name.replace("\\","/")).name
                with z.open(info) as src,target.open("wb") as dst:
                    import shutil
                    shutil.copyfileobj(src,dst,1024*1024)
        else:
            try:import py7zr
            except ImportError as e:raise ValueError("Install py7zr or extract Grid.pts / GridSkelet.coordpts first") from e
            with py7zr.SevenZipFile(path,"r") as z:
                name=archive_member(z.getnames())
                info=next(i for i in z.list() if i.filename==name)
                if info.uncompressed is None or info.uncompressed>2_000_000_000:raise ValueError("Coordinate file exceeds 2 GB import limit")
                # Write through a bounded factory into one fixed path, not archive-supplied filesystem paths.
                from py7zr.io import Py7zIO,WriterFactory
                target=Path(tmp)/PurePosixPath(name.replace("\\","/")).name
                class Sink(Py7zIO):
                    def __init__(self):self.f=target.open("w+b")
                    def write(self,s):
                        if self.f.tell()+len(s)>2_000_000_000:raise ValueError("Archive expansion limit")
                        return self.f.write(s)
                    def read(self,size=None):return self.f.read(-1 if size is None else size)
                    def seek(self,offset,whence=0):return self.f.seek(offset,whence)
                    def flush(self):self.f.flush()
                    def size(self):return target.stat().st_size
                    def close(self):self.f.flush()
                class Factory(WriterFactory):
                    def __init__(self):self.sink=None
                    def create(self,filename):
                        if filename!=name or self.sink is not None:raise ValueError("Unexpected archive output")
                        self.sink=Sink();return self.sink
                factory=Factory()
                try:z.extract(targets=[name],factory=factory)
                finally:
                    if factory.sink:factory.sink.f.close()
        return read_binary(target,limit,crop)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file");p.add_argument("--out",default="office-sample.xyz")
    p.add_argument("--limit",type=int,default=500000);p.add_argument("--crop",type=float,nargs=6)
    p.add_argument("--scale",type=float,default=1,help="Source coordinate units to metres")
    a=p.parse_args()
    if not 20<=a.limit<=5000000 or not math.isfinite(a.scale) or a.scale<=0:p.error("Invalid point limit or scale")
    reader=read_archive if Path(a.file).suffix.lower() in (".7z",".zip") else read_binary
    q=reader(a.file,a.limit,a.crop)*a.scale
    np.savetxt(a.out,q,fmt="%.6f")
    print(len(q),"sampled points; bounds",q.min(0),q.max(0))
