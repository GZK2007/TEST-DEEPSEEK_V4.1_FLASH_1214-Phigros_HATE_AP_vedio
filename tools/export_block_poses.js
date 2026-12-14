const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm'); const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8')).blockAreaList;
const times=process.argv.slice(2).map(Number);
(async()=>{
 const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0,coo_has:()=>0,coo_file:()=>0}});
 const s=instance.exports; let mem=new Uint8Array(s.memory.buffer); const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
 const allocStr=(st)=>{const bytes=Buffer.from(st); const p=s.coo_alloc(bytes.length)>>>0; U().set(bytes,p); return [p,bytes.length];};
 const handles=new Map(); const outPtr=s.coo_alloc(40)>>>0;
 function handle(bi){ if(handles.has(bi)) return handles.get(bi); const [p,n]=allocStr(JSON.stringify(blocks[bi])); const h=s.coo_block_new(p,n)>>>0; if(!h) throw Error('block_new '+bi); handles.set(bi,h); return h; }
 const result={};
 for(const t of times){
   const arr=[];
   for(let bi=0;bi<blocks.length;bi++){ const b=blocks[bi]; if(b.appearTime<=t && t<b.disappearTime){ const c=handle(bi); s.coo_block_pose(c,t,1440,1080,outPtr); const dv=new DataView(U().buffer,outPtr,40); const o={i:bi,sub:!!b.isSubtract,en:b.enableTime<=t&&t<b.disableTime,x:dv.getFloat64(0,true),y:dv.getFloat64(8,true),w:dv.getFloat64(16,true),h:dv.getFloat64(24,true),rot:dv.getFloat64(32,true)}; arr.push(o);} }
   result[t]=arr; console.log('t',t,'visible',arr.length,'enabled',arr.filter(b=>b.en).length,'sub',arr.filter(b=>b.sub).length,'handles',handles.size);
 }
 fs.writeFileSync('analysis/block_poses_sample.json',JSON.stringify(result));
})();
