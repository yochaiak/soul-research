import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const module=new WebAssembly.Module(readFileSync('artifacts/soul_wasm.wasm'));
assert.equal(WebAssembly.Module.imports(module).length,0);
function copy(){return new WebAssembly.Instance(module).exports}
function learn(engine,history){
  for(const t of history){
    const a=[0,0,0,0];
    for(let i=0;i<128;i++)if(t[i]==='1')a[i>>5]|=1<<(i%32);
    assert(engine.learn(...a)>0);
  }
  return engine.profile();
}
function solve(engine,obs){
  for(const [x,y] of obs)assert.equal(engine.observe(x,y),0);
  const ranks=[engine.rank(0),engine.rank(1)].filter(x=>x>=0);
  const labels=Array.from({length:128},(_,x)=>'01?'[engine.predict(x)]).join('');
  engine.reset();
  return [ranks,labels];
}
function replay([h,obs]){
  const a=copy(),b=copy(),cold=copy();
  const profiles=[learn(a,h[0]),learn(b,h[1])];
  const [p,q]=profiles;
  assert.equal(b.load(p,0),0);
  const result={donor:solve(a,obs),imported:solve(b,obs),cold:solve(cold,obs)};
  assert.equal(b.restore(),0);
  result.original=solve(b,obs);
  if(h.length===3){
    const c=copy(),clone=copy();
    const w=learn(copy(),h[2]);profiles.push(w);
    assert.equal(c.load(w,0),0);
    assert.equal(clone.load(p,0),0);
    result.unrelated=solve(c,obs);result.clean_copy=solve(clone,obs);
    result.restored=solve(b,obs);
    assert.equal(b.load(w,0),0);result.replaced=solve(b,obs);
    assert.equal(b.load(p,0),0);result.reimported=solve(b,obs);
    assert.equal(b.load(q,1),0);result.conflict=solve(b,obs);
  }
  return [profiles.map(p=>p.toString(16).padStart(8,'0')),result];
}
process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(replay)));
