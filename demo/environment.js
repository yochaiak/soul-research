// Private generator. No learner or grader code runs in this worker.
// The tables, rather than browser-specific random state, form the replay record.
'use strict';
const all=Array.from({length:128},(_,i)=>i), size=x=>x.toString(2).replaceAll('0','').length;
const bits=new Uint32Array(256);
let pos=bits.length;
function random(n){
  const ceiling=2**32-2**32%n;
  for(;;){
    if(pos===bits.length){crypto.getRandomValues(bits);pos=0}
    const k=bits[pos++];
    if(k<ceiling)return k%n;
  }
}
function shuffle(a){
  for(let i=a.length-1;i>0;i--){const j=random(i+1);[a[i],a[j]]=[a[j],a[i]]}
  return a;
}
const old=new Map(), rejected=[];
function seen(terms) {
  // Filter by per-vertex incidence, then try every possible coordinate relabeling.
  const sig=Array.from({length:7},(_,k)=>[0,1,2,3,4].map(d=>terms.filter(t=>size(t)===d&&(t>>k&1)).length).join('.')).sort().join('/')+'+'+terms.includes(0);
  const others=old.get(sig)||[];
  for(const other of others){
    function equiv(mapping,remaining){
      if(!remaining.length)return terms.every(t=>other.has(mapping.reduce((m,b,i)=>m|((t>>i&1)<<b),0)));
      return remaining.some(b=>equiv([...mapping,b],remaining.filter(y=>b!==y)));
    }
    if(equiv([],all.slice(0,7)))return true;
  }
  others.push(new Set(terms));old.set(sig,others);return false;
}
function subset(s){let a;do{a=s.filter(()=>random(2))}while(!a.length);return a}
function panel(d,ambiguous=false) {
  for(;;){
    const singles=subset(all.filter(t=>size(t)===1));
    const higher=all.filter(t=>size(t)===d && (!ambiguous || (t&64)));
    const terms=[...(random(2)?[0]:[]),...singles,...(ambiguous?[higher[random(higher.length)]]:subset(higher))];
    if(seen(terms)){rejected.push(terms);continue}
    const truth=all.map(x=>terms.reduce((y,t)=>y^Number((t&x)===t),0));
    return {terms,truth};
  }
}
let histories,target,stage=0;
onmessage=({data:m})=>{
  try{
    if(m.op==='start'&&stage===0) {
      const start=performance.now();
      histories=[2,3,4].map(d=>Array.from({length:9},()=>panel(d).truth.join('')));
      stage=1;
      postMessage({histories,generateMs:performance.now()-start});
    }else if(m.op==='draw'&&stage===1){
      if(!['match','reverse','unrelated','ambiguous','invisible'].includes(m.kind)||![0,1].includes(m.from)||![32,64].includes(m.budget)||!m.commit)throw Error('Invalid assignment');
      const start=performance.now(), {kind,from}=m;
      const d=kind==='reverse'?3-from:kind==='unrelated'?4:2+from;
      // Discard unused pre-commit entropy. All target draws use a new OS fill.
      pos=bits.length;
      const {terms,truth}=panel(d,kind==='ambiguous');
      const rows=shuffle(all.slice(0,kind==='ambiguous'?64:128)).slice(0,m.budget);
      const hidden=all.filter(x=>!rows.includes(x));
      const flip=kind==='invisible'?hidden[random(hidden.length)]:null;
      if(flip!==null)truth[flip]^=1;
      target={terms,flip,truth:truth.join(''),rejected};
      stage=2;
      postMessage({obs:rows.map(x=>[x,truth[x]]),drawMs:performance.now()-start});
    }else if(m.op==='seal'&&stage===2&&m.digest){
      stage=3;postMessage({sealed:m.digest});
    }else if(m.op==='reveal'&&stage===3){
      stage=4;postMessage(target);
    }else throw Error('Attempted an out-of-order draw or reveal');
  }catch(error){postMessage({error:String(error)})}
};
