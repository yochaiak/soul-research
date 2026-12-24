'use strict';
(()=>{
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s)), rec=window.transferRecord
const stages=all('[data-go]'),buttons=$('#lessonlist'),panel=$('#board'),legend=$('#legend'),note=$('#readout')
const next=$('#next'),prev=$('#prev'),undo=$('#undo'),own=$('#own')
let step=0,lesson=7,arm='imported',focusCell=0,byte=3
const literal=['Format','Switches','Lessons','Pattern']
const descriptions=[
 'Version 1 defines how to read these four bytes.',
 'Seven binary switches give 128 possible settings.',
 'Nine complete examples were observed. Each has 128 lights.',
 'Hex 06 is binary 00000110. Bits 1 and 2 mean that single switches and pairs appeared. This is the only byte whose value depends on the observed pattern.'
]
const lbuttons=rec.prefix[0].map((mask,i)=>{
 const b=document.createElement('button')
 b.textContent=i+1;b.setAttribute('aria-label','View lesson '+(i+1))
 b.onclick=()=>{lesson=i+1;draw()};buttons.append(b);return b
})
const cells=Array.from({length:128},(_,i)=>{
 let b=document.createElement('button')
 b.type='button';b.style.setProperty('--x',i%16)
 function select(){
   focusCell=i;note.textContent=b.getAttribute('aria-label')
   for (const c of cells)c.tabIndex=c===b?0:-1
 }
 b.onclick=select;b.onfocus=select
 b.onkeydown=e=>{
 const move={ArrowLeft:-1,ArrowRight:1,ArrowUp:-16,ArrowDown:16}
 if(e.key in move){e.preventDefault();cells[Math.min(127,Math.max(0,i+move[e.key]))].focus()}
 }
 return b
})
const bytes=rec.packets[0].match(/../g).map((pair,i)=>{
 const b=document.createElement('button');b.style.setProperty('--x',i)
 b.innerHTML='<strong>'+pair+'</strong><small>'+literal[i]+'</small>'
 b.onclick=()=>{byte=i;describe()};return b
})
function describe(){
 bytes.forEach((b,i)=>b.setAttribute('aria-pressed',byte===i))
 legend.textContent=descriptions[byte]
 note.textContent='Byte '+(byte+1)+' of 4 · Tap a byte to inspect it.'
}
let setting=0
function pair(){
 const a=lesson===8&&step===0
 $('#pair-test').hidden=!a
 $('#firstbit').setAttribute('aria-pressed',Boolean(setting&1))
 $('#secondbit').setAttribute('aria-pressed',Boolean(setting&2))
 const light=rec.sources[0][7][setting]==='1'
 $('#lit').textContent=light?'Light on':'Light off'
 $('#lit').classList.toggle('glow',light)
 cells.slice(0,4).forEach((b,i)=>b.classList.toggle('litsetting',a&&setting===i))
}
$('#firstbit').onclick=()=>{setting^=1;pair()}
$('#secondbit').onclick=()=>{setting^=2;pair()}
function draw(){
 setting=0;pair()
 const training=step===0,sending=step===1,changed=step===3,env=rec.tests[changed?'shift':'matched']
 const observed=new Set(env.obs.map(o=>o[0]))
 const [solved,good,bad,held]=env.scores[arm]
 const full=training?rec.sources[0][lesson-1]:env.truth
 let title,body,cta,who,info
 if(training){
  who='Engine A  /  Lesson '+lesson+' of 9'
  if(lesson<8){
    title=lesson===7?'Seven lessons. Only single switches.':'Single switches are enough.'
    body='Each lesson shows A all 128 settings of a different panel. So far, each switch that matters flips the light on its own.'
    cta=lesson===7?'Reveal lesson eight':'Next lesson'
  }else if(lesson===8){
    title='Two switches act together.'
    body='For the first time, the effect of flipping one switch depends on another. A adds pairs to the kinds of interaction it has seen.'
    cta='Finish lesson nine'
  }else{
    title='A knows what to look for.'
    body='One last panel completes the training. A keeps the sizes of the groups that mattered. The wiring and the answers stay behind.'
    cta='Inspect the four bytes'
  }
  info='A · Training panel '+String(lesson).padStart(2,'0')
 }else if(sending){
    title='A lesson small enough to read.'
    who='A → B  /  Independent engines'
    body='B has only seen singles and triples. Send A’s pattern instead. The target panel will be drawn after the handoff.'
    info='A · Outgoing profile';cta='Send to B & predict'
 }else{
    who=(arm==='cold'?'Cold control':arm==='own'?'B · Original history':'Engine B · Imported profile')+'  /  '+(changed?'New environment':'Matched environment')
    title=held===96?'All 96 withheld.':solved?'96 unseen lights. All correct.':good+' correct. '+bad+' wrong.'
    body=arm==='cold'?'With the same 32 clues and no restriction on possible group sizes, the control cannot settle any hidden light.':
       arm==='own'?'Without the import, B uses its original experience. It withholds '+held+' answers. The 32 clues are unchanged.':
       changed?'A new panel needs triples. The pair rule fits all 32 visible clues, then fails on half the hidden settings.':
       'A new wiring, 32 clues and a shared pattern. B works out all the other lights. A conventional learner makes exactly the same predictions.'
    cta=changed?'Return to matched panel':'Change environment'
    info=(arm==='cold'?'Cold · ':'B · ')+(changed?'Triple':'Pair')+' target'
 }
 $('#phase').textContent=title;$('#who').textContent=who;$('#context').textContent=body
 next.innerHTML=cta+' <b aria-hidden="true">→</b>'
 $('#panelname').textContent=info;$('#range').textContent=training?'128 settings':sending?'4 bytes':'32 clues · 96 hidden'
 $('#ask13').hidden=!changed;$('#options').hidden=step<2;buttons.hidden=!training;prev.hidden=step===0&&lesson===1
 undo.textContent=arm==='imported'?'Remove lesson':'Restore lesson'
 own.textContent=arm==='cold'?'Try B’s own history':'Try cold control'
 $('#bytehint').hidden=training
 $('#bytehint').textContent=sending?'01 07 09 06 · Only the final byte describes the pattern.':
 'Conventional learner · '+env.scores.learned[1]+' correct, '+env.scores.learned[2]+' wrong, '+env.scores.learned[3]+' withheld.'
 stages.forEach((b,i)=>b.setAttribute('aria-pressed',step===i))
 lbuttons.forEach((b,i)=>{b.setAttribute('aria-pressed',i+1===lesson);b.classList.toggle('done',i<lesson)})
 if(sending){
   panel.className='send';legend.className='byte';panel.replaceChildren(...bytes);describe();return
 }
 if(!panel.contains(cells[0]))panel.replaceChildren(...cells)
 panel.className=(step===2&&arm==='imported')?'fly':'';legend.className=''
 const on=full.split('1').length-1
 const totals=training?[['right',on+' lit'],['hold',(128-on)+' unlit']]:[['observed','32 clues'],['right',good+' correct'],['wrong',bad+' wrong'],['hold',held+' withheld']]
 legend.innerHTML=totals.map(([cl,t])=>'<span class="'+cl+'">'+t+'</span>').join('')
 const state=env.status[arm]
 cells.forEach((cell,i)=>{
    const value=full[i],v=state[i]
    const kind=training?(value==='1'?'on':'off'):observed.has(i)?'observed':v==='?'?'hold':v===value?'right':'wrong'
    const label=training?(value==='1'?'light on':'light off'):kind==='observed'?'given clue '+value:(v==='?'?'withheld':'prediction '+v)+' · actual '+value
    cell.textContent=({right:'✓',wrong:'×',hold:'?',observed:value})[kind]||''
    cell.className='tile '+kind;cell.tabIndex=focusCell===i?0:-1
    cell.setAttribute('aria-label','Setting '+i+' · '+i.toString(2).padStart(7,'0')+' · '+label)
 })
 pair();note.textContent=training?(lesson===8?'First pair effect · Mask 02 → 06':'Choose a light to inspect its seven switches.'):'Choose a setting · ✓ correct   × wrong   ? withheld'
}
function go(n){$('.instrument').classList.toggle('passing',step===1&&n===2);if(step<2||n<2)arm='imported';step=n;if(n===1)byte=3;draw()}
next.onclick=()=>{if(!step&&lesson<9){lesson++;draw()}else go(step===3?2:step+1)}
prev.onclick=()=>{if(!step)lesson=Math.max(1,lesson-1);if(step===1)lesson=9;go(Math.max(0,step-1))}
undo.onclick=()=>{$('.instrument').classList.remove('passing');arm=arm==='imported'?'own':'imported';draw()}
own.onclick=()=>{$('.instrument').classList.remove('passing');arm=arm==='cold'?'own':'cold';draw()}
stages.forEach((b,i)=>b.onclick=()=>{if(!i)lesson=7;go(i)})
$('#restart').onclick=()=>{lesson=7;go(0)}
draw()
const entries=[
 ['Public studies · Updated December 2026','Test what a machine can learn.','Read the newest studies in plain words, with their losses, or try the original transfer experiment. The evidence guide separates runnable work from recorded results.','science.html','Explore the research'],
 ['Stable release · Portable Rust','Build with the same core.','Engine exposes exact calculations and the transfer interface. It can also find the exact rule in a table although some rows disagree. The lab runs this code as WebAssembly. Certificate policies and inquiry programs remain in Research.','build.html','Build your first client'],
 ['Public source · Local AI workspace','Go from a question to a source.','SOULDEX uses the pinned numerical core alongside application tools. See why a document field can go straight to its source, without a model or a learned certificate.','retrieval.html','Inspect four real requests'],
 ['Public source · Experimental program','Make a file smaller.','SOUL Compress learns the structure of a file while it reads it. On 26 real files its archives were 10.2% smaller than with xz -9e, but xz restores about 8 times as fast. The Engine contributes nothing to it.','compression.html#program','See what it can and cannot do']
]
const tabs=all('[data-proj]')
tabs.forEach((btn,i)=>btn.onclick=()=>{
 tabs.forEach(b=>b.setAttribute('aria-pressed',b===btn))
 const [mark,title,body,url,label]=entries[i]
 $('#projmark').textContent=mark;$('#projtitle').textContent=title;$('#projtext').textContent=body
 $('#projlink').href=url;$('#projlink').textContent=label+' →'
})
})();
