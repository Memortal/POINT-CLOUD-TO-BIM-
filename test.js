const fs=require("fs"),assert=require("assert"),{reconstruct,score}=require("./engine.js"),{ifc,revit}=require("./exports.js");let cat=JSON.parse(fs.readFileSync("examples/catalog.json"));assert.equal(cat.length,10);for(let c of cat){let b="examples/"+c.id+"/",p=fs.readFileSync(b+"scan.xyz","utf8").trim().split("\n").map(x=>x.split(" ").map(Number)),r=JSON.parse(fs.readFileSync(b+"reference.json")),m=reconstruct(p),s=score(m,r);assert.equal(p.length,c.points);assert.equal(m.elements.length,c.reconstructed);assert.equal(+s.score.toFixed(2),c.score);assert.equal(ifc(m,"MEMO Benchmark "+c.id),fs.readFileSync(b+"reconstructed.ifc","utf8"));assert.equal(revit(m),fs.readFileSync(b+"native_revit.py","utf8"));console.log(c.id,c.name,s.score.toFixed(2))}console.log("10 benchmark regressions passed");
// Real apartment topology and evidence regression.
const topo=require("./topology.js"),evidence=require("./hierarchy-evidence.js");const rc=JSON.parse(fs.readFileSync("real/catalog.json")).filter(c=>c.id.startsWith("hl2-c-"));const old=JSON.parse(fs.readFileSync("real/apartment-c/reconstructed.json"));const stored=JSON.parse(fs.readFileSync("real/apartment-c/topology.json"));const top=topo(rc,old);assert.deepEqual(top,stored);assert.equal(top.metrics.footprintComponents,1);assert.equal(top.rooms.length,7);assert(top.rooms.every(r=>r.components===1));assert(Math.abs(top.metrics.footprintArea-top.metrics.polygonArea)<1e-6);assert(Math.abs(top.metrics.footprintArea-top.metrics.roomArea)<1e-6);assert.equal(top.metrics.unassignedArea,0);assert.equal(top.metrics.overlapArea,0);const clouds=rc.map(c=>fs.readFileSync(c.path+"/scan.xyz","utf8").trim().split(/\r?\n/).map(x=>x.trim().split(/\s+/).map(Number)));const candidates=evidence(top,clouds);console.log("Real apartment: "+clouds.flat().length+" points, "+top.metrics.roomArea.toFixed(2)+" m2, "+top.walls.length+" walls");console.log("Evidence candidates (unverified): "+JSON.stringify({openings:candidates.openings.length,vertical:candidates.columns.length,contents:candidates.contents.length,grids:top.gridCandidates.length}));

// Check both published graphs even when Python is unavailable.
for(const suffix of ["","-auto"]){
 const m=JSON.parse(fs.readFileSync("lab/model"+suffix+".json"));
 const nodes=new Map(m.nodes.map(n=>[n.id,n]));
 assert.equal(nodes.size,m.nodes.length);
 const zones=m.nodes.filter(v=>v.category==="Room");
 assert.equal(zones.length,suffix?8:7);
 function area(loop){return Math.abs(loop.slice(1).reduce((a,[x,y],i)=>a+x*loop[i][1]-y*loop[i][0],0)/2)}
 const gross=zones.reduce((a,v)=>a+area(v.loops[0]),0);
 assert(Math.abs(gross-area(nodes.get("B").loops[0][0]))<1e-7);
 const keys=new Set;
 for(const n of m.nodes){
  if(n.parent)assert(nodes.has(n.parent));
  if(n.host)assert.equal(nodes.get(n.host).category,"Wall");
  if(n.category==="Wall"){const key=[n.start.join(),n.end.join()].sort().join("|");assert(!keys.has(key));keys.add(key)}
 }
 console.log(m.mode,gross.toFixed(2),keys.size,"unique segments")
}
