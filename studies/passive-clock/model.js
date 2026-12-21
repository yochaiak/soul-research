(() => {
  'use strict';

  function impulse(lag, condition) {
    if (condition === 'no-stimulus') return [0, 0];
    if (condition === 'no-bond') return [(2 / 3) ** lag / 3, 0];
    let driven = 1 / 3;
    let second = 0;
    for (let i = 0; i < lag; i += 1) {
      [driven, second] = [(driven + second) / 3, (driven + 2 * second) / 3];
    }
    return [driven, second];
  }

  function score(newer, older, correlation) {
    return {
      accuracy: (1 + Math.max(newer, older)) / 2,
      squaredBias: (newer + older) ** 2 / (2 * (1 + correlation))
        + (newer - older) ** 2 / (2 * (1 - correlation)),
    };
  }

  function stationary(hazard) {
    const retention = 1 - 2 * hazard;
    const signal = 1 / 8;
    const boundary = 1 / 3;
    const coupling = retention / 3;
    const slow = 1 - 2 * coupling;
    const det = (1 - coupling) * slow - coupling ** 2;
    const driven = signal * boundary * slow / det;
    const second = signal * boundary * coupling / det;
    const recentWrite = boundary / (1 - (1 - boundary) * retention);
    return {
      material: score(driven, second, signal * retention * second),
      gated: score(signal * recentWrite, signal * retention * recentWrite ** 2, signal ** 2 * retention * recentWrite),
      fresh: score(signal, signal * retention, signal ** 2 * retention),
    };
  }

  globalThis.PassiveClock = Object.freeze({ impulse, stationary });
})();
