// SPDX-License-Identifier: AGPL-3.0-only
// Enable only complete sets of recorded results. Without JavaScript every case stays visible.
(() => {
  'use strict';
  const root = document.querySelector('.record.s22');
  if (!root) return;
  for (const group of root.querySelectorAll('[data-w22-target]')) {
    const board = document.getElementById(group.dataset.w22Target);
    if (!board || !root.contains(board)) continue;
    const buttons = [...group.querySelectorAll('button[data-w22]')];
    const panes = [...board.querySelectorAll('[data-w22-view]')];
    const initial = buttons.find(button => button.getAttribute('aria-pressed') === 'true');
    if (!initial || panes.length !== buttons.length || !buttons.every(button =>
      panes.filter(pane => pane.dataset.w22View === button.dataset.w22).length === 1)) continue;
    function select(chosen) {
      for (const button of buttons) button.setAttribute('aria-pressed', String(button === chosen));
      for (const pane of panes) pane.hidden = pane.dataset.w22View !== chosen.dataset.w22;
    }
    for (const button of buttons) button.addEventListener('click', () => select(button));
    select(initial);
    group.hidden = false;
  }
})();
