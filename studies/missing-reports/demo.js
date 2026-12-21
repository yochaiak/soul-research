'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');
const odds = element('odds');
const price = element('price');

function gcd(a, b) {
  return b === 0 ? a : gcd(b, a % b);
}

function fraction(a, b) {
  const divisor = gcd(a, b);
  return divisor === b ? String(a / divisor) : `${a / divisor}/${b / divisor}`;
}

function setCeiling(id, numerator, denominator, priceQuarters) {
  text(id, fraction(numerator, denominator));
  const gap = 4 * numerator - denominator * priceQuarters;
  text(id + '-action', gap > 0 ? 'Resolve' : gap < 0 ? 'Skip' : 'Tie');
}

function render() {
  const gamma = Number(odds.value);
  const fee = Number(price.value);
  const denominator = gamma + 1;
  const keepLoss = Math.max(0, 4 * denominator - 11);
  const waitLoss = Math.max(0, 11 * gamma - 4 * denominator);
  const lowValue = Math.min(7, 4 * gamma);
  const highValue = Math.min(7 * gamma, 4);

  text('odds-value', `${gamma}×`);
  text('price-value', fee);
  text('range-value', gamma === 1 ? '1/2' : `${fraction(1, denominator)}–${fraction(gamma, denominator)}`);
  text('uncertainty', keepLoss > 0 && waitLoss > 0
    ? 'Both choices are optimal in different compatible worlds.'
    : 'Maintaining is optimal throughout the compatible range.');
  setCeiling('uniform', Math.min(lowValue, highValue), denominator, fee * 4);
  setCeiling('absolute', highValue, denominator, fee * 4);
  setCeiling('normalized', lowValue, denominator, fee * 4);
  const totalLoss = keepLoss + waitLoss;
  text('regret', keepLoss === 0
    ? 'Without another report, maintaining always attains the best uninspected cost.'
    : `Without another report, a ${fraction(waitLoss, totalLoss)} chance of maintaining caps expected regret at ${fraction(keepLoss * waitLoss, denominator * totalLoss)} work units.`);
}

controls.addEventListener('input', render);
render();
controls.disabled = false;
