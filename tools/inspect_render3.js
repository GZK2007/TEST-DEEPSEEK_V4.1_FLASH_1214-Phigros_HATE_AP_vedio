const fs=require('fs'); const s=fs.readFileSync('analysis/render-DzoN0_L_.js','utf8');
for (const re of [/function [A-Za-z_$][\w$]*\([^)]*\)\{/g]) { let m; let names=[]; while((m=re.exec(s))) { names.push(m[0]); if(names.length>200) break; } console.log('functions',names.join(' | ')); }
for (const needle of ['shader','effects','noise','gl_FragColor','WebGL','block']) { let i=s.indexOf(needle); console.log('\n---',needle,i,'---'); if(i>=0) console.log(s.slice(Math.max(0,i-400), i+700)); }
