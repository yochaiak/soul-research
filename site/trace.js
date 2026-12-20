const witness={"matched":"ccccccccccocccococccccoccccccccoocococccocccccocccccoccoocococccccoocccccoccoccccccocccocoocococcoccccccccoccoccccccccccocococco","shift":"ccwcwcwwowoccwcoowocwwwcoccwocwcowcowocccwcccccwwoocwcccwcwwoowccowwocccwwwwwcwcowwccwwocwwocoocowcwwwocwwwwoccoowowcoooccwwccoo"};
const target=document.querySelector('#lights'), summary=document.querySelector('#reading')
function showTrace(mode){
 const cells=Array.from(witness[mode])
 target.replaceChildren(...cells.map(k=>{const b=document.createElement('i');b.className=k;return b}))
 summary.textContent=['observed','correct','wrong','withheld'].map((w,j)=>cells.filter(c=>c==='ocwu'[j]).length+' '+w).join(' · ')
 document.querySelectorAll('[data-env]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.env===mode))
 document.querySelector('#hint').textContent=mode==='matched'?'Pairs first appeared in lesson eight. B recovers all 96 hidden lights. Try switching the target to triples.':'Same packet, a fresh triple-effect target. The wrong family still fits the observations. Orange crosses mark 48 errors.'
}
document.querySelectorAll('[data-env]').forEach(b=>b.onclick=()=>showTrace(b.dataset.env))
showTrace('matched')
