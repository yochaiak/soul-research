/* Declared work units for the three-revision fixture in Cycle 85. */
(function () {
  'use strict';
  const cold = 15;
  const opening = 15;
  const failedAttempt = 2;
  const gains = [2, 2, 4];

  function policy(allowance) {
    const table = Array.from({ length: gains.length + 1 }, () => []);
    table[gains.length] = Array.from({ length: allowance + 1 }, () => ({ excess: 0 }));
    for (let index = gains.length - 1; index >= 0; index--) {
      for (let budget = 0; budget <= allowance; budget++) {
        const next = table[index + 1];
        const rebuild = next[budget].excess;
        const compatible = -gains[index] + next[budget].excess;
        const probe = budget === 0
          ? compatible
          : Math.max(compatible, failedAttempt + next[budget - 1].excess);
        table[index][budget] = { excess: Math.min(probe, rebuild), probe: probe < rebuild };
      }
    }
    return table;
  }

  function traceCosts(contract, failures) {
    const allowance = contract ? 1 : gains.length;
    if (failures.filter(Boolean).length > allowance) throw new RangeError('Trace exceeds its drift allowance.');
    const table = policy(allowance);
    let budget = allowance;
    const actions = gains.map((gain, index) => {
      if (!table[index][budget].probe) {
        return { action: 'Rebuild without testing the old proof', cost: cold };
      }
      if (failures[index]) {
        budget--;
        return { action: 'Verify, reject, then rebuild', cost: cold + failedAttempt };
      }
      return { action: 'Verify and revise the proof', cost: cold - gain };
    });
    const fixed = (sequence) => opening + gains.reduce((amount, gain, index) =>
      amount + (sequence[index] ? cold + failedAttempt : cold - gain), 0);
    const feasible = Array.from({ length: 1 << gains.length }, (_, mask) =>
      gains.map((_, index) => Boolean(mask & (1 << index))))
      .filter(sequence => sequence.filter(Boolean).length <= allowance);
    return {
      actions,
      adaptive: opening + actions.reduce((total, step) => total + step.cost, 0),
      adaptiveWorst: opening + cold * gains.length + table[0][allowance].excess,
      fixed: fixed(failures),
      fixedWorst: Math.max(...feasible.map(fixed))
    };
  }

  const api = { traceCosts };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else globalThis.revisionRetention = api;
}());
