// Orthogonal survey analysis. Extract observed coverage and test rectangular enclosures.
function spatialPlan(p){
 let x0=Infinity,y0=Infinity,X=-Infinity,Y=-Infinity,hist=new Map()
 for(let i=0;i<p.length;i+=3){
  x0=Math.min(x0,p[i]);y0=Math.min(y0,p[i+1]);X=Math.max(X,p[i]);Y=Math.max(Y,p[i+1])
  let k=Math.round(p[i+2]*20);hist.set(k,(hist.get(k)||0)+1)
 }
 const z=[...hist].sort((a,b)=>b[1]-a[1])[0][0]/20
 const step=.2,pad=9,W=Math.ceil((X-x0)/step)+2*pad,H=Math.ceil((Y-y0)/step)+2*pad,N=W*H
 x0-=step*pad;y0-=step*pad
 let hit=new Uint8Array(N),floor=[],mid=[],bins=[new Map(),new Map()]
 for(let i=0;i<p.length;i+=3){
  let x=p[i],y=p[i+1],h=p[i+2]-z
  hit[Math.floor((y-y0)/step)*W+Math.floor((x-x0)/step)]=1
  if(Math.abs(h)<.1)floor.push([x,y])
  if(h<.32||h>2.15)continue
  mid.push([x,y])
  for(let k of [0,1]){
   let at=k?y:x,v=k?x:y,key=Math.round(at*20)
   if(!bins[k].has(key))bins[k].set(key,[])
   bins[k].get(key).push([at,v,h])
  }
 }
 const morph=(m,r,grow)=>{
  for(let d of [1,W]){
   let t=new Uint8Array(N)
   for(let a=r*d;a<N-r*d;a++){
    for(let j=-r;j<=r;j++)if(m[a+j*d]===+grow){t[a]=1;break}
    if(!grow)t[a]=1-t[a]
   }
   m=t
  }
  return m
 }
 let mask=morph(morph(hit,3,true),3,false),seen=new Uint8Array(N),holes=[]
 for(let i=0;i<N;i++)if(!seen[i]){
  let q=[i],ext=false;seen[i]=1
  for(let j=0;j<q.length;j++){
   let a=q[j]
   if(a%W===0||a%W===W-1||a<W||a>=N-W){ext=true;continue}
   for(let b of [a-1,a+1,a-W,a+W])if(!seen[b]&&mask[b]===mask[i]){seen[b]=1;q.push(b)}
  }
  if(!mask[i]&&!ext){if(q.length<50)for(let a of q)mask[a]=1;else holes.push(q.length*step*step)}
  else if(mask[i]&&q.length<50)for(let a of q)mask[a]=0
 }
 let edges=[],area=0
 for(let i=0;i<N;i++)if(mask[i]){
  let x=x0+i%W*step,y=y0+Math.floor(i/W)*step
  area+=step*step
  for(let [d,u,v,s,t] of [[-1,0,0,0,1],[1,1,0,1,1],[-W,0,0,1,0],[W,0,1,1,1]])if(!mask[i+d])edges.push([x+step*u,y+step*v,x+step*s,y+step*t])
 }
 const lines=bins.map(bs=>{
  let out=[]
  for(let [key,pts] of bs){
   if(pts.length<25)continue
   let v=pts.map(t=>t[1]).sort((a,b)=>a-b)
   for(let i=0,j;i<v.length;i=j){
    j=i+1;while(j<v.length&&v[j]-v[j-1]<.78)j++
    let l=v[i],r=v[j-1]
    if(r-l<1.1||j-i<24||j-i<9*(r-l))continue
    let points=pts.filter(t=>t[1]>=l&&t[1]<=r)
    let a=points.map(t=>t[0]).sort((a,b)=>a-b),at=a[a.length>>1]
    if(a[Math.floor(a.length*.85)]-a[Math.floor(a.length*.15)]>.024)continue
    let cells=new Map()
    for(let [,b,h] of points){
     let m=Math.floor(b*3);cells.set(m,(cells.get(m)||0)|(h<.95?1:h<1.55?2:4))
    }
    if([...cells.values()].filter(v=>v!==1&&v!==2&&v!==4).length<1.1*(r-l))continue
    out.push({at,l,r,n:j-i,cells})
   }
  }
  return out.sort((a,b)=>a.at-b.at)
 })
 function score(f,l,r){
  if(f.l>l+.65||f.r<r-.65)return 0
  let yes=0,total=0
  for(let i=Math.floor(l*3);i<=Math.floor(r*3);i++){
   let v=f.cells.get(i);total++;if(v)yes+=v===1||v===2||v===4?.5:1
  }
  return yes/total
 }
 let candidates=[]
 for(let a of lines[0])for(let b of lines[0]){
  let x=a.at,X=b.at,w=X-x
  if(w<1.35||w>16)continue
  let ys=lines[1].filter(c=>score(c,x,X)>=.56&&c.at>=Math.max(a.l,b.l)-.65&&c.at<=Math.min(a.r,b.r)+.65)
  for(let c of ys)for(let d of ys){
   let y=c.at,Y=d.at,h=Y-y
   if(h<1.35||h>16||w*h<3)continue
   let sides=[score(a,y,Y),score(b,y,Y),score(c,x,X),score(d,x,X)]
   if(Math.min(...sides)<.56)continue
   if(lines[0].some(f=>f.at>x+.45&&f.at<X-.45&&score(f,y,Y)>.55)||ys.some(f=>f.at>y+.45&&f.at<Y-.45))continue
   // Resolve double faces toward the inside, allowing a single doorway gap.
   function inner(k,edge,sign,lo,hi){
    let best=edge
    for(let f of lines[k]){
     let delta=sign*(f.at-edge)
     if(delta<.055||delta>.26||delta<=sign*(best-edge))continue
     let u=Math.max(lo,f.l),v=Math.min(hi,f.r)
     if(v-u>.61*(hi-lo)&&score(f,u,v)>.55)best=f.at
    }
    return best
   }
   const ix=inner(0,x,1,y,Y),iy=inner(1,y,1,x,X),iw=inner(0,X,-1,y,Y)-ix,ih=inner(1,Y,-1,x,X)-iy
   if(iw<1.25||ih<1.25||iw*ih<3)continue
   let tiles=new Set()
   for(let [u,v] of floor)if(u>ix&&u<ix+iw&&v>iy&&v<iy+ih)tiles.add(Math.floor((u-ix)*5/iw)+5*Math.floor((v-iy)*5/ih))
   if(tiles.size<12)continue
   candidates.push({x:ix,y:iy,w:iw,h:ih,area:iw*ih,sides,floorCells:tiles.size,rank:sides.reduce((s,n)=>s+n,0)+tiles.size/25})
  }
 }
 let rooms=[]
 for(let a of candidates.sort((a,b)=>b.rank-a.rank||a.area-b.area)){
  if(rooms.some(b=>Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y))>.1*Math.min(a.area,b.area)))continue
  rooms.push(a)
 }
 let perimeter=edges.map(([x,y,X,Y])=>{
  let k=x===X?0:1,pos=k?y:x,v=k?x:y
  return [x,y,X,Y,lines[k].some(f=>Math.abs(f.at-pos)<.31&&f.l<=v+.2&&f.r>=v)]
 })
 // Trace closed rings with occupied cells on the left.
 let forward=new Map(),rings=[]
 for(let i=0;i<N;i++)if(mask[i])for(let [d,a,b] of [[-W,i,i+1],[1,i+1,i+1+W],[W,i+1+W,i+W],[-1,i+W,i]])if(!mask[i+d]){
  if(!forward.has(a))forward.set(a,[])
  forward.get(a).push(b)
 }
 while(forward.size){
  let start=forward.keys().next().value,cur=start,prev,points=[]
  do{
   let next=forward.get(cur),turn=next.indexOf(cur+({1:W,[-W]:1,'-1':-W,[W]:-1}[cur-prev]))
   let end=next.splice(turn<0?0:turn,1)[0]
   if(!next.length)forward.delete(cur)
   if(cur-prev!==end-cur)points.push([x0+(cur%W)*step,y0+Math.floor(cur/W)*step])
   prev=cur;cur=end
  }while(cur!==start)
  let signed=points.reduce((s,[x,y],i)=>{let [a,b]=points[(i+1)%points.length];return s+(x*b-y*a)/2},0)
  rings.push({type:signed>0?'SCAN_OUTLINE':'SCAN_GAP',signedArea:signed,points})
 }
 return {z,area,holes,rings,edges:perimeter,rooms,mid,lines:lines.map(ls=>ls.map(({cells,...a})=>a))}
}
if(typeof module!=='undefined')module.exports=spatialPlan
