"""Loopback-only worker. Run from lab. No arbitrary file paths or shell execution."""
from http.server import SimpleHTTPRequestHandler,HTTPServer
from build import prepare,reconstruct,json,glob
data=prepare(sorted(glob.glob('../real/hl2-c-*/scan.xyz')))
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory='..',**kwargs)
    def do_POST(self):
        if self.path!='/rebuild' or self.headers.get('Origin')!='http://127.0.0.1:8000':
            return self.send_error(403)
        try:
            req=json.loads(self.rfile.read(min(100000,int(self.headers['Content-Length']))))
            if not .06<=req['step']<=.2 or not .1<=req['gap']<=.8:raise ValueError('Check cell and gap values')
            out=reconstruct(data,req['mode']=='auto',req['step'],req['gap'],req)
            body=json.dumps(out,default=lambda a:a.item(),allow_nan=False).encode()
            self.send_response(200)
            self.send_header('Content-Type','application/json')
        except Exception as error:
            self.send_response(422)
            body=str(error).encode()
        self.end_headers()
        self.wfile.write(body)
HTTPServer(('127.0.0.1',8000),Handler).serve_forever()
