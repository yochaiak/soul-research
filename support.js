/* Local illustrations only. No form submission, persistence, network or analytics. */
(() => {
  'use strict';
  const model = document.querySelector('[data-sr-model]');
  if (model) {
    const controls = model.querySelector('[data-sr-controls]');
    const mix = model.querySelector('[data-sr-mix]');
    const output = model.querySelector('[data-sr-output]');
    const risk = model.querySelector('[data-sr-risk]');
    const usd = n => '$' + n.toLocaleString('en-US');
    function illustrate() {
      const dollars = Number(controls.querySelector('input[name="sr-goal"]:checked').value);
      const gift = Number(controls.querySelector('input[name="sr-gift"]:checked').value);
      const organizations = mix.checked ? dollars / 1000 : 0;
      const individuals = (dollars - organizations * 500) / gift;
      const suffix = organizations === 1 ? ' organization' : ' organizations';
      const teams = organizations ? ' + ' + organizations + suffix + ' at $500' : '';
      output.textContent = individuals.toLocaleString('en-US') + ' people at ' + usd(gift) + teams + ' = ' + usd(dollars) + ' per month';
      const lost = organizations ? 500 : gift;
      const who = organizations ? 'organization' : 'individual';
      risk.textContent = 'If one ' + who + ' leaves, ' + usd(dollars - lost) +
        ' remains. A broader base makes the work less dependent on a single decision.';
    }
    controls.addEventListener('change', illustrate);
    illustrate();
    controls.hidden = false;
  }

  const log = document.querySelector('[data-sr-log]');
  if (!log) return;
  const filters = log.querySelector('.sr-filters');
  const count = log.querySelector('.sr-count');
  const buttons = [...filters.querySelectorAll('[data-sr-view]')];
  const entries = [...log.querySelectorAll('[data-sr-topics]')];
  function select(view) {
    let shown = 0;
    for (const entry of entries) {
      entry.hidden = view !== 'all' && !entry.dataset.srTopics.split(' ').includes(view);
      if (!entry.hidden) shown += 1;
    }
    for (const b of buttons) b.setAttribute('aria-pressed', String(b.dataset.srView === view));
    count.textContent = shown + ' of ' + entries.length + ' entries shown.';
  }
  for (const b of buttons) b.addEventListener('click', () => select(b.dataset.srView));
  select('all');
  filters.hidden = false;
  // An in-page deep link should still work after filtering.
  window.addEventListener('hashchange', () => {
    const target = entries.find(entry => '#' + entry.id === location.hash);
    if (target && target.hidden) {
      select('all');
      target.scrollIntoView({ block:'start' });
    }
  });
})();
