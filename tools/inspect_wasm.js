const fs=require('fs');
const wasm=fs.readFileSync('analysis/coo.wasm');
WebAssembly.compile(wasm).then(m=>{
  console.log('IMPORTS',WebAssembly.Module.imports(m));
  console.log('EXPORTS',WebAssembly.Module.exports(m).map(e=>e.name+':'+e.kind).join(', '));
});
