// SI units, gravity aligned XYZ. Candidate reconstruction, one survey frame at a time.
function reconstruct(p,labels,planes){
 const groups=planes.map(()=>[])
 labels.forEach((id,i)=>{if(id)groups[id-1].push(i)})
 const faces=[],horizontal=[],out=[],rooms=[]
 const length=(a,b)=>Math.max(0,Math.min(a[1],b[1])-Math.max(a[0],b[0]))
 for(let f of planes){
  if(f.count<65)continue
  let axis=[f.a,f.b,f.c].findIndex(x=>Math.abs(x)>.9996)
  if(axis<0)continue
  let vals=[0,1,2].map(k=>groups[f.id-1].map(i=>p[i*3+k]).sort((a,b)=>a-b))
  let ranges=vals.map(v=>[v[Math.floor(v.length*.005)],v[Math.ceil(v.length*.995)-1]])
  let q=vals[axis],at=q[q.length>>1],rms=Math.sqrt(q.reduce((s,x)=>s+(x-at)**2,0)/q.length)
  if(rms>.024)continue
  let a={axis,at,ranges,rms,id:f.id,n:q.length}
  if(axis===2){horizontal.push(a);continue}
  let span=ranges[1-axis],z=ranges[2]
  if(z[1]-z[0]<1.65||span[1]-span[0]<.95)continue
  let bins=new Set(groups[f.id-1].map(i=>Math.floor(5*(p[3*i+1-axis]-span[0])/(span[1]-span[0]))+10*Math.floor(4*(p[3*i+2]-z[0])/(z[1]-z[0]))))
  if(bins.size>=10)faces.push({...a,span,z})
 }
 let heights=[]
 for(let i=2;i<p.length;i+=3)heights.push(p[i])
 heights.sort((a,b)=>a-b)
 let floor=horizontal.filter(a=>a.at<=heights[Math.floor(heights.length*.4)]&&a.n>=180).sort((a,b)=>b.n-a.n)[0]
 if(!floor)return {objects:[],reason:'No reliable floor datum. Try a larger sample or the default settings.'}
 const base=floor.at,pairs=[],used=new Set()
 for(let a of faces)for(let b of faces){
  let t=b.at-a.at
  if(a.axis!==b.axis||t<.075||t>.32)continue
  let common=length(a.span,b.span),h=length(a.z,b.z)
  if(common<.9||h<1.45||common<.46*Math.min(...[a,b].map(v=>v.span[1]-v.span[0])))continue
  pairs.push({a,b,t,score:common*h/(1+3*t)})
 }
 for(let {a,b,t} of pairs.sort((a,b)=>b.score-a.score)){
  if(used.has(a)||used.has(b))continue
  let low=Math.max(a.z[0],b.z[0]),high=Math.min(a.z[1],b.z[1])
  if(low>base+.65||high<base+1.65)continue
  let x=Math.max(a.span[0],b.span[0]),w=length(a.span,b.span)
  let origin=a.axis?[x,a.at,low]:[a.at,x,low],size=a.axis?[w,t,high-low]:[t,w,high-low]
  out.push({type:'IfcWall',id:'W'+(out.length+1),origin,size,planes:[a.id,b.id],basis:'Paired vertical faces. Common extents only. Openings unresolved.',rms:Math.max(a.rms,b.rms),thickness:t})
  used.add(a);used.add(b)
 }
 for(let c of horizontal){
  let h=c.at-base
  if(h<2||h>4.8||c.n<140)continue
  let sides=[]
  for(let k of [0,1])for(let edge of c.ranges[k]){
   let range=c.ranges[1-k]
   sides.push(faces.filter(a=>a.axis===k&&Math.abs(a.at-edge)<.14&&length(a.span,range)>.55*(range[1]-range[0])&&length(a.z,[base,c.at])>.66*h).sort((a,b)=>Math.abs(a.at-edge)-Math.abs(b.at-edge))[0])
  }
  if(sides.some(a=>!a))continue
  let [x,X,y,Y]=sides.map(a=>a.at),w=X-x,d=Y-y
  if(w<1||d<1||rooms.some(r=>length(r[0],[x,X])*length(r[1],[y,Y])>.2*w*d))continue
  let support=[floor,c].map(f=>{
   let cells=new Set()
   for(let i of groups[f.id-1]){
    let a=(p[3*i]-x)/w,b=(p[3*i+1]-y)/d
    if(a>=0&&a<1&&b>=0&&b<1)cells.add(Math.floor(a*5)+5*Math.floor(b*5))
   }
   return cells.size
  })
  if(Math.min(...support)<14)continue
  rooms.push([[x,X],[y,Y]])
  let common={planes:[floor.id,c.id,...sides.map(a=>a.id)],basis:'Rectangular enclosure inferred from six planes. Floor and ceiling are surface boundaries.',support,rms:Math.max(...[floor,c,...sides].map(a=>a.rms))}
  for(let [type,key,z,H] of [['IfcSpace','S',base,h],['IfcSlab','F',base,0],['IfcCovering','C',c.at,0]])out.push({...common,id:key+rooms.length,type,origin:[x,y,z],size:[w,d,H]})
 }
 let review=faces.filter(a=>!used.has(a)).map(a=>({plane:a.id,axis:a.axis,at:a.at,span:a.span,z:a.z,rms:a.rms}))
 return {base,floorPlane:floor.id,objects:out,review}
}
if(typeof module!=='undefined')module.exports={reconstruct}
function reviewFaces(r){
 return (r.review||[]).map(a=>({id:'R'+a.plane,type:'IfcBuildingElementProxy',origin:a.axis?[a.span[0],a.at,a.z[0]]:[a.at,a.span[0],a.z[0]],size:[a.axis?a.span[1]-a.span[0]:0,a.axis?0:a.span[1]-a.span[0],a.z[1]-a.z[0]],planes:[a.plane],basis:'Unpaired vertical extent. Classification and thickness unknown.',rms:a.rms}))
}
function corners(o){
 return Array.from({length:8},(_,i)=>o.origin.map((x,k)=>x+((i>>k)&1)*o.size[k]))
}
function writeIFC(r,name,objects=r.objects){
 if(!objects.length)throw Error('No elements selected')
 const lines=[],add=s=> '#'+lines.push('#'+(lines.length+1)+'='+s+';')
 const num=x=>x.toFixed(7),str=s=>"'"+String(s).replace(/'/g,"''")+"'"
 const abc='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$'
 const uid=()=>str(Array.from(crypto.getRandomValues(new Uint8Array(22)),(x,i)=>abc[x&(i?63:3)]).join(''))
 const pt=v=>add('IFCCARTESIANPOINT(('+v.map(num)+'))'),axis=v=>add('IFCAXIS2PLACEMENT3D('+pt(v)+',$,$)')
 const place=(v,parent='$')=>add('IFCLOCALPLACEMENT('+parent+','+axis(v)+')')
 const zero=[0,0,0],z=add('IFCDIRECTION((0.,0.,1.))'),ctx=add("IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-6,"+axis(zero)+",$)")
 const units=add('IFCUNITASSIGNMENT(('+['LENGTHUNIT.,$,.METRE','AREAUNIT.,$,.SQUARE_METRE','VOLUMEUNIT.,$,.CUBIC_METRE'].map(u=>add('IFCSIUNIT(*,.'+u+'.)'))+'))')
 const project=add('IFCPROJECT('+uid()+",$,'Scan candidates',$,$,$,$,("+ctx+'),'+units+')')
 const a=place(zero),b=place(zero,a),level=place([0,0,r.base],b)
 const site=add('IFCSITE('+uid()+",$,'Survey',$,$,"+a+',$,$,.ELEMENT.,$,$,$,$,$)')
 const building=add('IFCBUILDING('+uid()+",$,'Building',$,$,"+b+',$,$,.ELEMENT.,$,$,$)')
 const storey=add('IFCBUILDINGSTOREY('+uid()+',$,'+str(name)+',$,$,'+level+',$,$,.ELEMENT.,'+num(r.base)+')')
 const agg=(x,y)=>add('IFCRELAGGREGATES('+uid()+',$,$,$,'+x+',('+y+'))')
 agg(project,site);agg(site,building);agg(building,storey)
 let children=[],spaces=[]
 for(let o of objects){
  const [x,y,h]=o.size,[u,v,w]=o.origin
  const loc=place([u,v,w-r.base],level)
  let item,rep
  if(x*y*h>0){
   const axes=add('IFCAXIS2PLACEMENT2D('+pt([0,0])+',$)')
   const rect=add('IFCRECTANGLEPROFILEDEF(.AREA.,$,'+axes+','+num(x)+','+num(y)+')')
   item=add('IFCEXTRUDEDAREASOLID('+rect+','+axis([x/2,y/2,0])+','+z+','+num(h)+')')
   rep='SweptSolid'
  }else{
   let points=corners({origin:zero,size:o.size}),idx=x===0?[0,2,6,4]:y===0?[0,1,5,4]:[0,1,3,2]
   if(o.type==='IfcCovering')idx.reverse()
   let list=add('IFCCARTESIANPOINTLIST3D(('+idx.map(i=>'('+points[i].map(num)+')')+'))')
   item=add('IFCTRIANGULATEDFACESET('+list+',$,.F.,((1,2,3),(1,3,4)),$)')
   rep='Tessellation'
  }
  let body=add('IFCSHAPEREPRESENTATION('+ctx+",'Body',"+str(rep)+',('+item+'))')
  let shape=add('IFCPRODUCTDEFINITIONSHAPE($,$,('+body+'))')
  let tail={IfcWall:'$,.NOTDEFINED.',IfcSlab:'$,.FLOOR.',IfcCovering:'$,.CEILING.',IfcSpace:'$,.ELEMENT.,.NOTDEFINED.,$',IfcBuildingElementProxy:'$,.NOTDEFINED.'}[o.type]
  let id=add(o.type.toUpperCase()+'('+uid()+',$,'+str(o.id+' candidate')+','+str(o.basis)+',$,'+loc+','+shape+','+tail+')')
  ;(o.type==='IfcSpace'?spaces:children).push(id)
  let ps=[['SourcePlanes','IFCLABEL('+str(o.planes.map(i=>'P'+i).join(' '))+')'],['MaxFaceRMS','IFCLENGTHMEASURE('+num(o.rms)+')'],['ReviewStatus',"IFCLABEL('Provisional')"]]
  if(o.thickness)ps.push(['FaceSpacing','IFCLENGTHMEASURE('+num(o.thickness)+')'])
  let props=ps.map(([k,t])=>add('IFCPROPERTYSINGLEVALUE('+str(k)+',$,'+t+',$)'))
  let set=add('IFCPROPERTYSET('+uid()+",$,'ScanEvidence',$,("+props+'))')
  add('IFCRELDEFINESBYPROPERTIES('+uid()+',$,$,$,('+id+'),'+set+')')
 }
 if(spaces.length)agg(storey,spaces)
 if(children.length)add('IFCRELCONTAINEDINSPATIALSTRUCTURE('+uid()+',$,$,$,('+children+'),'+storey+')')
 return ["ISO-10303-21;","HEADER;","FILE_DESCRIPTION(('Survey candidates'),'2;1');","FILE_NAME('survey.ifc',"+str(new Date().toISOString().slice(0,19))+",('Survey'),('Survey'),'Scan Lab','Scan Lab','');","FILE_SCHEMA(('IFC4'));","ENDSEC;","DATA;",...lines,"ENDSEC;","END-ISO-10303-21;"].join('\n')
}
if(typeof module!=='undefined')Object.assign(module.exports,{writeIFC,corners,reviewFaces})
