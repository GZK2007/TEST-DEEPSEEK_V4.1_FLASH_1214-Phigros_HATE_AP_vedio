const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm'); const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8'));
(async()=>{
 const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0,coo_has:()=>0,coo_file:()=>0}});
 const s=instance.exports; let mem=new Uint8Array(s.memory.buffer); const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
 const allocStr=(st)=>{const bytes=Buffer.from(st); const p=s.coo_alloc(bytes.length)>>>0; U().set(bytes,p); return [p,bytes.length];};
 const outPtr=s.coo_alloc(40)>>>0;
 const test=blocks.blockAreaList[0]; const [p,n]=allocStr(JSON.stringify(test)); const h=s.coo_block_new(p,n)>>>0; console.log('handle',h);
 for (const t of [1.6326531,2,6,12.073]){ s.coo_block_pose(h,t,1440,1080,outPtr); const dv=new DataView(U().buffer,outPtr,40); console.log(t,{x:dv.getFloat64(0,true),y:dv.getFloat64(8,true),w:dv.getFloat64(16,true),h:dv.getFloat64(24,true),rot:dv.getFloat64(32,true)}); }
})();

