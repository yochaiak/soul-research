// SPDX-License-Identifier: AGPL-3.0-only
// Each pane is an existing observation. All remain readable without JavaScript.
(() => {
  'use strict';
  const root = document.querySelector('.record.s21');
  if (!root) return;
  for (const group of root.querySelectorAll('[data-w21-target]')) {
    const board = document.getElementById(group.dataset.w21Target);
    if (!board || !root.contains(board)) continue;
    const buttons = Array.from(group.querySelectorAll('button[data-w21]'));
    const panes = Array.from(board.querySelectorAll('[data-w21-view]'));
    const selected = buttons.find(button => button.getAttribute('aria-pressed') === 'true');
    if (!selected || panes.length !== buttons.length || !buttons.every(button =>
      panes.filter(pane => pane.dataset.w21View === button.dataset.w21).length === 1)) continue;
    function show(current) {
      for (const button of buttons) button.setAttribute('aria-pressed', String(button === current));
      for (const pane of panes) pane.hidden = pane.dataset.w21View !== current.dataset.w21;
    }
    for (const button of buttons) button.addEventListener('click', () => show(button));
    show(selected);
    group.hidden = false;
  }
})();
