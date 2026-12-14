const fs=require('fs');
console.log('start');
const wasm=fs.readFileSync('analysis/coo.wasm');
const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8')).blockAreaList;
console.log('blocks',blocks.length);
(async()=>{
 console.log('instantiate');
 const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0.5,coo_has:()=>0,coo_file:()=>0}});
 console.log('instantiated');
 const s=instance.exports; let mem=new Uint8Array(s.memory.buffer); const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
 const allocStr=(st)=>{const bytes=Buffer.from(st); const p=s.coo_alloc(bytes.length)>>>0; U().set(bytes,p); return [p,bytes.length];};
 const outPtr=s.coo_alloc(40)>>>0;
 const N=2, FPS=30, W=1440, H=1080;
 const handles=new Int32Array(blocks.length).fill(-1);
 const events=[];
 for(let i=0;i<blocks.length;i++){
   const b=blocks[i];
   const f0=Math.max(0,Math.ceil(b.enableTime*FPS-1e-9));
   const f1=Math.min(N,Math.ceil(b.disableTime*FPS-1e-9));
   if(f1>f0){ events.push([f0,1,i]); events.push([f1,-1,i]); }
 }
 events.sort((a,b)=>a[0]-b[0] || a[1]-b[1]);
 console.log('events',events.length,events.slice(0,3));
 const active=new Set(); let ei=0;
 function ensure(i){ if(handles[i]<0){ const [p,n]=allocStr(JSON.stringify(blocks[i])); handles[i]=s.coo_block_new(p,n)>>>0; if(!handles[i]) throw new Error('block_new failed '+i); } }
 for(let f=0;f<N;f++){
   while(ei<events.length && events[ei][0]<=f){ const [_,d,i]=events[ei++]; if(d===1){ensure(i); active.add(i);} else active.delete(i); }
   console.log('frame',f,'active',active.size);
   const t=f/FPS;
   for(const i of active){ const h=handles[i]; s.coo_block_pose(h,t,W,H,outPtr); const dv=new DataView(U().buffer,outPtr,40); if(f===0) console.log(i,blocks[i].isSubtract,dv.getFloat64(0,true),dv.getFloat64(8,true)); }
 }
 console.log('done');
})();
