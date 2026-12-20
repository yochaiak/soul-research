'use strict';
// A fresh worker owns all unrevealed target data. Wasm gets only scalars.
const get=id=>document.getElementById(id);
const hex=x=>x.toString(16).padStart(8,'0');
const now=()=>performance.now();
const hash=async data=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',
    data instanceof Uint8Array?data:new TextEncoder().encode(JSON.stringify(data)))),b=>b.toString(16).padStart(2,'0')).join('');
function demand(ok,why){if(!ok)throw Error(why)}
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function worker(id){
  const url=URL.createObjectURL(new Blob([get(id).textContent],{type:'text/javascript'}));
  const service=new Worker(url);
  URL.revokeObjectURL(url);
  return {
    call(message){
      return new Promise((resolve,reject)=>{
        service.onmessage=({data})=>data.error?reject(Error(data.error)):resolve(data);
        service.onerror=e=>reject(Error(e.message||'This browser blocked the local worker.'));
        service.postMessage(message);
      });
    },
    close(){service.terminate()}
  }
}
class Trial {
  async prepare(replay=null){
    this.replayInput=replay;
    this.start=now();
    if(!replay)this.environment=worker('generator-source');
    this.grader=worker('grader-source');
    const wasm=Uint8Array.from(atob(get('engine-bytes').textContent.trim()),c=>c.charCodeAt(0));
    const module=await WebAssembly.compile(wasm);
    demand(WebAssembly.Module.imports(module).length===0,'Engine expects external inputs');
    const w=Array.from({length:6},()=>new WebAssembly.Instance(module,{}).exports);
    demand(new Set(w.map(x=>x.memory.buffer)).size===w.length,'Memory isolation');
    this.engines=w;
    const {histories,generateMs}=replay?{histories:replay.histories,generateMs:0}:await this.environment.call({op:'start'});
    this.inspection=await this.grader.call({op:'inspect',histories});
    this.data={schema:'transfer-receipt/1',mode:'browser',revision:REVISION,
      wasm:await hash(wasm),histories,profiles:[],times:{generateMs,inspectMs:this.inspection.elapsed,
      train:[0,0,0],inference:{},setupMs:now()-this.start},
      memory:{instanceBytes:w[0].state_bytes(),linearBytes:w.map(x=>x.memory.buffer.byteLength)},browser:navigator.userAgent};
    demand(this.data.wasm===REVISION.wasm,'Embedded engine differs from the build manifest');
  }
  learn(i){
    const d=this.data;
    d.histories.forEach((g,k)=>{
      const start=now();
      const words=[0,0,0,0];
      for(let x=0;x<128;x++)if(g[i][x]==='1')words[x>>5]|=1<<(x&31);
      const order=this.engines[k].learn(...words);
      d.times.train[k]+=now()-start;
      demand(order===this.inspection.counts[k][i].reduce((m,n,j)=>n?m|1<<j:m,0),'Lesson mismatch');
      if(i===8){
        const p=this.engines[k].profile();
        demand(p===this.inspection.profiles[k],'Export mismatch');
        d.profiles.push(p);
      }
    });
  }
  async transfer(from,kind,budget){
    const d=this.data,[a,b,source,c,cold,original]=this.engines;
    const donor=from?b:a, recipient=from?a:b;
    this.roles={donor,imported:recipient,wrong:c,cold,original};
    // Original is a clean independent recipient with its pre-transfer profile.
    const start=now();
    const packets=[donor.profile(),source.profile(),recipient.profile()];
    demand(recipient.load(packets[0],0)===0&&c.load(packets[1],0)===0&&original.load(packets[2],0)===0,'Import failed');
    d.times.handoffMs=now()-start;
    Object.assign(d,{from,kind,budget,packets,selectedAt:this.replayInput?.selectedAt||new Date().toISOString()});
    d.commit=await hash([d.wasm,d.histories,d.profiles,packets,from,kind,budget,d.selectedAt]);
    if(this.replayInput){
      demand(this.replayInput.commit===d.commit,'Export or profile commitment changed');
    }
  }
  async draw(){
    const d=this.data,{from,kind,budget}=d;
    const task=this.replayInput?{obs:this.replayInput.obs,drawMs:0}:await this.environment.call({op:'draw',from,kind,budget,commit:d.commit});
    d.obs=task.obs;d.times.drawMs=task.drawMs;
    d.arms={};this.traces={};
    for(const name of Object.keys(this.roles))this.traces[name]=[];
  }
  read(e){
    const ranks=[e.rank(0),e.rank(1)].filter(n=>n!==-1);
    const labels=Array.from({length:128},(_,i)=>'01?'[e.predict(i)]).join('');
    demand(labels.length===128,'Invalid prediction');
    return {ranks,labels};
  }
  observe(i){
    const d=this.data;
    for(const [name,e] of Object.entries(this.roles)){
      const start=now();
      demand(e.observe(...d.obs[i])===0,'Rejected observation');
      const snap=this.read(e);
      d.times.inference[name]=(d.times.inference[name]||0)+now()-start;
      this.traces[name].push(snap);
      if(i===d.budget-1)d.arms[name]=snap;
    }
  }
  replay(name,changes){
    const d=this.data,e=this.roles.imported;
    const start=now();e.reset();
    for(const op of changes){
      const result=op===null?e.restore():e.load(op[0],op[1]);
      demand(result===0,'Replacement rejected');
    }
    const trace=[];
    for(const [x,y] of d.obs){
      demand(e.observe(x,y)===0,'Replay mismatch');
      trace.push(this.read(e));
    }
    d.times.inference[name]=now()-start;
    return trace;
  }
  async seal(){
    const d=this.data, [good,wrong,original]=d.packets;
    for(const [name,changes,check] of [
      ['removed',[null],'original'],['replacement',[[wrong,0]],'wrong'],
      ['conflict',[[good,0],[original,1]],null],['restored',[[good,0]],'donor']]){
      const trace=this.replay(name,changes);
      if(check)demand(JSON.stringify(trace)===JSON.stringify(this.traces[check]),'Failed trace replay for '+name);
      d.arms[name]=trace.at(-1);
    }
    const {controls,cost,elapsed}=await this.grader.call({...d,op:'seal'});
    d.times.controlMs=cost;d.times.predictionAuditMs=elapsed;d.controls=controls;
    d.digest=await hash([d.commit,d.obs,d.arms,d.controls]);
    const response=this.replayInput?{sealed:this.replayInput.digest}:await this.environment.call({op:'seal',digest:d.digest});
    demand(response.sealed===d.digest,'Commitment failed');
    d.sealedAt=new Date().toISOString();
  }
  async reveal(){
    const d=this.data;
    demand(d.digest===await hash([d.commit,d.obs,d.arms,d.controls]),'Forecast changed');
    d.answer=this.replayInput?this.replayInput.answer:await this.environment.call({op:'reveal'});
    this.environment?.close();
    const result=await this.grader.call({...d,op:'grade'});
    d.scores=result.scores;d.hidden=result.hidden;d.times.gradeMs=result.elapsed;
    d.times.openToGradeMs=now()-this.start;
    d.postChecks=[];
    this.grader.close();
  }
  intervene(name){
    const [p,q,o]=this.data.packets;
    const changes={removed:[null],replacement:[[q,0]],conflict:[[p,0],[o,1]],restored:[[p,0]]};
    const t=now(),expected=this.data.arms[name],trace=this.replay('post_'+name,changes[name]);
    demand(JSON.stringify(trace.at(-1))===JSON.stringify(expected),'Replayed result differs from sealed control');
    this.data.postChecks.push({name,ms:now()-t,observations:this.data.budget});
  }
  dispose(){this.environment?.close();this.grader?.close()}
}
