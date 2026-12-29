import fs from 'node:fs'
const e=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync('.work/risk.wasm'))).exports
e.__wasm_call_ctors()
let ptr=0,capacity=0
export function load(a){
 const need=a.byteLength+40000
 if(need>capacity){
  if(ptr)e.blood_free(ptr,capacity)
  ptr=e.blood_alloc(need,16)
  if(!ptr)throw Error('allocation failed')
  capacity=need
 }
 new Float64Array(e.memory.buffer,ptr,a.length).set(a)
 return a.length
}
export function compute(n,w,m){
 const len=(w?n/w:1)*(m?1:5), dest=ptr+8*n
 const rc=e.metrics(ptr,n,BigInt(w),m,dest,len)
 if(rc===-1)throw Error('EmptySeriesError')
 if(rc!==1)throw Error('trap')
 return new Float64Array(e.memory.buffer,dest,len).slice()
}
