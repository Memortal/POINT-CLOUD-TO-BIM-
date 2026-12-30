// Fit connected planar patches without architectural labels. Input units are metres.
function segment(p,r,t,minSize,progress=()=>{}){
 const n=p.length/3,labels=new Int32Array(n),grid=new Map(),keys=new Float64Array(n)
 const key=(x,y,z)=>x+y*32768+z*1073741824
 for(let i=0;i<n;i++){
  const a=3*i,k=key(Math.floor(p[a]/r),Math.floor(p[a+1]/r),Math.floor(p[a+2]/r))
  keys[i]=k
  if(!grid.has(k))grid.set(k,[])
  grid.get(k).push(i)
 }
 const shifts=[]
 for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)for(let k=-1;k<=1;k++)shifts.push(key(i,j,k))
 function near(i){
  let out=[],a=i*3
  for(const shift of shifts){
   const bag=grid.get(keys[i]+shift)
   if(bag)for(let j of bag){
    let b=j*3
    if((p[b]-p[a])**2+(p[b+1]-p[a+1])**2+(p[b+2]-p[a+2])**2<=r*r)out.push(j)
   }
  }
  return out
 }
 function fit(ids){
  let x=0,y=0,z=0,m=ids.length
  for(let i of ids){x+=p[3*i];y+=p[3*i+1];z+=p[3*i+2]}
  x/=m;y/=m;z/=m
  let xx=0,yy=0,zz=0,xy=0,xz=0,yz=0
  for(let i of ids){
   let a=p[3*i]-x,b=p[3*i+1]-y,c=p[3*i+2]-z
   xx+=a*a;yy+=b*b;zz+=c*c;xy+=a*b;xz+=a*c;yz+=b*c
  }
  let A=[xx,xy,xz,xy,yy,yz,xz,yz,zz],V=[1,0,0,0,1,0,0,0,1]
  for(let h=0;h<10;h++){
   let u=0,v=1
   if(Math.abs(A[2])>Math.abs(A[1]))v=2
   if(Math.abs(A[5])>Math.abs(A[v])){u=1;v=2}
   if(Math.abs(A[3*u+v])<1e-13)break
   let q=.5*Math.atan2(2*A[3*u+v],A[4*v]-A[4*u]),c=Math.cos(q),s=Math.sin(q)
   for(let M of [A,V])for(let k=0;k<9;k+=3){
    let a=M[k+u],b=M[k+v];M[k+u]=a*c-b*s;M[k+v]=a*s+b*c
   }
   for(let k=0;k<3;k++){
    let a=A[3*u+k],b=A[3*v+k];A[3*u+k]=a*c-b*s;A[3*v+k]=a*s+b*c
   }
  }
  let [j,k]=[0,1,2].sort((a,b)=>A[4*a]-A[4*b])
  let a=V[j],b=V[j+3],c=V[j+6]
  if((Math.abs(c)>.6?c:Math.abs(a)>Math.abs(b)?a:b)<0){a=-a;b=-b;c=-c}
  return {a,b,c,d:a*x+b*y+c*z,center:[x,y,z],rms:Math.sqrt(Math.max(0,A[4*j]/m)),spread:Math.sqrt(Math.max(0,A[4*k]/m))}
 }
 const dist=(f,i)=>Math.abs(f.a*p[3*i]+f.b*p[3*i+1]+f.c*p[3*i+2]-f.d)
 const normals=new Array(n),seeds=[],marks=new Int32Array(n)
 for(let i=0;i<n;i++){
  if(i%5000===0)progress(Math.round(18*i/n))
  let nb=near(i)
  if(nb.length<7)continue
  let f=fit(nb)
  if(f.spread>r*.105&&f.rms<Math.min(t*.78,r*.09)&&f.rms<f.spread*.3){
   normals[i]=f;seeds.push(i)
  }
 }
 seeds.sort((i,j)=>normals[i].rms-normals[j].rms)
 const planes=[]
 for(let h=0;h<seeds.length;h++){
  if(h%3000===0)progress(18+Math.floor(15*h/seeds.length))
  const seed=seeds[h]
  if(labels[seed]||marks[seed]<0)continue
  let ids=[seed],f=normals[seed],update=14
  marks[seed]=h+1
  for(let k=0;k<ids.length;k++){
   if(k===update){f=fit(ids);update*=2}
   for(let j of near(ids[k])){
    if(labels[j]||marks[j]===h+1)continue
    const g=normals[j]
    if(!g||Math.abs(f.a*g.a+f.b*g.b+f.c*g.c)<.955||dist(f,j)>t)continue
    marks[j]=h+1;ids.push(j)
   }
  }
  if(ids.length<minSize){for(let j of ids)marks[j]=-1;continue}
  for(let k=0;k<3;k++){f=fit(ids);ids=ids.filter(j=>dist(f,j)<=t);if(ids.length<minSize)break}
  if(ids.length<minSize||f.spread<r*.17)continue
  const id=planes.length+1
  let sum=0,max=0
  for(let j of ids){labels[j]=id;let delta=dist(f,j);sum+=delta**2;max=Math.max(max,delta)}
  planes.push({...f,id,count:ids.length,rms:Math.sqrt(sum/ids.length),max})
 }
 // One boundary pass. Require two seed neighbours and a matching plane distance.
 const base=labels.slice(),votes=new Uint16Array(planes.length+1)
 for(let i=0;i<n;i++){
  if(i%5000===0)progress(33+Math.floor(10*i/n))
  if(base[i])continue
  let best=0,delta=t,nb=near(i)
  for(let j of nb){
   let id=base[j];if(!id||++votes[id]<2)continue
   let f=planes[id-1],d=dist(f,i)
   if(d<delta){best=id;delta=d}
  }
  for(let j of nb)votes[base[j]]=0
  if(best){
   labels[i]=best;let f=planes[best-1]
   f.rms=Math.sqrt((f.count*f.rms*f.rms+delta*delta)/(f.count+1));f.max=Math.max(f.max,delta);f.count++
  }
 }
 // Refine residuals with local RANSAC, followed by constrained region growth.
 const initial=labels.reduce((s,v)=>s+(v!==0),0),baseCount=planes.length
 const eps=Math.min(.012,t*.76),small=Math.max(10,Math.ceil(minSize*.43))
 const sq=(i,j)=>(p[3*i]-p[3*j])**2+(p[3*i+1]-p[3*j+1])**2+(p[3*i+2]-p[3*j+2])**2
 const adj=new Array(n),seeds2=[],local=new Array(n)
 function neighbors(i){
  if(adj[i])return adj[i]
  let ids=near(i).filter(j=>!base[j]&&j!==i)
  ids.sort((a,b)=>sq(i,a)-sq(i,b))
  return adj[i]=ids.slice(0,32)
 }
 function propose(i,nb){
  let best=0,inliers=null
  for(let turn=0;turn<22;turn++){
   const u=nb[(turn*7+1)%nb.length],v=nb[(turn*11+Math.floor(turn/4)+3)%nb.length]
   if(u===v)continue
   const x=p[3*i],y=p[3*i+1],z=p[3*i+2],ax=p[3*u]-x,ay=p[3*u+1]-y,az=p[3*u+2]-z,bx=p[3*v]-x,by=p[3*v+1]-y,bz=p[3*v+2]-z
   let a=ay*bz-az*by,b=az*bx-ax*bz,c=ax*by-ay*bx,m=Math.hypot(a,b,c)
   if(m<r*r*.008)continue
   a/=m;b/=m;c/=m
   let f={a,b,c,d:a*x+b*y+c*z},pts=[i],score=0
   for(const j of nb){
    const d=dist(f,j)
    if(d<=eps){pts.push(j);score+=1-.6*(d/eps)**2}
   }
   if(score>best){best=score;inliers=pts}
  }
  if(!inliers||inliers.length<7||best<.29*nb.length)return
  const f=fit(inliers)
  if(f.spread<Math.max(r*.055,3*f.rms)||dist(f,i)>eps)return
  f.score=best/(1+f.rms/eps)
  return f
 }
 for(let i=0;i<n;i++){
  if(i%4000===0)progress(43+Math.floor(15*i/n))
  if(labels[i])continue
  let nb=neighbors(i).filter(j=>!labels[j])
  if(nb.length<6)continue
  let f=propose(i,nb)
  if(f){local[i]=f;seeds2.push(i)}
 }
 seeds2.sort((i,j)=>local[j].score-local[i].score)
 marks.fill(0)
 const align=(f,g)=>Math.abs(f.a*g.a+f.b*g.b+f.c*g.c)
 for(let h=0;h<seeds2.length;h++){
  if(h%1000===0)progress(58+Math.floor(9*h/seeds2.length))
  const seed=seeds2[h]
  if(labels[seed])continue
  let f=local[seed],ids=[seed],update=12,token=h+1
  marks[seed]=token
  for(let k=0;k<ids.length;k++){
   if(k===update){f=fit(ids);update*=2}
   let i=ids[k]
   if(k&&(!local[i]||align(f,local[i])<.90))continue
   for(let j of neighbors(i)){
    if(labels[j]||marks[j]===token||dist(f,j)>eps)continue
    if(local[j]&&align(f,local[j])<.75)continue
    marks[j]=token;ids.push(j)
   }
  }
  if(ids.length<small)continue
  for(let k=0;k<3;k++){
   f=fit(ids);ids=ids.filter(j=>dist(f,j)<=eps)
   if(ids.length<small)break
  }
  if(ids.length<small||f.spread<Math.max(.085*r,4*f.rms)||f.rms>eps*.6)continue
  let id=planes.length+1,sum=0,max=0
  for(let j of ids){labels[j]=id;let d=dist(f,j);sum+=d*d;max=Math.max(max,d)}
  planes.push({...f,id,count:ids.length,rms:Math.sqrt(sum/ids.length),max,method:'local consensus'})
 }
 // Extend existing planes only with independent support from three nearby labels.
 const counts=new Uint32Array(planes.length+1)
 for(let pass=0;pass<3;pass++){
  const fixed=labels.slice()
  for(let i=0;i<n;i++){
   if(labels[i])continue
   let nb=near(i),best=0,delta=t
   for(let j of nb){
    const id=fixed[j]
    if(!id||++counts[id]!==3)continue
    let f=planes[id-1],d=dist(f,i)
    if(d<delta&&(!local[i]||align(f,local[i])>.85)){best=id;delta=d}
   }
   for(let j of nb)counts[fixed[j]]=0
   if(best){labels[i]=best;let f=planes[best-1];f.rms=Math.sqrt((f.count*f.rms*f.rms+delta**2)/(f.count+1));f.max=Math.max(f.max,delta);f.count++}
  }
  progress(68+pass*2)
 }
 // Larger neighborhoods on sparse residuals. Reuse the same point tolerance.
 const extended=[]
 for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++)for(let k=-2;k<=2;k++)extended.push(key(i,j,k))
 function wide(i,limit,skipAssigned){
  const nb=[]
  for(const delta of extended){
   let bag=grid.get(keys[i]+delta)
   if(bag)for(let j of bag)if(i!==j&&(!skipAssigned||!labels[j])&&sq(i,j)<=limit*limit)nb.push(j)
  }
  return nb.sort((a,b)=>sq(i,a)-sq(i,b))
 }
 const sparse=[]
 for(let i=0;i<n;i++){
  if(i%5000===0)progress(73+Math.floor(9*i/n))
  if(labels[i])continue
  const nb=wide(i,1.85*r,true).slice(0,36)
  if(nb.length<small-1)continue
  const f=propose(i,nb)
  if(f)sparse.push({i,f,nb})
 }
 sparse.sort((a,b)=>b.f.score-a.f.score)
 for(let {i,f,nb} of sparse){
  if(labels[i])continue
  let ids=[i,...nb.filter(j=>!labels[j]&&dist(f,j)<=eps)]
  if(ids.length<small)continue
  f=fit(ids)
  ids=ids.filter(j=>dist(f,j)<=eps)
  if(ids.length<small||f.spread<Math.max(.15*r,5*f.rms)||f.rms>.55*eps)continue
  let id=planes.length+1,sum=0,max=0
  for(const j of ids){labels[j]=id;let d=dist(f,j);sum+=d*d;max=Math.max(max,d)}
  planes.push({...f,id,count:ids.length,rms:Math.sqrt(sum/ids.length),max,method:'sparse consensus'})
 }
 // For non-planar residuals report a local tangent disc, without changing plane IDs.
 // A seed is never used in its own normal estimation. Unreliable normals are flagged.
 let localCount=0,weakCount=0
 let coarse
 function expand(i){
  if(!coarse){
   coarse=new Map()
   for(let j=0;j<n;j++){
    let k=coarseKey(j)
    if(!coarse.has(k))coarse.set(k,[])
    coarse.get(k).push(j)
   }
  }
  let ids=[]
  for(let delta of extended)for(let j of coarse.get(coarseKey(i)+delta)||[])if(j!==i)ids.push(j)
  return ids.sort((a,b)=>sq(i,a)-sq(i,b)).slice(0,12)
 }
 const coarseKey=i=>key(...[0,1,2].map(k=>Math.floor(p[i*3+k]/Math.max(1,4*r))))
 const discs=new Float32Array(n*6)
 for(let i=0;i<n;i++){
  if(i%4000===0)progress(83+Math.floor(16*i/n))
  if(labels[i])continue
  let ids=near(i).filter(j=>j!==i).sort((a,b)=>sq(i,a)-sq(i,b))
  if(ids.length<12)ids=wide(i,2*r,false)
  let distant=ids.length<6
  if(distant)ids=expand(i)
  if(ids.length<6)continue
  let chosen=null,quality=Infinity
  for(let count of [7,13,23]){
   if(ids.length<Math.min(count,6))break
   const nb=ids.slice(0,count),g=fit(nb)
   if(g.spread<.001||!Number.isFinite(g.rms))continue
   let offset=dist(g,i),score=(offset+g.rms)/g.spread
   if(score<quality){quality=score;chosen={g,offset}}
   if(ids.length<=count)break
  }
  if(!distant&&(!chosen||quality>.55||chosen.offset>t||chosen.g.rms>t)){
   let pool=ids.slice(0,22),model=propose(pool[0],pool.slice(1))
   if(model){
    const inliers=pool.filter(j=>dist(model,j)<=eps)
    if(inliers.length>=7){
     const g=fit(inliers),offset=dist(g,i),score=(g.rms+offset)/g.spread
     if(g.spread>.05*r&&score<quality&&offset<=t&&g.rms<=t){chosen={g,offset};quality=score}
    }
   }
  }
  if(!chosen)continue
  let {g,offset}=chosen
  let size=Math.min(.28*r,.55*Math.sqrt(sq(i,ids[1])||sq(i,ids[5])))
  if(!(size>0))continue
  const reliable=!distant&&g.rms<=t&&offset<=t&&quality<=.55
  if(reliable)localCount++;else weakCount++
  discs.set([g.a,g.b,g.c,size,g.rms,offset],6*i)
  if(!reliable)discs[6*i+3]*=-1
 }
 progress(100)
 return {planes,labels,initial,baseCount,discs,localCount,weakCount}
}
if(typeof module!=='undefined')module.exports=segment
// Project onto a local plane frame and retain occupied cells only.
// Cell area is sampled support and is not a surveyed boundary.
function supports(p,labels,planes,r){
 const cell=r*.51
 let patches=planes.map(f=>{
  let {a,b,c}=f,U=Math.abs(c)<.85?[-b,a,0]:[c,0,-a],length=Math.hypot(...U)
  U=U.map(x=>x/length)
  let [l,m,n]=U,V=[b*n-c*m,c*l-a*n,a*m-b*l]
  return {U,V,cells:new Set(),base:[a*f.d,b*f.d,c*f.d],cell}
 })
 for(let i=0;i<labels.length;i++){
  if(!labels[i])continue
  const patch=patches[labels[i]-1],x=p[3*i],y=p[3*i+1],z=p[3*i+2]
  const pos=([a,b,c])=>Math.floor((a*x+b*y+c*z)/cell)
  patch.cells.add(65536*pos(patch.U)+pos(patch.V)+32768)
 }
 return patches
}
function vertices(patch,key){
 const i=Math.floor(key/65536),j=key-i*65536-32768
 let {U,V,cell,base}=patch
 return [[i,j],[i+1,j],[i+1,j+1],[i,j+1]].map(([a,b])=>base.map((x,k)=>x+cell*(a*U[k]+b*V[k])))
}
function objText(patches,id){
 let lines=['# planar support grid, metres, Z up'],k=1
 patches.forEach((patch,j)=>{
  if(id&&j+1!==id)return
  lines.push('o P'+(j+1))
  const seen=new Map()
  for(const key of patch.cells){
   let vs=vertices(patch,key),indices=[key,key+65536,key+65537,key+1].map((offset,h)=>{
    if(!seen.has(offset)){seen.set(offset,k++);lines.push('v '+vs[h].map(t=>t.toFixed(6)).join(' '))}
    return seen.get(offset)
   })
   lines.push('f '+indices.join(' '))
  }
 })
 return lines.join('\n')
}
if(typeof module!=='undefined')Object.assign(module.exports,{supports,vertices,objText})
