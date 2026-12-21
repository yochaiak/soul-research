'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');
const order = element('order');
const counts = [1, 6, 7, 1, 1, 8, 7, 1];

function gcd(a, b) {
  return b === 0 ? a : gcd(b, a % b);
}

function fraction(numerator, denominator) {
  const divisor = gcd(numerator, denominator);
  return denominator === divisor ? String(numerator / divisor) : `${numerator / divisor}/${denominator / divisor}`;
}

function render() {
  const [first, second] = Array.from(order.value, digit => 1 << (2 - Number(digit)));
  let afterFirst = 0;
  let afterSecond = 0;
  for (const [world, count] of counts.entries()) {
    if ((world & first) !== 0) continue;
    afterFirst += count;
    if ((world & second) === 0) afterSecond += count;
  }
  const total = 32 + afterFirst + afterSecond;
  const gap = total - 50;
  text('second', `${afterFirst} of 32`);
  text('third', `${afterSecond} of 32`);
  text('selected-cost', fraction(total, 32));
  text('comparison', gap === 0
    ? 'This order attains the minimum expected cost.'
    : `This order costs ${fraction(gap, 32)} more per case than an optimal order.`);
}

controls.addEventListener('change', render);
render();
controls.disabled = false;
