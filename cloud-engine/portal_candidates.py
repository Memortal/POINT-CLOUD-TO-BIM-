import numpy as np, shapely as sh,json
from scipy import ndimage as nd
from full_grid import layers
def detect(g,layout,origin):
 lim,w,f,runs=layers(g)
 outside=nd.binary_propagation(np.pad(np.ones((1,1),bool),((0,lim.shape[0]-1),(0,lim.shape[1]-1))),mask=~lim)
 rooms=layout['rooms']
 yy,xx=np.indices(lim.shape)
 zones=np.where(outside,-1,0)
 for i,r in enumerate(rooms):
  x,y=r['x'],r['y']
  sel=(xx>=int((x-origin[0])*20)-1)&(xx<=int((x+r['w']-origin[0])*20)+1)&(yy>=int((y-origin[1])*20)-1)&(yy<=int((y+r['h']-origin[1])*20)+1)
  mask=sh.contains_xy(sh.Polygon(r['points'],r['holes']),origin[0]+(xx[sel]+.5)/20,origin[1]+(yy[sel]+.5)/20)
  zones[sel]=np.where(mask,i+1,zones[sel])
 out=[]
 def label(n):return rooms[n-1]['id'] if n>0 else 'EXT' if n<0 else '?'
 for k,run in enumerate(runs):
  A=run.T if k else run
  Z=zones.T if k else zones
  G=g.transpose(0,2,1) if k else g
  for j in np.where(A.any(1))[0]:
   inds=np.flatnonzero(A[j])
   for m in np.flatnonzero((np.diff(inds)>=13)&(np.diff(inds)<=53)):
    l,h=inds[m]+1,inds[m+1]
    def side(sign):
     for step in range(2,14):
      if j+step*sign<0 or j+step*sign>=len(A):break
      a=Z[j+step*sign,l+3:h-3]
      val=np.bincount(a+1).argmax()-1
      if val and (a==val).mean()>=.55:return val
     return 0
    a,b=side(-1),side(1)
    if not a or not b or a==b:continue
    cut=G[:,j-2:j+3,l+2:h-2]
    free=(cut[3:6].sum(axis=(0,1))<10).mean()
    head=(cut[7:9].sum(axis=(0,1))>5).mean()
    floor=(cut[1].sum(axis=0)>1).mean()
    low=(cut[2].sum(axis=0)>2).mean()
    x,y=[origin[k]+(l+h)/40,origin[1-k]+(j+.5)/20][::1-2*k]
    out.append(dict(x=round(x,3),y=round(y,3),axis='VH'[1-k],width=(h-l)/20,a=label(a),b=label(b),free=round(float(free),2),head=round(float(head),2),floor=round(float(floor),2),low=round(float(low),2)))
 result=[]
 for v in sorted(out,key=lambda a:-(3*a['free']+a['floor']+a['head']-a['low'])):
  if any(np.hypot(v['x']-u['x'],v['y']-u['y'])<.55 for u in result):continue
  result.append(v)
 return result
