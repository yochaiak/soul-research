(() => {
  'use strict';
  const get=id=>document.getElementById(id);
  const show=(id,text)=>{ get(id).textContent=text; };
  const percent=value=>`${(100*value).toFixed(2)}%`;

  function updateWorld(){
    const selected=get('world').value==='selected';
    const {counts,missed,posterior,payoff}=globalThis.TimelyStudy.experiment(selected);
    for(const [i,first] of ['minus','plus'].entries()) {
      for(const [j,latest] of ['minus','plus'].entries()) show(`${first}-${latest}`,percent(counts[i][j]));
      show(`miss-${first}`,percent(missed[i]));
    }
    show('posterior',percent(posterior));
    show('payoff',payoff>0?`+${payoff.toFixed(6)}`:'0.000000');
    show('decision',selected?'Skip the paid read. Even a timely pair of negatives no longer justifies acting.':'Buy the second read after a first negative. Act after two timely negatives.');
  }

  function ratio(ticks){
    if(ticks===0) return '0';
    if(ticks===16) return '1';
    let numerator=ticks, denominator=16;
    while(numerator%2===0){numerator/=2; denominator/=2;}
    return `${numerator}/${denominator}`;
  }

  function updateSignals(){
    const first=Number(get('first').value), second=Number(get('second').value);
    const factor=value=>value ? `${Number(value.toFixed(2))}×` : 'Unidentified';
    show('first-value',ratio(first));
    show('second-value',ratio(second));
    show('pair-error',factor(first && second ? 256/(first*second) : 0));
    show('latest-error',factor(second ? 16/second : 0));
  }

  for(const [id,callback] of [['world-control',updateWorld],['signal-controls',updateSignals]]) {
    const control=get(id);
    control.addEventListener('input',callback);
    control.disabled=false;
    callback();
  }
})();
