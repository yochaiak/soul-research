/* Integer mass units of 1/8192 over the fixed Cycle 82 source and readiness laws. */
(function () {
  'use strict';

  const scale = 8192;
  const signs = [-1, 1];
  const pairs = signs.flatMap(first => signs.map(latest => [first, latest]));
  const sum = values => values.reduce((total, value) => total + value, 0);
  const reward = sign => sign < 0 ? 2 : -3;
  const adjustments = {0: -2, 1: 2, 4: 2, 5: -2};
  const limits = { drift: [5, 12288], raw: [1, 2048], both: [1, 1024], target: [1, 518] };

  function expectedValue(rows) {
    return sum(signs.map(firstRaw => {
      const branches = signs.map(latestRaw => rows.filter(cell => cell.firstRaw === firstRaw && cell.latestRaw === latestRaw));
      const cells = branches.flat();
      const offered = sum(cells.map(cell => cell.capacity));
      const before = sum(cells.map(cell => cell.capacity * reward(cell.first)));
      const missed = sum(cells.map(cell => (cell.capacity - cell.ready) * reward(cell.first)));
      const timely = branches.map(branch => sum(branch.map(cell => cell.ready * reward(cell.latest))));
      const after = sum([missed, ...timely].map(value => Math.max(0, value))) - offered / 128;
      return Math.max(0, before, after);
    }));
  }

  function mechanism(kind) {
    const cells = pairs.flatMap(([first, latest], row) => pairs.map(([firstRaw, latestRaw], column) => {
      const base = (first === latest ? 7 : 1) * (8 + first * firstRaw) * (8 + latest * latestRaw);
      const change = kind === 'switch' ? adjustments[row * 4 + column] || 0 : 0;
      return { first, latest, firstRaw, latestRaw, capacity: 2 * base, ready: base + change, change };
    }));
    const marginals = signsAt => pairs.map(pair => sum(cells.filter(cell =>
      signsAt.every((name, index) => cell[name] === pair[index])
    ).map(cell => cell.ready)));
    const target = sum(cells.filter(cell => cell.firstRaw < 0 && cell.latestRaw < 0 && cell.latest < 0).map(cell => cell.ready));
    return {
      cells,
      rows: marginals(['first', 'latest']),
      columns: marginals(['firstRaw', 'latestRaw']),
      total: sum(cells.map(cell => cell.ready)),
      target,
      payoff: expectedValue(cells)
    };
  }

  function audit(evidence) {
    const [numerator, denominator] = limits[evidence];
    const samples = Math.ceil(Math.log(0.05) / Math.log1p(-numerator / denominator));
    return { limit: `${numerator}/${denominator}`, samples };
  }

  const api = { mechanism, audit, scale };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else globalThis.deadlineMechanism = api;
}());
