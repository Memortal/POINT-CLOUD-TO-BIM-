'use strict'
const $=s=>document.getElementById(s),canvas=$('view'),ctx=canvas.getContext('2d')
const stages=['Captured points','Exterior boundary','Spatial partition','Walls + floor','Hosted candidates','Structural review','Room components','Service review']
const groups={Room:['Room'],Wall:['Wall'],Opening:['Door','Window'],Structure:['Column','Grid','Beam / duct'],Residual:['Cluster','Pipe']}
let layers,model,report,reference,points,stage=3,selection,edits=[],table=[],dirty=false
let yaw=-.55,tilt=.92,zoom=1,pan=[0,0],perspective=false,drag,hits=[],measure=false,first,scale
const palette=['#75b7b6','#efba79','#96aadd','#d59782','#86c8a2','#c6a2d3','#aeb878','#91bad6']
const num=x=>typeof x==='number'?Number(x.toFixed(3)):x??'—'
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%'
const group=k=>model.nodes.filter(v=>groups[k]?.includes(v.category)||v.category===k)
const props=obj=>Object.entries(obj).map(([k,v])=>'<div>'+k+'<em>'+num(v)+'</em></div>').join('')
const worker=new Worker('lab/cloud.js')
worker.onerror=()=>{$('status').textContent='Scan worker failed. Reload to retry.'}
worker.onmessage=({data})=>{
 if(data.error){$('status').textContent=data.error;return}
 points=data;$('status').textContent=points.reduce((n,a)=>n+a.length/3,0).toLocaleString('en-US')+' points loaded · metres';draw()
}
async function load(){
 const suffix=$('mode').value
 const data=await Promise.all(['model','report','reference'].map(async n=>{
 const r=await fetch('lab/'+n+suffix+'.json');if(!r.ok)throw Error(n);return r.json()}))
 if(suffix!==$('mode').value)return
 ;[model,report,reference]=data
 edits=[];dirty=false
 if(!points)worker.postMessage(model.source)
 refresh()
}
function refresh(){
 const a=model.metrics,s=$('mode').value
 $('audit').innerHTML=props({'Gross m²':a.gross,'Net estimate m²':a.net,'Wall band m²':a.wallArea,'Gap / overlap m²':num(a.gap)+' / '+num(a.overlap),'Coverage':pct(a.coverage/100),'Edge support':pct(a.boundarySupport)})
 $('accuracy').innerHTML=dirty?'Revalidate edited model locally':props({'Net plan IoU':pct(report.netIoU),'Boundary MAE m':report.boundaryDistance.mae,'Matched walls':report.walls.matched+' / '+report.walls.reference,'Opening F1':pct(report.openingCandidates.f1)})
 $('links').innerHTML=Object.entries({'IFC4 shell':'model'+s+'.ifc','BIM graph':'model'+s+'.json','Accuracy report':'report'+s+'.json','Revit add-in source':'revit/Command.cs'}).map(([a,b])=>'<a download href="lab/'+b+'">'+a+' ↓</a>').join('')+(dirty?'<small>Original exports only</small>':'')
 $('tree').innerHTML=''
 for(const k in groups){
 const d=document.createElement('details'),list=group(k)
 d.innerHTML='<summary>'+k+' · '+list.length+'</summary>';d.open=k==='Room'
 for(const v of list){const b=document.createElement('button');b.textContent=v.id+'  '+(v.name||v.category);b.onclick=()=>select(v,true);d.append(b)}
 $('tree').append(d)
 }
 go(stage)
}
function go(i){
 stage=i
 $("layer").hidden=i!==0
 $('timeline').innerHTML=''
 stages.forEach((n,j)=>{const b=document.createElement('button');b.textContent='0'+j+'   '+n;b.className=i===j?'active':'';b.onclick=()=>go(j);$('timeline').append(b)})
 $('schedule').value=['Room','Room','Room','Wall','Opening','Structure','Residual','Residual'][i]
 schedule()
 select([model.nodes[3],group('Boundary')[0],group('Room')[0],group('Wall')[0],group('Opening')[0],group('Structure')[0],group('Cluster')[0],group('Pipe')[0]][i])
}
function schedule(){
 const k=$('schedule').value,items=group(k)
 const fields={Room:['id','name','gross','net','volume','connected'],Wall:['id','rooms','length','thickness','method','confidence'],Opening:['id','category','host','width','head','sill','status'],Structure:['id','category','rooms','points','status'],Residual:['id','category','rooms','points','status']}[k]
 table=[fields,...items.map(v=>fields.map(f=>num(v[f])))]
 $('count').textContent=items.length+' elements · m / m² / m³'
 $('rows').innerHTML='<table>'+table.map((r,i)=>'<tr>'+r.map(x=>i?'<td>'+x+'</td>':'<th>'+x+'</th>').join('')+'</tr>').join('')+'</table>'
 $('rows').querySelectorAll('tr').forEach((r,i)=>{if(i)r.onclick=()=>select(items[i-1],true)})
}
function edit(e){edits.push(e);$('message').textContent=edits.length+' queued edits. Rebuild locally to apply.'}
function select(v,reveal=false){
 if(reveal&&v){let i=v.category==='Room'?2:v.category==='Wall'?3:v.host?4:v.category==='Cluster'?6:v.category==='Pipe'?7:5;if(stage<i)go(i)}
 selection=v
 $('actions').innerHTML=''
 if(!v){$('info').textContent='No supported candidates';draw();return}
 const fields=Object.fromEntries(Object.entries(v).filter(([k,x])=>x!=null&&!['loops','revision','endpoints','axis','family'].includes(k)&&(!Array.isArray(x)||x.length)).map(([k,x])=>[k,Array.isArray(x)?x.map(num).join(', '):x]))
 if(stage===0)Object.assign(fields,{retained:model.source.retained,voxel:model.source.voxel,yaw:model.source.yawDegrees})
 $('info').innerHTML=props(fields)
 function action(label,fn){let b=document.createElement('button');b.textContent=label;b.onclick=fn;$('actions').append(b)}
 if(v.category==='Wall'){
 const axis=Number(v.start[0]!==v.end[0])
 action('Move axis',()=>{const to=Number(prompt('Move all aligned vertices to coordinate (m)',v.start[axis]));if(to>0)edit({op:'move',axis,from:v.start[axis],to})})
 action('Width',()=>{const value=Number(prompt('Width (m)',v.thickness));if(value>=.05&&value<=.6)edit({op:'width',edge:[v.start,v.end],value})})
 }
 if(v.category==='Room'){
 const index=group('Room').indexOf(v)
 action('Merge',()=>{let j=prompt('Adjacent ID',v.connected[0]);if(v.connected.includes(j))edit({op:'merge',indices:[index,group('Room').findIndex(x=>x.id===j)]})})
 action('Split',()=>{const x=Number(prompt('Vertical split at X (m)',v.location[0]));if(x>0)edit({op:'split',index,line:[[x,-100],[x,100]]})})
 }
 if(['review','approved','rejected'].includes(v.status))for(const status of ['approved','rejected'])action(status==='approved'?'Approve':'Reject',()=>{
 const family=status==='approved'?prompt('Loaded Revit type name, if applicable',''):null
 edit({op:'review',id:v.id,anchor:v.center??v.position??v.coordinate,status,family})
 })
 draw()
}
function draw(){
 if(!model)return
 const w=canvas.clientWidth,h=canvas.clientHeight,dpr=Math.min(2,devicePixelRatio)
 canvas.width=w*dpr;canvas.height=h*dpr;ctx.scale(dpr,dpr)
 scale=Math.min(w,h)*zoom/15.8
 const clip=+$('clip').value,solo=$('solo').checked,H=model.source.ceiling-model.source.floor
 const c=Math.cos(yaw),s=Math.sin(yaw),ct=Math.cos(tilt),st=Math.sin(tilt)
 function pr([x,y,z=0]){
 x-=5.4;y-=6.45;z-=1
 const u=x*c-y*s,v=x*s+y*c,depth=v*st-z*ct,k=scale/(perspective?1+depth/25:1)
 return [w/2+pan[0]+u*k,h/2+pan[1]-(v*ct+z*st)*k,depth]
 }
 hits=[]
 function face(pts,fill,stroke,v,width=1){
 const path=new Path2D()
 pts.map(pr).forEach(([x,y],i)=>i?path.lineTo(x,y):path.moveTo(x,y));path.closePath()
 if(fill){ctx.fillStyle=fill;ctx.fill(path)}
 ctx.strokeStyle=v&&v===selection?'#ea5424':stroke;ctx.lineWidth=v&&v===selection?2.5:width;ctx.stroke(path)
 if(v)hits.push([path,v])
 }
 let queue=[]
 function solid(r,z,t,color,v,wire=false){
 let a=[]
 r.forEach((p,i)=>{let q=r[(i+1)%r.length];if(p[1]<=clip)a.push(p);if((p[1]<=clip)!==(q[1]<=clip))a.push([p[0]+(q[0]-p[0])*(clip-p[1])/(q[1]-p[1]),clip])})
 if(a.length<3)return
 const top=a.map(p=>[...p,t])
 const add=(pts,alpha)=>queue.push([pts.reduce((sum,p)=>sum+pr(p)[2],0)/pts.length,pts,wire?null:color+alpha,wire?'#be397a':'#354f5c',v])
 a.forEach((p,i)=>{const j=(i+1)%a.length;add([[...p,z],[...a[j],z],top[j],top[i]],i%2?'bf':'ed')})
 add(top,'ff')
 }
 function rect(a,b,d){
 const len=Math.hypot(b[0]-a[0],b[1]-a[1]),x=(b[1]-a[1])*d/len/2,y=(a[0]-b[0])*d/len/2
 return [[a[0]+x,a[1]+y],[b[0]+x,b[1]+y],[b[0]-x,b[1]-y],[a[0]-x,a[1]-y]]
 }
 if(!solo&&stage>=1){
 const boundary=group('Boundary')[0]
 for(const r of boundary.loops)face(r[0],'#ffffff99','#143640',boundary,2)
 if(stage>=2)group('Room').forEach((r,i)=>face(r.loops[0],palette[i%8]+'99','#ffffff',r))
 if(stage>=3)for(const v of group('Wall')){
 const x=$('paint').value,color=x==='Support'?(v.confidence>.85?'#6ebea3':'#ffb95e'):x==='Deviation'?(v.deviation==null?'#888888':v.deviation<.06?'#7ac4be':'#df7257'):(v.rooms.length===1?'#c5d3da':'#f2eee4')
 solid(rect(v.start,v.end,v.thickness),0,H,color,v)
 }
 if(stage>=4)for(const v of group('Opening')){
 const ends=[-1,1].map(sign=>v.position.map((p,i)=>p+sign*v.direction[i]*v.width/2))
 solid(rect(...ends,.29),v.sill,v.head,'#f7a034',v)
 }
 if(stage>=5)for(const v of [...group('Structure'),...(stage>=6?group('Residual'):[])]){
 if(!v.min||v.category==='Pipe'&&stage<7)continue
 const [x,y,z]=v.min,[X,Y,Z]=v.max
 solid([[x,y],[X,y],[X,Y],[x,Y]],z-model.source.floor,Z-model.source.floor,v.category==='Cluster'?'#73b5ae':'#ab78ca',v)
 }
 }
 queue.sort((a,b)=>b[0]-a[0]).forEach(q=>face(...q.slice(1)))
 if($('ref').checked||solo){
 for(const v of reference)for(const r of v.loops){
 if(v.category==='Space'&&!solo)continue
 face(r[0].map(p=>[...p,v.bottom]),solo?'#da92bb40':null,'#b93072',null,1.4)
 if(tilt>.01&&v.category!=='Space'){
 face(r[0].map(p=>[...p,v.top]),null,'#b93072')
 for(const p of r[0])face([[...p,v.bottom],[...p,v.top]],null,'#b93072')
 }
 }}
 if(stage===0&&!solo&&layers?.[$('layer').value]){
 const grid=layers[$('layer').value],k=12.5/grid.length
 grid.forEach((row,i)=>row.forEach((value,j)=>{
 if(!value||j*k>clip)return
 const x=i*k,y=j*k
 const color='rgba(0,95,90,'+Math.min(1,Math.log(1+value)/5)+')'
 face([[x,y],[x+k,y],[x+k,y+k],[x,y+k]],color,'transparent')
 }))
 }else if(!solo&&points&&(stage===0||$('scan').checked))points.forEach((a,i)=>{
 ctx.fillStyle=stage===0?palette[i%8]+'cf':'#173c5080'
 for(let j=0;j<a.length;j+=drag?15:3){if(a[j+1]>clip)continue;let [x,y]=pr([a[j],a[j+1],a[j+2]]);ctx.fillRect(x,y,1.35,1.35)}
 })
 if(!solo&&stage>=2)for(const v of group('Room')){
 const [x,y]=pr(v.location);ctx.fillStyle='#143640';ctx.fillRect(x-17,y-9,34,17);ctx.font='11px monospace';ctx.fillStyle='white';ctx.fillText(v.id,x-10,y+3)
 }
 $('stamp').textContent=(solo?'IFC · registered profiles':stages[stage])+'  /  '+(selection?.id||'—')+($('ref').checked?' · magenta IFC':'')+(stage>=4?' · orange = review':'')
}
function fit(){zoom=1;pan=[0,0];draw()}
function camera(y,t,cut=13){yaw=y;tilt=t;$('clip').value=cut;perspective=false;measure=false;first=null;$('measure').className='';$('persp').className='';fit()}
$('plan').onclick=()=>camera(0,0)
$('iso').onclick=()=>camera(-.55,.92)
$('front').onclick=()=>camera(Math.PI,Math.PI/2)
$('section').onclick=()=>camera(Math.PI,Math.PI/2,6)
$('fit').onclick=fit
$('persp').onclick=()=>{perspective=!perspective;$('persp').className=perspective?'active':'';measure=false;$('measure').className='';draw()}
$('measure').onclick=()=>{if(measure){measure=false;$('measure').className='';return}camera(0,0);measure=true;$('measure').className='active';$('hint').textContent='Pick two points in plan'}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.offsetX,e.offsetY,yaw,tilt,...pan]}
canvas.onpointermove=e=>{
 if(!drag||measure)return
 const [x,y,Y,T,a,b]=drag,dx=e.offsetX-x,dy=e.offsetY-y
 if(e.shiftKey)pan=[a+dx,b+dy]
 else{yaw=Y+dx*.01;tilt=Math.max(0,Math.min(Math.PI/2,T+dy*.01))}
 draw()
}
canvas.onpointerup=e=>{
 const x=e.offsetX,y=e.offsetY,click=drag&&Math.hypot(x-drag[0],y-drag[1])<4;drag=null;draw()
 if(measure){
 if(!first){first=[x,y];$('hint').textContent='Pick endpoint'}
 else{$('hint').textContent=(Math.hypot(x-first[0],y-first[1])/scale).toFixed(3)+' m';ctx.beginPath();ctx.moveTo(...first);ctx.lineTo(x,y);ctx.strokeStyle='red';ctx.stroke();first=null}
 }else if(click){const k=canvas.width/canvas.clientWidth;const v=hits.reverse().find(([p])=>ctx.isPointInPath(p,x*k,y*k));if(v)select(v[1])}
}
canvas.onwheel=e=>{e.preventDefault();first=null;zoom=Math.max(.3,Math.min(16,zoom*Math.exp(-e.deltaY*.001)));draw()}
function save(name,data){const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([data]));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
$('csv').onclick=()=>save('schedule.csv',table.map(r=>r.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\n'))
$('schedule').onchange=schedule
$('mode').onchange=load
for(const k of ['clip','scan','paint','ref','solo'])$(k).oninput=draw
const request=()=>({history:edits,mode:model.mode,step:+$('cell').value,gap:+$('gap').value})
$('save').onclick=()=>save('review.json',JSON.stringify(request()))
$('undo').onclick=()=>{edits.pop();$('message').textContent=edits.length+' edits queued. Recompute to refresh.'}
$('rebuild').onclick=async()=>{
 $('message').textContent='Rebuilding…'
 try{
 const r=await fetch('/rebuild',{method:'POST',body:JSON.stringify(request()),headers:{'Content-Type':'application/json'}})
 if(!r.ok)throw Error(r.status===422?await r.text():'Start lab/serve.py to apply edits. Pages is read-only.')
 model=await r.json();dirty=true;refresh();$('message').textContent='Updated. Export reviewed graph below.'
 const b=document.createElement('button');b.textContent='Updated JSON ↓';b.onclick=()=>save('reviewed.json',JSON.stringify(model));$('message').append(b)
 }catch(e){$('message').textContent=e.message}
}
window.onresize=draw
load().catch(e=>$('status').textContent=e.message)
if(location.hostname!=='127.0.0.1')$('rebuild').hidden=true

fetch('lab/layers.json').then(r=>r.json()).then(a=>{
 layers=a
 for(const k in a)$('layer').add(new Option(k,k))
 $('layer').onchange=()=>$('plan').click()
})
