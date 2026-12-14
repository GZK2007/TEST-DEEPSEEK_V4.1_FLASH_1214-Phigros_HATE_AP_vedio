const fs=require('fs'); const s=fs.readFileSync('analysis/render-DzoN0_L_.js','utf8');
let idx=0; const needles=['globalCompositeOperation','topRightPercentage','fillRect(-','blockAreaList'];
for (const needle of needles){let i=s.indexOf(needle); console.log('\n---',needle,i,'---'); console.log(s.slice(Math.max(0,i-700),i+900));}
