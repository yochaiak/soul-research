(() => {
  'use strict';
  const element = (id) => document.getElementById(id);
  const settings = element('settings');
  const match = element('match');
  const change = element('change');
  const undo = element('undo');
  const path = [];
  let plan;
  let charge;

  function fraction(value) {
    const [numerator, denominator = 1] = value.split('/').map(Number);
    return numerator / denominator;
  }

  function signed(value) {
    const magnitude = Math.abs(value).toFixed(6);
    if (Number(magnitude) === 0) return '0.000000';
    return (value < 0 ? '−' : '+') + magnitude;
  }

  function updatePath() {
    const matches = path.reduce((sum, item) => sum + item, 0);
    const { belief, action } = plan.tree[path.length][matches];
    element('belief').textContent = `${(belief * 100).toFixed(1)}%`;
    element('spent').textContent = `${path.length * charge} units`;
    element('decision').textContent = {
      read: 'Verify one outcome before deciding.',
      issue: 'Renew. The expected benefit now justifies the modeled cost.',
      abstain: 'Stop here. Skip the optional renewal.',
    }[action];
    element('history').textContent = path.length
      ? path.map((item) => item ? 'Compatible' : 'Incompatible').join(' → ')
      : 'No outcomes checked yet.';
    match.disabled = action !== 'read';
    change.disabled = action !== 'read';
    undo.disabled = path.length === 0;
    if (action !== 'read' && path.length) undo.focus();
  }

  function updatePlan() {
    path.length = 0;
    charge = fraction(element('cost').value);
    plan = globalThis.AuditStudy.plan(element('audit').value, fraction(element('prior').value), charge);
    element('adaptive').textContent = signed(plan.tree[0][0].score);
    element('batch').textContent = signed(plan.batch.score);
    element('batch-reads').textContent = `${plan.batch.reads} ${plan.batch.reads === 1 ? 'read' : 'reads'}`;
    element('world-a').textContent = `${signed(plan.worlds[0])} units`;
    element('world-b').textContent = `${signed(plan.worlds[1])} units`;
    updatePath();
  }

  settings.addEventListener('change', updatePlan);
  match.addEventListener('click', () => { path.push(1); updatePath(); });
  change.addEventListener('click', () => { path.push(0); updatePath(); });
  undo.addEventListener('click', () => { path.pop(); updatePath(); if (undo.disabled) match.focus(); });
  settings.disabled = false;
  updatePlan();
})();
