'use strict';
(() => {
  const scope = document.querySelector('.dv-root');
  if (!scope) return;
  const by = id => scope.querySelector('#dv-' + id);
  const chooser = scope.querySelector('.dv-chooser');
  const tabs = Array.from(chooser.querySelectorAll('button'));
  const panels = tabs.map(t => document.getElementById(t.getAttribute('aria-controls')));
  function choose(n, focus) {
    tabs.forEach((tab, i) => {
      tab.setAttribute('aria-selected', String(i === n));
      tab.tabIndex = i === n ? 0 : -1;
      panels[i].hidden = i !== n;
    });
    if (focus) tabs[n].focus();
  }
  chooser.setAttribute('role', 'tablist');
  tabs.forEach((tab, i) => {
    tab.setAttribute('role', 'tab');
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
    panels[i].tabIndex = 0;
    tab.addEventListener('click', () => choose(i, false));
    tab.addEventListener('keydown', event => {
      const index = {
        ArrowLeft: (i + tabs.length - 1) % tabs.length,
        ArrowRight: (i + 1) % tabs.length,
        Home: 0, End: tabs.length - 1,
      }[event.key];
      if (index == null) return;
      event.preventDefault(); choose(index, true);
    });
  });
  choose(0, false);
  chooser.hidden = false;
  scope.querySelectorAll('.dv-copy').forEach(button => {
    const box = button.closest('.dv-box');
    const code = box.querySelector('code');
    button.hidden = false;
    let timer;
    button.setAttribute('aria-live', 'polite');
    button.addEventListener('click', async () => {
      const text = code.textContent;
      box.querySelector('.dv-copy-note')?.remove();
      clearTimeout(timer);
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = 'Copied';
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges(); selection.addRange(range);
        const note = document.createElement('p');
        note.className = 'dv-copy-note';
        note.setAttribute('role', 'status');
        note.textContent = 'Text selected. Use your device’s Copy command.';
        box.appendChild(note);
        button.textContent = 'Selected';
      }
      timer = window.setTimeout(() => {
        button.textContent = 'Copy';
      }, 2200);
    });
  });
  const input = by('x');
  const trace = by('trace');
  const minus = v => String(v).replace('-', '−');
  const gcd = (a, b) => b === 0 ? a : gcd(b, a % b);
  function update() {
    const x = Number(input.value);
    // This is a live illustration of the stated equation, independent of the Rust client.
    const numerator = x * x + 9;
    const unit = gcd(numerator, 9);
    const value = unit === 9 ? String(numerator / 9) : (numerator / unit) + '/' + (9 / unit);
    const observed = [-3, 0, 3, 6].includes(x);
    const y = 295 - 6 * x * x;
    trace.setAttribute('transform', 'translate(' + (331 + 43 * x) + ' ' + y + ')');
    trace.querySelector('line').setAttribute('y2', String(322 - y));
    trace.querySelector('.dv-target').setAttribute('opacity', observed ? '0' : '1');
    by('fraction').textContent = value;
    by('argument').textContent = x;
    by('output').textContent = minus(x) + ' → ' + value;
    input.setAttribute('aria-valuetext', 'x equals ' + x + '. ' + (observed ? 'Observed' : 'Conditional') + ' value ' + value + '.');
    by('prediction').textContent = 'For x = ' + minus(x) + ', ' +
      (observed ? 'the supplied value is ' : 'the supplied quadratic gives ') + value +
      '. Compare it with the command-line result.';
  }
  scope.querySelector('.dv-slide').hidden = false;
  input.addEventListener('input', update);
  update();
})();
