"""Loopback-only worker. Run from lab. No arbitrary file paths or shell execution."""
from http.server import SimpleHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
from tempfile import TemporaryDirectory
import math, zipfile, hashlib
import numpy as np
from build import prepare,reconstruct,json,glob,write
from undet import read_binary
data=prepare(sorted(glob.glob('../real/hl2-c-*/scan.xyz')))
ORIGIN='http://127.0.0.1:8000'
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory='..',**kwargs)
    def reply(self,body,status=200,kind='application/json'):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path=='/health-recon':
            if self.headers.get('Host')!='127.0.0.1:8000':return self.send_error(403)
            return self.reply(b'{"undet":true,"multistorey":true}')
        super().do_GET()
    def do_POST(self):
        if self.headers.get('Origin')!=ORIGIN or self.headers.get('Host')!='127.0.0.1:8000':
            return self.send_error(403)
        url=urlsplit(self.path)
        try:
            length=int(self.headers['Content-Length'])
            if url.path=='/rebuild':
                if not 0<length<=100000:raise ValueError('Request size limit')
                req=json.loads(self.rfile.read(length))
                if not .06<=req['step']<=.2 or not .1<=req['gap']<=.8:raise ValueError('Check cell and gap values')
                out=reconstruct(data,req['mode']=='auto',req['step'],req['gap'],req)
                return self.reply(json.dumps(out,default=lambda a:a.item(),allow_nan=False).encode())
            if url.path=='/convert-multistorey':
                if not 0<length<=1500000000:raise ValueError('File exceeds 1.5 GB limit')
                req=parse_qs(url.query)
                names={'grid.pts':'Grid.pts','gridskelet.coordpts':'GridSkelet.coordpts'}
                name=names.get(req['name'][0].lower())
                if name is None or req.get('interior')!=['yes']:raise ValueError('Supported file and confirmed interior coverage required')
                scale=float(req['scale'][0]);crop=[float(x) for x in req['crop'][0].split(',')]
                levels=[float(x) for x in req['levels'][0].split(',')];cap=int(req['cap'][0])
                if len(crop)!=6 or not 1e-6<=scale<=1e6:raise ValueError('Invalid crop or scale')
                from multistorey import run
                with TemporaryDirectory(prefix='memo-multistorey-') as tmp:
                    root=Path(tmp);raw=root/name
                    with raw.open('wb') as f:
                        left=length
                        while left:
                            chunk=self.rfile.read(min(left,1024*1024))
                            if not chunk:raise ValueError('Incomplete file upload')
                            f.write(chunk);left-=len(chunk)
                    result=root/'result'
                    run(raw,crop,levels,scale,result,cap)
                    bundle=root/'building.zip'
                    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
                        for p in result.rglob('*'):
                            if p.is_file():z.write(p,p.relative_to(result))
                    return self.reply(bundle.read_bytes(),kind='application/zip')
            if url.path=='/convert-undet':
                if not 0<length<=1500000000:raise ValueError('File exceeds 1.5 GB limit')
                req=parse_qs(url.query)
                name=req['name'][0].lower()
                if name not in ('grid.pts','gridskelet.coordpts'):raise ValueError('Unsupported coordinate filename')
                name='Grid.pts' if name=='grid.pts' else 'GridSkelet.coordpts'
                scale=float(req['scale'][0]);b=np.array([float(x) for x in req['crop'][0].split(',')]);cap=int(req['cap'][0])
                if not math.isfinite(scale) or not 1e-6<=scale<=1e6 or len(b)!=6 or not np.isfinite(b).all():raise ValueError('Invalid units or crop')
                size=b[3:]-b[:3]
                if not 2<=size[2]<=6 or min(size[:2])<=0 or max(size[:2])>80 or not 20000<=cap<=500000:raise ValueError('Select one storey within 80 x 80 m and a supported sample limit')
                from recon import optimize,audit_graph
                from recon_v2 import refine_topology,opening_evidence
                from export_ifc import export
                with TemporaryDirectory(prefix='memo-convert-') as tmp:
                    root=Path(tmp);raw=root/name
                    with raw.open('wb') as f:
                        left=length
                        while left:
                            chunk=self.rfile.read(min(left,1024*1024))
                            if not chunk:raise ValueError('Incomplete file upload')
                            f.write(chunk);left-=len(chunk)
                    points=read_binary(raw,cap,b/scale)*scale
                    if len(points)<1000:raise ValueError('Too few points in crop')
                    # prepare() expects metric XYZ. Crop before decimation in read_binary.
                    xyz=root/'crop.xyz';np.savetxt(xyz,points,fmt='%.6f')
                    prepared=prepare([str(xyz)])
                    model,geometry=optimize(prepared,2)
                    model,topology=refine_topology(prepared,model,1)
                    openings=opening_evidence(prepared,model)
                    audit=audit_graph(model)
                    if not audit['passed']:raise ValueError('Graph validation failed: '+str(audit['issues']))
                    model['source']['files']=[name]
                    model['source']['cropMetres']=b.tolist()
                    model['source']['sourceScale']=scale
                    graph=root/'model.json';write(graph,model)
                    ifc=root/'model.ifc';products=export(model,ifc)
                    report=dict(schema='memo.recon/0.1',source=model['source'],optimization=geometry,topology=audit,topologyOptimization=topology,openingEvidence=openings,referenceUsed=False,ifcGeometryCount=products,graphSha256=hashlib.sha256(graph.read_bytes()).hexdigest(),nativeRvt='not generated; requires Revit 2027 runtime',scope='one cropped storey, inferred orthogonal architecture')
                    write(root/'report.json',report)
                    bundle=root/'reconstruction.zip'
                    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
                        for p in (graph,ifc,root/'report.json'):z.write(p,p.name)
                    return self.reply(bundle.read_bytes(),kind='application/zip')
            return self.send_error(404)
        except Exception as error:
            return self.reply(str(error).encode(),422,'text/plain; charset=utf-8')
HTTPServer(('127.0.0.1',8000),Handler).serve_forever()
