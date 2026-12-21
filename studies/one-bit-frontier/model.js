(() => {
  'use strict';
  const readCorrelation = 1 / 8;

  function frontier(hazard, activation, gain, loss) {
    const k = 1 - 2 * hazard;
    const rho = readCorrelation;
    const entry = activation / 2;
    const traffic = entry + 1 / 2;
    const difference = rho * (entry - 1 / 2);
    const determinant = traffic * (1 - k + k * traffic) - k * difference ** 2;
    const confidenceScale = 1 - k * (1 - rho ** 2) * (1 / 2 - entry);
    const active = entry * confidenceScale / determinant;
    const correct = (1 + rho / confidenceScale) / 2;
    const ceiling = (1 + rho / (1 - k * (1 - rho ** 2) / 2)) / 2;
    const required = loss / (gain + loss);
    return { active, correct, ceiling, required, value: active * ((gain + loss) * correct - loss) };
  }

  globalThis.OneBitStudy = Object.freeze({ frontier });
})();
