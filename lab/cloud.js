onmessage=async({data:m})=>{
 try{
 const a=await Promise.all(m.files.map(async f=>{
 const res=await fetch(f);if(!res.ok)throw Error(f)
 const values=new Float32Array((await res.text()).trim().split(/\s+/).map(Number))
 const R=m.sourceToLocal
 for(let j=0;j<values.length;j+=3){
 const x=values[j],y=values[j+1]
 values[j]=x*R[0][0]+y*R[1][0];values[j+1]=x*R[0][1]+y*R[1][1];values[j+2]-=m.floor
 }return values}))
 postMessage(a,a.map(v=>v.buffer))
 }catch(e){postMessage({error:String(e)})}
}
