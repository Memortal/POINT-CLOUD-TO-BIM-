importScripts("survey-evidence.js");
self.onmessage=async({data})=>{
 try{
 const {file,scale,region,stage}=data;
 const stride=file.name.toLowerCase()==="grid.pts"?24:12,total=file.size/stride;
 if(!Number.isInteger(total)||total<20||!Number.isFinite(scale)||scale<=0)throw Error("Invalid scan");
 const cells=new Map(),bins=new Map();let selected=0;
 for(let start=0;start<total;start+=250000){
  let end=Math.min(total,start+250000),v=new DataView(await file.slice(start*stride,end*stride).arrayBuffer());
  for(let i=0;i<end-start;i++){
   let x=v.getFloat32(i*stride,true)*scale,y=v.getFloat32(i*stride+4,true)*scale,z=v.getFloat32(i*stride+8,true)*scale;
   if(!Number.isFinite(x)||!Number.isFinite(y)||!Number.isFinite(z))throw Error("Invalid coordinate");
   if(region&&(x<region[0]||y<region[1]||z<region[2]||x>region[3]||y>region[4]||z>region[5]))continue;
   selected++;let X=Math.floor(x),Y=Math.floor(y),id=X+","+Y;
   if(stage==="clusters"){
    let c=cells.get(id);if(!c){c={x:X,y:Y,min:z,max:z,bands:new Set(),count:0};cells.set(id,c)}
    c.count++;c.min=Math.min(c.min,z);c.max=Math.max(c.max,z);c.bands.add(Math.floor(z/.5));
    if(cells.size>250000)throw Error("Survey too large for this analysis; crop first");
   }else{
    let iz=Math.floor(z/.1),b=bins.get(iz);
    if(!b){b={bin:iz,count:0,xy:new Set()};bins.set(iz,b)}
    b.count++;b.xy.add(id);
    if(bins.size>10000)throw Error("Elevation range too large; crop first");
   }
  }
  self.postMessage({progress:end/total,selected});
 }
 let result=stage==="clusters"?MemoEvidence.components(cells):MemoEvidence.elevationCandidates([...bins.values()].map(b=>({bin:b.bin,count:b.count,cells:b.xy.size})));
 self.postMessage({done:true,stage,result,selected,total});
 }catch(e){self.postMessage({error:e.message})}
};
