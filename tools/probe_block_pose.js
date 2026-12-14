const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm');
const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8')).blockAreaList;
(async()=>{
  console.log('start');
  const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0,coo_has:()=>0,coo_file:()=>0}});
  console.log('instantiated');
  const s=instance.exports; let mem=new Uint8Array(s.memory.buffer);
  const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
  function allocBytes(arr,bytesPer){const n=arr.length*bytesPer;const ptr=s.coo_alloc(n)>>>0;if(!ptr) throw Error('oom');U().set(new Uint8Array(arr.buffer,arr.byteOffset,n),ptr);return ptr;}
  function newBlock(b){const str=JSON.stringify(b);const bytes=new TextEncoder().encode(str);const ptr=allocBytes(bytes,1);const h=s.coo_block_new(ptr,bytes.length);if(!h) throw Error('block_new failed '+str);return h;}
  function pose(h,t,w=1440,hh=1080){const ptr=allocBytes(new Float64Array(5),8);const rc=s.coo_block_pose(h,t,w,hh,ptr); if(rc) throw Error('pose rc '+rc); const d=new DataView(U().buffer,ptr,40); return {x:d.getFloat64(0,true),y:d.getFloat64(8,true),w:d.getFloat64(16,true),h:d.getFloat64(24,true),rot:d.getFloat64(32,true)};}
  const b=blocks[0]; console.log('block',JSON.stringify(b).slice(0,200)); const h=newBlock(b); console.log('handle',h);
  for(const t of [1.6,2.0,b['enableTime'],b['disableTime']+0.1,20]) console.log('t',t.toFixed(3),JSON.stringify(pose(h,t)));
  process.exit(0);
})().catch(e=>{console.error('ERR',e);process.exit(1)});
