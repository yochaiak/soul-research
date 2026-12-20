'use strict';
(()=>{
const d=window.QUESTIONS, el=s=>document.getElementById(s),put=(k,v)=>{el(k).textContent=v},num=n=>n.toLocaleString('en-US'), ns=x=>(x/1e6).toFixed(3)
let ix=38,m=0,pos=1,answered=false,showCpu=false
const expr=t=>t.length===1?t[0]:t[0]+'('+t.slice(1).map(expr).join(', ')+')'
const names=d.methods.map(x=>x.name),hints=[
 'Keep the procedure composed from this history. Each address is a question. A useful answer supplies a new constraint.',
 'Keep the same experience budget, erase the resulting procedure and start at the supplied powers of two.',
 'Carry a program learned on a different history. An exact solver still checks every answer on the new box.',
 'Choose among complete, human-written programs by testing them on earlier tasks. This is the later V2 menu.',
 'Search the same language using the source examples together, without the staged sequence of development.',
 'Skip training. Try powers of two, then the remaining addresses in order. This is the later V2 direct control.']
const ar=()=>d.targets[ix].arms[m]
d.targets.forEach((t,i)=>el('target').add(new Option((i+1)+' · '+t.world+' / '+t.id.slice(-2),i)))
names.forEach((name,i)=>{const b=document.createElement('button');b.textContent=name;b.onclick=()=>load(ix,i);el('methods').append(b)})
function bars(id,values,units,hot){
 const max=Math.max(...values)
 el(id).innerHTML=values.map((x,i)=>'<div class="qrow '+(i===hot?'hot':'')+'"><span>'+names[i]+'</span><div><b style="width:'+100*x/max+'%"></b></div><strong>'+ (units?x.toFixed(3)+' ms':num(x))+'</strong></div>').join('')
}
function compare(){
 const t=d.targets[ix],a=t.arms.map(x=>x.q.length),delta=x=>x>0?x+' more than':x<0?(-x)+' fewer than':'the same number as'
 put('finding','On '+t.id+', the acquired program needed '+a[0]+' observations, '+delta(a[0]-a[1])+' erasure. The other donor needed '+a[2]+', '+delta(a[2]-a[1])+' erasure.')
 bars('bycase',a,false,m)
 put('parity','All six agree · rank '+t.rank+' of '+t.n+' · '+(t.rank===t.n?'one unique result.':'insufficient rank for a unique result. Every address was checked.')+' Highlighted row follows your selection.')
 el('sequences').innerHTML=t.arms.map((arm,i)=>'<p><b>'+names[i]+' · '+ns(arm.cpuNs)+' ms of primary target CPU</b><br>'+arm.q.join(' → ')+'</p>').join('')
}
function totals(){
 el('cpu').setAttribute('aria-pressed',showCpu);el('counts').setAttribute('aria-pressed',!showCpu)
 bars('byall',d.methods.map(x=>showCpu?x.totals.medianCpuMs:x.totals.contacts),showCpu,0)
 put('measure',showCpu?'Median lifetime process CPU across three method-order rotations. Shorter means less work.':'Number of actual questions on the 160 targets. Source observations appear below. Shorter means fewer questions.')
}
el('timing').innerHTML=d.methods.map(x=>{
 const s=x.measurements.slice().sort((a,b)=>a.cpuNs-b.cpuNs)[1], sum=s.trainingCpuNs+s.testCpuNs+s.sourceAcquisitionCpuNs
 return '<tr><th>'+x.name+' · V'+x.version+'</th>'+[s.sourceAcquisitionCpuNs,s.trainingCpuNs,s.testCpuNs,s.cpuNs-sum,s.cpuNs].map(n=>'<td>'+ns(n)+'</td>').join('')+'</tr>'
}).join('')
function load(index,method=0){
 ix=index;m=method;pos=1;const t=d.targets[ix],arm=ar(),h=d.worlds[arm.donor],carried=m===0||m===2
 el('target').value=ix
 Array.from(el('methods').children).forEach((b,i)=>b.setAttribute('aria-pressed',i===m))
 put('world',t.id+' · '+(ix+1)+' of 160')
 put('qtitle',['Keep the lesson.','Erase the lesson.','Swap the donor.','Choose from a menu.','Learn in one batch.','Start from scratch.'][m])
 put('qlesson',hints[m])
 put('expr',expr(arm.procedure))
 put('tree',names[m]+' · '+(m===5?'no prior history':arm.donor+' history')+'\n'+JSON.stringify(arm.procedure))
 put('history',carried?'Source · '+arm.donor+' history, '+num(h.sourceContacts)+' previous contacts. Target · '+t.world+'. The first program after each acquisition stage follows.':
  m===5?'This direct control uses zero training tasks. Its starting rule was supplied.':
  m===1?'The erased control sees the same 16 earlier tasks. It discards the learned procedure and uses the supplied powers of two.':
  m===3?'The conventional control picks a complete program from a supplied menu, using the earlier tasks.':
  'The pooled control trains on the 16 earlier tasks in one batch. It has no staged developmental history.')
 if(carried) h.stages.forEach(stage=>{let item=document.createElement('code');item.className='progress13';item.textContent=stage.episodes+' tasks · '+expr(stage.code[0]);el('history').append(item)})
 put('calls','All proposed addresses before fallback, including any duplicates, in order — '+arm.proposals.join(', ')+'.')
 put('context',2**t.n+' addresses')
 put('desknote', (ix===38?'Selected example where the acquired procedure helps. ':ix===7?'Selected counterexample where both transfers hurt. ':'')+'Follow the numbered questions in order. Addresses run from zero, left to right, then down. The line joins visited addresses. The last point is orange. Move the slider or select another method on this same target.')
 el('step').max=arm.q.length; render();compare()
}
// The trace drives the replay. This optional arithmetic explanation must reproduce it.
function breakdown(tree,j,t){
 const mask=2**t.n-1,lines=[]
 function visit([op,left,right]){
  if(!left)return ({j,n:t.n,meta:t.meta,mask})[op]??Number(op)
  const a=visit(left),b=right?visit(right):0
  const result=({xor:a^b,and:a&b,or:a|b,not:mask^a,add:(a+b)&mask,sub:(a-b)&mask,shl:(a<<(b%t.n))&mask,shr:a>>(b%t.n),mod:b?a%b:0})[op]
  const line=op+'('+a+(right?', '+b:'')+') = '+result
  if(!lines.includes(line))lines.push(line)
  return result
 }
 const value=visit(tree)
 return {value,lines}
}
function render(){
 const t=d.targets[ix],arm=ar(),q=arm.q,active=q.slice(0,pos),N=2**t.n,cols=2**Math.ceil(t.n/2),rows=N/cols,done=pos===q.length
 const x=a=>20+(a%cols)*(470/(cols-1)),y=a=>20+Math.floor(a/cols)*(228/(rows-1)),r=Math.min(14,95/rows)
 let svg=Array.from({length:N},(_,a)=>'<circle cx="'+x(a)+'" cy="'+y(a)+'" r="'+Math.min(4,r/2)+'" fill="#56817d"/>').join('')
 svg+='<polyline points="'+active.map(a=>x(a)+','+y(a)).join(' ')+'" fill="none" stroke="#7fe0bd" stroke-width="1.7" opacity=".86"/>'
 svg+=active.map((a,i)=>'<g><title>Question '+(i+1)+' · address '+a+'</title><circle cx="'+x(a)+'" cy="'+y(a)+'" r="'+r+'" fill="'+(i===pos-1?'#ff9869':'#c8fdd4')+'"/>'+(pos<=12?'<text x="'+x(a)+'" y="'+y(a)+'" dy=".34em" text-anchor="middle" font-size="'+r+'" font-weight="bold" fill="#103733">'+(i+1)+'</text>':'')+'</g>').join('')
 el('plot').innerHTML=svg;el('plot').setAttribute('aria-label','Visited addresses in order, '+active.join(', '))
 put('meter',pos+' / '+q.length);put('current',pos?'Latest address · '+q[pos-1]:'No addresses visited')
 el('advance').disabled=el('finish').disabled=done;el('step').value=pos
 const j=arm.proposals.indexOf(q[pos])
 put('operands','n = '+t.n+'  ·  meta = '+t.meta+'  ·  mask = '+(N-1)+(done?'  ·  finished':j<0?'  ·  fallback':'  ·  j = '+j))
 el('explain').open=false;el('explain').hidden=done
 if(!done){
  const math=j<0?null:breakdown(arm.procedure,j,t)
  if(math && math.value!==q[pos])throw Error('Trace and explanation disagree')
  put('calc',math?'Computed here from the recorded expression. Read inside out. '+(math.lines.join(' · ')||'Use '+math.value)+'.':'Try the unused powers of two first, then the lowest unused address. The next is '+q[pos]+'.')
 }
 const last=q[pos-1],pair=t.observed[last]
 const group=pair?Array.from({length:t.n},(_,i)=>pair[0]&(1<<i)?i+1:null).filter(Boolean):[]
 put('observed',pair?'Switches '+(group.join(', ')||'∅')+'  ·  '+(pair[1]?'odd':'even')+' number on. Calculated from the recorded row.':'Addresses start at zero in the upper left. Each row runs left to right.')
 put('challenge',done?(t.rank===t.n?'Full rank. One answer verified.':'Every address tested. Several answers remain.'):'Which address did it ask for next?')
 el('choices').replaceChildren();put('feedback','');answered=false
 if(done){const a=document.createElement('a');a.href='#comparison';a.textContent='Compare all six methods ↓';el('choices').append(a);return}
 const options=[q[pos]]
 for(let i=1;i<N&&options.length<3;i++){const alt=(q[pos]+i*13)%N;if(!active.includes(alt))options.push(alt)}
 for(const v of options.sort((a,b)=>a-b)){
  const b=document.createElement('button');b.textContent=v;b.onclick=()=>{
   if(answered)return
   answered=true
   for(const bt of el('choices').children){bt.classList.toggle('match13',Number(bt.textContent)===q[pos]);bt.setAttribute('aria-disabled','true')}
   put('feedback',(v===q[pos]?'Exactly. ':'You chose '+v+'. ')+'The '+(j<0?'fallback':'procedure')+' chose '+q[pos]+'. Select Next question to see it.')
  };el('choices').append(b)
 }
}
el('drawcase').onclick=()=>load((ix+1+Math.floor(Math.random()*159))%160)
el('example').onclick=()=>load(38);el('adverse').onclick=()=>load(7,2)
el('target').onchange=e=>load(+e.target.value)
el('advance').onclick=()=>{if(pos<ar().q.length)pos++;render()}
el('step').oninput=e=>{pos=+e.target.value;render()}
el('rewind').onclick=()=>{pos=0;render()};el('finish').onclick=()=>{pos=ar().q.length;render()}
el('counts').onclick=()=>{showCpu=false;totals()};el('cpu').onclick=()=>{showCpu=true;totals()}
load(ix);totals()
})()
