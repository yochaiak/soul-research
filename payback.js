'use strict';
(()=>{
const q=id=>document.getElementById(id),write=(id,t)=>q(id).textContent=t
const data=window.economics
let world,step=8,limit=24,play=null
const format=n=>(n/1e6).toFixed(3),svg=q('curve')
function lineChart(){
 const w=Math.max(245,Math.floor(svg.getBoundingClientRect().width)),h=w<480?245:296,pad=38,top=18,bottom=h-35,end=w-10
 svg.setAttribute('viewBox','0 0 '+w+' '+h)
 const keys=['fixed','credit','paired'],ink=['#b44522','#006859','#485591']
 const scale=Math.max(...keys.map(k=>world[k][limit]))/1e6, unit=scale<2?.5:scale<7?2:scale<14?4:scale<25?5:scale<50?10:30
 const ymax=Math.ceil(scale/unit)*unit
 const x=i=>pad+(end-pad)*i/limit, y=v=>bottom-(bottom-top)*(v/1e6)/ymax
 const line=(a,b,c,d,color,rest='')=>'<path d="M'+a+' '+b+' L'+c+' '+d+'" stroke="'+color+'" '+rest+'/>'
 const label=(a,b,text,align='middle',color='#425954')=>'<text x="'+a+'" y="'+b+'" text-anchor="'+align+'" font-size="11" fill="'+color+'">'+text+'</text>'
 let v=''
 for(let n=0;n<=ymax;n+=unit)v+=line(pad,y(n*1e6),end,y(n*1e6),'#d4dbd1')+label(pad-9,y(n*1e6)+4,n,'end')
 for(let i=0;i<=4;i++)v+=label(x(i*limit/4),h-11,i*limit/4,i===4?'end':'middle')
 const ix=world.milestone
 if(ix<=limit){
  v+=line(x(ix),top,x(ix),bottom,'#789786','stroke-dasharray="3 4"')
  v+=label(x(ix)+(ix>limit*.58?-4:4),13,(w<370?'Lead ':'Sustained lead · ')+ix,ix>limit*.58?'end':'start','#006859')
 }
 v+=line(x(step),top,x(step),bottom,'#163937','stroke-width="1.5"')
 keys.forEach((k,j)=>{
    const pts=world[k].slice(0,limit+1).map((n,i)=>x(i).toFixed(2)+','+y(n).toFixed(2))
    v+='<g fill="none" stroke="'+ink[j]+'" stroke-width="2.7" stroke-linejoin="round" '+(j===2?'stroke-dasharray="6 3"':'')+'><polyline points="'+pts.slice(step).join(' ')+'" opacity=".27"/><polyline points="'+pts.slice(0,step+1).join(' ')+'"/></g>'
 })
 for(let j=0;j<3;j++)v+='<circle fill="'+ink[j]+'" stroke="white" stroke-width="1.5" cx="'+x(step)+'" cy="'+y(world[keys[j]][step])+'" r="4.6"/>'
 svg.innerHTML=v
 svg.setAttribute('aria-label','Request '+step+'. Cumulative CPU in ms. '+keys.map(k=>k+' '+format(world[k][step])).join(', ')+'. Sustained lead starts at '+ix+'.')
}
function render(){
 const {log,certs,milestone}=world, row=log[step-1]
 if(step>limit)limit=224
 const made=certs.filter(c=>c.through<=row.id), app=log.slice(0,step).filter(d=>d.route==='certificate').length
 const cert=row.route==='certificate'?certs.find(c=>c.id===row.certificate):made.find(c=>c.through===row.id)
 const d=world.fixed[step]-world.credit[step],word=d>0?'saved':d===0?'difference':'extra'
 q('time').max=limit;q('time').value=step;write('upto',limit);write('count',step);write('made',made.length);write('used',app)
 write('zoom',limit===224?'Jump to first 24':'Show all 224')
 write('phase',step>=milestone?'Sustained lead':row.route==='certificate'?'Reusing a proof':row.acquisition_work?'Acquisition work':'Checking an expression')
 write('delta',format(Math.abs(d))+' ms '+word);q('time').setAttribute('aria-valuetext','Request '+step+', '+q('delta').textContent)
 write('obs',step===milestone?'From this request through 224, the credit policy stays ahead of the fixed method.':step>milestone?'The cumulative lead over fixed computation has held since request '+milestone+'.':d>0?'This lead is temporary. It becomes sustained at request '+milestone+'.':'The cost has yet to pay off. Compare the elapsed CPU for the same requests.')
 for(const k of ['fixed','credit','paired'])write(k,format(world[k][step])+' ms')
 write('ref',row.id+' · '+(row.answer?'Identity true':'Identity false'))
 const parts=[row.route==='certificate'?'Reused certificate '+(cert.id+1)+'.':cert?'Acquired certificate '+(cert.id+1)+'.':'Current method · '+row.route.replaceAll('-',' ')+'.']
 if(cert)parts.push('Proved from '+cert.sources+' examples through request '+(Number(cert.through.split('_')[1])+1)+'. It checks '+cert.fixed.length+' fixed positions and '+cert.equalities.length+' equality constraints.')
 parts.push(row.direct_work.toLocaleString('en-US')+' direct work units and '+row.acquisition_work.toLocaleString('en-US')+' acquisition units on this request. These units exclude bookkeeping, which the CPU plot includes.')
 parts.push('Fixed comparator · '+(world.fixedName==='whole-lru'?'whole-result LRU cache.':'hybrid exact proof.'))
 write('invoice',parts.join(' '));lineChart()
}
function stop(){clearTimeout(play);play=null;write('play','▶ Play')}
function seek(n){stop();step=n;render()}
function tick(){if(step>=224){stop();return}step++;render();play=setTimeout(tick,step===world.milestone?1200:step<22?340:65)}
q('play').onclick=()=>{if(play!==null){stop();return}if(step===224){step=0;limit=24}write('play','Ⅱ Pause');tick()}
q('time').oninput=e=>seek(+e.target.value)

q('zoom').onclick=()=>{limit=limit===224?24:224;seek(Math.min(step,limit))}
q('early').onclick=()=>{limit=24;seek(+world.certs[0].through.split('_')[1]+1)}
q('reuse').onclick=()=>{limit=24;seek(world.log.findIndex(r=>r.route==='certificate')+1)}
q('even').onclick=()=>{limit=world.milestone>24?224:24;seek(world.milestone)}
q('finish').onclick=()=>seek(224)
q('world').onchange=()=>{world=data.worlds[q('world').value];limit=224;seek(world.milestone)}
world=data.worlds.L00;render()
window.addEventListener('resize',lineChart)
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()})
const eps=Array.from(q('episodes').children)
function episode(i){
 eps.forEach((b,j)=>b.setAttribute('aria-pressed',i===j))
 q('rankbars').replaceChildren()
 for(const [k,n] of [['This episode',[10,7,6][i]],['Together',[10,10,15][i]]]){
   const row=document.createElement('div')
   row.innerHTML='<div>'+k+'<b>'+n+'</b></div>'+Array.from({length:15},(_,j)=>'<i class="'+(j<n?'marked':'')+'"></i>').join('')
   q('rankbars').append(row)
 }
 write('rankread',['The first experience distinguishes ten independent directions in the space of action sequences.','The next seven fit inside the first ten. Even a different experience can add nothing new.','This episode alone has rank six. Combined with earlier experience, it raises the rank to 15. No single episode contained all these distinctions.'][i])
}
eps.forEach((b,i)=>b.onclick=()=>episode(i));episode(0)
const records=data.scope.filter(r=>r.x!==0)
let per=true,selected=records.findIndex(t=>t.partial&&!t.full)
const dots=records.map((r,i)=>{
 const b=document.createElement('button')
 b.onclick=()=>choose(i)
 b.onkeydown=e=>{
   const m={ArrowRight:1,ArrowLeft:-1,ArrowUp:-15,ArrowDown:15}
   if(e.key in m){e.preventDefault();choose(Math.max(0,Math.min(149,i+m[e.key])));dots[selected].focus()}
 }
 q('dots').append(b);return b
})
function choose(i){
 selected=i
 const r=records[i]
 dots.forEach((b,j)=>{b.tabIndex=i===j?0:-1;b.setAttribute('aria-pressed',i===j)})
 write('witness',r.id+' · Input '+r.x+' · '+(r.full?'Safe under both checks.':!per?'Rejected with its entire machine. Direct computation used.':r.partial?'Recovered by checking this input. Every required relation holds.':'Rejected. A relation fails. Witness ['+r.witness.join(', ')+']. Used direct computation.')+' Result '+r.result+'.')
}
function drawScope(){
 q('whole').setAttribute('aria-pressed',!per);q('partial').setAttribute('aria-pressed',per)
 dots.forEach((b,i)=>{
  const r=records[i]
  b.className=r.full?'safe':r.partial&&per?'gained':per?'unsafe':'excluded'
  b.setAttribute('aria-label',r.id+' · '+({safe:'qualified',gained:'recovered',unsafe:'witness against reuse',excluded:'machine excluded'})[b.className])
  b.textContent=({safe:'',gained:'+',unsafe:'×',excluded:'·'})[b.className]
 })
 write('legend03',per?'30 original  /  +60 recovered  /  ×60 unsafe':'30 original  /  120 excluded')
 choose(selected)
}
q('whole').onclick=()=>{per=false;drawScope()}
q('partial').onclick=()=>{per=true;drawScope()}
for(const [id,test] of [['valid',r=>r.partial&&!r.full],['reject',r=>!r.partial]]){
 q(id).onclick=()=>{per=true;selected=records.findIndex(test);drawScope()}
}
drawScope()
})();
