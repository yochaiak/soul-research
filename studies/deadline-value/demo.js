(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const show = (id, text) => { get(id).textContent = text; };
  const controls = get('controls');
  const messages = {
    skip: 'Skip the optional read. Its expected value does not cover the charge.',
    try: 'After a first negative, try the second read without buying the availability check.',
    check: 'After a first negative, pay the check fee and read only when the second contact will arrive.',
  };

  function update() {
    const arrival = Number(get('arrival').value) / 100;
    const charge = Number(get('read').value) / 4096;
    const fee = Number(get('check').value) / 4096;
    const result = globalThis.DeadlineStudy.compare(arrival, charge, fee);
    show('arrival-value', `${get('arrival').value}%`);
    show('read-value', charge.toFixed(6));
    show('check-value', fee.toFixed(6));
    for (const key of ['fixed', 'blind', 'optimized', 'tagged', 'untagged']) {
      const value = result[key].toFixed(6);
      show(key, `${Number(value) ? '+' : ''}${value}`);
    }
    show('decision', messages[result.plan]);
    show('fixed-plan', result.fixed > 1e-12
      ? 'The best fixed plan commits to the second read before seeing the first.'
      : 'The best fixed plan skips the second read.');
  }

  controls.addEventListener('input', update);
  controls.disabled = false;
  update();
})();
