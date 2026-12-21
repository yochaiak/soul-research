'use strict';

const worldControls = document.getElementById('world-controls');
const worlds = {
  low: {overlap: 7, bCost: 74, best: 'A', other: 'B'},
  high: {overlap: 11, bCost: 70, best: 'B', other: 'A'},
};
const write = (id, text) => { document.getElementById(id).textContent = text; };

for (const button of worldControls.querySelectorAll('button')) {
  button.addEventListener('click', () => {
    const {overlap, bCost, best, other} = worlds[button.dataset.world];
    for (const option of worldControls.querySelectorAll('button')) {
      option.setAttribute('aria-pressed', String(option === button));
    }
    write('overlap', `${overlap} / 40`);
    write('b-cost', bCost);
    write('choice', `Check ${best}. It saves 2 work units over checking ${other}.`);
  });
}

const horizon = document.getElementById('horizon');
horizon.addEventListener('input', () => {
  const uses = Number(horizon.value);
  write('uses', uses);
  write('ordinary', (uses / 10).toFixed(1));
  write('paid', ((2 * uses - 110) / 10).toFixed(1));
});

worldControls.disabled = false;
document.getElementById('horizon-controls').disabled = false;
