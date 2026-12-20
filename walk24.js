// SPDX-License-Identifier: AGPL-3.0-only
// Switch between recorded comparisons. All three panels remain readable without JavaScript.
(() => {
  const controls=document.querySelector('[data-c24-controls]')
  const output=document.getElementById('c24-output')
  if(!controls || !output)return
  const buttons=Array.from(controls.querySelectorAll('[data-c24-view]'))
  const panels=Array.from(output.querySelectorAll('[data-c24-result]'))
  if(buttons.length!==3||buttons.some(b=>!panels.some(p=>p.dataset.c24Result===b.dataset.c24View)))return
  function select(key){
    for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.c24View===key))
    for(const p of panels)p.hidden=p.dataset.c24Result!==key
    output.dataset.current=key
  }
  for(const b of buttons)b.addEventListener('click',()=>select(b.dataset.c24View))
  select('matched')
  controls.hidden=false
})()
