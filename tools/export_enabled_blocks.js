const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm');
const blocks=JSON.parse(fs.readFileSync('analysis/block_areas.json','utf8')).blockAreaList;
(async()=>{
 const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0.5,coo_has:()=>0,coo_file:()=>0}});
 const s=instance.exports; let mem=new Uint8Array(s.memory.buffer); const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
 const allocStr=(st)=>{const bytes=Buffer.from(st); const p=s.coo_alloc(bytes.length)>>>0; U().set(bytes,p); return [p,bytes.length];};
 const outPtr=s.coo_alloc(40)>>>0;
 const N=5250, FPS=30, W=1440, H=1080;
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
 const parts=[]; let total=0, maxc=0;
 for(let f=0;f<N;f++){
   while(ei<events.length && events[ei][0]<=f){ const [_,d,i]=events[ei++]; if(d===1){ensure(i); active.add(i);} else active.delete(i); }
   const t=f/FPS, recs=[];
   for(const i of active){ const h=handles[i]; s.coo_block_pose(h,t,W,H,outPtr); const dv=new DataView(U().buffer,outPtr,40); recs.push([dv.getFloat64(0,true),dv.getFloat64(8,true),dv.getFloat64(16,true),dv.getFloat64(24,true),dv.getFloat64(32,true),blocks[i].isSubtract?1:0]); }
   maxc=Math.max(maxc,recs.length); total+=recs.length;
   const buf=Buffer.alloc(4+recs.length*24); buf.writeUInt32LE(recs.length,0);
   let off=4; for(const r of recs){ buf.writeFloatLE(r[0],off); buf.writeFloatLE(r[1],off+4); buf.writeFloatLE(r[2],off+8); buf.writeFloatLE(r[3],off+12); buf.writeFloatLE(r[4],off+16); buf.writeUInt8(r[5],off+20); off+=24; }
   parts.push(buf);
 }
 const out=Buffer.concat(parts); fs.writeFileSync('analysis/enabled_blocks.bin',out);
 fs.writeFileSync('analysis/enabled_blocks_meta.json',JSON.stringify({fps:FPS,frames:N,W,H,recordBytes:24,format:'count u32; per record 5xfloat32 (x,y,w,h,rot) + u8 sub + pad3'}));
 console.log('wrote',out.length,'records',total,'max/frame',maxc);
})();
