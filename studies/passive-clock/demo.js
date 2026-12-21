(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const show = (id, text) => { get(id).textContent = text; };

  function updateImpulse() {
    const lag = Number(get('lag').value);
    const [x, y] = globalThis.PassiveClock.impulse(lag, get('condition').value);
    show('lag-value', lag);
    for (const [site, value] of [['site-x', x], ['site-y', y]]) {
      get(site).value = value;
      show(`${site}-value`, value.toFixed(4));
    }
  }

  function updateStationary() {
    const selected = get('hazard').value;
    const [numerator, denominator = 1] = selected.split('/').map(Number);
    const scores = globalThis.PassiveClock.stationary(numerator / denominator);
    for (const [name, score] of Object.entries(scores)) {
      show(`${name}-accuracy`, `${(score.accuracy * 100).toFixed(2)}%`);
      show(`${name}-confidence`, score.squaredBias.toFixed(5));
    }
    const gain = (scores.gated.accuracy - scores.material.accuracy) * 100;
    show('inference-summary', gain < 1e-9
      ? 'The material and the same-write register tie on accuracy at this reversal rate.'
      : `The same-write register leads the material by ${gain.toFixed(2)} percentage points.`);
  }

  get('impulse-settings').addEventListener('input', updateImpulse);
  get('hazard-settings').addEventListener('change', updateStationary);
  get('impulse-settings').disabled = false;
  get('hazard-settings').disabled = false;
  updateImpulse();
  updateStationary();
})();
