/* Exact arithmetic in units of 1/4096 over the fixed Cycle 80 source. */
(function () {
  'use strict';

  const scale = 4096;
  const signs = [-1, 1];
  const fee = scale / (2 * 128);
  const reward = sign => sign < 0 ? 2 : -3;
  const sum = values => values.reduce((total, value) => total + value, 0);

  function cell(firstRaw, latestRaw, evidence) {
    const atoms = signs.flatMap(first => signs.map(latest => ({
      first,
      latest,
      cap: (first === latest ? 7 : 1) * (8 + first * firstRaw) * (8 + latest * latestRaw)
    })));
    const trusted = evidence === 'all' ||
      (evidence === 'targeted' && firstRaw < 0 && latestRaw < 0);
    return (trusted ? signs.map(sign => atoms.filter(atom => atom.latest === sign)) : [atoms])
      .map(group => ({ atoms: group, ready: sum(group.map(atom => atom.cap)) / 2 }));
  }

  function extreme(groups, score, direction) {
    return sum(groups.map(({atoms, ready}) => {
      let remaining = ready;
      let total = 0;
      const entries = atoms.map(atom => ({cap: atom.cap, value: score(atom)}));
      entries.sort((left, right) => direction * (left.value - right.value));
      for (const {cap, value} of entries) {
        const mass = Math.min(remaining, cap);
        total += mass * value;
        remaining -= mass;
      }
      return total;
    }));
  }

  function choose(firstRaw, evidence) {
    const groups = signs.map(latestRaw => cell(firstRaw, latestRaw, evidence));
    const unconditional = sum(groups.flat().flatMap(group =>
      group.atoms.map(atom => atom.cap * reward(atom.first))
    ));
    const missScore = atom => -reward(atom.first);
    const missed = [
      unconditional + extreme(groups.flat(), missScore, 1),
      unconditional + extreme(groups.flat(), missScore, -1)
    ];
    let best = { value: 0, kind: 'abstain' };
    if (unconditional > 0) best = { value: unconditional, kind: 'immediate' };
    for (const onMiss of [0, 1]) {
      const timely = [];
      let value = onMiss * unconditional - fee;
      for (const group of groups) {
        const drop = extreme(group, atom => onMiss * missScore(atom), 1);
        const act = extreme(group, atom => onMiss * missScore(atom) + reward(atom.latest), 1);
        timely.push(act > drop);
        value += Math.max(drop, act);
      }
      if (value > best.value) best = { value, kind: 'buy', onMiss: Boolean(onMiss), timely };
    }
    return { best, missed };
  }

  function audit(evidence) {
    const rows = signs.map(sign => choose(sign, evidence));
    return { value: sum(rows.map(row => row.best.value)), rows };
  }

  const api = { audit, scale };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else globalThis.readinessAudit = api;
}());
