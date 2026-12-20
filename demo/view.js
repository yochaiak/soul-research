'use strict';
let budget=64,trial,stage='start',from=0,kind='match',busy=false,lesson=-1,nObs=0,selection='imported',results=[],openedOrder=false;
const motion=matchMedia('(prefers-reduced-motion: reduce)');
const range=n=>Array.from({length:n},(_,i)=>i);
const ms=x=>!Number.isFinite(x)?'Unmeasured':x<.01?'&lt;0.01 ms':x.toFixed(2)+' ms';
const tag=t=>`<span class="micro">${t}</span>`;
const button=(id,title,cl='secondary')=>`<button type="button" class="${cl}" id="${id}">${title}</button>`;
const next=(id,title)=>button(id,title+' <span class="arr" aria-hidden="true">→</span>','cta');
const names={match:'Matched family',reverse:'Reversed family',unrelated:'Unrelated wiring',ambiguous:'Ambiguous evidence',invisible:'Hidden change'};
const help={match:'The new panel uses the same group sizes as the donor, with independently chosen wiring.',reverse:'The recipient’s earlier experience now fits better than the imported lesson.',unrelated:'Groups of four can now change the light. The third source may become useful.',ambiguous:'One switch stays off for every observation. Effects involving it cannot be settled.',invisible:'One hidden light changes after sampling. No observed light signals that change.'};
const labels={donor:'Donor',imported:'Recipient · transfer',wrong:'C · other history',cold:'No experience',original:'Recipient · own history',removed:'Transfer removed',replacement:'Replaced with C',conflict:'Both explanations',restored:'Transfer restored',adaptive:'Two-family solver',interpolation:'Conventional · same lesson',learned:'Conventional · learned lesson',degree:'Minimum degree'};
const inspectOrder=['imported','donor','wrong','cold','original','removed','replacement','conflict','restored','adaptive','interpolation','learned','degree'];
const colors=[['#006860','#d4efe3'],['#2a4e9d','#dce7fc'],['#97451f','#f7e4d7'],['#506778','#e5ebee']];
const table=(heads,rows)=>`<div class="scroll" tabindex="0" role="region" aria-label="${heads.join(', ')}"><table><thead><tr>${heads.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((c,i)=>i===0?`<th scope="row">${c}</th>`:`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
function modal(html){get('inside').innerHTML=html;get('modal').showModal();get('modal').scrollTop=0}
function on(id,fn){get(id).onclick=event=>Promise.resolve().then(()=>fn(event)).catch(fail)}
function fail(error){
  busy=false;trial?.dispose();
  get('error').hidden=false;
  get('error').textContent='Run stopped · '+error.message+'. No result accepted. Reopen this file in a browser that supports local workers and WebAssembly.';
  const returnLink=document.createElement('a');
  returnLink.href='./studies/learning/explore.html';
  returnLink.textContent='Browse the recorded trials';
  get('error').append(' ',returnLink);
  get('error').scrollIntoView();
  if(trial?.data&&!trial.data.scores)results.push({failed:String(error),trial:trial.data});
  get('runCount').textContent=results.length;
  document.querySelectorAll('.cta').forEach(b=>b.disabled=true);
  console.error(error);
}
function show(id){
  for(const section of ['lab','order','evidence'])get(section).hidden=section!==id;
  for(const b of document.querySelectorAll('nav button'))b.setAttribute('aria-pressed',b.dataset.tab===id);
  if(id==='order'&&!openedOrder){window.showOrder(get('order'));openedOrder=true}
  window.scrollTo(0,0);
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>show(b.dataset.tab));
const steps=['Learn','Choose','Transfer','Predict','Reveal','Compare'];
const stepIndex={learn:0,choose:1,transfer:2,predict:3,sealed:4,done:5};
function updatePath(){
  const p=get('track'),i=stepIndex[stage];
  p.hidden=i===undefined;
  if(!p.hidden)p.innerHTML=steps.map((s,k)=>`<li class="${k<i?'complete':''}" ${i===k?'aria-current="step"':''}><span>${k<i?'✓':k+1}</span>${s}</li>`).join('');
}
function announce(words){
  get('announcement').textContent=words;
}
function cue(){
  // A dynamic stage replaces the previous button. Keep the keyboard near the next action.
  if(get('lab').hidden||get('modal').open)return;
  const title=get('intro').querySelector('h1');
  if(!title)return;
  if(document.activeElement===document.body)title.focus({preventScroll:true});
  if(get('hero').getBoundingClientRect().top<0)window.scrollTo({top:0,behavior:'instant'});
}
const sizeLabel=['','singles','pairs','triples','groups of four'];
function family(p){
  return [1,2,3,4].filter(k=>p>>k&1).map(k=>sizeLabel[k]).join(' + ');
}
function lamp(y){
  return `<span class="lamp ${Number(y)?'lit':''}">${Number(y)?'On':'Off'}</span>`;
}
function setting(x,y){
  const lamps=Array.from(x.toString(2).padStart(7,'0'),(b,i)=>`<span class="bit ${Number(b)?'up':''}"><small>${7-i}</small><i>${b}</i></span>`).join('');
  return `<div role="img" aria-label="Switches 7 to 1, ${x.toString(2).padStart(7,'0').split('').join(', ')}. Light ${Number(y)?'on':'off'}." class="setting">${lamps}${lamp(y)}</div>`;
}
function preview(){
  let x=0;
  const panel=trial.data.histories[0][0];
  const levers=range(7).map(i=>`<button type="button" role="switch" data-bit="${6-i}" aria-label="Switch ${7-i}" aria-checked="false"><span>${7-i}</span><i></i><small>Off</small></button>`).join('');
  get('flow').innerHTML=`<section class="practice"><div><h2>Try the first panel</h2><p>Flip a switch. The ring marks your setting on the freshly generated panel. The light shows its measured value.</p></div>
  <div class="circuit"><div id="toggles" role="group" aria-label="Try A’s first training panel">${levers}</div>
  <output id="lit" aria-live="polite"></output></div></section>`;
  const update=()=>{
    for(const b of get('toggles').children){
      const v=Boolean((x>>Number(b.dataset.bit))&1);
      b.setAttribute('aria-checked',v);
      b.querySelector('small').textContent=v?'On':'Off';
    }
    get('lit').innerHTML=lamp(panel[x])+`<small>Setting ${x}</small>`;
    paint(panel,'A  /  Example 1   ·   setting '+x+' / range 0–127',x);
  };
  for(const b of get('toggles').children)b.onclick=()=>{x^=1<<Number(b.dataset.bit);update()};
  update();
}
function lane(side,id,label){
  return `<div class="endpoint ${side}"><b>${id}</b><span>${label}</span></div>`;
}
function packet(p){
  return record(p).split(' ').map((v,i)=>`<span style="--j:${i}"><b>${v}</b><small>${['Format','Inputs','Lessons','Sizes'][i]}</small></span>`).join('');
}
function bridge(src,dst,p){
  return `<div class="bridge" id="handoff" aria-label="Four bytes sent from ${src} to ${dst}">
    ${lane('out',src,'Donor')}
    <div class="transit"><div class="bytes">${packet(p)}</div><div class="rail" aria-hidden="true"><i></i></div></div>
    ${lane('in',dst,'Receiver')}
  </div>`;
}
function observeCommon(d,i){
  const [x,y]=d.obs[i];
  get('flow').innerHTML=`<div class="sample">
  <div><h3>Observation ${i+1} of ${d.budget}</h3><p>Every copy sees these same switches and light.</p></div>
  ${setting(x,y)}<span class="chip">Setting ${x}</span></div>`;
}
function brief(d){
  const s=d.scores.imported,r=d.scores.original;
  const title=s.solved?'Every hidden light correct':s.wrong?`${s.wrong} wrong ${s.wrong===1?'answer':'answers'}`:
      s.correct===0?'All hidden answers withheld':`${s.unknown} ${s.unknown===1?'answer':'answers'} withheld`;
  const outcome=s.solved?(r.solved?'The recipient solved it with its own history too.':'With its own history the recipient left the panel unsolved.'):
    (r.solved?'The recipient solved it with its original lesson.':'The recipient fell short of a full solution with either lesson.');
  return {title,outcome};
}
function signed(v){
  return v>0?'+'+v:v<0?'−'+Math.abs(v):'0';
}
function change(s,r){
  return `${signed(s.correct-r.correct)} correct · ${signed(s.wrong-r.wrong)} wrong · ${signed(s.unknown-r.unknown)} withheld`;
}
function answerRate(s){
  const answered=s.correct+s.wrong;
  return answered?(100*s.wrong/answered).toFixed(2)+'%':'No answers';
}
function compareStrip(d){
  const n=d.hidden.length;
  function strip(key,name){
    const s=d.scores[key];
    const item=(value,type)=>`<span class="${type}" style="width:${100*value/n}%"></span>`;
    return `<div class="scoreline"><div class="caption"><strong>${name}</strong><span class="${s.solved?'good':''}">${verdict(s)}</span></div>
      <div class="meter" aria-hidden="true">${item(s.correct,'right')}${item(s.wrong,'miss')}${item(s.unknown,'skipped')}</div>
      <div class="scorecounts"><span>${s.correct} correct</span><span class="${s.wrong?'bad':''}">${s.wrong} wrong</span><span>${s.unknown} withheld</span></div></div>`;
  }
  const {dst:recipient}=assignment(d);
  const same=d.arms.imported.labels===d.controls.learned.labels;
  return `<section class="box contrasts" id="contrast"><div class="row"><h2>What changed for ${recipient}?</h2><span class="chip">${d.budget} observed · ${n} hidden</span></div>
  <p>One mistake or one withheld light leaves the entire panel unsolved.</p>
  <div class="strips">${strip('imported',recipient+' with transfer')}${strip('original',recipient+' with own lesson')}${strip('learned','Conventional learner')}${strip('adaptive','Two-family solver')}</div>
  <div class="difference">Transfer minus own lesson &nbsp; <strong>${change(d.scores.imported,d.scores.original)}</strong></div>
  <p class="aside">The conventional learner reconstructed its own lesson from the same examples. ${same?'It matched every prediction and refusal.':'Its decisions differed from the receiver’s.'} The two-family solver saw only the target and required all remaining pair and triple explanations to agree.</p></section>`;
}
// Eight traces of sixteen measured lights. Curves between markers are display aids.
function paint(bits,title,picked=-1){
  const cv=get('surface'),ctx=cv.getContext('2d');
  ctx.clearRect(0,0,1500,890);
  get('plotLabel').textContent=title;
  const field=Array.from(bits,v=>v==='?'?.5:Number(v));
  cv.setAttribute('aria-label',title+'. '+field.filter(x=>x===1).length+' on, '+field.filter(x=>x===0).length+' off, '+field.filter(x=>x===.5).length+' unknown.');
  const at=(r,c)=>field[Math.max(0,Math.min(7,r))*16+Math.max(0,Math.min(15,c))];
  function signal(r,c){
    const f=Math.floor(c),t=(1-Math.cos((c-f)*Math.PI))/2;
    return at(r,f)*(1-t)+at(r,f+1)*t;
  }
  function point(r,c){
    const j=Math.floor(r),t=(1-Math.cos((r-j)*Math.PI))/2;
    const v=signal(j,c)*(1-t)+signal(j+1,c)*t;
    const u=c/15,z=r/7,a=Math.sin(Math.PI*u);
    const x=318+u*996-z*248+z*u*318;
    const y=332+z*357-u*152+Math.sin(u*8+z*4)*46*a-v*(58+154*a);
    return [x,y,v];
  }
  ctx.save();ctx.translate(52,66);ctx.scale(1,.945);
  for(let y=22;y<807;y+=34)for(let x=56;x<1436;x+=34){
    ctx.fillStyle='rgba(163,224,219,.16)';ctx.fillRect(x,y,2.5,2.5);
  }
  ctx.lineWidth=1;
  for(let i=0;i<=15;i++){
    const [x,y]=point(7,i);
    ctx.strokeStyle='rgba(111,224,218,.22)';ctx.setLineDash([4,6]);ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x,780-i*10);ctx.stroke();ctx.setLineDash([]);
    if(i%3===0){ctx.fillStyle='#80aaa9';ctx.font='19px monospace';ctx.fillText(String(i).padStart(2,'0'),x-10,811-i*10)}
  }
  for(let s=0;s<=105;s++){
    const r=s/15;
    ctx.beginPath();
    for(let col=0;col<=240;col++){
      const [x,y]=point(r,col/16);
      if(!col)ctx.moveTo(x,y);else ctx.lineTo(x,y);
    }
    const line=ctx.createLinearGradient(110,0,1360,140);
    line.addColorStop(0,'#467be1');line.addColorStop(.34,'#60b8f0');line.addColorStop(.65,'#60eed2');line.addColorStop(1,'#e2f5ac');
    ctx.lineWidth=s%15===0?2.7:1.45;
    ctx.strokeStyle=line;ctx.globalAlpha=s%15===0?.94:.39+.23*r/7;
    ctx.stroke();ctx.globalAlpha=1;
    if(s%15===0){
      for(let c=0;c<=15;c++){
        const [x,y,v]=point(r,c);
        ctx.fillStyle=v===1?'#d5ffdf':v===0?'#559dbd':'#718890';
        ctx.shadowColor='#67ffdc';ctx.shadowBlur=v===1?17:0;
        ctx.beginPath();ctx.arc(x,y,v===1?5.6:3.3,0,Math.PI*2);ctx.fill();
        ctx.shadowBlur=0;
      }
    }
  }
  if(picked>=0){
    const [x,y]=point(picked>>4,picked&15);
    ctx.lineWidth=4;ctx.strokeStyle='#ffedbe';
    ctx.beginPath();ctx.arc(x,y,19,0,Math.PI*2);ctx.stroke();
    ctx.fillStyle='#ffedbe';ctx.font='bold 28px monospace';ctx.fillText('#'+picked,x-25,y-32);
  }
  ctx.restore();
}
function hero(k,title,p,actions='',compact=false){
  updatePath();
  get('hero').classList.toggle('mini',compact);
  get('intro').innerHTML=`<div class="kicker">${k}</div><h1 tabindex="-1">${title}</h1><p>${p}</p>${actions?' <div class="actions">'+actions+'</div>':''}`;
}
function record(p){return hex(p).match(/../g).join(' ')}
// Before transfer the form is a preference. From commitment onward the
// receipt defines which source sent what, including in history and replay.
function assignment(d){
  const {from,packets,profiles}=d;
  demand(d.commit&&[0,1].includes(from)&&packets.length===3&&
    packets[0]===profiles[from]&&packets[1]===profiles[2]&&packets[2]===profiles[1-from],
    'Packet differs from the assigned source');
  const src='AB'[from],dst='AB'[1-from],lesson=packets[0];
  const direction=src+' → '+dst;
  const role=['A','B'].map(id=>id===src?'donor':'imported').concat('wrong','cold');
  return {src,dst,direction,lesson,role,badge:direction+' · '+record(lesson)};
}
function verifyHandoff(run){
  const d=run.data,route=assignment(d);
  demand(run.roles.donor===run.engines[d.from]&&run.roles.imported===run.engines[1-d.from],
    'Engine assignment differs from the committed direction');
  if(d.digest){
    const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
    demand(same(run.traces.imported,run.traces.donor)&&
      same(d.arms.imported,run.traces.imported.at(-1))&&
      same(d.arms.imported,run.read(run.roles.imported)),
      'Recipient predictions differ from the locked handoff');
  }
  return route;
}
function roleLabels(d){
  const {src,dst}=assignment(d);
  return {...labels,donor:src+' · donor',imported:dst+' · transfer',original:dst+' · own history'};
}
function overview(){
  const d=trial.data;
  const known=lesson>=0,active=nObs>0,graded=!!d.scores;
  const role=active?assignment(d).role:[];
  const items=['A','B','C','Ø'].map((id,i)=>{
    const arm=graded&&role[i]==='imported'?selection:role[i],source=i<3?i:null;
    let bits='?'.repeat(128),title=['Learner','Learner','Other history','Control'][i];
    let detail=['Learns from its own examples','Learns from its own examples','Receives an unrelated lesson','Starts without a lesson'][i];
    let status=i===3?'No prior':'Awaiting experience';
    if(known && i!==3){
      bits=d.histories[source][lesson];
      const sizes=trial.inspection.counts[i][lesson];
      detail=sizes.map((n,k)=>n?n+' '+['','singles','pairs','triples','quartets'][k]:'').filter(Boolean).join(' · ');
      status='Example '+(lesson+1)+' / 9'+(i===2?' · source for C':'');
      if(lesson===8)detail=family(d.profiles[i]);
    }
    if(active){
      title=['Donor',graded&&selection!=='imported'?'Recipient · replay':'Recipient','Other history','Control'][['donor','imported','wrong','cold'].indexOf(role[i])];
      const trace=graded?d.arms[arm]:trial.traces[arm][nObs-1];
      bits=trace.labels;
      const observed=new Set(d.obs.slice(0,nObs).map(o=>o[0]));
      const ready=range(128).filter(x=>!observed.has(x)&&bits[x]!=='?').length;
      status=trace.ranks.length?'Rank '+trace.ranks.join(' / '):'Prior contradicted';
      detail=ready+' forecasts · '+(128-nObs-ready)+' unknown';
      if(graded){
        const s=d.scores[arm];
        status=s.solved?'Solved · all hidden rows':'Unsolved · '+s.unknown+' withheld';
        detail=`<b>${s.correct} correct</b> · ${s.wrong} wrong`;
      }
    }
    const grid=Array.from(bits,(b,x)=>{
      const observed=active&&d.obs.slice(0,nObs).some(o=>o[0]===x);
      const cl=observed?'observed':b==='?'?'':graded&&d.answer.truth[x]!==b?'wrong':b==='1'?'on':'off';
      return `<i class="${cl}"></i>`;
    }).join('');
    const sample=active?setting(...d.obs[nObs-1]):known&&i<3?setting(127,bits[127]):'';
    return `<div class="card" style="--tone:${colors[i][0]};--tint:${colors[i][1]}"><div class="idline"><span class="token">${id}</span><h3>${title}</h3></div><p>${detail}</p>${sample}<div class="matrix" aria-hidden="true">${grid}</div>${tag(status)}</div>`;
  });
  get('bench').innerHTML=`<div class="topline"><h2>${active?'The same evidence':'Meet the engines'}</h2><span class="chip">${active?nObs+' / '+d.budget+' observations':'Wasm '+REVISION.wasm.slice(0,8)+' · separate memory'}</span></div><div class="grid">${items.join('')}</div>${active?'<p class="caption" style="margin-top:10px">Each square represents a switch setting. Slate marks observed settings, color shows predicted lights and pale gray means unknown. Orange marks a mistake after reveal. The switches show the last common observation.</p>':known?'<p class="caption">Switches 7 to 1 are all on at setting 127. The matrices show all 128 readings per source. C’s separate source trains on groups of four.</p>':''}`;
}
function explain(){
 modal(`${tag('Experiment guide')}<h2>Seven switches. One light.</h2>
 <p>Each setting of seven switches produces a light that is either on or off. That makes 128 settings. A single switch or a group can toggle the light. Two toggles cancel.</p>
 <h3>1 &nbsp; Learn from old panels</h3><p>A and B each see nine complete panels with different wiring. A separate source learns a third history for C. The Engine works out which sizes of groups mattered. It keeps only those sizes and a count.</p>
 <h3>2 &nbsp; Choose a lesson</h3><p>Transfer one four-byte record. You choose the direction and whether experience should apply. Only then does a separate generator create a new panel. No example wiring crosses the boundary.</p>
 <h3>3 &nbsp; Check every prediction</h3><p>Every engine sees the same 64 settings in the same order, or 32 in the limited test. An engine answers only if all its remaining rules agree. The independent checker locks every forecast before revealing the remaining lights. One wrong or unknown light leaves the panel unsolved.</p>
 <h3>Who supplied the rule?</h3><p>We chose how to express combinations of switches. The Engine detects which group sizes occur. In this live version the very first panel is enough to identify them. An ordinary solver can recover the same lesson. See the Evidence tab for the separate study with less informative examples.</p><h3>What does the landscape show?</h3><p>The eight curves each connect 16 consecutive lights of a real example. Bright markers indicate on. The lines between curves interpolate for display. The experiment scores only discrete settings.</p>`)
}
async function create(){
  trial?.dispose();trial=new Trial();lesson=-1;nObs=0;selection='imported';stage='start';
  get('flow').innerHTML=get('report').innerHTML='';
  await trial.prepare();
  preview();
  get('lab-protocol').hidden=false;
  hero('Live lab &nbsp;/&nbsp; Seven switches, one light','Can one engine<br><em>teach another?</em>','Give two copies different experience. Transfer a four-byte lesson, generate a new panel and check every prediction. You decide whose experience to trust.',next('start','Begin experiment')+button('guide','How it works','ghost'));
  overview();
  get('learnMore').innerHTML=`<div class="topline"><span class="caption">7 switches &nbsp; / &nbsp; 128 settings &nbsp; / &nbsp; no models or network</span><input type="file" id="loadReceipt" hidden accept=".json,application/json"><button id="replaySaved">Replay receipt ↑</button>${button('researchlink','Read the verified results ↗','')}</div>`;
  on('replaySaved',()=>get('loadReceipt').click());
  get('loadReceipt').onchange=async e=>{
    const file=e.target.files[0];if(!file)return;
    try{demand(file.size<=4000000,'Receipt too large');
      const input=JSON.parse(await file.text());
      const batch=Array.isArray(input)?input:[input];demand(batch.length>0&&batch.length<=100,'Choose 1–100 runs');
      modal('<h2>Replaying saved experiments…</h2>');
      let summary='';
      for(const item of batch){
        const counts=await replaySaved(item);
        summary+='<p>'+counts+'</p>';
      }
      get('inside').innerHTML='<h2>Replay matched</h2>'+summary+'<p>These are saved trials. Replays do not add fresh evidence. For a separate verification of history, duplication and timing fields use the Python checker.</p>';
    }catch(err){
      if(!get('modal').open)modal('');
      get('inside').textContent='Replay refused. '+err.message;
    }finally{e.target.value=''}
  };
  on('researchlink',()=>show('evidence'));on('guide',explain);on('start',learn);
  if(results.length)cue();
  busy=false;
}
async function replaySaved(item){
  demand(item.schema==='transfer-receipt/1'&&item.mode==='browser'&&
    item.wasm===REVISION.wasm&&Object.hasOwn(names,item.kind)&&[0,1].includes(item.from)&&
    [64,32].includes(item.budget)&&item.obs.length===item.budget&&item.obs.every(o=>Array.isArray(o)&&o.length===2&&Number.isInteger(o[0])&&o[0]>=0&&o[0]<128&&[0,1].includes(o[1])),'Different build or malformed receipt');
  for(const key of Object.keys(REVISION))if(item.revision[key]!==undefined)demand(item.revision[key]===REVISION[key],'Different source revision');
  const copy=new Trial();
  try{
    await copy.prepare(item);
    for(let i=0;i<9;i++)copy.learn(i);
    await copy.transfer(item.from,item.kind,item.budget);verifyHandoff(copy);await copy.draw();
    for(let i=0;i<item.budget;i++)copy.observe(i);
    await copy.seal();const {badge}=verifyHandoff(copy);await copy.reveal();
    for(const key of ['packets','profiles','arms','controls','scores','hidden']){
      demand(JSON.stringify(item[key])===JSON.stringify(copy.data[key]),'Mismatch in '+key);
    }
    const s=copy.data.scores.imported;
    return names[copy.data.kind]+' · '+badge+' · '+copy.data.budget+' observations · '+s.correct+' correct, '+s.wrong+' wrong, '+s.unknown+' unknown.';
  }finally{copy.dispose()}
}
async function learn(){
  if(busy)return;
  get('lab-protocol').hidden=true;
  busy=true;stage='learn';get('flow').innerHTML=get('learnMore').innerHTML='';
  hero('01 / Learn','Learning from <em>experience</em>','Each example contains 128 measured lights. The Engine reconstructs the switches that act together.','',true);
  get('intro').insertAdjacentHTML('beforeend','<div id="progress"><i></i></div><div id="lessonNumber" class="micro"></div>');
  announce('Learning from nine complete panels per source.');cue();
  for(let i=0;i<9;i++){
    trial.learn(i);lesson=i;
    paint(trial.data.histories[0][i],'A   /   Example '+(i+1)+'   ·   128 lights');
    get('progress').firstChild.style.width=(i+1)/9*100+'%';
    get('lessonNumber').textContent='Example '+(i+1)+' / 9';
    overview();if(!motion.matches)await delay(335);
  }
  busy=false;choose();
}
function choose(){
  stage='choose';
  hero('02 / Choose','Which lesson <em>travels?</em>','A learned that pairs of switches can act together. B saw groups of three. Neither retains the wiring. C will receive a lesson about groups of four.',button('inspect','Inspect all nine lessons','ghost'),true);
  on('inspect',inspect);announce('Training complete. Choose the donor, observation budget and environment.');cue();
  get('flow').innerHTML=`<div class="box"><div class="row"><h3>Set the experiment</h3><span class="chip">Target not generated</span></div><div class="tools">
  <label>Lesson direction<select id="dir"><option value="0">A → B · pairs</option><option value="1">B → A · triples</option></select></label>
  <label>Target observations<select id="budget"><option value="64">64 · primary</option><option value="32">32 · limited</option></select></label><label>Environment<select id="condition">${Object.entries(names).map(([v,t])=>`<option value="${v}">${t}</option>`).join('')}</select></label>
  ${next('send','Transfer lesson')}</div><div id="conditionHelp" aria-live="polite"></div></div>`;
  function describe(){
    budget=Number(get('budget').value);from=Number(get('dir').value);kind=get('condition').value;
    get('conditionHelp').innerHTML=`<p>${help[kind]}</p><small>Packet &nbsp; <code>${record(trial.data.profiles[from])}</code> &nbsp; Version · switches · examples · order mask</small>`;
    paint(trial.data.histories[from][8],(from?'B':'A')+'  /  Final example   ·   128 lights');
  }
  get('dir').value=String(from);get('condition').value=kind;
  get('budget').value=String(budget);get('budget').onchange=get('dir').onchange=get('condition').onchange=describe;describe();
  on('send',async()=>{
    if(busy)return;busy=true;
    get('send').disabled=true;
    for(const field of ['dir','budget','condition'])get(field).disabled=true;
    get('inspect').disabled=true;
    stage='transfer';await trial.transfer(from,kind,budget);
    const d=trial.data;
    const {src,dst,direction,lesson:sent}=verifyHandoff(trial);
    hero('03 / Transfer','Four bytes <em>transferred</em>','The recipient has loaded the summary. C received an independent lesson. The target does not exist yet.',next('draw','Generate & predict')+button('inspect','Inspect lesson','ghost'),true);
    get('flow').innerHTML=`<div class="box"><div class="row"><h3>${direction} &nbsp; · &nbsp; ${family(sent)}</h3><span class="chip">Committed before generation</span></div>${bridge(src,dst,sent)}<p>${names[d.kind]} · ${d.budget} observations for each engine. ${help[d.kind]}</p><small>History and assignment &nbsp; <code>${d.commit.slice(0,16)}</code></small></div>`;
    get('bench').innerHTML='<div class="topline"><h2>Active knowledge</h2></div>'+table(['Role','What the Engine may use','Packet'],[[src+' · donor','Own examples reduced to orders',record(sent)],[dst+' · recipient','Imported orders in place of its own',record(sent)],['C · other','Singles and groups of four',record(d.packets[1])],['Cold control','All orders remain possible','None']]);
    busy=false;on('inspect',inspect);on('draw',predict);
    announce(src+' sent '+family(sent)+' to '+dst+'. Generate a fresh target.');cue();
  });
}
function inspect(){
 const d=trial.data;
 modal(`${tag('Acquired structure')}<h2>What crosses the boundary?</h2><p>The first table shows each summary in hexadecimal. The second counts the effects found on each complete panel. One input can matter on its own or as part of a group. Within each example, switching a group on toggles the light. Two toggles cancel.</p>
 ${table(['Source','4-byte packet','Orders'],d.profiles.map((p,i)=>[['A','B','Source for C'][i],'<code>'+record(p)+'</code>',[1,2,3,4].filter(k=>p>>k&1).join(' + ')]))}
 <p>Only the order mask varies. For pairs, 2¹ + 2² gives 6. Triples give 0a in hexadecimal. The other three bytes specify the format, seven inputs and nine examples. The constant is always allowed. The packet omits the switch indices, coefficients and old answers.</p>
 ${table(['Example','A · singles / pairs','B · singles / triples','C source · singles / fours'],range(9).map(i=>[i+1,...trial.inspection.counts.map((g,j)=>g[i][1]+' / '+g[i][j+2])]))}
 <h3>Derivation</h3><p>The coefficient for a set S is the parity of all lights with only a subset of S switched on. Applying this transform twice must recover all 128 observations.</p>`)
}

