'use strict';
(() => {
  // Replay only. Every bar uses one complete measured condition, including erasure.
  const $ = id => document.getElementById(id);
  const cohorts = window.proofRecords.panels.slice(0, 2);
  const ms = ns => (ns / 1e6).toFixed(3);
  let erased = false, loss = false;
  const main = () => erased ? 'eager-erased' : 'eager-paired';
  function read(group) {
    const histories = group.histories.filter(h => !loss || h.targets === 21);
    const sum = fn => histories.reduce((s,h) => s + fn(h),0);
    const values = method => [0,1,2,3].map(k => sum(h => {
      const m = h.methods[method];
      return m.runs[m.medianIndex][k];
    }));
    return {
      histories, targets:sum(h=>h.targets), sources:sum(h=>h.sources),
      hits:sum(h=>h.methods[main()].hits),
      rows:[
        ['Matched direct',values('direct')],
        [erased ? 'Rules erased' : 'Paired proof',values(main())],
        ['Preset + online',values('preset-online')],
        ['Online only',values('eager-online')]
      ]
    };
  }
  function render() {
    const records = cohorts.map(read);
    const max = Math.max(...records.flatMap(g=>g.rows.map(r=>r[1][0])));
    const names = ['First cohort','Independent replication'];
    $('all14').setAttribute('aria-pressed',!loss);
    $('loss14').setAttribute('aria-pressed',loss);
    $('erase14').dataset.erased=String(erased);
    $('erase14').textContent=erased?'Restore learned rules':'Erase learned rules';
    const {sources,targets}=records[0];
    $('scope14').textContent=(loss?'Reordering terms':'Seven histories')+' · '+sources+' earlier + '+targets+' new tasks per group';
    const messages=[];
    $('plots14').innerHTML=records.map(({rows,hits,targets},i)=>{
      const direct=rows[0][1][0], delta=direct-rows[1][1][0];
      const percent=(Math.abs(delta)/direct*100).toFixed(2)+'%';
      const relation=delta>=0?'less':'more';
      const label=percent+' '+relation+' CPU';
      messages.push(names[i]+', '+label+' than matched direct, '+hits+' rule matches.');
      return '<section class="panel14'+(delta<0?' over14':'')+'"><h3>'+names[i]+'</h3>'+
        '<div class="saving14"><strong>'+percent+'</strong> '+relation+' CPU <span>vs direct</span></div>'+
        rows.map(([name,t],j)=>'<div class="bar14 b14-'+j+'"><div>'+name+'<b>'+ms(t[0])+' ms</b></div>'+
          '<div class="track14" aria-hidden="true"><i style="width:'+(t[0]/max*100)+'%"></i></div></div>').join('')+
        '<div class="delta14">'+ms(Math.abs(delta))+' ms '+(delta>=0?'saved':'extra')+' · '+hits+' of '+targets+' new tasks solved by rule</div></section>';
    }).join('');
    $('parts14').innerHTML=records.map(({rows},i)=>
      '<div><h3>'+names[i]+'</h3>'+rows.slice(0,2).map(([name,t])=>
      '<div class="cost14"><b>'+name+'</b><span>Earlier tasks <b>'+ms(t[1])+' ms</b></span>'+
      '<span>New tasks <b>'+ms(t[2])+' ms</b></span><span>Other work <b>'+ms(t[3])+' ms</b></span>'+
      '<span>Total <b>'+ms(t[0])+' ms</b></span></div>').join('')+'</div>').join('');
    const why=loss?'Reordering terms keeps the expression the same size. This learner admitted only rules that shortened it. No rule could help here.':
      erased?'Learning still cost time. Erasing the rules before the new tasks removed every match and added 7.305 and 7.330 ms compared with keeping them.':
      'The paired method reused rules from earlier tasks. The two conventional alternatives could also learn during the new tasks. That’s what “online” means here. Preset rules plus online learning won the first cohort. Paired proof won the second.';
    $('reason14').innerHTML='<span class="announce14">'+messages.join(' ')+'</span>'+
      (loss&&erased?'The recorded erasure run also paid the cost of learning. ':'')+why;
  }
  $('all14').onclick=()=>{loss=false;render()};
  $('loss14').onclick=()=>{loss=true;render()};
  $('erase14').onclick=()=>{erased=!erased;render()};
  render();
  $('replay14').hidden=false;
})();
