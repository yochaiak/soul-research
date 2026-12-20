'use strict';
(()=>{
 const records=window.WORD,el=k=>document.getElementById(k),pick=el('record')
 const labels={'calc':'Calculation','text-compare':'Text comparison','no-calc':'No calculation','fall-through':'Outside scope'}
 records.forEach((r,i)=>pick.add(new Option((i+1)+' · '+r.id+' · '+r.locale.toUpperCase()+' · '+labels[r.result],r.id)))
 function view(id){
  const r=records.find(v=>v.id===id)
  pick.value=id
  el('prompt').textContent=r.question
  el('prompt').lang=r.locale;el('answer').lang=r.handled?r.locale:'en'
  el('state').textContent=r.handled?'Handled · Zero model calls':'Fall-through · Subsequent route ungraded'
  el('status13').textContent=labels[r.result]
  el('answer').textContent=r.handled?r.answer.replace(/\*\*|\x60\x60\x60source-record|\x60/g,'').replace(/\n{3,}/g,'\n\n'):'The deterministic route returned no reply for this request.'
  el('lines').replaceChildren()
  r.references.forEach((l,i)=>{
   const b=document.createElement('blockquote'),s=document.createElement('small'),t=document.createElement('div')
   s.textContent='[S'+(i+1)+']  '+l.name+' · section '+l.section+' · offset '+l.start
   t.textContent=l.text;t.dir='auto';b.append(s,t);el('lines').append(b)
  })
 }
 pick.onchange=()=>view(pick.value)
 document.querySelectorAll('[data-record]').forEach(b=>b.onclick=()=>view(b.dataset.record))
 view('h03')
})()
