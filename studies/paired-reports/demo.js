'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');
const overlap = element('overlap');
const fee = element('fee');
const display = hundredths => (hundredths / 100).toFixed(2);
const names = {
  cold: 'Rebuilding on demand',
  warm: 'Keeping the subtotal current',
  single: 'One individual check',
  sequential: 'Sequential checks',
  paired: 'The shared check',
};

function render() {
  const shared = Number(overlap.value);
  const union = 100 - shared;
  const conditional = 100 - 2 * shared;
  const charge = Math.round(Number(fee.value) * 100);
  const maintain = 600;
  const laterWithoutCheck = Math.min(maintain, 8 * conditional);
  const laterWithCheck = 50 + 6 * conditional;
  const costs = {
    cold: 8 * union,
    warm: maintain,
    single: 50 + (maintain + laterWithoutCheck) / 2,
    sequential: 50 + (maintain + Math.min(laterWithoutCheck, laterWithCheck)) / 2,
    paired: charge + 6 * union,
  };

  text('overlap-value', `${shared}%`);
  text('union-value', `${union}%`);
  text('conditional-value', `${conditional}%`);
  text('fee-value', display(charge));

  const least = Math.min(...Object.values(costs));
  for (const [name, cost] of Object.entries(costs)) text(name, display(cost));
  const winners = Object.keys(costs).filter(name => costs[name] === least).map(name => names[name]);
  text('choice', winners.length === 1
    ? `${winners[0]} has the lowest expected work.`
    : `Lowest expected work is tied at ${display(least)} work units.`);
}

controls.addEventListener('input', render);
render();
controls.disabled = false;
