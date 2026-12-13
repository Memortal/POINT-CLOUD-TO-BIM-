"""Run from lab/. Reference validation is a separate process."""
import json,glob,argparse
from pathlib import Path
import numpy as np
import shapely as s
from ingest import prepare
from partition import partition,audit,segments
from evidence import wall,clusters

def write(path,obj):
    Path(path).write_text(json.dumps(obj,default=lambda x:x.item(),allow_nan=False,separators=(',',':'))+'\n')

def rings(poly):return [list(r.coords) for r in s.get_rings(poly)]

def reconstruct(data,auto=False,step=.1,gap=.4,review=None):
    p,n,labels,meta=data
    shell,zones=partition(*data,step,gap,auto)
    polys=[a for a,i in zones]
    history=[]
    if review:
        history=review['history']
        for edit in history:
            if edit['op']=='move':
                axis=edit['axis']
                def move(x):
                    x[x[:,axis]==edit['from'],axis]=edit['to']
                    return x
                shell=s.transform(shell,move)
                polys=[s.transform(r,move) for r in polys]
            if edit['op']=='merge':
                i,j=edit['indices']
                polys[i]=polys[i].union(polys[j]).simplify(0)
                polys.pop(j)
            if edit['op']=='split':
                from shapely.ops import split
                i=edit['index']
                a,b=split(polys[i],s.LineString(edit['line'])).geoms
                polys[i]=a
                polys.append(b)
            audit(shell,polys)
    metrics=audit(shell,polys)
    z=meta['floor']
    h=meta['ceiling']-z
    ids=['R%02d'%(i+1) for i in range(len(polys))]
    nodes=[]
    def node(id,category,parent,**fields):
        item=dict(id=id,category=category,parent=parent,level='L1',material=None,family=None,
                  host=None,rooms=[],connected=[],method='spatial hierarchy',status='inferred',
                  confidence=None,deviation=None,validation='unverified',revision=len(history))
        item.update(fields)
        nodes.append(item)
        return item
    node('Project','Project',None)
    node('Site','Site','Project')
    node('Building','Building','Site')
    node('L1','Level','Building',elevation=z,height=h,method='horizontal modes',status='estimated')
    node('B','Boundary','L1',loops=[rings(r) for r in s.get_parts(shell)],method='projected occupancy',validation='valid')
    for j,r in enumerate(s.get_parts(shell)):
        for k,hole in enumerate(r.interiors):
            node(f'V{j}-{k}','Void','B',ring=list(hole.coords),method='enclosed scan gap')
    node('F1','Floor','B',thickness=.2,method='footprint extrusion',rooms=ids)
    walls=[]
    cuts=[]
    opening=0
    for i,(a,b,ri) in enumerate(segments(polys)):
        info,holes=wall(p,n,a,b,z,h,len(ri)==2)
        wid='W%02d'%(i+1)
        rooms=[ids[j] for j in ri]
        w=node(wid,'Wall','B',start=a,end=b,rooms=rooms,height=h,**info)
        for edit in history:
            if edit["op"]=="width" and edit["edge"]==[list(a),list(b)]:
                if not .05<=edit["value"]<=.6:raise ValueError("Width outside review range")
                w.update(thickness=edit['value'],method='reviewed width',deviation=None)
        w['family']='Basic '+str(round(w['thickness']*1000))+' mm'
        walls.append(w)
        cuts.append(s.LineString([a,b]).buffer(w['thickness']/2,cap_style='square'))
        for hole in holes:
            opening+=1
            node('O%02d'%opening,hole.pop('category'),wid,host=wid,rooms=rooms,status='review',
                 method='local wall gap',**hole)
    band=s.union_all(cuts)
    metrics.update(wallArea=band.intersection(shell).area,net=0)
    exterior=[w for w in walls if len(w['rooms'])==1]
    metrics['boundarySupport']=sum(w['length']*w['confidence'] for w in exterior)/shell.length
    obj=0
    for i,r in enumerate(polys):
        net=r.difference(band)
        metrics['net']+=net.area
        room=ids[i]
        adj=sorted({j for w in walls if room in w['rooms'] for j in w['rooms'] if j!=room})
        name='Zone '+str(i+1)
        if not auto and not any(e["op"] in ("merge","split") for e in history) and all('hl2-c-' in f for f in meta['files']):
            name=json.load(open('../real/catalog.json'))[zones[i][1]]['name'].split(' / ')[1]
        node(room,'Room','B',name=name,loops=rings(r),gross=r.area,net=net.area,volume=r.area*h,
             perimeter=r.length,centroid=list(r.centroid.coords[0]),location=list(net.representative_point().coords[0]),
             connected=adj,method='vertical barriers' if auto else 'capture seeds',validation='partition checked')
        for item in clusters(p,net,z,h):
            obj+=1
            node('E%03d'%obj,item.pop('category'),room,rooms=[room],status='review',method='residual components',**item)
    cols=[v for v in nodes if v['category']=='Column']
    runs=[v for v in nodes if v['category'] in ('Pipe','Beam / duct')]
    for i,c in enumerate(cols):
        for b in cols[:i]:
            for axis in range(2):
                if abs(c['center'][axis]-b['center'][axis])<.09 and np.linalg.norm(np.subtract(c['center'],b['center']))>1:
                    node('G'+str(len(nodes)),'Grid','L1',axis=axis,coordinate=(c['center'][axis]+b['center'][axis])/2,
                         connected=[c['id'],b['id']],status='review',method='column alignment')
    for a in runs:
        a['connected']=[b['id'] for b in runs if b!=a and min(np.linalg.norm(np.subtract(x,y)) for x in a['endpoints'] for y in b['endpoints'])<.15]
    for v in nodes:
        for e in history:
            if e['op']=='review' and v['id']==e['id'] and e['anchor']==v.get('center',v.get('position',v.get('coordinate'))):
                v.update(status=e['status'],family=e.get('family'))
    return dict(units='m',mode='auto' if auto else 'seeded',step=step,gap=gap,source=meta,metrics=metrics,nodes=nodes,history=history)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('files',nargs='*')
    cli.add_argument('--scale',type=float,default=1)
    cli.add_argument('--review')
    cli.add_argument('--step',type=float,default=.1)
    cli.add_argument('--gap',type=float,default=.4)
    cli.add_argument('--auto',action='store_true')
    cli.add_argument('--out',default='model')
    args=cli.parse_args()
    data=prepare(args.files or sorted(glob.glob('../real/hl2-c-*/scan.xyz')),args.scale)
    review=json.load(open(args.review)) if args.review else None
    if review:
        args.step=review.get('step',args.step)
        args.gap=review.get('gap',args.gap)
    for auto in ([review['mode']=='auto'] if review else [True] if args.auto or len(args.files)==1 else [False,True]):
        m=reconstruct(data,auto,args.step,args.gap,review)
        write(args.out+('-auto' if auto else '')+'.json',m)
        print(m['mode'],m['metrics'])
