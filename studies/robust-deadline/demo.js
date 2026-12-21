(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const show = (id, text) => { get(id).textContent = text; };
  const chart = get('chart');
  const controls = get('controls');
  const compare = (...args) => globalThis.RobustDeadline.compare(...args);
  const curves = [ ['independent','#17574b',[]], ['reversal','#a15332',[6,4]], ['state','#33496b',[2,4]] ];

  function draw(q, h, c) {
    const {width, height} = chart.getBoundingClientRect();
    if (!width || !height) return;
    const scale = window.devicePixelRatio || 1;
    chart.width = Math.round(width * scale);
    chart.height = Math.round(height * scale);
    const ctx = chart.getContext('2d');
    if (!ctx) return;
    ctx.scale(scale,scale);
    const left=46, right=width-18, top=17, bottom=height-42;
    const ymax=Math.max(.006, Math.ceil(compare(1,h,c).independent * 500) / 500);
    const x=p=>left+p*(right-left);
    const y=v=>bottom-v*(bottom-top)/ymax;
    ctx.font='11px system-ui, sans-serif';
    ctx.fillStyle='#4b615a';
    ctx.strokeStyle='#c8d5c7';
    for(let n=0;n<=3;n+=1){
      const v=n*ymax/3;
      ctx.beginPath(); ctx.moveTo(left,y(v)); ctx.lineTo(right,y(v)); ctx.stroke();
      ctx.textAlign='right'; ctx.fillText(v.toFixed(3),left-5,y(v)+4);
    }
    ctx.textAlign='center';
    for(const p of [0,.5,1]) ctx.fillText(`${100*p}%`,x(p),bottom+16);
    ctx.fillText('Chance a second read arrives in time',(left+right)/2,bottom+36);
    ctx.strokeStyle='#a9ada1'; ctx.lineWidth=1.25;
    ctx.beginPath(); ctx.moveTo(x(q),top); ctx.lineTo(x(q),bottom); ctx.stroke();
    for(const [key,color,dash] of curves){
      ctx.strokeStyle=color; ctx.setLineDash(dash); ctx.lineWidth=2.5; ctx.beginPath();
      for(let i=0;i<=100;i+=1){
        const p=i/100, v=compare(p,h,c)[key];
        if(i===0) ctx.moveTo(x(p),y(v)); else ctx.lineTo(x(p),y(v));
      }
      ctx.stroke();
    }
  }

  function update(){
    const q=Number(get('completion').value)/100;
    const h=Number(get('hazard').value)/64;
    const c=Number(get('charge').value)/4096;
    const r=compare(q,h,c);
    show('completion-value',`${get('completion').value}%`);
    show('hazard-value',`${(100*h).toFixed(2)}%`);
    show('charge-value',c.toFixed(6));
    for(const [key] of curves){
      const shown=r[key].toFixed(6);
      show(key,`${Number(shown)?'+':''}${shown}`);
    }
    let note='At this charge, abstention is optimal even with independent arrivals.';
    if(r.state>1e-12) note='A paid read has guaranteed positive value even when arrivals can depend on the hidden state.';
    else if(r.reversal>1e-12) note='A paid read has guaranteed value under the reversal-only model. Allowing hidden-state-dependent arrival removes this guarantee.';
    else if(r.independent>1e-12) note='A paid read has positive value if the deadline is independent. Neither of the two broader models guarantees a gain.';
    show('decision',note);
    draw(q,h,c);
  }

  controls.addEventListener('input',update);
  controls.disabled=false;
  new ResizeObserver(update).observe(chart);
  update();
})();
