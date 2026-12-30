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
  if(i%5000===0)progress(Math.round(50*i/n))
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
  if(h%3000===0)progress(50+Math.floor(34*h/seeds.length))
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
  if(i%5000===0)progress(85+Math.floor(14*i/n))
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
 progress(100)
 return {planes,labels}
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
