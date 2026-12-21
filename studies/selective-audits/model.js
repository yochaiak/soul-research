/* Exact finite witness from Cycle 83. Payoff and audit cost use separate units. */
(function () {
  'use strict';

  const costs = { A: 5, B: 4, C: 3 };
  const measured = { A: 0, B: 0, C: 1 };

  function audit(audited, expanded) {
    const capA = audited.has('A') ? measured.A : 2;
    const capB = audited.has('B') ? measured.B : 2;
    const minC = audited.has('C') ? measured.C : 0;
    const maxC = audited.has('C') ? measured.C : 2;
    const newFlow = expanded ? 2 - Math.max(capA, capB) : 0;
    const lower = 1 + 5 * (minC - capA - capB - newFlow);
    const upper = 1 + 5 * maxC;
    const cost = Object.keys(costs).reduce((total, key) => total + (audited.has(key) ? costs[key] : 0), 3);
    return { lower, upper, cost, measured };
  }

  function retention(survivalPercent, storage) {
    return (survivalPercent - 10 - 20 * storage) / 10;
  }

  const api = { audit, retention };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else globalThis.selectiveAudits = api;
}());
