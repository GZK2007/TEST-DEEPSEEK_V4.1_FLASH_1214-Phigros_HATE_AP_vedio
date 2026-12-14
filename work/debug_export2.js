const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm');
const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8')).blockAreaList;
(async()=>{
 const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0.5,coo_has:()=>0,coo_file:()=>0}});
 const s=instance.exports; let mem=new Uint8Array(s.memory.buffer); const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
 const allocStr=(st)=>{const bytes=Buffer.from(st); const p=s.coo_alloc(bytes.length)>>>0; U().set(bytes,p); return [p,bytes.length];};
 const outPtr=s.coo_alloc(40)>>>0;
 const N=300, FPS=30, W=1440, H=1080;
 const handles=new Int32Array(blocks.length).fill(-1);
 const events=[];
 for(let i=0;i<blocks.length;i++){
   const b=blocks[i];
   const f0=Math.max(0,Math.ceil(b.enableTime*FPS-1e-9));
   const f1=Math.min(N,Math.ceil(b.disableTime*FPS-1e-9));
   if(f1>f0){ events.push([f0,1,i]); events.push([f1,-1,i]); }
 }
 events.sort((a,b)=>a[0]-b[0] || a[1]-b[1]);
 const active=new Set(); let ei=0;
 function ensure(i){ if(handles[i]<0){ const [p,n]=allocStr(JSON.stringify(blocks[i])); handles[i]=s.coo_block_new(p,n)>>>0; if(!handles[i]) throw new Error('block_new failed '+i); } }
 let total=0;
 const t0=Date.now();
 for(let f=0;f<N;f++){
   while(ei<events.length && events[ei][0]<=f){ const [_,d,i]=events[ei++]; if(d===1){ensure(i); active.add(i);} else active.delete(i); }
   const t=f/FPS; total+=active.size;
   for(const i of active){ const h=handles[i]; s.coo_block_pose(h,t,W,H,outPtr); const dv=new DataView(U().buffer,outPtr,40); if(f===200&&i===13016) console.log('13016',t,dv.getFloat64(0,true),dv.getFloat64(8,true),dv.getFloat64(16,true),dv.getFloat64(24,true),dv.getFloat64(32,true)); }
   if(f%50===0) console.log('frame',f,'active',active.size,'ms',Date.now()-t0);
 }
 console.log('done records',total,'ms',Date.now()-t0);
})();
