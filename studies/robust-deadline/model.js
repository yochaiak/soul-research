(() => {
  'use strict';
  function compare(q, h, c) {
    const lo = Math.max(0, h + q - 1);
    const hi = Math.min(h, q);
    const net = conditionalGross => Math.max(0, conditionalGross - c) / 2;
    return {
      independent: net(q * Math.max(0, 15 - 78 * h) / 256),
      reversal: net(Math.max(0, 15 * q - 78 * h) / 256),
      state: net(Math.max(0, 15 * q - 351 * hi + 273 * lo) / 256),
    };
  }
  globalThis.RobustDeadline = Object.freeze({ compare });
})();
