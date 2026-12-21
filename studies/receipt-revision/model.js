/* Exact Cycle 84 witness in units of 1/24. The flow slider uses quarters. */
(function () {
  'use strict';
  const scale = 24;

  function revise(quarters, limited) {
    const total = quarters * 6;
    const triangle = Math.min(limited ? scale / 2 : 2 * scale, total / 3);
    const pair = Math.min(2 * scale - triangle, (total - 3 * triangle) / 2);
    return {
      total, pair, triangle, shared: pair + triangle,
      bound: 11 * scale - 5 * pair - 10 * triangle,
      coarse: 11 * scale - 5 * total
    };
  }

  const api = { revise, scale };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else globalThis.receiptRevision = api;
}());
