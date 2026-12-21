(function () {
  'use strict';
  const { audit, scale } = globalThis.readinessAudit;
  const controls = document.getElementById('evidence');
  const element = id => document.getElementById(id);

  function fraction(value) {
    if (value === 0) return '0';
    let left = Math.abs(value);
    let right = scale;
    while (right > 0) [left, right] = [right, left % right];
    return `${value < 0 ? '−' : ''}${Math.abs(value) / left}/${scale / left}`;
  }

  function render() {
    const evidence = controls.querySelector(':checked').value;
    const { value, rows } = audit(evidence);
    element('value').textContent = fraction(value);
    element('policy').textContent = rows[0].best.kind === 'buy'
      ? 'Buy after a first negative. Act only after two timely negatives.'
      : 'Abstain.';
    element('reason').textContent = evidence === 'counts'
      ? 'The counts admit a deadline law under which a second read has no value.'
      : 'The trusted count makes this policy profitable for every deadline law consistent with the evidence.';
    element('miss-value').textContent = `[${rows[0].missed.map(fraction).join(', ')}]`;
  }

  controls.addEventListener('change', render);
  render();
  controls.disabled = false;
}());
