(function () {
  'use strict';
  const { revise, scale } = globalThis.receiptRevision;
  const element = id => document.getElementById(id);
  const text = (id, value) => { element(id).textContent = value; };

  function ratio(units) {
    let numerator = Math.abs(units);
    let divisor = scale;
    while (divisor > 0) [numerator, divisor] = [divisor, numerator % divisor];
    const prefix = units < 0 ? '−' : '';
    return scale === numerator
      ? prefix + Math.abs(units) / scale
      : `${prefix}${Math.abs(units) / numerator}/${scale / numerator}`;
  }

  function draw() {
    const { total, pair, triangle, shared, bound, coarse } = revise(
      Number(element('budget').value), element('cap').checked
    );
    for (const [id, units] of Object.entries({ 'budget-value': total, pair, triangle, shared, bound, coarse })) {
      text(id, ratio(units));
    }
    element('budget').setAttribute('aria-valuetext', ratio(total));
    text('decision', bound > 0 ? 'Positive payoff certified' : 'Positive payoff unresolved');
  }

  element('controls').addEventListener('input', draw);
  draw();
  element('controls').disabled = false;
}());
