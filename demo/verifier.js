// Independent column-space test. The Engine instead eliminates rows of monomials.
'use strict';
const rows=Array.from({length:128},(_,i)=>i);
const pop=x=>x.toString(2).split('1').length-1;
const bit=i=>1n<<BigInt(i), full=bit(128)-1n;
const columns=rows.map(t=>rows.reduce((v,x)=>(t&x)===t?v|bit(x):v,0n));
function assert(value,why){if(!value)throw Error(why)}
function analyze(table){
  assert(/^[01]{128}$/.test(table),'Invalid history');
  const counts=Array(8).fill(0);
  for(let t=1;t<128;t++){
    let y=0;
    for(let j=t;;j=(j-1)&t){y^=Number(table[j]);if(!j)break}
    counts[pop(t)]+=y;
  }
  assert(!counts[7]&&counts.some(Boolean),'Invalid interaction order');
  return counts;
}
function fit(obs,masks){
  let chosen=0n,measured=0n;
  for(const [x,y] of obs){chosen|=bit(x);if(y)measured|=bit(x)}
  const ranks=[];let zero=0n,one=0n;
  for(const scope of masks){
    const pivots=new Map();let uncertain=0n;
    for(const t of rows){
      if(t && !(scope>>pop(t)&1))continue;
      let v=columns[t];
      while(v&chosen){
        const p=(v&chosen).toString(2).length-1;
        if(!pivots.has(p)){pivots.set(p,v);break}
        v^=pivots.get(p);
      }
      if(!(v&chosen))uncertain|=v;
    }
    let lift=0n;
    while((lift^measured)&chosen){
      const p=((lift^measured)&chosen).toString(2).length-1;
      if(!pivots.has(p))break;
      lift^=pivots.get(p);
    }
    if((lift^measured)&chosen)continue;
    ranks.push(pivots.size);
    one|=lift|uncertain;zero|=(lift^full)|uncertain;
  }
  return {ranks,labels:rows.map(x=>((zero^one)&bit(x))?((one&bit(x))?'1':'0'):'?').join('')};
}
function prepare(histories) {
  assert(histories.length===3,'Missing experience');
  const counts=histories.map(group=>{
    assert(group.length===9,'Need nine examples');
    return group.map(analyze);
  });
  const profiles=counts.map(seq=>0x01070900|seq.reduce((m,c)=>c.reduce((o,n,d)=>n?o|1<<d:o,m),0));
  return {counts,profiles};
}
function verify(data,graded){
  const {histories,profiles,from,obs,arms,kind}=data;
  assert([0,1].includes(from),'Unknown donor');
  assert([32,64].includes(data.budget) && obs.length===data.budget && new Set(obs.map(o=>o[0])).size===data.budget && obs.every(([x,y])=>rows.includes(x)&&(y===0||y===1)),'Observation budget');
  const original=prepare(histories);
  assert(JSON.stringify(profiles)===JSON.stringify(original.profiles),'Profile mismatch');
  const d=profiles[from]&255,r=profiles[1-from]&255,c=profiles[2]&255;
  const scopes={donor:[d],imported:[d],wrong:[c],cold:[254],original:[r],removed:[r],replacement:[c],conflict:[d,r],restored:[d]};
  const controls={},cost={};
  function timed(name,fn){const start=performance.now();controls[name]=fn();cost[name]=performance.now()-start}
  timed('adaptive',()=>fit(obs,[6,10]));
  timed('interpolation',()=>fit(obs,[d]));
  timed('learned',()=>{let mask=0;for(const h of histories[from])analyze(h).forEach((n,i)=>{if(n)mask|=1<<i});return fit(obs,[mask])});
  timed('degree',()=>{for(let degree=0;degree<=7;degree++){
    const candidate=fit(obs,[(2<<degree)-2]);
    if(candidate.ranks.length)return candidate;
  }});
  assert(Object.keys(arms).length===Object.keys(scopes).length,'Incomplete comparison');
  for(const [name,masks] of Object.entries(scopes)){
    assert(JSON.stringify(fit(obs,masks))===JSON.stringify(arms[name]),'Failed prediction or rank check for '+name);
  }
  if(!graded)return {controls,cost};
  assert(JSON.stringify(controls)===JSON.stringify(data.controls),'Comparison changed');
  const {truth,terms,flip}=data.answer;
  assert(/^[01]{128}$/.test(truth)&&!histories.flat().includes(truth),'Repeated or invalid table');
  assert(terms.every(t=>rows.includes(t))&&new Set(terms).size===terms.length,'Bad terms');
  if(kind==='ambiguous'){
    const high=terms.filter(t=>pop(t)>1);
    assert(high.length===1&&(high[0]&64)!==0&&obs.every(([x])=>x<64),'Ambiguity condition mismatch');
  }
  const degree=kind==='unrelated'?4:kind==='reverse'?3-from:2+from;
  assert(terms.some(t=>pop(t)===degree)&&terms.some(t=>pop(t)===1)&&terms.every(t=>[0,1,degree].includes(pop(t))),'Wrong target family');
  assert((kind==='invisible'&&rows.includes(flip)&&obs.every(([x])=>x!==flip))||(kind!=='invisible'&&flip===null),'Undeclared shift');
  for(const x of rows){
    const val=terms.filter(t=>!(t&~x)).length%2;
    assert((val^Number(flip===x))===Number(truth[x]),'Direct truth check failed');
  }
  assert(obs.every(([x,y])=>Number(truth[x])===y),'Target transcript mismatch');
  const hidden=rows.filter(x=>!obs.some(([j])=>x===j)),scores={};
  for(const [name,{labels}] of Object.entries({...arms,...controls})){
    const correct=hidden.filter(x=>labels[x]===truth[x]).length;
    const unknown=hidden.filter(x=>labels[x]==='?').length;
    scores[name]={solved:correct===hidden.length,correct,wrong:hidden.length-correct-unknown,unknown};
  }
  return {scores,hidden};
}
onmessage=({data})=>{
  try{
    const start=performance.now();
    const value=data.op==='inspect'?prepare(data.histories):verify(data,data.op==='grade');
    postMessage({...value,elapsed:performance.now()-start});
  }catch(e){postMessage({error:String(e)})}
};
