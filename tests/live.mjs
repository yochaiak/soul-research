// Exercise the actual unbundled trial and both isolated worker programs.
// These are integration checks. Never pool their results with the native panel.
import {readFileSync, writeFileSync} from 'node:fs';
import vm from 'node:vm';
import {Worker as Thread} from 'node:worker_threads';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('..',import.meta.url)));
const bin=readFileSync(process.env.SOUL_WASM || 'artifacts/soul_wasm.wasm');
const REVISION={wasm:createHash('sha256').update(bin).digest('hex')};
for(const [k,f] of Object.entries({session:"demo/session.js",verifier:"demo/verifier.js",generator:"demo/environment.js",protocol:"studies/transfer/protocol.md"}))REVISION[k]=createHash("sha256").update(readFileSync(f)).digest("hex");
const source={'engine-bytes':bin.toString('base64'),'generator-source':readFileSync('demo/environment.js','utf8'),'grader-source':readFileSync('demo/verifier.js','utf8')};
class Worker {
  constructor(blob){
    const bridge="const {parentPort}=require('node:worker_threads');global.postMessage=m=>parentPort.postMessage(m);global.onmessage=null;parentPort.on('message',data=>onmessage({data}));\n";
    this.w=new Thread(bridge+blob.src,{eval:true});
    this.w.on('message',data=>this.onmessage({data}));this.w.on('error',e=>this.onerror(e));
  }
  terminate(){this.w.terminate()}
  postMessage(data){this.w.postMessage(data)}
}
const Trial=vm.runInNewContext(readFileSync('demo/session.js','utf8')+'\nTrial',{
  crypto,TextEncoder,Worker,atob,REVISION,performance,navigator:{userAgent:'Node integration '+process.version},
  Blob:class{constructor(src){this.src=src[0]}},URL:{createObjectURL:b=>b,revokeObjectURL:()=>{}},
  document:{getElementById:id=>({textContent:source[id]})}
});
const receipts=[];
for(const n of [64,32])for(const from of [0,1])for(const kind of ['match','reverse','ambiguous','unrelated','invisible']){
  const trial=new Trial();
  try {
    await trial.prepare();
    for(let i=0;i<9;i++)trial.learn(i);
    await trial.transfer(from,kind,n);
    assert(!trial.data.obs);await trial.draw();assert(!trial.data.answer);
    for(let i=0;i<n;i++)trial.observe(i);
    await trial.seal();assert(!trial.data.answer);await trial.reveal();
    for(const op of ['removed','replacement','conflict','restored'])trial.intervene(op);
    receipts.push(trial.data);
  }finally{trial.dispose()}
}
// The in-page replay must re-run the module, including restored and contrary priors.
const view=readFileSync('demo/view.js','utf8');
// Check the copy shown to visitors on these same recorded integration outcomes.
// No generated display-only result is permitted to replace a measured score.
const render=vm.runInNewContext(view.slice(0,view.indexOf("on('logbutton'"))+
  '\n({brief,comparison,compareStrip,change,answerRate,bridge,replaySaved,assignment,verifyHandoff})',{
  REVISION,Trial,demand:assert.ok,document:{querySelectorAll:()=>[]},matchMedia:()=>({matches:true}),
  hex:p=>p.toString(16).padStart(8,'0')
});
const {replaySaved}=render;
for(const r of receipts){
  const handoff=r.from?'B → A · 01 07 09 0a':'A → B · 01 07 09 06';
  assert.equal(render.assignment(r).badge,handoff);
  assert.ok((await replaySaved(r)).includes(handoff));
  assert.ok(render.compareStrip(r).includes('What changed for '+handoff[4]+'?'));
  assert.ok(render.comparison(r).includes(handoff[4]+' · transfer'));
  const mismatched=structuredClone(r);
  mismatched.from=1-r.from;
  assert.throws(()=>render.assignment(mismatched),/Packet differs/);
  const result=r.scores.imported, original=r.scores.original;
  const title=render.brief(r).title;
  const compact=render.compareStrip(r), full=render.comparison(r);
  assert.equal(title==='Every hidden light correct',result.correct===r.hidden.length);
  assert.equal(title.includes('wrong'),result.wrong>0);
  assert.equal(title.includes('withheld'),result.unknown>0&&!result.wrong);
  assert.match(compact,/Conventional learner/);
  assert.match(compact,/Two-family solver/);
  assert.ok(compact.includes(render.change(result,original)));
  assert.equal(render.answerRate(r.scores.cold),'No answers');
  assert.doesNotMatch(title+compact+full,/undefined|NaN|Infinity/);
  assert.equal((full.match(/<tr>/g)||[]).length,1+Object.keys(r.scores).length);
  const bytes=Array.from(render.bridge('x','y',r.packets[0]).matchAll(/<b>([0-9a-f]{2})<\/b>/g),m=>m[1]);
  assert.equal(bytes.join(''),r.packets[0].toString(16).padStart(8,'0'));
}
const broken=structuredClone(receipts[0]);broken.scores.imported.correct++;
await assert.rejects(replaySaved(broken),/Mismatch/);
if(process.argv[2])writeFileSync(process.argv[2],JSON.stringify(receipts),{flag:'wx'});
console.log('Verified',receipts.length,'complete independent trials, including both directions, both budgets and four post-reveal checks per trial.');
