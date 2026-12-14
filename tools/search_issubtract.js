const fs=require('fs');
for (const f of fs.readdirSync('analysis').filter(f=>f.endsWith('.js'))) {
  const s=fs.readFileSync('analysis/'+f,'utf8');
  let idx=s.indexOf('isSubtract');
  if(idx>=0){ console.log('\n===',f,'==='); for(let k=0;k<3;k++){const i=s.indexOf('isSubtract', k===0?0:(s.indexOf('isSubtract')+1)); if(i<0)break; console.log(s.slice(Math.max(0,i-300),i+500)); break;} }
}
