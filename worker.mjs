import fs from 'node:fs'
const [impl,task,...specs]=process.argv.slice(2)
const wasm=impl==='wasm'
const lib=await import(wasm?'./glue.mjs':'./.work/ts/dist/index.mjs')
const funcs=[lib.volatility,lib.downsideDeviation,lib.maxDrawdown,lib.sharpe,lib.sortino]
function prepare(a,w){
 if(wasm)return lib.load(a)
 return Array.from({length:w?a.length/w:1},(_,i)=>Array.from(a.subarray(i*w,i*w+w)))
}
function call(b,w,m){
 if(wasm)return lib.compute(b,w,m)
 const out=new Float64Array(b.length*(m?1:5))
 let k=0
 for(const r of b){
  if(m)out[k++]=funcs[m-1](r)
  else for(const f of funcs)out[k++]=f(r)
 }
 return out
}
if(task==='cases'){
 const cases=JSON.parse(fs.readFileSync('.work/cases.json'))
 const results=cases.map(x=>{
  const b=prepare(Float64Array.from(x,v=>v??NaN),x.length)
  return Array.from({length:6},(_,m)=>{
   try{return Array.from(call(b,x.length,m),v=>Number.isFinite(v)?v:String(v))}
   catch(e){return Array(m?1:5).fill(e.message==='EmptySeriesError'?e.message:e.name)}
  }).flat()
 })
 console.log(JSON.stringify(results))
 process.exitCode=0
}
function read(path){
 const b=fs.readFileSync(path)
 return new Float64Array(b.buffer,b.byteOffset,b.byteLength/8)
}
const idle=process.memoryUsage.rss()
for(const spec of specs){
 const [idx,rows,w,m,ready]=spec.split(',').map(Number)
 const a=read('.work/'+idx+'.bin')
 const b=ready?prepare(a,w):null
 let run=()=>call(ready?b:prepare(a,w),w,m)
 if(task==='cold'){console.log(JSON.stringify([...run()]));break}
 if(task==='rss'){
  const out=run()
  console.log(JSON.stringify([idle,process.resourceUsage().maxRSS*1024,[...out]]));break
 }
 let want=read('.work/'+idx+'.gold')
 if(m===6){
  const {measureStrategyRisk}=await import('./.work/mr/dist/index.mjs')
  let p=1
  const nav=[1,...Array.from(a,x=>p*=1+x)]
  const metric=(x,i)=>call(prepare(Float64Array.from(x),x.length),x.length,i)[0]
  const math=wasm?{downsideDeviation:x=>metric(x,2),maxDrawdown:x=>metric(x,3),std:x=>metric(x,1)/Math.sqrt(252)}:undefined
  run=()=>Object.values(measureStrategyRisk(nav,math))
  want=Object.values(measureStrategyRisk(nav))
 }else if(m)want=want.filter((_,i)=>i%5===m-1)
 let count=1
 for(let i=0;i<60;i++){
  let elapsed=0,n=0
  while(elapsed<1e8){
   const out=[]
   const t=performance.now()
   for(let j=0;j<count;j++)out.push(run())
   elapsed+=Math.round((performance.now()-t)*1e6)
   n+=count
   for(const v of out){
    if(v.length!==want.length)throw Error(spec)
    for(let k=0;k<v.length;k++)if(!(Math.abs(v[k]-want[k])<=1e-12+1e-9*Math.abs(want[k])))throw Error([spec,k,v[k],want[k]])
   }
   count=Math.max(1,Math.min(8192,Math.floor((elapsed<1e8?1.1e8-elapsed:1.1e8)*n/elapsed)))
  }
  console.log(spec,i,n,elapsed)
 }
}
