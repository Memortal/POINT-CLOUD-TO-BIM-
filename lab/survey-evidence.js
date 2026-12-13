/* MEMO RECON evidence engine. Pure functions also run under Node.
 * Buildings and floors are hypotheses, never confirmed from point density alone.
 */
(function(root){
"use strict";
const key=(x,y)=>x+","+y;
function components(cells,minBands=8){
 const tall=new Map([...cells].filter(([,v])=>v.bands.size>=minBands&&v.max-v.min>=3));
 const seen=new Set(),out=[];
 for(const [k,v] of tall){
  if(seen.has(k))continue;seen.add(k);let stack=[v],group=[];
  while(stack.length){let p=stack.pop();group.push(p);
   for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){let id=key(p.x+dx,p.y+dy);if(!seen.has(id)&&tall.has(id)){seen.add(id);stack.push(tall.get(id))}}
  }
  if(group.length<6)continue;
  let lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity],points=0;
  for(let p of group){lo[0]=Math.min(lo[0],p.x);lo[1]=Math.min(lo[1],p.y);lo[2]=Math.min(lo[2],p.min);hi[0]=Math.max(hi[0],p.x+1);hi[1]=Math.max(hi[1],p.y+1);hi[2]=Math.max(hi[2],p.max);points+=p.count}
  out.push({bounds:[...lo,...hi],cells:group.length,points,status:"unclassified vertical cluster",method:"1 m XY cells with at least eight occupied 0.5 m Z bands"});
 }
 return out.sort((a,b)=>b.cells-a.cells).slice(0,15).map((x,i)=>({...x,id:"C"+String(i+1).padStart(2,"0")}));
}
function elevationCandidates(bins){
 const hist=new Map(bins.map(b=>[b.bin,b]));
 const raw=[];
 for(const b of bins){let n=b.count,area=b.cells;
  if(n<30||area<6)continue;
  let near=0,areaNear=0;for(let d=-2;d<=2;d++)if(d){near+=hist.get(b.bin+d)?.count||0;areaNear+=hist.get(b.bin+d)?.cells||0}
  let ratio=n/Math.max(1,near/4),spread=area/Math.max(1,areaNear/4);
  if(ratio<1.35||spread<1.1)continue;
  raw.push({elevation:(b.bin+.5)*.1,points:n,occupiedXYCells:area,localPeakRatio:ratio,spreadRatio:spread,score:Math.log1p(area)*Math.min(5,ratio)*Math.min(3,spread),status:"horizontal elevation candidate; floor/roof/ground unknown"});
 }
 const picked=[];for(let v of raw.sort((a,b)=>b.score-a.score)){if(picked.every(x=>Math.abs(x.elevation-v.elevation)>=.45))picked.push(v);if(picked.length>=40)break}
 return picked.sort((a,b)=>a.elevation-b.elevation);
}
function graph(levels,source,region){
 const nodes=[{id:"Project",category:"Project",parent:null},{id:"Site",category:"Site",parent:"Project"},{id:"BuildingCandidate",category:"BuildingCandidate",parent:"Site",status:"unclassified",bounds:region||null}];
 const sorted=[...levels].sort((a,b)=>a.elevation-b.elevation);
 sorted.forEach((v,i)=>{let id="L"+String(i+1).padStart(2,"0");nodes.push({id,category:"LevelCandidate",parent:"BuildingCandidate",elevation:v.elevation,status:"review required",evidence:v,nextCandidate:i+1<sorted.length?"L"+String(i+2).padStart(2,"0"):null,intervalToNext:i+1<sorted.length?sorted[i+1].elevation-v.elevation:null});});
 return {schema:"memo.recon.survey-evidence/1",units:"m",source,nodes,limitations:["No confirmed storeys or room topology","No surface normals or scanner visibility in this browser evidence pass","No native RVT generation"]};
}
const api={components,elevationCandidates,graph};if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.MemoEvidence=api;
})(typeof self!=="undefined"?self:globalThis);