async function predict(){
  if(busy)return;busy=true;
  stage='predict';get('flow').innerHTML='';
  const d=trial.data,{budget}=d,{dst,badge}=verifyHandoff(trial);
  hero('04 / Predict · '+badge,'Following <em>the evidence</em>','Each engine sees exactly the same settings, in the same order. The missing lights are held by a separate worker.','',true);
  get('intro').insertAdjacentHTML('beforeend','<div id="progress"><i></i></div><small id="count" style="color:#a7f0d5"></small>');
  announce('Drawing a fresh panel and testing every method.');cue();
  await trial.draw();
  for(let i=0;i<budget;i++){
    trial.observe(i);nObs=i+1;
    if((nObs%4===0&&!motion.matches)||nObs===budget){
      get('progress').firstChild.style.width=nObs/budget*100+'%';
      get('count').textContent=nObs+' observations · '+(128-budget)+' held back';
      observeCommon(d,i);overview();
      paint(trial.traces.imported[i].labels,dst+' · Recipient   /   Conditional predictions');
      if(!motion.matches)await delay(110);
    }
  }
  await trial.seal();verifyHandoff(trial);busy=false;stage='sealed';
  const count=d.hidden?.length||128-budget;
  hero('05 / Reveal','Predictions <em>locked</em>','All methods have committed their answers. The checker has verified which forecasts follow from the observations. The '+count+' hidden lights are still sealed.',next('reveal','Reveal results')+button('rows','Review observations','ghost'),true);
  on('reveal',reveal);on('rows',observations);announce('Predictions locked. Inspect the observations or reveal the answers.');cue();
  get('flow').innerHTML=`<div class="row tools"><small>${names[d.kind]} · ${badge}</small><small>Forecast commitment &nbsp;<code>${d.digest.slice(0,14)}</code></small></div>`;
}
function observations(){
 const d=trial.data;
 modal(`${tag('Ordered observations · '+d.budget+'/128')}<h2>What the engines saw</h2>
 <p>Switch 1 is the rightmost bit. The last column counts independent constraints on the imported hypothesis. A dash means no allowed law still fits.</p>
 ${table(['Step','Setting','Switches','Light','Rank'],d.obs.map(([x,y],i)=>[i+1,x,'<code>'+x.toString(2).padStart(7,'0')+'</code>',y?'On':'Off',trial.traces.imported[i].ranks.join('/')||'—']))}`);
}
const verdict=s=>s.solved?'Solved':'Unsolved';
function comparison(d){
 const labels=roleLabels(d);
 return table(['Method','Panel','Correct','Wrong','Withheld','Error if answered','Rank'],inspectOrder.map(a=>{
   const s=d.scores[a],pred=d.arms[a]||d.controls[a];
   return [labels[a],`<b class="${s.solved?'good':''}">${verdict(s)}</b>`,s.correct,`<b class="${s.wrong?'bad':''}">${s.wrong}</b>`,s.unknown,answerRate(s),pred.ranks.join(' / ')||'—'];
 }));
}
function actions(){
  const d=trial.data;
  get('flow').innerHTML=compareStrip(d)+`<div class="box"><div class="row"><h3>Change the recipient’s knowledge</h3><small>Same ${d.budget} observations</small></div>
  <div class="segment">${[['removed','Remove lesson'],['replacement','Replace with C'],['conflict','Keep both'],['restored','Restore lesson']].map(([o,t])=>`<button data-op="${o}" aria-pressed="false">${t}</button>`).join('')}</div>
  <p id="intervention" aria-live="polite">Remove restores the recipient’s own experience. Keep both requires agreement between surviving explanations. The comparison above stays fixed.</p></div>`;
  document.querySelectorAll('[data-op]').forEach(b=>b.onclick=()=>{
    try{
      selection=b.dataset.op;
      trial.intervene(selection);
      for(const x of document.querySelectorAll('[data-op]'))x.setAttribute('aria-pressed',x===b);
      const s=d.scores[selection],r=d.arms[selection].ranks;
      get('intervention').textContent=labels[selection]+' · '+verdict(s)+' · '+s.correct+' correct, '+s.wrong+' wrong, '+s.unknown+' unknown. '+(r.length===0?'Every rule in this family contradicts an observation.':r.length>1?'Two families survive. An answer requires agreement.':'One family survives with rank '+r[0]+'.')+' Change from transfer · '+change(s,d.scores.imported)+'. Replay verified.';
      paint(d.arms[selection].labels,labels[selection]+' / replay');
      overview();get('method').value=selection;drawRows();
    }catch(e){fail(e)}
  })
}
function drawRows(){
  const d=trial.data,m=get('method').value,p=d.arms[m]||d.controls[m];
  const yy=d.answer.truth;
  const status=x=>p.labels[x]==='?'?'unknown':p.labels[x]===yy[x]?'hit':'miss';
  const choice={unknown:'withheld',hit:'correct',miss:'wrong'};
  const icon={unknown:'?',hit:'✓',miss:'×'};
  get('rowgrid').innerHTML=d.hidden.map(x=>`<button aria-label="Setting ${x}, ${choice[status(x)]}" tabindex="-1" data-x="${x}" class="${status(x)}"><span>${x}</span>${icon[status(x)]}</button>`).join('');
  function row(x){
    for(const b of document.querySelectorAll('[data-x]')){
      const active=Number(b.dataset.x)===x;
      b.setAttribute('aria-pressed',active);
      b.tabIndex=active?0:-1;
    }
    const pred=p.labels[x],terms=d.answer.terms.filter(t=>(x&t)===t);
    const switches=t=>range(7).filter(i=>t>>i&1).map(i=>'x'+(i+1)).join('·')||'1';
    const valid=p.ranks.length;
    const reason=pred!=='?'?(pred===yy[x]?'All surviving rules agree with the observed truth.':'Every surviving rule gives this wrong answer. The assumed family can fit the observations and still fail here.'):!valid?'No rule survived the observed lights.':'Compatible rules allow both answers.';
    get('oneRow').innerHTML=`<div class="switches">${Array.from(x.toString(2).padStart(7,'0'),n=>`<span class="${n==='0'?'zero':''}">${n}</span>`).join('')}</div>
    <h3>Setting ${x} &nbsp; / &nbsp; ${pred==='?'?'Unknown':'Predicted '+(pred==='1'?'on':'off')} · observed truth ${yy[x]==='1'?'on':'off'}</h3><p>${reason} ${d.answer.flip===x?'This light was changed outside the observation set.':''}</p>
    <small>Active terms, with x1 on the right &nbsp; <code>${terms.map(switches).join(' ⊕ ')||'0'}${d.answer.flip===x?' ⊕ 1 (shift)':''}</code></small>`;
  }
  for(const b of document.querySelectorAll('[data-x]'))b.onclick=()=>row(Number(b.dataset.x));
  const grid=get('rowgrid');
  grid.onkeydown=e=>{
    const cols=getComputedStyle(grid).gridTemplateColumns.split(' ').length;
    const delta={ArrowUp:-cols,ArrowDown:cols,ArrowLeft:-1,ArrowRight:1}[e.key];
    if(!delta)return;
    e.preventDefault();
    const current=d.hidden.indexOf(Number(e.target.dataset.x));
    const position=Math.max(0,Math.min(d.hidden.length-1,current+delta));
    row(d.hidden[position]);grid.children[position].focus();
  };
  // Prefer the first error, then the first refusal, for inspection.
  row(d.hidden.find(x=>status(x)==='miss')??d.hidden.find(x=>status(x)==='unknown')??d.hidden[0]);
}
async function reveal(){
  if(busy)return;busy=true;
  const {badge}=verifyHandoff(trial);
  await trial.reveal();const d=trial.data,{budget}=d,labels=roleLabels(d);stage='done';
  const s=d.scores.imported,{title,outcome}=brief(d);
  const detail=`${s.correct} correct · ${s.wrong} wrong · ${s.unknown} withheld, out of ${d.hidden.length} hidden settings. ${outcome} The conventional learner ${d.controls.learned.labels===d.arms.imported.labels?'made identical decisions':'made different decisions'}.`;
  results.push(d);get('runCount').textContent=results.length;
  hero('06 / '+names[d.kind]+' · '+badge+' · '+verdict(s),title,detail,next('again','New experiment')+button('receipt','Save receipt ↓','ghost'),true);
  paint(d.answer.truth,'Actual lights / revealed');
  on('again',async()=>{if(busy)return;busy=true;get('again').disabled=true;window.scrollTo(0,0);await create()});
  on('receipt',()=>save(d,'soul-run-'+results.length));
  actions();overview();announce('Checked locally. '+badge+'. '+title+'. '+detail);cue();
  get('report').innerHTML=`<div class="box"><div class="row"><h2>Every method</h2><span class="chip">${128-budget} hidden lights</span></div>
  <p>Rank counts independent constraints in each surviving family. A dash means none survived. The error rate divides wrong answers by all answers given. A method that withheld every answer has no rate.</p>
  ${comparison(d)}
  <p>The conventional same-lesson solver uses the imported sizes directly. The minimum-degree solver searches from the simplest consistent rules upward. The unrestricted control allows every Boolean rule.</p>
  <div class="tools">${button('inputTable','Ordered observations')+button('originalLessons','Inspect lessons')+button('evidenceButton','See frozen studies')}</div></div>
  <div class="box"><div class="row"><h2>Inspect a prediction</h2><select id="method" aria-label="Prediction method">${inspectOrder.map(m=>`<option value="${m}">${labels[m]}</option>`).join('')}</select></div>
  <p>Choose a hidden setting to see the arithmetic. A check means correct, × means wrong and ? means withheld. The arrow keys move between settings.</p><div id="rowgrid" role="group" aria-label="Inspect a hidden setting"></div><div id="oneRow" aria-live="polite"></div></div>
  <details><summary>What did this cost?</summary>
  <p>Each of three training sources received 9 × 128 = 1,152 old lights. The recipient keeps its original two-byte summary. Four bytes travel per handoff, plus a separate four-byte control copy. The unrestricted engine sees no history. The Wasm engines have no old answers during prediction. The independently trained conventional control refits from 1,152 donor lights. Its fitting cost is included. Grading repeats each conventional fit and checks all histories again.</p>
  ${table(['Operation','Elapsed in this browser'],[
    ['Setup including history and inspection',ms(d.times.setupMs)],['Generate histories',ms(d.times.generateMs)],['Check histories',ms(d.times.inspectMs)],
    ...d.times.train.map((n,i)=>['Learn · '+['A','B','source for C'][i],ms(n)]),['Export + three imports',ms(d.times.handoffMs)],['Generate target',ms(d.times.drawMs)],
    ...Object.entries(d.times.inference).map(([k,v])=>[labels[k]??'Replay',ms(v)]),...Object.entries(d.times.controlMs).map(([k,v])=>[labels[k]??'Comparison',ms(v)]),['Forecast audit incl. comparisons',ms(d.times.predictionAuditMs)],['Grade incl. rechecking forecasts',ms(d.times.gradeMs)],['Setup through reveal incl. user time',ms(d.times.openToGradeMs)]
  ])}
  <p>Rows overlap. Engine times include JS calls, reading all 128 statuses at every step and trace capture. Six separate memories hold ${d.memory.instanceBytes.toLocaleString('en-US')} bytes of state per instance inside ${d.memory.linearBytes[0].toLocaleString('en-US')} bytes of allocated linear memory each. Nine Engine comparisons use ${9*budget} target contacts and the four conventional methods use ${4*budget} more. Each optional replay adds ${budget}. Post-reveal times are in the receipt.</p><p>Wall readings may round to zero. CPU, peak browser memory and energy are unmeasured. The native panels include separate process accounting.</p></details>
  <details><summary>What made this result possible?</summary><p>Seven switches define 128 possible settings. A light is the parity of active effects. A pair family has 1 + 7 + 21 = 29 free coefficients. A triple family has 1 + 7 + 35 = 43. The unrestricted family has 128. Every observed light gives one linear equation over binary arithmetic.</p><p>Rank counts independent equations. A conditional answer exists when the requested row is a combination of the observed equations. The independent checker looks for free variations by reducing columns instead. Multiple families can remain consistent and disagree. A missing output counts against the whole task.</p>
  <p>You chose the donor and the environment. The designers supplied the mathematical language. The Engine recovered the sizes of the interacting groups. Each live training panel contains the full set of sizes, so the first example already reveals the family. Since A and B always have opposite families here, a solver given that rule can infer the donor from the recipient alone.</p><p>In a separate audit with independently chosen histories, another learner recovered every decision using half the source readings. When the target family switched, transfer made ${FORMAL.learning.shift.imported[2]} errors across 256 panels. See Evidence for the full comparison.</p></details>`;
  get('method').onchange=drawRows;drawRows();on('inputTable',observations);on('originalLessons',inspect);on('evidenceButton',()=>show('evidence'));
  busy=false;
}
function save(data,name){
 const blob=new Blob([JSON.stringify(data)],{type:'application/json'});
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
on('logbutton',()=>{
  modal(`${tag('This session')}<h2>Experiment history</h2><p>All completed attempts stay here until this tab closes. Save a receipt to reproduce a result. Each includes synthetic inputs, browser version, commitments, predictions and measured times.</p>
  ${results.length?results.map((d,i)=>d.failed?'<p>Run stopped. No grade.</p>':`<details><summary>${i+1} · ${names[d.kind]} · ${assignment(d).badge} · ${d.budget} observations · ${verdict(d.scores.imported)}</summary>${comparison(d)}${button('save'+i,'Save this receipt')}</details>`).join('')+'<div class="actions">'+button('saveAll','Save all runs ↓')+'</div>':'<p>No completed experiments yet.</p>'}
  <p>From SOUL Research, verify locally with <code>python3.11 -B tools/verify_browser.py FILE.json</code>.</p>`);
  results.forEach((d,i)=>{if(!d.failed)on('save'+i,()=>save(d,'soul-run-'+(i+1)))});
  if(results.length)on('saveAll',()=>save(results,'soul-session'));
});
on('about',()=>modal(`${tag('SOUL Engine · portable computation')}<h2>One local file</h2><p>The Rust library runs as separate WebAssembly instances with no imported functions. The generator and checker each run in a separate local worker. The owner of this computer can inspect the page. Local commitments support replay and do not prove external witnessing.</p>
<p>Engine module<br><code>${REVISION.wasm}</code></p><p>Verifier<br><code>${REVISION.verifier}</code></p>
<p><a href="README.md">Research source guide</a> · <a href="studies/transfer/protocol.md">Protocol</a> · <a href="LICENSE">GNU AGPLv3</a> · <a href="THIRD_PARTY_NOTICES.md">Notices</a> · <a href="SUPPORT.md">Support the research</a></p>
<p>These relative links require the adjacent source kit. The complete experiment works from this file alone.</p>`));
function evidence(){
 const a=FORMAL.primary,b=FORMAL.budget,{matched,shift}=FORMAL.learning;
 const count=n=>n.toLocaleString('en-US');
 const tab=entries=>table(['Method','Solved','Correct','Wrong','Withheld'],entries.map(([title,row])=>[title,...row.map(count)]));
 get('evidence').innerHTML=`${tag('Recorded studies / native Engine')}<h2>When does experience help?</h2>
 <p class="lead">The receiver can use group sizes learned from old observations to constrain a fresh problem. Ordinary solvers given the same information matched its predictions. The transfer comparisons count every hidden light, including mistakes and refusals.</p>
 <p class="caption">The studies and their independent checks ran locally. Opening a report or the audit replay requires the adjacent Research kit. Keep this tab open to retain your live runs.</p>
 <section class="sheet">${tag('01 / Primary study · 256 fresh panels')}<h3>With 64 observations, public knowledge can be enough.</h3><p>Two separately seeded batches tested both directions. The experimental design chose a matching history before each target was drawn. A four-byte summary let the recipient solve 255 panels. The strongest conventional comparison tied it without needing the history.</p>
 ${tab([['Transferred lesson',a.imported],['Original recipient',a.original],['Unrelated history',a.unrelated],['No experience',a.cold],['Public two-family solver',a.public_families],['Same prior · ordinary',a.same_profile],['Minimum degree',a.minimum_degree]])}
 <p>One panel left 16 settings unresolved at rank 42 of 43. All 12 predeclared paired tests passed at 0.05 / 12. The primary study used 296 trials including 40 challenges. Native generation through grading took ${FORMAL.seconds} seconds on one Apple Silicon Mac. Separate CPU, memory, replay and interval records are in the report.</p>
 <a href="studies/transfer/report.md" target="_blank" rel="noopener">Primary report and costs ↗</a></section>
 <section class="box">${tag('02 / Separate study · 256 new panels')}<h3>With 32 observations, the comparison rule matters.</h3>
 <p>This follow-up was proposed after the primary study and registered before its own draw. The matched prior solved 95 panels and the two-family consensus solver solved 32. All 63 additional solutions came from panels with pair effects. Neither solved a triple panel. Conventional interpolation with the same information tied the Engine again.</p>
 ${tab([['Transferred lesson',b.imported],['Original recipient',b.original],['No experience',b.cold],['Public two-family solver',b.public],['Same prior · ordinary',b.same_profile]])}
 <a href="studies/budget/report.md" target="_blank" rel="noopener">Limited-budget report ↗</a></section>
 <section class="box">${tag('03 / Retrospective audit · same original records')}<h3>Could a solver skip the transfer?</h3>
 <p>Yes, with the assignment rule. In the original studies and this live lab, one source sees singles and pairs, the other singles and triples. The first full panel already shows every size. A solver using the opposite family rule and 29 chosen readings from the recipient’s first panel reproduced every imported decision across all 512 original matched trials.</p>
 <p>At 32 observations a target-only solver that preferred pairs whenever the data allowed them solved ${FORMAL.pair_first[0]} of 256, tying the transfer. It also made ${FORMAL.pair_first[2]} wrong predictions on 12 triple panels. The matched transfer made none.</p></section>
 <section class="box">${tag('04 / Challenges · eight panels each')}<h3>A prior can be misleading</h3>
 ${tab(Object.entries(FORMAL.challenges).map(([k,v])=>[k,v.imported]))}
 <p>Reversing the assignment let the original recipient solve all eight, while the transfer solved none. Holding both explanations recovered all eight. On invisible changes both missed the changed light every time. Conditional certainty is vulnerable to a change that leaves every observation unchanged.</p></section>
 <section class="box">${tag('05 / Separate learning audit · 256 histories')}<h3>When the first example reveals only part of the rule</h3>
 <p>Each source drew its own family independently. Each example had a one-in-four chance to show the larger interaction. The first, third and ninth lesson profiles led to ${matched.first[0]}, ${matched.third[0]} and ${matched.imported[0]} complete solutions on 256 matched targets. The two early profiles used a conventional readout of the intermediate Engine state. Only the ninth was exported. All 81 solves used pairs.</p>
 <p>Each donor faced two fresh targets with 32 observations each. Matched targets used the donor’s family. Switched targets used the other family. Each condition included 24,576 hidden lights. The table keeps the two conditions separate.</p>
 ${tab([['Transfer · matched',matched.imported],['Conventional learner · matched',matched.learned],['Pair-first · matched',matched.pair_first],['Most likely family · matched',matched.map_family],['Transfer · switched',shift.imported],['Conventional learner · switched',shift.learned],['Pair-first · switched',shift.pair_first],['Most likely family · switched',shift.map_family]])}
 <p>Pair-first prefers a consistent pair explanation. The likelihood solver prefers the family that gives the observations higher probability. Both work from target readings alone. The conventional learner used the public limit of three switches per interaction. It reproduced every prediction and refusal with 576 source readings, half the Engine’s 1,152. A longer history helped only until the first revealing example. Choosing a suitable donor remains an experimental decision.</p>
 <div class="actions"><a href="studies/learning/explore.html" target="_blank" rel="noopener">Explore all 256 histories ↗</a><a href="studies/learning/FINDINGS.md" target="_blank" rel="noopener">Read the audit ↗</a></div></section>
 <section class="box">${tag('Archive / Cycles 9 and 10')}<h3>Why compare competing explanations?</h3>
 <p>In Cycle 9, the original rule made 46 wrong forecasts on 36 targets. The stronger conventional approach kept alternatives alive and moved 39 observations from cues to outcomes. On exactly those new observations the old rule made 38 errors and the new one made six.</p>
 <div class="tools"><label>Archived environment<select id="archiveCase"></select></label></div>
 <div id="archiveData" aria-live="polite"></div>
 <p>Contacts count cue and outcome observations. The three methods can spend the same overall budget differently. CPU and retained memory below cover the whole archived study. The individual environments have no separate timing records.</p>
 ${table(['Full study','Lifetime CPU','Peak retained bytes'],['guarded-dual','challenger-coordinate','challenger-parity'].map((id,i)=>{const a=FORMAL.cycle9[id];return [['Original','Alternatives','Parity checks'][i],ms(a.lifetime.cpu_seconds*1000),a.peak_retained_python_bytes.toLocaleString('en-US')]}))}
 <p>Lifetime CPU fell 29.60% and retained memory grew 54.99%. In Cycle 10, all four representations agreed across 5,376 statuses. Each had 297 correct, six wrong and 615 withheld forecasts. The separate nonlinear study showed why a low-degree explanation can be wrong even after every observed constraint has been met.</p>
 <p>These historical studies use different tasks. The selector reads archived grades and does not repeat the original investigation. The live lab applies conditional row-space prediction and retains distinct explanations, without claiming autonomous selection.</p></section>
 <button class="cta" id="backlab">Return to transfer lab</button>`;
 const views={'all':'All 36 targets','stable-guard':'Stable cue','swapped-guard-parity':'Reversed cue','changed-irrelevant-action':'Irrelevant action changed','indistinguishable-accessible':'Ambiguous evidence','inaccessible-outcome-change':'Invisible change','outside-acquired-laws':'Outside learned laws','unknown-graph':'Unfamiliar structure'};
 const menu=get('archiveCase');
 for(const [k,v] of Object.entries(views))menu.add(new Option(v,k));
 menu.onchange=()=>{
   const rows=['guarded-dual','challenger-coordinate','challenger-parity'].map((id,i)=>{
     const method=FORMAL.cycle9[id],count=menu.value==='all'?method.counts:method.by_category[menu.value];
     return [['Original','Alternatives','Parity checks'][i],count.targets,count.probe_contacts||0,count.outcome_contacts||0,count.correct||0,count.wrong||0,count.withheld||0];
   });
   get('archiveData').innerHTML=table(['Recorded method','Targets','Cues','Outcomes','Correct','Wrong','Unknown'],rows);
 };
 menu.onchange();
 on('backlab',()=>show('lab'));
}
function unavailable(reason) {
  trial?.dispose();
  get('lab-unsupported').textContent=reason+' No live result was produced.';
  for (const id of ['hero','track','flow','bench','report','learnMore','lab-protocol']) get(id).hidden=true;
  get('lab-fallback').hidden=false;
  announce('Live experiment unavailable. Two recorded alternatives are available.');
}
evidence();
if (typeof WebAssembly!=='object'||typeof WebAssembly.compile!=='function') {
  unavailable('WebAssembly is unavailable in this browser.');
} else if (typeof Worker!=='function'||typeof URL.createObjectURL!=='function') {
  unavailable('Local browser workers are unavailable here.');
} else if (!globalThis.crypto?.subtle) {
  unavailable('The browser cannot check the local module on this page.');
} else {
  create().catch(error=>{
    // Keep startup failures visible. A recording must never stand in for a live run.
    unavailable('The browser could not start the local lab or verify its inputs.');
    console.error(error);
  });
}

