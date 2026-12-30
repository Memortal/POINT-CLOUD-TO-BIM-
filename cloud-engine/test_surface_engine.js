// Geometry unit tests only. No assessment inputs.
const assert=require('node:assert/strict')
const segment=require('./surface_engine.js')
const cloud=[]
for(const start of [-2,1]){
 for(let i=0;i<24;i++)for(let j=0;j<23;j++){
  let x=start+i*.032,y=j*.032
  cloud.push(x,y,.33*x-.2*y+.5+.001*Math.sin(i+j))
 }
}
cloud.push(3,4,8)
const p=Float32Array.from(cloud)
const run=()=>segment(p,.115,.012,25)
const {planes,labels}=run()
assert.equal(planes.length,2)
assert.equal(labels.at(-1),0)
assert.deepEqual(labels,run().labels)
const patches=segment.supports(p,labels,planes,.115)
for(const plane of planes){
 assert(plane.max<.012)
 assert(plane.count>520)
 const patch=patches[plane.id-1]
 for(const key of patch.cells){
  for(const [x,y,z] of segment.vertices(patch,key)){
   assert(Math.abs(x*plane.a+y*plane.b+z*plane.c-plane.d)<1e-6)
  }
 }
 assert(segment.objText(patches,plane.id).includes('\nf '))
}
assert.equal(segment(new Float32Array(0),.1,.01,25).planes.length,0)
console.log('Surface connectivity, residuals, repeatability, outlier retention and OBJ tests passed.')
