(function () {
  'use strict';
  const { mechanism, audit, scale } = globalThis.deadlineMechanism;
  const labels = {
    drift: 'This comparison needs paired readiness bits for each episode. It can include episodes where no second observation was delivered.',
    raw: 'The global audit also needs exact matching counts of ready episodes by raw pair.',
    both: 'This option assumes exact matching counts by raw and hidden pair. Independently checking the hidden totals can itself require label work.',
    target: 'To select this group, the audit needs the potential second raw sign even for missed reads, or an equivalent sampling design.'
  };
  const el = id => document.getElementById(id);
  const formatCount = new Intl.NumberFormat('en');
  const text = (id, value) => { el(id).textContent = value; };

  function mass(value) {
    if (value === 0) return '0';
    let common = 1;
    while (value % (2 * common) === 0 && scale % (2 * common) === 0) common *= 2;
    return `${value / common}/${scale / common}`;
  }

  function drawMatrix() {
    const kind = el('mechanism').querySelector(':checked').value;
    const result = mechanism(kind);
    for (const [index, cell] of result.cells.entries()) {
      const output = document.querySelector(`[data-cell="${index}"]`);
      output.textContent = cell.ready;
      output.classList.toggle('changed', cell.change !== 0);
      if (cell.change) {
        const delta = document.createElement('span');
        delta.className = 'delta';
        delta.textContent = cell.change > 0 ? ' +2' : ' −2';
        output.append(delta);
      }
    }
    result.rows.forEach((value, index) => { document.querySelector(`[data-row="${index}"]`).textContent = value; });
    result.columns.forEach((value, index) => { document.querySelector(`[data-column="${index}"]`).textContent = value; });
    text('total', result.total);
    text('payoff', mass(result.payoff));
    text('target', `${result.target / 2}/${scale / 2}`);
    text('change-summary', kind === 'switch'
      ? 'Four entries changed. Every row total and column total stayed the same. The signs show each change from the independent ticket.'
      : 'Each cell has half its unconditional mass ready.');
  }

  function drawAudit() {
    const evidence = el('audit').value;
    const result = audit(evidence);
    text('limit', result.limit);
    text('samples', formatCount.format(result.samples));
    text('audit-detail', labels[evidence]);
  }

  el('mechanism').addEventListener('change', drawMatrix);
  el('audit-controls').addEventListener('change', drawAudit);
  drawMatrix();
  drawAudit();
  el('mechanism').disabled = false;
  el('audit-controls').disabled = false;
}());
