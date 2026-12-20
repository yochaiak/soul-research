// SPDX-License-Identifier: AGPL-3.0-only
// Each control reveals an existing observation. No task, timing or future is simulated.
(() => {
  'use strict';
  const root = document.querySelector('.record.s20');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  function bind(group, show) {
    const buttons = Array.from(group.querySelectorAll('button'));
    const choose = selected => {
      for (const button of buttons) {
        button.setAttribute('aria-pressed', String(button === selected));
      }
      show(selected);
    };
    const initial = buttons.find(button => button.getAttribute('aria-pressed') === 'true');
    if (!initial) return;
    for (const button of buttons) button.addEventListener('click', () => choose(button));
    choose(initial);
    group.hidden = false;
  }
  function parent(id, kept) {
    const item = find(id);
    item.classList.toggle('is-missing', !kept);
    item.querySelector('small').textContent = kept ? 'Retained' : 'Removed';
  }
  bind(find('#w20-controls'), button => {
    const item = button.dataset;
    const found = item.found === '1';
    parent('#w20-p', item.p === '1');
    parent('#w20-q', item.q === '1');
    find('#w20-board').classList.toggle('is-absent', !found);
    find('#w20-label').textContent = found ? 'Verified shortcut' : 'Reference only · absent';
    const status = find('#w20-status');
    status.classList.toggle('is-absent', !found);
    status.querySelector('strong').textContent = found ? 'Proposed and verified' : 'Not proposed';
    status.querySelector('p').textContent = item.note;
  });
  for (const group of root.querySelectorAll('[data-switch]')) {
    const views = document.getElementById(group.dataset.switch).querySelectorAll('[data-view]');
    bind(group, button => {
      for (const view of views) view.hidden = view.dataset.view !== button.dataset.pane;
    });
  }
})();
