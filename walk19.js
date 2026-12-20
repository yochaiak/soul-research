// SPDX-License-Identifier: AGPL-3.0-only
// Each selection reads one recorded outcome. The later sequence stays fixed.
(() => {
  'use strict';
  const root = document.getElementById('walkthrough');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  const group = find('.w19-buttons');
  if (!group) return;
  const board = find('#w19-board');
  const status = find('#w19-status');
  const message = status.querySelector('p');
  const branches = {
    'w19-keep': [true, true, true, message.textContent],
    'w19-raw': [true, true, false,
      'Both rules helped solve the task. Searching only the original calculation for new rules missed this combination.'],
    'w19-remove-a': [false, true, false,
      'Without P, the calculation never produced the shared factor (a + c) that Q could pull out.'],
    'w19-remove-b': [true, false, false,
      'P still factored each pair. Without Q, the search stopped short of combining the two products into one.'],
    'w19-remove-both': [false, false, false,
      'Neither parent was available. SOUL still solved the task, but never proposed the combined rule.'],
    'w19-matched': [true, true, true,
      'Two other rules, close in size to P and Q, were unused on this task. Removing those two left the proposal intact.'],
    'w19-restore': [true, true, true,
      'Restoring the exact state from before removal brought back the same proposal. The exact check passed again.']
  };
  function parent(selector, available) {
    const row = find(selector);
    row.classList.toggle('w19-missing', !available);
    row.querySelector('small').textContent = available ? 'Retained' : 'Removed';
  }
  function choose(button) {
    const [p, q, admitted, explanation] = branches[button.id];
    for (const option of group.children) option.setAttribute('aria-pressed', String(option === button));
    parent('#w19-p', p);
    parent('#w19-q', q);
    board.classList.toggle('w19-absent', !admitted);
    find('#w19-rule-label').textContent = admitted ? 'New rule · Verified' : 'Reference rule · Not proposed';
    status.classList.toggle('w19-absent', !admitted);
    status.querySelector('strong').textContent = admitted ? 'Proposed and verified' : 'Not proposed';
    message.textContent = explanation;
  }
  for (const button of group.children) button.addEventListener('click', () => choose(button));
  group.hidden = false;
})();
