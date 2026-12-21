'use strict';

const layouts = document.getElementById('layouts');
const audit = document.getElementById('audit');
const auditCell = document.getElementById('audit-cell');
const parksRepairs = document.getElementById('park-repairs');
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const dollars = cents => money.format(cents / 100);
const write = (id, text) => { document.getElementById(id).textContent = text; };

// Values belong to these built-in synthetic fixtures. The result below uses
// only the declared margins and, when selected, the separately approved cell.
const roads = [3200, 1800];
const parks = { cycle: [1400, 3600], bridge: [null, 3600] };
let layout = 'cycle';
let audited = false;

function render() {
  const current = parks[layout];
  const cycle = layout === 'cycle';
  const roadsTotal = roads[0] + roads[1];
  const parksTotal = (current[0] ?? 0) + current[1];
  const repairsTotal = roads[0] + (current[0] ?? 0);
  const trainingTotal = roads[1] + current[1];
  for (const button of layouts.querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button.dataset.layout === layout));
  }
  audit.disabled = !cycle;
  audit.setAttribute('aria-pressed', String(audited));
  audit.textContent = audited ? 'Hide approved audit' : 'Read approved audit';
  auditCell.textContent = audited ? dollars(roads[1]) : 'Unread';
  auditCell.classList.toggle('audit-value', audited);
  parksRepairs.textContent = cycle ? 'Unread' : 'Outside scope';
  parksRepairs.classList.toggle('absent', !cycle);
  write('road-total', dollars(roadsTotal));
  write('park-total', dollars(parksTotal));
  write('repair-total', dollars(repairsTotal));
  write('training-total', dollars(trainingTotal));
  write('grand-total', dollars(roadsTotal + parksTotal));
  if (!cycle) {
    write('answer', dollars(repairsTotal));
    write('reading', 'The Repairs total comes from one permitted overlap, so its margin already answers the request.');
    write('explanation', 'Parks × Repairs is outside this fixture’s declared scope. The target is a bridge and needs no cell audit.');
    write('audit-hint', 'The current Repairs total is enough.');
  } else if (audited) {
    write('answer', dollars(roadsTotal - roads[1]));
    write('reading', dollars(roadsTotal) + ' Roads total − ' + dollars(roads[1]) + ' Roads × Training audit.');
    write('explanation', 'The approved audit breaks the cycle. Only one unread overlap now contributes to the Roads total.');
    write('audit-hint', 'Hide the audit to return to the same margins by themselves.');
  } else {
    write('answer', 'Undetermined');
    write('reading', 'Both ' + dollars(roads[0]) + ' and ' + dollars(roads[0] + 200) + ' are compatible with the four exact margins.');
    write('explanation', 'In a cycle, an increase in one cell can be offset by changes in the other three. The marginals then stay fixed.');
    write('audit-hint', 'The optional audit reads the Roads × Training subtotal in this synthetic example.');
  }
}

for (const button of layouts.querySelectorAll('button')) {
  button.addEventListener('click', () => {
    if (layout === button.dataset.layout) return;
    layout = button.dataset.layout;
    audited = false;
    render();
  });
}
audit.addEventListener('click', () => {
  audited = !audited;
  render();
});
layouts.disabled = false;
render();
