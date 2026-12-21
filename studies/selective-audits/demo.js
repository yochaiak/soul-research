(function () {
  'use strict';

  const { audit, retention } = globalThis.selectiveAudits;
  const element = id => document.getElementById(id);
  const text = (id, value) => { element(id).textContent = value; };
  const signed = number => number < 0 ? `−${Math.abs(number)}` : String(number);

  function drawAudit() {
    const keys = new Set(Array.from(element('audits').querySelectorAll('input:checked'), box => box.value));
    const expanded = element('scope').value === 'expanded';
    const { lower, upper, cost, measured } = audit(keys, expanded);
    text('interval', lower === upper ? signed(lower) : `[${signed(lower)}, ${signed(upper)}]`);
    text('cost', `${cost} units`);
    text('decision', lower > 0 ? 'Positive payoff certified' : upper <= 0 ? 'Abstention certified' : 'Decision unresolved');
    for (const [key, value] of Object.entries(measured)) {
      text(`audit-${key.toLowerCase()}`, keys.has(key) ? value : 'Unknown');
    }
    text('scope-note', expanded
      ? 'The new cells keep all margins and audited values unchanged. The payoff can still fall because the old components can now exchange mass.'
      : 'With independent components, one exact edge measurement determines that component. The interval covers every table allowed by the current evidence.');
  }

  function drawRetention() {
    const survival = Number(element('survival').value);
    const storage = Number(element('storage').value);
    const saving = retention(survival, storage);
    text('survival-number', `${survival}%`);
    text('storage-number', `${storage} units`);
    text('saving', `${signed(saving)} ${Math.abs(saving) === 1 ? 'unit' : 'units'}`);
  }

  element('audits').addEventListener('change', drawAudit);
  element('scope-controls').addEventListener('change', drawAudit);
  element('retention').addEventListener('input', drawRetention);
  drawAudit();
  drawRetention();
  for (const id of ['audits', 'scope-controls', 'retention']) element(id).disabled = false;
}());
