(function () {
  'use strict';
  const { traceCosts } = globalThis.revisionRetention;
  const element = id => document.getElementById(id);
  const controls = element('controls');
  const trace = element('trace');
  const contract = element('contract');

  function draw() {
    const all = trace.querySelector('option[value="xxx"]');
    all.disabled = contract.checked;
    if (trace.selectedOptions[0].disabled) trace.value = '---';

    const outcomes = Array.from(trace.value, step => step === 'x');
    const result = traceCosts(contract.checked, outcomes);
    element('adaptive-cost').textContent = result.adaptive;
    element('adaptive-worst').textContent = result.adaptiveWorst;
    element('fixed-cost').textContent = result.fixed;
    element('fixed-worst').textContent = result.fixedWorst;
    element('actions').replaceChildren(...result.actions.map(({ action, cost }) => {
      const item = document.createElement('li');
      const amount = document.createElement('span');
      amount.textContent = `${cost} units`;
      item.append(action, ' ', amount);
      return item;
    }));
  }

  controls.addEventListener('change', draw);
  draw();
  controls.disabled = false;
}());
