// SPDX-License-Identifier: AGPL-3.0-only
// A local reader for recorded examples. No solver, remote data or persisted input.
(() => {
  'use strict';
  const root = document.getElementById('walkthrough');
  if (!root) return;
  const find = selector => root.querySelector(selector);
  const list = selector => Array.from(root.querySelectorAll(selector));
  const steps = list('[data-w18-step]');
  const scenes = steps.map(step => find('#' + step.getAttribute('aria-controls')));
  const next = find('#w18-next');
  const back = find('#w18-back');
  const position = find('#w18-count');
  const reader = find('.w18-reader');
  const stepsBar = find('.w18-steps');
  const labels = ['See the proposal', 'Check the rule', 'See it in use', 'Spot the trap', 'Replay'];
  const verdict = find('#w18-verdict');
  const rejected = verdict.textContent;
  const reply = find('#w18-feedback');
  const answers = list('[data-w18-answer]');
  const on = find('#w18-enabled');
  const off = find('#w18-disabled');
  const reading = find('#w18-reading');
  const withRule = reading.textContent;
  let index = 0;

  function compare(disabled) {
    on.setAttribute('aria-pressed', String(!disabled));
    off.setAttribute('aria-pressed', String(disabled));
    find('#w18-before').hidden = !disabled;
    find('#w18-after').hidden = disabled;
    find('#w18-route').textContent = disabled ? 'enter the proof unchanged' : 'apply the rule';
    reading.textContent = disabled ? 'Discovery off · 159 proof work units · Correct' : withRule;
  }

  function predict(choice) {
    for (const button of answers) button.setAttribute('aria-pressed', String(choice === button));
    verdict.textContent = choice ? rejected : 'Will this proposal pass?';
    reply.hidden = !choice;
    if (choice) {
      find('#w18-feedback strong').textContent = choice.dataset.w18Answer === 'no'
        ? 'Right. SOUL rejected this proposal.' : 'SOUL rejected this proposal.';
    }
  }

  function show(i, move = true) {
    index = i;
    steps.forEach((button, n) => {
      scenes[n].hidden = i !== n;
      if (i === n) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    back.setAttribute('aria-disabled', String(i === 0));
    position.textContent = (i + 1) + ' / ' + steps.length;
    next.firstElementChild.textContent = labels[i];
    if (i === 0) {
      compare(false);
      predict(null);
    }
    if (move) {
      const scene = scenes[i];
      reader.textContent = 'Step ' + (i + 1) + ' of ' + steps.length + '. '
        + scene.querySelector('h3').textContent + '. ' + scene.querySelector('p').textContent;
      if (stepsBar.getBoundingClientRect().top < 0) stepsBar.scrollIntoView({ block: 'start' });
    }
  }

  steps.forEach((button, i) => button.addEventListener('click', () => show(i)));
  next.addEventListener('click', () => show((index + 1) % steps.length));
  back.addEventListener('click', () => { if (index > 0) show(index - 1); });
  on.addEventListener('click', () => compare(false));
  off.addEventListener('click', () => compare(true));
  answers.forEach(button => button.addEventListener('click', () => predict(button)));
  show(0, false);
  list('.w18-steps, .w18-controls, .w18-toggle').forEach(el => { el.hidden = false; });
})();
