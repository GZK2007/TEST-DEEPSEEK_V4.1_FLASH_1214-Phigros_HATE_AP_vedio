const fs=require('fs'); const s=fs.readFileSync('analysis/coo-DagoS_SB.js','utf8');
for (const needle of ['coo_block_new','coo_block_pose','coo_chart_tween','coo_chart_pose']) {
  const i=s.indexOf(needle); console.log('\n---',needle,'at',i,'---'); console.log(s.slice(Math.max(0,i-350), i+500));
}
