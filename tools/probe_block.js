const fs=require('fs');
const d=fs.readFileSync('analysis/phc_out3.bin'); const s=d.toString('utf8');
console.log('bytes',d.length,'chars',s.length,'first',JSON.stringify(s.slice(0,10)),'last',JSON.stringify(s.slice(-10)));
const f=11177324;
try{const o=JSON.parse('{'+s.slice(1,f)+'}'); console.log('JS parse f success keys',Object.keys(o), Object.keys(o).length); }catch(e){console.log('JS parse f fail',e.message);}
try{const o=JSON.parse('{'+s.slice(1,f-1)+'}'); console.log('JS parse f-1 success keys',Object.keys(o)); }catch(e){console.log('JS parse f-1 fail',e.message);}
