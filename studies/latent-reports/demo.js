'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');
const prior = element('prior');
const fees = [2, 3, 4]; // Quarter-units.
const totalMass = 100 * 20 ** 6;
const format = value => (value / (4 * totalMass)).toFixed(6);

function model(priorPercent) {
  const survival = (a, b) => (
    (100 - priorPercent) * 19 ** a * 16 ** b + priorPercent * 2 ** a * 4 ** b
  ) * 20 ** (6 - a - b);
  const exact = Array.from({length:4}, () => Array(4));
  const moves = (a, b) => {
    const mass = survival(a, b);
    const result = [];
    if (a < 3) result.push({type:'A', a:a+1, b, fee:fees[a], hit:mass-survival(a+1,b)});
    if (b < 3) result.push({type:'B', a, b:b+1, fee:fees[b], hit:mass-survival(a,b+1)});
    return result.map(move => ({...move, gain:20 * move.hit - move.fee * mass}));
  };
  for (let a = 3; a >= 0; a--) {
    for (let b = 3; b >= 0; b--) {
      exact[a][b] = {gain:0,path:[]};
      for (const move of moves(a,b)) {
        const tail = exact[move.a][move.b];
        const gain = move.gain + tail.gain;
        if (gain > exact[a][b].gain) exact[a][b] = {gain,path:[move.type,...tail.path]};
      }
    }
  }
  let a = 0;
  let b = 0;
  let greedy = 0;
  while (true) {
    const next = moves(a,b).filter(move => move.gain > 0)
      .sort((left,right) => left.fee * right.hit - right.fee * left.hit)[0];
    if (!next) break;
    greedy += next.gain;
    ({a,b} = next);
  }
  const cold = 48 * (totalMass - survival(3,3));
  return {cold, blind:28*totalMass, greedy, exact:exact[0][0]};
}

function render() {
  const value = Number(prior.value);
  const result = model(value);
  const blindGain = result.cold - result.blind;
  const best = Math.max(0, blindGain, result.exact.gain);
  text('prior-value', `${value}%`);
  text('cold', format(result.cold));
  text('blind', format(result.blind));
  text('greedy', format(result.cold - Math.max(0, blindGain, result.greedy)));
  text('exact', format(result.cold - best));
  const policy = best === 0 ? 'Exact policy · rebuild on demand'
    : best === blindGain ? 'Exact policy · maintain without checking'
    : `Exact path on negatives · ${result.exact.path.join(' → ')}`;
  text('policy', policy);
}

controls.addEventListener('input',render);
render();
controls.disabled = false;
