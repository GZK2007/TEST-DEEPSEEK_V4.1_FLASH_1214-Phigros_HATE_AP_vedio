const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm');
const phc=fs.readFileSync('analysis/hate_AT.phc');
(async()=>{
  const {instance}=await WebAssembly.instantiate(wasm,{env:{coo_random:()=>0,coo_has:()=>0,coo_file:()=>0}});
  const s=instance.exports; let mem=new Uint8Array(s.memory.buffer);
  const U=()=>{if(mem.buffer!==s.memory.buffer) mem=new Uint8Array(s.memory.buffer); return mem;};
  const v=(i)=>{const p=s.coo_out(i)>>>0,n=s.coo_len(i)>>>0;return U().slice(p,p+n);};
  const allocBytes=(arr,bytesPer)=>{const n=arr.length*bytesPer;const ptr=s.coo_alloc(n)>>>0;if(!ptr) throw Error('oom');U().set(new Uint8Array(arr.buffer,arr.byteOffset,n),ptr);return [ptr,n];};
  s.coo_reset();
  const [inPtr,inLen]=allocBytes(phc,1);
  const rc=s.coo_phc_decode(inPtr,inLen); if(rc) throw Error('decode '+rc);
  const b0=v(0), b1=v(1), b2=v(2), b3=v(3);
  const t=new Float64Array(b0.buffer,b0.byteOffset,b0.length/8), n1=new Float64Array(b1.buffer,b1.byteOffset,b1.length/8), r=new Float32Array(b2.buffer,b2.byteOffset,b2.length/4);
  const nlines=t[2]; let i=4,a=0,o=0; const lines=[];
  const readNotes=(cnt)=>{const out=[];for(let k=0;k<cnt;k++,a+=6)out.push({type:n1[a],time:n1[a+1],positionX:n1[a+2],holdTime:n1[a+3],speed:n1[a+4],floorPosition:n1[a+5]});return out;};
  const readSpeed=(cnt)=>{const out=[];for(let k=0;k<cnt;k++,o+=4)out.push({startTime:r[o],endTime:r[o+1],value:r[o+2],floorPosition:r[o+3]});return out;};
  const readEv=(cnt)=>{const out=[];for(let k=0;k<cnt;k++,o+=6)out.push({startTime:r[o],endTime:r[o+1],start:r[o+2],end:r[o+3],start2:r[o+4],end2:r[o+5]});return out;};
  for(let li=0;li<nlines;li++){
    const bpm=t[i], nspeed=t[i+1], na=t[i+2], nb=t[i+3], nm=t[i+4], nr=t[i+5], nd=t[i+6]; i+=7;
    const speed=readSpeed(nspeed); const above=readNotes(na); const below=readNotes(nb);
    const mv=readEv(nm), rot=readEv(nr), dis=readEv(nd);
    lines.push({index:li,bpm,speed,above,below,mv,rot,dis});
  }
  console.log('parsed lines',lines.length,'notes',lines.reduce((s,l)=>s+l.above.length+l.below.length,0));
  // build pose handles
  const handles=[]; const posePtr=s.coo_alloc(32)>>>0;
  for(const l of lines){
    const mvArr=new Float64Array(l.mv.length*6);
    l.mv.forEach((e,k)=>{mvArr.set([e.startTime,e.endTime,e.start,e.end,e.start2,e.end2],k*6);});
    const rotArr=new Float64Array(l.rot.length*4); l.rot.forEach((e,k)=>rotArr.set([e.startTime,e.endTime,e.start,e.end],k*4));
    const disArr=new Float64Array(l.dis.length*4); l.dis.forEach((e,k)=>disArr.set([e.startTime,e.endTime,e.start,e.end],k*4));
    const [mp]=allocBytes(mvArr,8); const [rp]=allocBytes(rotArr,8); const [dp]=allocBytes(disArr,8);
    s.coo_reset === undefined; // noop
    const h=s.coo_chart_tween(mp,mvArr.length,rp,rotArr.length,dp,disArr.length);
    if(!h) throw Error('tween failed line '+l.index);
    handles.push(h);
  }
  const out=new Float64Array(4);
  function pose(lineIdx,tSec){
    const ticks=tSec*lines[lineIdx].bpm/1.875;
    s.coo_chart_pose(handles[lineIdx],ticks,posePtr);
    U(); // refresh
    for(let k=0;k<4;k++) out[k]=new Float64Array(U().buffer,posePtr,4)[k];
    return {x:out[0],y:out[1],rot:out[2],alpha:out[3]};
  }
  console.log('line0 pos t=0',pose(0,0));
  console.log('line0 pos t=20',pose(0,20));
  console.log('line11 pos t=5.442',pose(11,5.442));
  // all notes
  const notes=[]; const W=1440,H=1080,p=W*0.05625;
  for(const l of lines){
    for(const [below,arr] of [[false,l.above],[true,l.below]]){
      for(const n of arr){
        const sec=n.time*1.875/l.bpm, holdSec=n.holdTime*1.875/l.bpm;
        const ps=pose(l.index,sec);
        const I=below?-1:1, L=I*n.positionX*p;
        const x=ps.x*W + Math.cos(ps.rot)*L;
        const y=ps.y*H + Math.sin(ps.rot)*L;
        notes.push({line:l.index,below,type:n.type,time:n.time,sec,holdTick:n.holdTime,holdSec,speed:n.speed,floorPosition:n.floorPosition,positionX:n.positionX,noteX:x,noteY:y,linePose:ps});
      }
    }
  }
  notes.sort((a,b)=>a.sec-b.sec || a.line-b.line || a.positionX-b.positionX);
  console.log('notes',notes.length,'hit x range',Math.min(...notes.map(n=>n.noteX)),Math.max(...notes.map(n=>n.noteX)),'y range',Math.min(...notes.map(n=>n.noteY)),Math.max(...notes.map(n=>n.noteY)));
  console.log('first 8',notes.slice(0,8).map(n=>({t:+n.sec.toFixed(3),type:n.type,x:+n.noteX.toFixed(1),y:+n.noteY.toFixed(1),line:n.line,hold:+n.holdSec.toFixed(3)})));
  // sample line0 pose over time
  const samples=[]; for(let tt=0;tt<=175;tt+=5) samples.push({t:tt,pose:pose(0,tt)});
  fs.writeFileSync('analysis/hit_positions.json',JSON.stringify(notes));
  fs.writeFileSync('analysis/line0_pose_samples.json',JSON.stringify(samples));
  console.log('sample poses line0',samples.slice(0,8).map(q=>({t:q.t,x:+q.pose.x.toFixed(3),y:+q.pose.y.toFixed(3),rot:+(q.pose.rot*180/Math.PI).toFixed(1),alpha:+q.pose.alpha.toFixed(2)})));
})().catch(e=>{console.error(e);process.exit(1);});
