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
// Wide code and tables scroll sideways. Let the keyboard reach them too.
function reach(){document.querySelectorAll('pre,table').forEach(e=>{if(e.scrollWidth>e.clientWidth&&/auto|scroll/.test(getComputedStyle(e).overflowX)&&!e.closest('[tabindex]'))e.tabIndex=0})}
addEventListener('load',reach);addEventListener('resize',reach)
})();
