'use strict';
(()=>{
const menu=document.querySelector('.navopen'),nav=document.querySelector('#navigation')
function set(open){menu.setAttribute('aria-expanded',open);nav.classList.toggle('open',open)}
menu.addEventListener('click',()=>set(!nav.classList.contains('open')))
document.addEventListener('click',e=>{if(!menu.contains(e.target))set(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&nav.classList.contains('open')){set(false);menu.focus()}})
if(typeof WebAssembly!=='object'||typeof Worker==='undefined'){
 document.querySelectorAll('[data-live]').forEach(a=>{a.href='index.html#experiment';a.innerText='Use recorded replay · live lab unavailable'})
}
})();
