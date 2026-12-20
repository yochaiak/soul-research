// Cycle 7. Two literal blocks at the end hold inputs and trial evidence separately.
// Regenerate with python3 -B tests/test_order.py --refresh-demo.
(() => {
  "use strict";
  const laws = ["S3", "C6"];
  const groups = [
    {label:"Fresh 7 × 5", start:1296, size:128, w:7, h:5},
    {label:"Fresh 5 × 7", start:1424, size:128, w:5, h:7},
    {label:"Exhaustive 2 × 2", start:0, size:1296, w:2, h:2}
  ];
  const range = n => Array.from({length:n}, (_, i) => i);
  const digits = s => Array.from(s, Number);
  const rowsOf = (a, w) => range(a.length / w).map(i => a.slice(i*w, (i+1)*w));
  const transpose = rows => rows[0].map((_, i) => rows.map(row => row[i]));
  const inventory = values => range(6).map(x => values.filter(v => x === v).length);
  const equal = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
  const score = (a, b) => a.filter((v, i) => v === b[i]).length;
  const requireMatch = ok => { if (!ok) throw new Error("Cycle 7 comparison failed"); };

  // Each source line gives width, height, initial field, histories, updates,
  // selected column and a list of source row numbers for each column.
  function unpack(s) {
    const [w, h, initial, histories, shifts, probe, indices] = s.split(" ").map(digits);
    const world = {w:w[0], h:h[0], initial:rowsOf(initial, w[0]),
      histories:rowsOf(histories, w[0]), shifts:rowsOf(shifts, 2),
      probe:probe[0], permutation:rowsOf(indices, h[0])};
    requireMatch(world.initial.length === world.h && world.histories.length === world.h
      && world.permutation.length === world.w && world.probe < world.w
      && world.permutation.every(p => equal(p.slice().sort(), range(world.h))));
    return world;
  }

  const permutations = ["012", "021", "102", "120", "201", "210"];
  // The medium uses a product table. The scalar calculation below composes
  // images directly, without reading either this table or any cell.
  const table = {};
  for (const law of laws) {
    table[law] = range(6).map(a => range(6).map(b => law === "C6" ? (a+b)%6 :
      permutations.indexOf(digits(permutations[b]).map(i => permutations[a][i]).join(""))));
  }

  function contact(values, law, cargo=0, visit) {
    const residents = [];
    for (const old of values) {
      residents.push(cargo);
      const next = table[law][cargo][old];
      if (visit) visit(cargo, old, next);
      cargo = next;
    }
    return {residents, outlet:cargo};
  }

  function undo(values, law, outlet) {
    const prior = [];
    for (let y = values.length - 1; y >= 0; y--) {
      prior[y] = table[law][values[y]].indexOf(outlet);
      outlet = values[y];
    }
    requireMatch(outlet === 0);
    return prior;
  }

  function acquire(world, law, visit) {
    return world.histories.map((history, y) => {
      let row = world.initial[y];
      for (const symbol of history) {
        let x = 0;
        row = contact(row, law, symbol, visit &&
          ((a, b, c) => visit(x++, y, symbol, a, b, c))).residents;
      }
      return row;
    });
  }

  function triangular(histories, law) {
    let multiplies = 0;
    function product(a, b) {
      multiplies++;
      if (law === "C6") return (a + b) % 6;
      const p = permutations[a], q = permutations[b];
      return permutations.indexOf(p[q[0]] + p[q[1]] + p[q[2]]);
    }
    const rows = histories.map(history => {
      let prefix = [];
      for (let a of history) {
        const next = [a];
        for (const b of prefix) {
          a = product(a, b);
          next.push(a);
        }
        prefix = next;
      }
      return prefix;
    });
    return {rows, expected:transpose(rows).map(c => c.reduce(product, 0)), multiplies};
  }

  function trial(world, law) {
    const {w, h} = world;
    const warm = acquire(world, law);
    const direct = triangular(world.histories, law);
    requireMatch(equal(warm.flat(), direct.rows.flat()));
    const original = transpose(warm);
    const shuffled = original.map((col, x) => world.permutation[x].map(y => col[y]));
    const outlets = cols => cols.map(col => contact(col, law).outlet);
    const outputs = outlets(original);
    requireMatch(equal(outputs, direct.expected));
    let commuting = 0, noncommuting = 0;
    for (const [x, col] of original.entries()) {
      requireMatch(equal(inventory(col), inventory(shuffled[x])));
      for (let y = 1; y < h; y++) {
        const a = col[y-1], b = col[y];
        if (a === b) continue;
        const swapped = col.slice();
        [swapped[y-1], swapped[y]] = [b, a];
        const changed = contact(swapped, law).outlet !== direct.expected[x];
        requireMatch(changed === (table[law][a][b] !== table[law][b][a]));
        if (changed) noncommuting++; else commuting++;
      }
    }
    const repeated = [];
    let current = original[world.probe];
    for (let i = 0; i < h; i++) {
      const {residents, outlet} = contact(current, law);
      repeated.push(outlet);
      current = residents;
    }
    requireMatch(current.every(x => x === 0));
    for (const outlet of repeated.slice().reverse()) current = undo(current, law, outlet);
    requireMatch(equal(current, original[world.probe]));
    const changed = warm.slice(), histories = world.histories.slice();
    for (const [y, a] of world.shifts) {
      changed[y] = contact(changed[y], law, a).residents;
      histories[y] = histories[y].slice(1).concat(a);
    }
    const updated = outlets(transpose(changed));
    requireMatch(equal(updated, triangular(histories, law).expected));
    return {original, shuffled, fields:{
      warm:warm.flat(), expected:direct.expected, warm_outputs:outputs,
      cold_outputs:outlets(transpose(world.initial)), shuffled_outputs:outlets(shuffled),
      noncommuting, commuting, repeated, new_outputs:updated,
      model_primary_contacts:w*h*(w+1), direct_primary_multiplies:direct.multiplies
    }};
  }

  function pack(fields) {
    return Object.values(fields).map(v => Array.isArray(v) ? v.join("") : v).join(" ");
  }

  function checkAll() {
    // Finish all predictions before accessing any recorded answers.
    const worlds = inputLines().split("\n").map(unpack);
    requireMatch(worlds.length === 1552);
    const live = worlds.map(world => laws.map(law => trial(world, law)));
    const records = evidenceLines().split("\n");
    requireMatch(records.length === 3104);
    const totals = groups.map(({start, size, w, h}) => laws.map((law, j) => {
      const stats = {probes:0, cold:0, warm:0, shuffled:0, second:0, contacts:0, direct:0};
      for (let i = start; i < start+size; i++) {
        requireMatch(worlds[i].w === w && worlds[i].h === h);
        const fields = live[i][j].fields;
        requireMatch(pack(fields) === records[2*i+j]);
        const [, expected, warm, cold, shuffled, , , repeated, , contacts, direct] =
          records[2*i+j].split(" ");
        stats.probes += w;
        stats.cold += score(digits(cold), digits(expected));
        stats.warm += score(digits(warm), digits(expected));
        stats.shuffled += score(digits(shuffled), digits(expected));
        stats.second += Number(repeated[0] !== repeated[1]);
        stats.contacts += Number(contacts);
        stats.direct += Number(direct);
      }
      return stats;
    }));
    const fresh = laws.map((_, j) => {
      const sum = {};
      for (const k in totals[0][j]) sum[k] = totals[0][j][k] + totals[1][j][k];
      return sum;
    });
    return {worlds, live, records, totals, fresh};
  }

  const style = `
  .so-order {--ink:#112c36;--teal:#006860;--blue:#2a4e9d;--line:#cbd7d0;
    --paper:#f6f6ef;--soft:#e1eee8;--quiet:#455c5f; color:var(--ink);
    max-width:1000px;margin:auto;padding:clamp(12px,3vw,28px);background:var(--paper);
    font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums;border-radius:18px;
    text-align:left;overflow-wrap:anywhere;container-type:inline-size}
  .so-order * {box-sizing:border-box;letter-spacing:normal}
  .so-order h2,.so-order h3,.so-order p {margin:0 0 .65rem;line-height:1.45;color:inherit}
  .so-order h2 {font-family:inherit;font-weight:700;font-size:clamp(1.5rem,4vw,2.1rem);letter-spacing:-.035em;line-height:1.15}
  .so-order h3 {font-size:1.08rem;font-weight:700}
  .so-order .so-label {color:var(--teal);font-size:.77rem;text-transform:uppercase;
    letter-spacing:.12em;font-weight:750;margin-bottom:.5rem}
  .so-order .so-help {font-size:.88rem;color:var(--quiet)}
  .so-order .so-controls {display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin:.9rem 0}
  .so-order label {display:inline-flex;align-items:center;gap:.5rem;font-weight:600;font-size:.9rem}
  .so-order :is(button,input,select) {appearance:auto;min-width:0;min-height:42px;
    max-width:100%;width:auto;line-height:1.25;font:600 .9rem system-ui,sans-serif;
    border:1px solid #90a6a2;border-radius:8px;color:var(--ink);background:#fffef9;
    padding:.55rem .78rem;box-shadow:none;margin:0;cursor:pointer}
  .so-order input[type=number] {width:5.5rem}
  .so-order button:hover:not(:disabled) {outline:2px solid var(--teal);outline-offset:1px}
  .so-order button:disabled {cursor:default;opacity:.56}
  .so-order :is(button[aria-pressed=true],button.so-main) {background:var(--teal);color:white;border-color:var(--teal)}
  .so-order :focus-visible {outline:3px solid var(--blue)!important;outline-offset:3px!important}
  .so-order .so-segment {display:flex;gap:4px;margin-inline-start:auto}
  .so-order .so-body {display:grid;grid-template-columns:1.36fr 1fr;gap:clamp(12px,2vw,24px)}
  .so-order .so-board,.so-order .so-side {min-width:0;padding:clamp(.55rem,2vw,1.2rem);
    background:#fffef9;border:1px solid var(--line);border-radius:14px}
  .so-order .so-matrix {display:grid;gap:5px;grid-template-columns:repeat(7,minmax(0,1fr));
    max-width:490px;margin:0 auto .7rem}
  .so-order .so-matrix[data-w="5"] {grid-template-columns:repeat(5,minmax(0,1fr));max-width:330px}
  .so-order .so-matrix[data-w="2"] {grid-template-columns:repeat(2,minmax(0,1fr));max-width:160px}
  .so-order .so-matrix :is(button,span) {display:grid;place-items:center;
    border-radius:7px;min-width:0;width:100%;padding:0;height:clamp(32px,6cqw,53px)}
  .so-order .so-matrix span {font-weight:670;font-size:1.04rem;color:var(--ink);
    background:var(--soft);border:1px solid transparent}
  .so-order .so-matrix span.so-picked {color:white;background:var(--teal)}
  .so-order .so-matrix span.so-hit {color:white;background:var(--blue);outline:2px solid var(--ink)}
  .so-order .so-matrix span.so-miss {color:var(--blue);background:#e7ecfd;border-color:var(--blue)}
  .so-order .so-matrix span.so-ok {background:var(--paper);color:var(--teal)}
  .so-order .so-path {font-weight:700;color:var(--blue);font-size:1rem;word-spacing:.13rem}
  .so-order .so-num {font-size:1.6rem;font-weight:750;line-height:1.1;color:var(--teal)}
  .so-order .so-strip {display:grid;grid-template-columns:repeat(3,1fr);gap:5px;
    margin:1rem 0 .75rem;border-block:1px solid var(--line);padding:.7rem 0}
  .so-order .so-strip > div {font-size:.87rem;color:var(--quiet)}
  .so-order .so-strip strong {display:block;font-size:1.2rem;color:var(--ink)}
  .so-order details {border:none;background:transparent;border-top:1px solid var(--line);
    margin:1rem 0 0;padding:.75rem 0 0}
  .so-order summary {color:var(--teal);font-weight:650;cursor:pointer;padding:.3rem 0}
  .so-order input[type=range] {display:block;flex:1;min-width:110px;accent-color:var(--teal);padding:0}
  .so-order .so-scroll {overflow:auto;max-width:100%}
  .so-order table {width:100%;border-collapse:collapse;font-size:.88rem;margin:.6rem 0;background:transparent}
  .so-order :is(td,th) {border:none;border-bottom:1px solid var(--line);padding:.32rem;
    background:transparent;text-align:right;white-space:nowrap;font-size:inherit;color:var(--ink)}
  .so-order :is(th,td):first-child {text-align:left}
  .so-order th {font-family:inherit;text-transform:none;font-weight:650}
  .so-order .so-inventory :is(td,th) {padding:.24rem .13rem;font-size:.85rem}
  .so-order .so-inventory tbody tr:last-child {color:var(--teal)}
  .so-order .so-rows {overflow-wrap:anywhere;word-break:break-word;white-space:pre-wrap;
    background:#fffef9;color:var(--ink);padding:.65rem;font: .875rem/1.7 ui-monospace,monospace}
  @container (max-width:690px) {
    .so-order .so-body {grid-template-columns:1fr}
    .so-order .so-segment {margin-inline-start:0}
    .so-order .so-matrix {gap:3px}
    .so-order .so-strip > div {font-size:.8rem}
  }
  `;

  const format = n => n.toLocaleString("en-US");
  const cells = row => row.map(x => `<td>${x}</td>`).join("");
  const row = (name, values) => `<tr><th scope="row">${name}</th>${cells(values)}</tr>`;
  function results(data) {
    const section = (label, pair) => pair.map((stats, j) =>
      row(label + " · " + laws[j], ["cold","warm","shuffled"].map(k =>
        format(stats[k]) + "/" + format(stats.probes)))).join("");
    const s3 = data.fresh[0];
    return `<h3>Recorded results · correct outlets</h3>
      <p>The two fresh cohorts contain 256 worlds. One example cannot tell us how often a shuffle changes an answer.</p>
      <div class="so-scroll" tabindex="0" role="region" aria-label="Archive comparison">
        <table aria-label="Recorded correct outlets out of all column probes">
          <thead><tr><th>Worlds · rule</th><th>Unexposed</th><th>Original</th><th>Shuffled</th></tr></thead>
          <tbody>${section("All fresh", data.fresh)}
          ${groups.map((g,i) => section(g.label, data.totals[i])).join("")}</tbody>
        </table>
      </div>
      <p>In S3, a second probe changed the outlet in ${s3.second}/256 fresh worlds.
      Even when a shuffle leaves every answer intact, a read can still change the material.</p>
      <p class="so-help">For the fresh S3 histories and one probe of each column,
      direct computation used ${format(s3.direct)} group multiplications.
      The medium took ${format(s3.contacts)} contacts. These counts measure neither time nor energy.</p>
      <p class="so-help">The browser recomputed all 3,104 trials and matched every recorded trial field.
      The separate Python archive audit used 368,005 scalar contacts. Run
      <code>python3 -B tools/replay.py cycle7-emergence</code> to repeat that audit.</p>`;
  }

  function layout(data) {
    return `<style>${style}</style>
      <div class="so-label">Cycle 7 · Reversible memory</div>
      <h2>What changes when the order changes?</h2>
      <p>Send a 0 down a column. Each cell keeps the incoming symbol. The moving symbol
      combines with the old one and travels on. Can the same symbols in a different order give a different answer?</p>
      <div class="so-controls">
        <label>Set <select data-id="group">${groups.map((g,i) =>
          `<option value="${i}">${g.label}</option>`).join("")}</select></label>
        <label>World <input data-id="number" type="number" min="1" value="1"></label>
        <span data-id="size"></span>
        <button type="button" data-id="prev" aria-label="Previous world">←</button>
        <button type="button" data-id="next" aria-label="Next world">→</button>
        <div class="so-segment" role="group" aria-label="Combination rule">
          <button type="button" data-id="S3">S3</button>
          <button type="button" data-id="C6">C6</button>
        </div>
      </div>
      <p class="so-help" data-id="rule"></p>
      <div class="so-label">First probes · Independent copies</div>
      <div class="so-strip" data-id="score"></div>
      <div class="so-controls">
        <button type="button" data-id="shuffle" class="so-main">Shuffle columns</button>
        <button type="button" data-id="reset">Reset order</button>
        <button type="button" data-id="probe">Probe column</button>
        <button type="button" data-id="undo">Undo probe</button>
      </div>
      <div class="so-body">
        <section class="so-board">
          <div class="so-label" data-id="mode"></div>
          <p class="so-help">Choose a numbered column to trace a probe ↓</p>
          <div class="so-matrix" data-id="picks" role="group" aria-label="Column to probe"></div>
          <div class="so-matrix" data-id="board" role="img"></div>
          <p class="so-help">Next outlets · ✓ matches the original target, × differs</p>
          <div class="so-matrix" data-id="outlets" role="img"></div>
          <p class="so-help">Targets from the input histories</p>
          <div class="so-matrix" data-id="targets" role="img"></div>
          <div aria-live="polite" aria-atomic="true" data-id="status"></div>
        </section>
        <section class="so-side">
          <div class="so-label" data-id="path-title"></div>
          <p data-id="path" class="so-path"></p>
          <p class="so-help" data-id="trail"></p>
          <div class="so-scroll" data-id="inventory"></div>
          <p class="so-help" data-id="equality"></p>
          <div class="so-controls">
            <label>Swap rows <select data-id="swap-pair"></select></label>
            <button type="button" data-id="swap">Swap</button>
          </div>
          <p class="so-help">Use adjacent swaps to try your own order. A swap starts from the pre-probe copy and clears previous reads.</p>
        </section>
      </div>
      <details data-id="acquisition">
        <summary>Follow the incoming symbols across each row</summary>
        <p>Start with the unexposed field. Move the slider one contact at a time or play the row histories.
        The blue cell just received a symbol. This replay uses a separate copy.</p>
        <div class="so-controls">
          <button type="button" data-id="play">Play</button>
          <button type="button" data-id="step">Step</button>
          <input data-id="seek" type="range" min="0" step="1" aria-label="Acquisition contact">
        </div>
        <div class="so-matrix" data-id="animation" role="img"></div>
        <p data-id="pulse" class="so-help"></p>
        <div class="so-rows" data-id="histories"></div>
      </details>
      <details>
        <summary>Inspect this world and its recorded controls</summary>
        <p>The browser builds each row from its history. Separately, starting with an empty prefix,
        each incoming symbol starts a new prefix. Combine it with each old prefix value in turn,
        appending each running product. Combine the resulting columns from top to bottom for the targets.</p>
        <p class="so-help" data-id="location"></p>
        <div class="so-scroll" tabindex="0" role="region" aria-label="Recomputed and archived trial">
          <table aria-label="Live calculations and matching archive fields">
            <thead><tr><th>Field</th><th>Live</th><th>Recorded</th></tr></thead>
            <tbody data-id="record"></tbody>
          </table>
        </div>
        <div class="so-rows" data-id="inputs"></div>
        <p class="so-help">S3 symbols 0 to 5 stand for permutations 012, 021, 102, 120, 201, 210.
        Apply the resident permutation first, then the carrier permutation. C6 adds the symbols modulo six.</p>
      </details>
      <details open><summary>Compare every recorded world</summary>${results(data)}</details>`;
  }

  function mount(host, data) {
    host.innerHTML = layout(data);
    const el = name => host.querySelector(`[data-id="${name}"]`);
    let index, x, world, sample, base, current, reads, mode, law = "S3";
    let frames = [], timer;
    const ratio = (actual, target) => score(actual, target) + "/" + target.length;
    const vectors = rows => rows.map(r => r.join(" ")).join("\n");
    const matrix = (id, rows, active) => {
      const node = el(id);
      node.dataset.w = world.w;
      node.setAttribute("aria-label", rows.map((r, i) => `Row ${i+1}, ${r.join(", ")}`).join(". "));
      node.innerHTML = rows.map((r,y) => r.map((v,i) =>
        `<span class="${active(i,y)}">${v}</span>`).join("")).join("");
    };

    function draw() {
      const {w, h} = world;
      const target = sample.fields.expected;
      const next = current.map(c => contact(c, law).outlet);
      const count = reads.reduce((n, a) => n + a.length, 0);
      el("mode").textContent = `Live · ${mode} · ${count} ${count === 1 ? "read" : "reads"}`;
      el("picks").querySelectorAll("button").forEach((b,i) => b.setAttribute("aria-pressed", i === x));
      matrix("board", transpose(current), i => i === x ? "so-picked" : "");
      matrix("outlets", [next.map((v,i) => (v === target[i] ? "✓" : "×") + v)],
        i => next[i] === target[i] ? "so-ok" : "so-miss");
      matrix("targets", [target], () => "");
      el("status").innerHTML = `<strong class="so-num">${ratio(next,target)}</strong>
        next outlets match · Column ${x+1}${reads[x].length ?
          " last emitted " + reads[x][reads[x].length-1] + " and" : ""} would now emit ${next[x]}.`;
      el("probe").textContent = reads[x].length ? "Probe again" : "Probe column";
      el("undo").disabled = !reads[x].length;
      el("path-title").textContent = `Column ${x+1} · Next probe`;
      const route = [0];
      contact(current[x], law, 0, (a, b, c) => route.push(c));
      el("path").textContent = route.join(" → ");
      el("trail").textContent = `Carrier after each contact, starting at 0. Saved outlets for this column · ${
        reads[x].length ? reads[x].join(", ") : "none"}. After ${h} neutral reads the column is all zeros.
        Undo uses the saved outlet.`;
      el("inventory").innerHTML = `<table class="so-inventory" aria-label="Counts of each symbol">
        <thead><tr><th>Symbol</th>${range(6).map(v => `<th scope="col">${v}</th>`).join("")}</tr></thead>
        <tbody>${row("Original", inventory(sample.original[x]))}
        ${row("Shuffled", inventory(sample.shuffled[x]))}
        ${mode === "Custom" ? row("Custom", inventory(base[x])) : ""}
        ${row("Now", inventory(current[x]))}</tbody></table>`;
      el("equality").textContent = `All ${w} columns keep their symbol counts when reordered. A probe can replace symbols.`;
    }

    function reset(modeName, columns) {
      mode = modeName;
      base = columns.map(c => c.slice());
      current = base.map(c => c.slice());
      reads = range(world.w).map(() => []);
      draw();
    }

    function pause() {
      clearInterval(timer);
      timer = undefined;
      el("play").textContent = "Play";
    }
    function frame(number) {
      const f = frames[number];
      el("seek").value = number;
      matrix("animation", f.rows, (i,j) => i === f.x && j === f.y ? "so-hit" : "");
      el("pulse").textContent = f.caption;
      if (number === frames.length-1) pause();
    }
    function buildFrames() {
      pause();
      const field = world.initial.map(r => r.slice());
      frames = [{rows:world.initial, caption:"Initial field · No incoming symbols yet."}];
      acquire(world, law, (i, j, symbol, a, b, c) => {
        field[j][i] = a;
        frames.push({x:i, y:j, rows:field.map(r => r.slice()),
          caption:`Contact ${frames.length}/${world.w**2 * world.h} · Row ${j+1}, column ${i+1}.
          The row started this pass with ${symbol}. The cell took ${a} in place of ${b}.
          The carrier leaves with ${c}.`});
      });
      el("seek").max = frames.length-1;
      frame(0);
      el("histories").textContent = "Incoming symbols, oldest first\n" + vectors(world.histories);
    }

    function choose(n) {
      const group = groups[Number(el("group").value)];
      const j = laws.indexOf(law);
      n = Math.min(group.size, Math.max(1, Math.round(n) || 1));
      el("number").max = group.size;
      el("number").value = n;
      el("size").textContent = "of " + format(group.size);
      el("prev").disabled = n === 1;
      el("next").disabled = n === group.size;
      index = group.start + n-1;
      world = data.worlds[index];
      sample = data.live[index][j];
      x = world.probe;
      for (const name of laws) el(name).setAttribute("aria-pressed", name === law);
      el("rule").textContent = law === "S3" ?
        "S3 composes permutations. The order can change the outlet. Compare with C6 on the same inputs." :
        "C6 adds modulo six. Reordering a column preserves the sum. A read still changes any column containing a nonzero symbol.";
      const f = sample.fields;
      el("score").innerHTML = [["Unexposed", f.cold_outputs], ["Original", f.warm_outputs],
        ["Shuffled", f.shuffled_outputs]].map(([title,a]) =>
          `<div>${title}<strong>${ratio(a, f.expected)} match</strong></div>`).join("");
      el("picks").dataset.w = world.w;
      el("picks").innerHTML = range(world.w).map(i =>
        `<button type="button" aria-label="Trace column ${i+1}">${i+1}</button>`).join("");
      el("picks").querySelectorAll("button").forEach((b,i) => {
        b.onclick = () => { x = i; draw(); };
      });
      el("swap-pair").innerHTML = range(world.h-1).map(i =>
        `<option value="${i}">${i+1} ↔ ${i+2}</option>`).join("");
      el("location").textContent = `results.jsonl · line ${index+1} · ${law} · recorded probe in column ${world.probe+1}.
        These are the pre-probe trials. Interactive edits leave the comparison unchanged.`;
      const saved = data.records[2*index+j].split(" ");
      const labels = ["Acquired field", "Target", "Original", "Unexposed", "Shuffled",
        "Swaps that changed the outlet", "Other unequal swaps", "Repeated outlets",
        "Updated outlets", "Modeled contacts", "Direct multiplications"];
      const show = (s,i) => i === 0 ? rowsOf(digits(s), world.w).map(v => v.join("")).join(" · ") : s;
      el("record").innerHTML = pack(f).split(" ").map((text,i) =>
        row(labels[i], [show(text,i), show(saved[i],i)])).join("");
      el("inputs").textContent = "Initial symbols\n" + vectors(world.initial)
        + "\n\nInput histories\n" + vectors(world.histories)
        + "\n\nSource rows for each shuffled column, numbered from 1\n"
        + vectors(world.permutation.map(p => p.map(i => i+1)))
        + "\n\nUpdates in time order\n" + world.shifts.map(([i,a]) => `Row ${i+1} receives ${a}`).join("\n");
      buildFrames();
      reset("Original", sample.original);
    }

    el("group").onchange = () => choose(1);
    el("number").onchange = () => choose(Number(el("number").value));
    el("prev").onclick = () => choose(Number(el("number").value)-1);
    el("next").onclick = () => choose(Number(el("number").value)+1);
    for (const name of laws) el(name).onclick = () => { law = name; choose(Number(el("number").value)); };
    el("shuffle").onclick = () => reset("Archived shuffle", sample.shuffled);
    el("reset").onclick = () => reset("Original", sample.original);
    el("probe").onclick = () => {
      const {residents, outlet} = contact(current[x], law);
      current[x] = residents;
      reads[x].push(outlet);
      draw();
    };
    el("undo").onclick = () => {
      if (!reads[x].length) return;
      current[x] = undo(current[x], law, reads[x].pop());
      draw();
    };
    el("swap").onclick = () => {
      const i = Number(el("swap-pair").value);
      const custom = base.map(c => c.slice());
      [custom[x][i], custom[x][i+1]] = [custom[x][i+1], custom[x][i]];
      reset("Custom", custom);
    };
    const advance = () => frame((Number(el("seek").value)+1) % frames.length);
    el("seek").oninput = () => { pause(); frame(Number(el("seek").value)); };
    el("step").onclick = () => { pause(); advance(); };
    el("play").onclick = () => {
      if (timer !== undefined) return pause();
      el("play").textContent = "Pause";
      timer = setInterval(() => host.isConnected ? advance() : pause(), 125);
    };
    el("acquisition").ontoggle = () => { if (!el("acquisition").open) pause(); };
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const reduce = () => { pause(); el("play").hidden = motion.matches; };
    reduce();
    if (motion.addEventListener) motion.addEventListener("change", reduce);
    choose(1);
    return () => {
      pause();
      if (motion.removeEventListener) motion.removeEventListener("change", reduce);
    };
  }

  const mounted = new WeakMap();
  let checked;
  window.showOrder = function showOrder(container) {
    if (mounted.has(container)) mounted.get(container)();
    const host = document.createElement("section");
    host.className = "so-order";
    host.setAttribute("aria-label", "Order and memory experiment");
    container.replaceChildren(host);
    try {
      if (!checked) checked = checkAll();
      mounted.set(container, mount(host, checked));
    } catch (error) {
      host.setAttribute("role", "alert");
      host.textContent = "The experiment could not verify or display every trial. No comparison is available.";
      throw error;
    }
  };

  // BEGIN GENERATED ORDER RECORDS
  function inputLines() { return `2 2 1345 0000 05 1 1010
2 2 1345 0001 12 0 1010
2 2 1345 0002 04 1 1010
2 2 1345 0003 12 0 1010
2 2 1345 0004 05 0 1010
2 2 1345 0005 01 0 1010
2 2 1345 0010 02 1 1010
2 2 1345 0011 03 1 1010
2 2 1345 0012 15 1 1010
2 2 1345 0013 11 1 1010
2 2 1345 0014 01 1 1010
2 2 1345 0015 11 1 1010
2 2 1345 0020 10 1 1010
2 2 1345 0021 05 0 1010
2 2 1345 0022 15 0 1010
2 2 1345 0023 13 0 1010
2 2 1345 0024 14 1 1010
2 2 1345 0025 10 1 1010
2 2 1345 0030 03 1 1010
2 2 1345 0031 14 1 1010
2 2 1345 0032 14 0 1010
2 2 1345 0033 01 1 1010
2 2 1345 0034 01 1 1010
2 2 1345 0035 01 1 1010
2 2 1345 0040 00 1 1010
2 2 1345 0041 14 1 1010
2 2 1345 0042 10 1 1010
2 2 1345 0043 01 1 1010
2 2 1345 0044 04 1 1010
2 2 1345 0045 15 1 1010
2 2 1345 0050 12 0 1010
2 2 1345 0051 01 0 1010
2 2 1345 0052 13 1 1010
2 2 1345 0053 13 1 1010
2 2 1345 0054 01 0 1010
2 2 1345 0055 01 1 1010
2 2 1345 0100 14 0 1010
2 2 1345 0101 03 1 1010
2 2 1345 0102 14 0 1010
2 2 1345 0103 13 1 1010
2 2 1345 0104 05 1 1010
2 2 1345 0105 10 1 1010
2 2 1345 0110 14 1 1010
2 2 1345 0111 04 0 1010
2 2 1345 0112 13 0 1010
2 2 1345 0113 01 0 1010
2 2 1345 0114 15 0 1010
2 2 1345 0115 02 0 1010
2 2 1345 0120 05 0 1010
2 2 1345 0121 11 1 1010
2 2 1345 0122 14 0 1010
2 2 1345 0123 15 1 1010
2 2 1345 0124 03 0 1010
2 2 1345 0125 11 0 1010
2 2 1345 0130 15 0 1010
2 2 1345 0131 12 1 1010
2 2 1345 0132 10 0 1010
2 2 1345 0133 05 0 1010
2 2 1345 0134 13 1 1010
2 2 1345 0135 10 0 1010
2 2 1345 0140 11 0 1010
2 2 1345 0141 04 0 1010
2 2 1345 0142 12 1 1010
2 2 1345 0143 03 0 1010
2 2 1345 0144 01 1 1010
2 2 1345 0145 03 1 1010
2 2 1345 0150 02 0 1010
2 2 1345 0151 05 1 1010
2 2 1345 0152 02 0 1010
2 2 1345 0153 13 1 1010
2 2 1345 0154 13 1 1010
2 2 1345 0155 14 1 1010
2 2 1345 0200 10 1 1010
2 2 1345 0201 00 1 1010
2 2 1345 0202 01 0 1010
2 2 1345 0203 15 1 1010
2 2 1345 0204 03 1 1010
2 2 1345 0205 11 0 1010
2 2 1345 0210 12 1 1010
2 2 1345 0211 00 1 1010
2 2 1345 0212 14 1 1010
2 2 1345 0213 02 1 1010
2 2 1345 0214 14 0 1010
2 2 1345 0215 14 1 1010
2 2 1345 0220 01 0 1010
2 2 1345 0221 05 0 1010
2 2 1345 0222 01 1 1010
2 2 1345 0223 13 0 1010
2 2 1345 0224 10 1 1010
2 2 1345 0225 01 0 1010
2 2 1345 0230 12 1 1010
2 2 1345 0231 05 1 1010
2 2 1345 0232 02 0 1010
2 2 1345 0233 02 1 1010
2 2 1345 0234 12 0 1010
2 2 1345 0235 13 1 1010
2 2 1345 0240 03 0 1010
2 2 1345 0241 01 1 1010
2 2 1345 0242 15 1 1010
2 2 1345 0243 01 1 1010
2 2 1345 0244 13 0 1010
2 2 1345 0245 02 1 1010
2 2 1345 0250 03 0 1010
2 2 1345 0251 10 0 1010
2 2 1345 0252 15 0 1010
2 2 1345 0253 15 0 1010
2 2 1345 0254 05 0 1010
2 2 1345 0255 04 1 1010
2 2 1345 0300 10 1 1010
2 2 1345 0301 13 1 1010
2 2 1345 0302 10 0 1010
2 2 1345 0303 02 0 1010
2 2 1345 0304 03 1 1010
2 2 1345 0305 14 1 1010
2 2 1345 0310 12 1 1010
2 2 1345 0311 10 0 1010
2 2 1345 0312 02 0 1010
2 2 1345 0313 11 1 1010
2 2 1345 0314 03 0 1010
2 2 1345 0315 05 0 1010
2 2 1345 0320 14 1 1010
2 2 1345 0321 11 1 1010
2 2 1345 0322 02 0 1010
2 2 1345 0323 10 0 1010
2 2 1345 0324 13 1 1010
2 2 1345 0325 00 1 1010
2 2 1345 0330 12 1 1010
2 2 1345 0331 01 0 1010
2 2 1345 0332 00 1 1010
2 2 1345 0333 03 1 1010
2 2 1345 0334 03 0 1010
2 2 1345 0335 12 0 1010
2 2 1345 0340 10 0 1010
2 2 1345 0341 02 1 1010
2 2 1345 0342 11 0 1010
2 2 1345 0343 12 0 1010
2 2 1345 0344 12 0 1010
2 2 1345 0345 12 0 1010
2 2 1345 0350 00 0 1010
2 2 1345 0351 01 0 1010
2 2 1345 0352 05 1 1010
2 2 1345 0353 03 1 1010
2 2 1345 0354 15 1 1010
2 2 1345 0355 02 1 1010
2 2 1345 0400 03 0 1010
2 2 1345 0401 01 0 1010
2 2 1345 0402 14 1 1010
2 2 1345 0403 14 0 1010
2 2 1345 0404 13 0 1010
2 2 1345 0405 10 1 1010
2 2 1345 0410 01 0 1010
2 2 1345 0411 10 1 1010
2 2 1345 0412 13 1 1010
2 2 1345 0413 04 0 1010
2 2 1345 0414 11 0 1010
2 2 1345 0415 03 1 1010
2 2 1345 0420 15 0 1010
2 2 1345 0421 02 0 1010
2 2 1345 0422 14 1 1010
2 2 1345 0423 01 0 1010
2 2 1345 0424 11 1 1010
2 2 1345 0425 10 1 1010
2 2 1345 0430 01 1 1010
2 2 1345 0431 12 0 1010
2 2 1345 0432 01 1 1010
2 2 1345 0433 00 0 1010
2 2 1345 0434 12 1 1010
2 2 1345 0435 02 1 1010
2 2 1345 0440 00 0 1010
2 2 1345 0441 03 1 1010
2 2 1345 0442 15 0 1010
2 2 1345 0443 15 1 1010
2 2 1345 0444 11 0 1010
2 2 1345 0445 03 0 1010
2 2 1345 0450 13 0 1010
2 2 1345 0451 01 1 1010
2 2 1345 0452 05 0 1010
2 2 1345 0453 14 0 1010
2 2 1345 0454 14 0 1010
2 2 1345 0455 01 0 1010
2 2 1345 0500 02 1 1010
2 2 1345 0501 02 0 1010
2 2 1345 0502 00 1 1010
2 2 1345 0503 01 1 1010
2 2 1345 0504 01 0 1010
2 2 1345 0505 05 1 1010
2 2 1345 0510 14 0 1010
2 2 1345 0511 10 1 1010
2 2 1345 0512 02 1 1010
2 2 1345 0513 14 0 1010
2 2 1345 0514 00 1 1010
2 2 1345 0515 01 0 1010
2 2 1345 0520 05 0 1010
2 2 1345 0521 03 1 1010
2 2 1345 0522 14 1 1010
2 2 1345 0523 00 0 1010
2 2 1345 0524 05 1 1010
2 2 1345 0525 01 1 1010
2 2 1345 0530 03 1 1010
2 2 1345 0531 01 1 1010
2 2 1345 0532 00 0 1010
2 2 1345 0533 01 0 1010
2 2 1345 0534 03 1 1010
2 2 1345 0535 03 0 1010
2 2 1345 0540 14 0 1010
2 2 1345 0541 14 0 1010
2 2 1345 0542 05 0 1010
2 2 1345 0543 01 0 1010
2 2 1345 0544 05 0 1010
2 2 1345 0545 13 1 1010
2 2 1345 0550 14 0 1010
2 2 1345 0551 14 0 1010
2 2 1345 0552 03 0 1010
2 2 1345 0553 01 1 1010
2 2 1345 0554 05 0 1010
2 2 1345 0555 00 1 1010
2 2 1345 1000 11 1 1010
2 2 1345 1001 04 1 1010
2 2 1345 1002 03 0 1010
2 2 1345 1003 05 1 1010
2 2 1345 1004 14 0 1010
2 2 1345 1005 10 1 1010
2 2 1345 1010 04 0 1010
2 2 1345 1011 14 0 1010
2 2 1345 1012 10 1 1010
2 2 1345 1013 05 1 1010
2 2 1345 1014 02 0 1010
2 2 1345 1015 04 1 1010
2 2 1345 1020 11 0 1010
2 2 1345 1021 14 0 1010
2 2 1345 1022 04 0 1010
2 2 1345 1023 02 1 1010
2 2 1345 1024 10 0 1010
2 2 1345 1025 05 0 1010
2 2 1345 1030 02 1 1010
2 2 1345 1031 01 0 1010
2 2 1345 1032 03 0 1010
2 2 1345 1033 10 1 1010
2 2 1345 1034 00 1 1010
2 2 1345 1035 12 0 1010
2 2 1345 1040 12 0 1010
2 2 1345 1041 13 1 1010
2 2 1345 1042 05 0 1010
2 2 1345 1043 03 0 1010
2 2 1345 1044 14 1 1010
2 2 1345 1045 03 0 1010
2 2 1345 1050 02 1 1010
2 2 1345 1051 11 0 1010
2 2 1345 1052 10 0 1010
2 2 1345 1053 01 0 1010
2 2 1345 1054 00 1 1010
2 2 1345 1055 01 1 1010
2 2 1345 1100 03 1 1010
2 2 1345 1101 10 0 1010
2 2 1345 1102 13 1 1010
2 2 1345 1103 04 0 1010
2 2 1345 1104 00 0 1010
2 2 1345 1105 10 1 1010
2 2 1345 1110 13 1 1010
2 2 1345 1111 04 0 1010
2 2 1345 1112 02 1 1010
2 2 1345 1113 01 0 1010
2 2 1345 1114 02 0 1010
2 2 1345 1115 11 0 1010
2 2 1345 1120 15 0 1010
2 2 1345 1121 10 1 1010
2 2 1345 1122 00 0 1010
2 2 1345 1123 02 1 1010
2 2 1345 1124 14 0 1010
2 2 1345 1125 11 0 1010
2 2 1345 1130 05 1 1010
2 2 1345 1131 14 0 1010
2 2 1345 1132 04 1 1010
2 2 1345 1133 13 0 1010
2 2 1345 1134 14 0 1010
2 2 1345 1135 04 1 1010
2 2 1345 1140 10 0 1010
2 2 1345 1141 04 1 1010
2 2 1345 1142 14 1 1010
2 2 1345 1143 12 1 1010
2 2 1345 1144 13 1 1010
2 2 1345 1145 11 0 1010
2 2 1345 1150 14 0 1010
2 2 1345 1151 03 0 1010
2 2 1345 1152 12 0 1010
2 2 1345 1153 13 1 1010
2 2 1345 1154 02 1 1010
2 2 1345 1155 13 0 1010
2 2 1345 1200 13 0 1010
2 2 1345 1201 11 0 1010
2 2 1345 1202 10 1 1010
2 2 1345 1203 04 1 1010
2 2 1345 1204 05 1 1010
2 2 1345 1205 11 1 1010
2 2 1345 1210 14 0 1010
2 2 1345 1211 14 1 1010
2 2 1345 1212 01 0 1010
2 2 1345 1213 13 0 1010
2 2 1345 1214 02 1 1010
2 2 1345 1215 03 0 1010
2 2 1345 1220 14 0 1010
2 2 1345 1221 00 0 1010
2 2 1345 1222 11 1 1010
2 2 1345 1223 04 0 1010
2 2 1345 1224 12 0 1010
2 2 1345 1225 12 0 1010
2 2 1345 1230 00 0 1010
2 2 1345 1231 13 1 1010
2 2 1345 1232 03 1 1010
2 2 1345 1233 00 1 1010
2 2 1345 1234 11 0 1010
2 2 1345 1235 00 0 1010
2 2 1345 1240 11 0 1010
2 2 1345 1241 03 0 1010
2 2 1345 1242 02 0 1010
2 2 1345 1243 15 1 1010
2 2 1345 1244 13 0 1010
2 2 1345 1245 12 1 1010
2 2 1345 1250 10 0 1010
2 2 1345 1251 03 1 1010
2 2 1345 1252 14 0 1010
2 2 1345 1253 04 1 1010
2 2 1345 1254 12 1 1010
2 2 1345 1255 03 0 1010
2 2 1345 1300 15 0 1010
2 2 1345 1301 14 1 1010
2 2 1345 1302 00 0 1010
2 2 1345 1303 13 0 1010
2 2 1345 1304 13 1 1010
2 2 1345 1305 02 0 1010
2 2 1345 1310 13 0 1010
2 2 1345 1311 02 1 1010
2 2 1345 1312 05 0 1010
2 2 1345 1313 10 0 1010
2 2 1345 1314 11 0 1010
2 2 1345 1315 00 0 1010
2 2 1345 1320 13 1 1010
2 2 1345 1321 04 1 1010
2 2 1345 1322 12 0 1010
2 2 1345 1323 00 0 1010
2 2 1345 1324 13 0 1010
2 2 1345 1325 04 0 1010
2 2 1345 1330 15 0 1010
2 2 1345 1331 05 1 1010
2 2 1345 1332 05 0 1010
2 2 1345 1333 00 0 1010
2 2 1345 1334 01 1 1010
2 2 1345 1335 13 1 1010
2 2 1345 1340 00 1 1010
2 2 1345 1341 01 0 1010
2 2 1345 1342 10 1 1010
2 2 1345 1343 12 1 1010
2 2 1345 1344 13 0 1010
2 2 1345 1345 05 1 1010
2 2 1345 1350 12 0 1010
2 2 1345 1351 01 1 1010
2 2 1345 1352 13 1 1010
2 2 1345 1353 02 0 1010
2 2 1345 1354 15 0 1010
2 2 1345 1355 02 1 1010
2 2 1345 1400 00 0 1010
2 2 1345 1401 02 1 1010
2 2 1345 1402 04 0 1010
2 2 1345 1403 01 1 1010
2 2 1345 1404 11 1 1010
2 2 1345 1405 02 1 1010
2 2 1345 1410 05 1 1010
2 2 1345 1411 14 1 1010
2 2 1345 1412 01 0 1010
2 2 1345 1413 04 1 1010
2 2 1345 1414 15 0 1010
2 2 1345 1415 10 1 1010
2 2 1345 1420 15 0 1010
2 2 1345 1421 11 1 1010
2 2 1345 1422 15 1 1010
2 2 1345 1423 12 0 1010
2 2 1345 1424 05 0 1010
2 2 1345 1425 05 0 1010
2 2 1345 1430 12 0 1010
2 2 1345 1431 14 1 1010
2 2 1345 1432 00 1 1010
2 2 1345 1433 01 0 1010
2 2 1345 1434 15 0 1010
2 2 1345 1435 03 1 1010
2 2 1345 1440 15 0 1010
2 2 1345 1441 04 1 1010
2 2 1345 1442 04 1 1010
2 2 1345 1443 03 0 1010
2 2 1345 1444 03 1 1010
2 2 1345 1445 14 0 1010
2 2 1345 1450 13 1 1010
2 2 1345 1451 13 1 1010
2 2 1345 1452 02 0 1010
2 2 1345 1453 14 1 1010
2 2 1345 1454 03 0 1010
2 2 1345 1455 00 1 1010
2 2 1345 1500 14 1 1010
2 2 1345 1501 15 0 1010
2 2 1345 1502 04 1 1010
2 2 1345 1503 05 0 1010
2 2 1345 1504 05 0 1010
2 2 1345 1505 01 0 1010
2 2 1345 1510 01 0 1010
2 2 1345 1511 15 0 1010
2 2 1345 1512 02 1 1010
2 2 1345 1513 04 1 1010
2 2 1345 1514 10 1 1010
2 2 1345 1515 15 1 1010
2 2 1345 1520 14 1 1010
2 2 1345 1521 10 0 1010
2 2 1345 1522 14 1 1010
2 2 1345 1523 12 0 1010
2 2 1345 1524 01 1 1010
2 2 1345 1525 15 1 1010
2 2 1345 1530 12 0 1010
2 2 1345 1531 11 0 1010
2 2 1345 1532 05 1 1010
2 2 1345 1533 02 0 1010
2 2 1345 1534 00 1 1010
2 2 1345 1535 12 0 1010
2 2 1345 1540 00 1 1010
2 2 1345 1541 05 0 1010
2 2 1345 1542 15 0 1010
2 2 1345 1543 14 0 1010
2 2 1345 1544 02 1 1010
2 2 1345 1545 15 0 1010
2 2 1345 1550 13 1 1010
2 2 1345 1551 15 1 1010
2 2 1345 1552 11 1 1010
2 2 1345 1553 11 1 1010
2 2 1345 1554 01 0 1010
2 2 1345 1555 11 0 1010
2 2 1345 2000 02 1 1010
2 2 1345 2001 03 0 1010
2 2 1345 2002 11 1 1010
2 2 1345 2003 04 0 1010
2 2 1345 2004 00 0 1010
2 2 1345 2005 11 1 1010
2 2 1345 2010 02 1 1010
2 2 1345 2011 03 0 1010
2 2 1345 2012 02 0 1010
2 2 1345 2013 12 0 1010
2 2 1345 2014 02 0 1010
2 2 1345 2015 12 1 1010
2 2 1345 2020 14 1 1010
2 2 1345 2021 03 0 1010
2 2 1345 2022 02 0 1010
2 2 1345 2023 12 0 1010
2 2 1345 2024 13 1 1010
2 2 1345 2025 05 0 1010
2 2 1345 2030 01 0 1010
2 2 1345 2031 04 1 1010
2 2 1345 2032 14 1 1010
2 2 1345 2033 15 1 1010
2 2 1345 2034 02 0 1010
2 2 1345 2035 15 1 1010
2 2 1345 2040 01 1 1010
2 2 1345 2041 13 0 1010
2 2 1345 2042 12 0 1010
2 2 1345 2043 01 0 1010
2 2 1345 2044 03 0 1010
2 2 1345 2045 13 1 1010
2 2 1345 2050 12 0 1010
2 2 1345 2051 05 0 1010
2 2 1345 2052 02 0 1010
2 2 1345 2053 10 0 1010
2 2 1345 2054 03 0 1010
2 2 1345 2055 13 1 1010
2 2 1345 2100 01 0 1010
2 2 1345 2101 04 0 1010
2 2 1345 2102 10 0 1010
2 2 1345 2103 02 0 1010
2 2 1345 2104 01 1 1010
2 2 1345 2105 15 1 1010
2 2 1345 2110 13 0 1010
2 2 1345 2111 01 0 1010
2 2 1345 2112 10 0 1010
2 2 1345 2113 15 0 1010
2 2 1345 2114 05 1 1010
2 2 1345 2115 04 0 1010
2 2 1345 2120 02 1 1010
2 2 1345 2121 10 1 1010
2 2 1345 2122 05 0 1010
2 2 1345 2123 01 0 1010
2 2 1345 2124 10 1 1010
2 2 1345 2125 11 1 1010
2 2 1345 2130 03 1 1010
2 2 1345 2131 13 1 1010
2 2 1345 2132 12 1 1010
2 2 1345 2133 14 0 1010
2 2 1345 2134 11 0 1010
2 2 1345 2135 11 0 1010
2 2 1345 2140 05 1 1010
2 2 1345 2141 11 1 1010
2 2 1345 2142 15 0 1010
2 2 1345 2143 13 0 1010
2 2 1345 2144 03 0 1010
2 2 1345 2145 04 0 1010
2 2 1345 2150 00 1 1010
2 2 1345 2151 04 1 1010
2 2 1345 2152 00 0 1010
2 2 1345 2153 00 0 1010
2 2 1345 2154 05 0 1010
2 2 1345 2155 10 0 1010
2 2 1345 2200 00 0 1010
2 2 1345 2201 04 1 1010
2 2 1345 2202 15 1 1010
2 2 1345 2203 04 1 1010
2 2 1345 2204 12 0 1010
2 2 1345 2205 11 1 1010
2 2 1345 2210 03 1 1010
2 2 1345 2211 03 1 1010
2 2 1345 2212 13 0 1010
2 2 1345 2213 15 1 1010
2 2 1345 2214 04 1 1010
2 2 1345 2215 13 0 1010
2 2 1345 2220 05 1 1010
2 2 1345 2221 11 1 1010
2 2 1345 2222 03 0 1010
2 2 1345 2223 01 0 1010
2 2 1345 2224 13 1 1010
2 2 1345 2225 04 1 1010
2 2 1345 2230 01 1 1010
2 2 1345 2231 11 0 1010
2 2 1345 2232 04 1 1010
2 2 1345 2233 13 1 1010
2 2 1345 2234 14 0 1010
2 2 1345 2235 02 0 1010
2 2 1345 2240 05 1 1010
2 2 1345 2241 05 0 1010
2 2 1345 2242 05 1 1010
2 2 1345 2243 04 0 1010
2 2 1345 2244 00 1 1010
2 2 1345 2245 15 0 1010
2 2 1345 2250 10 1 1010
2 2 1345 2251 03 1 1010
2 2 1345 2252 02 1 1010
2 2 1345 2253 01 1 1010
2 2 1345 2254 04 0 1010
2 2 1345 2255 15 0 1010
2 2 1345 2300 11 1 1010
2 2 1345 2301 14 1 1010
2 2 1345 2302 03 1 1010
2 2 1345 2303 15 0 1010
2 2 1345 2304 05 1 1010
2 2 1345 2305 03 0 1010
2 2 1345 2310 00 1 1010
2 2 1345 2311 05 0 1010
2 2 1345 2312 02 1 1010
2 2 1345 2313 03 0 1010
2 2 1345 2314 01 0 1010
2 2 1345 2315 04 0 1010
2 2 1345 2320 13 0 1010
2 2 1345 2321 00 0 1010
2 2 1345 2322 04 0 1010
2 2 1345 2323 12 0 1010
2 2 1345 2324 02 1 1010
2 2 1345 2325 02 1 1010
2 2 1345 2330 13 0 1010
2 2 1345 2331 10 1 1010
2 2 1345 2332 10 0 1010
2 2 1345 2333 15 0 1010
2 2 1345 2334 03 1 1010
2 2 1345 2335 00 1 1010
2 2 1345 2340 10 1 1010
2 2 1345 2341 13 1 1010
2 2 1345 2342 01 0 1010
2 2 1345 2343 03 1 1010
2 2 1345 2344 10 1 1010
2 2 1345 2345 04 1 1010
2 2 1345 2350 12 1 1010
2 2 1345 2351 12 0 1010
2 2 1345 2352 05 0 1010
2 2 1345 2353 11 1 1010
2 2 1345 2354 10 1 1010
2 2 1345 2355 13 1 1010
2 2 1345 2400 04 0 1010
2 2 1345 2401 10 0 1010
2 2 1345 2402 04 0 1010
2 2 1345 2403 03 0 1010
2 2 1345 2404 10 0 1010
2 2 1345 2405 11 0 1010
2 2 1345 2410 13 0 1010
2 2 1345 2411 01 0 1010
2 2 1345 2412 14 0 1010
2 2 1345 2413 04 0 1010
2 2 1345 2414 15 1 1010
2 2 1345 2415 11 1 1010
2 2 1345 2420 11 1 1010
2 2 1345 2421 14 1 1010
2 2 1345 2422 02 1 1010
2 2 1345 2423 11 1 1010
2 2 1345 2424 12 0 1010
2 2 1345 2425 12 0 1010
2 2 1345 2430 10 1 1010
2 2 1345 2431 02 1 1010
2 2 1345 2432 00 1 1010
2 2 1345 2433 12 1 1010
2 2 1345 2434 00 1 1010
2 2 1345 2435 00 0 1010
2 2 1345 2440 11 0 1010
2 2 1345 2441 02 1 1010
2 2 1345 2442 13 1 1010
2 2 1345 2443 02 0 1010
2 2 1345 2444 02 0 1010
2 2 1345 2445 14 0 1010
2 2 1345 2450 15 1 1010
2 2 1345 2451 14 0 1010
2 2 1345 2452 14 1 1010
2 2 1345 2453 04 0 1010
2 2 1345 2454 12 1 1010
2 2 1345 2455 11 1 1010
2 2 1345 2500 01 1 1010
2 2 1345 2501 03 0 1010
2 2 1345 2502 04 1 1010
2 2 1345 2503 00 1 1010
2 2 1345 2504 01 1 1010
2 2 1345 2505 05 0 1010
2 2 1345 2510 03 0 1010
2 2 1345 2511 12 1 1010
2 2 1345 2512 01 1 1010
2 2 1345 2513 15 1 1010
2 2 1345 2514 04 1 1010
2 2 1345 2515 14 1 1010
2 2 1345 2520 14 1 1010
2 2 1345 2521 10 0 1010
2 2 1345 2522 12 1 1010
2 2 1345 2523 01 1 1010
2 2 1345 2524 03 1 1010
2 2 1345 2525 14 1 1010
2 2 1345 2530 13 0 1010
2 2 1345 2531 02 1 1010
2 2 1345 2532 15 0 1010
2 2 1345 2533 05 1 1010
2 2 1345 2534 01 1 1010
2 2 1345 2535 14 1 1010
2 2 1345 2540 04 0 1010
2 2 1345 2541 01 0 1010
2 2 1345 2542 02 0 1010
2 2 1345 2543 04 0 1010
2 2 1345 2544 05 1 1010
2 2 1345 2545 00 1 1010
2 2 1345 2550 15 0 1010
2 2 1345 2551 12 0 1010
2 2 1345 2552 11 1 1010
2 2 1345 2553 10 0 1010
2 2 1345 2554 01 0 1010
2 2 1345 2555 12 0 1010
2 2 1345 3000 10 1 1010
2 2 1345 3001 11 1 1010
2 2 1345 3002 00 1 1010
2 2 1345 3003 14 0 1010
2 2 1345 3004 12 0 1010
2 2 1345 3005 00 0 1010
2 2 1345 3010 00 1 1010
2 2 1345 3011 01 1 1010
2 2 1345 3012 10 0 1010
2 2 1345 3013 15 0 1010
2 2 1345 3014 00 1 1010
2 2 1345 3015 00 1 1010
2 2 1345 3020 04 0 1010
2 2 1345 3021 12 1 1010
2 2 1345 3022 11 1 1010
2 2 1345 3023 10 1 1010
2 2 1345 3024 12 0 1010
2 2 1345 3025 01 0 1010
2 2 1345 3030 15 0 1010
2 2 1345 3031 12 1 1010
2 2 1345 3032 01 0 1010
2 2 1345 3033 04 0 1010
2 2 1345 3034 03 0 1010
2 2 1345 3035 04 1 1010
2 2 1345 3040 01 1 1010
2 2 1345 3041 12 1 1010
2 2 1345 3042 14 1 1010
2 2 1345 3043 00 0 1010
2 2 1345 3044 12 1 1010
2 2 1345 3045 00 1 1010
2 2 1345 3050 12 1 1010
2 2 1345 3051 05 1 1010
2 2 1345 3052 13 1 1010
2 2 1345 3053 10 1 1010
2 2 1345 3054 14 1 1010
2 2 1345 3055 01 1 1010
2 2 1345 3100 02 1 1010
2 2 1345 3101 04 0 1010
2 2 1345 3102 00 0 1010
2 2 1345 3103 15 1 1010
2 2 1345 3104 15 0 1010
2 2 1345 3105 11 0 1010
2 2 1345 3110 03 1 1010
2 2 1345 3111 00 1 1010
2 2 1345 3112 01 0 1010
2 2 1345 3113 13 1 1010
2 2 1345 3114 02 1 1010
2 2 1345 3115 12 1 1010
2 2 1345 3120 05 0 1010
2 2 1345 3121 05 0 1010
2 2 1345 3122 13 1 1010
2 2 1345 3123 12 0 1010
2 2 1345 3124 11 0 1010
2 2 1345 3125 02 0 1010
2 2 1345 3130 14 1 1010
2 2 1345 3131 15 0 1010
2 2 1345 3132 02 0 1010
2 2 1345 3133 04 0 1010
2 2 1345 3134 13 1 1010
2 2 1345 3135 10 1 1010
2 2 1345 3140 05 0 1010
2 2 1345 3141 01 0 1010
2 2 1345 3142 11 1 1010
2 2 1345 3143 11 0 1010
2 2 1345 3144 02 1 1010
2 2 1345 3145 14 1 1010
2 2 1345 3150 10 0 1010
2 2 1345 3151 04 0 1010
2 2 1345 3152 02 1 1010
2 2 1345 3153 03 0 1010
2 2 1345 3154 04 1 1010
2 2 1345 3155 12 0 1010
2 2 1345 3200 01 1 1010
2 2 1345 3201 00 1 1010
2 2 1345 3202 14 0 1010
2 2 1345 3203 00 1 1010
2 2 1345 3204 15 1 1010
2 2 1345 3205 14 0 1010
2 2 1345 3210 05 1 1010
2 2 1345 3211 15 0 1010
2 2 1345 3212 11 0 1010
2 2 1345 3213 02 0 1010
2 2 1345 3214 00 1 1010
2 2 1345 3215 10 1 1010
2 2 1345 3220 13 0 1010
2 2 1345 3221 01 1 1010
2 2 1345 3222 13 0 1010
2 2 1345 3223 10 0 1010
2 2 1345 3224 12 0 1010
2 2 1345 3225 14 1 1010
2 2 1345 3230 14 0 1010
2 2 1345 3231 13 1 1010
2 2 1345 3232 10 1 1010
2 2 1345 3233 14 0 1010
2 2 1345 3234 12 1 1010
2 2 1345 3235 11 0 1010
2 2 1345 3240 02 1 1010
2 2 1345 3241 05 0 1010
2 2 1345 3242 05 1 1010
2 2 1345 3243 00 0 1010
2 2 1345 3244 12 0 1010
2 2 1345 3245 04 1 1010
2 2 1345 3250 03 1 1010
2 2 1345 3251 00 0 1010
2 2 1345 3252 04 0 1010
2 2 1345 3253 12 1 1010
2 2 1345 3254 00 0 1010
2 2 1345 3255 01 0 1010
2 2 1345 3300 00 0 1010
2 2 1345 3301 01 1 1010
2 2 1345 3302 01 1 1010
2 2 1345 3303 00 0 1010
2 2 1345 3304 14 0 1010
2 2 1345 3305 00 0 1010
2 2 1345 3310 15 1 1010
2 2 1345 3311 14 0 1010
2 2 1345 3312 03 0 1010
2 2 1345 3313 01 0 1010
2 2 1345 3314 00 1 1010
2 2 1345 3315 14 0 1010
2 2 1345 3320 14 0 1010
2 2 1345 3321 05 0 1010
2 2 1345 3322 14 0 1010
2 2 1345 3323 12 1 1010
2 2 1345 3324 14 1 1010
2 2 1345 3325 00 1 1010
2 2 1345 3330 11 1 1010
2 2 1345 3331 15 0 1010
2 2 1345 3332 00 1 1010
2 2 1345 3333 03 0 1010
2 2 1345 3334 15 0 1010
2 2 1345 3335 12 0 1010
2 2 1345 3340 04 1 1010
2 2 1345 3341 03 1 1010
2 2 1345 3342 03 0 1010
2 2 1345 3343 03 1 1010
2 2 1345 3344 12 0 1010
2 2 1345 3345 00 1 1010
2 2 1345 3350 15 0 1010
2 2 1345 3351 13 0 1010
2 2 1345 3352 12 1 1010
2 2 1345 3353 05 0 1010
2 2 1345 3354 01 1 1010
2 2 1345 3355 15 0 1010
2 2 1345 3400 02 0 1010
2 2 1345 3401 15 0 1010
2 2 1345 3402 13 0 1010
2 2 1345 3403 10 1 1010
2 2 1345 3404 01 1 1010
2 2 1345 3405 13 1 1010
2 2 1345 3410 04 1 1010
2 2 1345 3411 15 0 1010
2 2 1345 3412 03 1 1010
2 2 1345 3413 15 0 1010
2 2 1345 3414 00 1 1010
2 2 1345 3415 05 0 1010
2 2 1345 3420 11 1 1010
2 2 1345 3421 10 1 1010
2 2 1345 3422 03 0 1010
2 2 1345 3423 10 0 1010
2 2 1345 3424 00 1 1010
2 2 1345 3425 02 0 1010
2 2 1345 3430 04 1 1010
2 2 1345 3431 00 0 1010
2 2 1345 3432 05 0 1010
2 2 1345 3433 15 1 1010
2 2 1345 3434 15 1 1010
2 2 1345 3435 14 1 1010
2 2 1345 3440 15 0 1010
2 2 1345 3441 00 0 1010
2 2 1345 3442 15 0 1010
2 2 1345 3443 14 1 1010
2 2 1345 3444 15 1 1010
2 2 1345 3445 14 0 1010
2 2 1345 3450 02 0 1010
2 2 1345 3451 15 1 1010
2 2 1345 3452 10 1 1010
2 2 1345 3453 14 0 1010
2 2 1345 3454 01 0 1010
2 2 1345 3455 01 0 1010
2 2 1345 3500 04 1 1010
2 2 1345 3501 11 0 1010
2 2 1345 3502 10 1 1010
2 2 1345 3503 03 0 1010
2 2 1345 3504 15 0 1010
2 2 1345 3505 01 1 1010
2 2 1345 3510 15 0 1010
2 2 1345 3511 10 1 1010
2 2 1345 3512 13 0 1010
2 2 1345 3513 03 1 1010
2 2 1345 3514 12 0 1010
2 2 1345 3515 13 1 1010
2 2 1345 3520 14 1 1010
2 2 1345 3521 14 0 1010
2 2 1345 3522 04 1 1010
2 2 1345 3523 10 1 1010
2 2 1345 3524 10 1 1010
2 2 1345 3525 11 1 1010
2 2 1345 3530 13 1 1010
2 2 1345 3531 10 1 1010
2 2 1345 3532 12 0 1010
2 2 1345 3533 11 1 1010
2 2 1345 3534 04 0 1010
2 2 1345 3535 01 0 1010
2 2 1345 3540 14 0 1010
2 2 1345 3541 04 1 1010
2 2 1345 3542 15 1 1010
2 2 1345 3543 13 1 1010
2 2 1345 3544 10 1 1010
2 2 1345 3545 11 0 1010
2 2 1345 3550 12 0 1010
2 2 1345 3551 05 0 1010
2 2 1345 3552 05 1 1010
2 2 1345 3553 10 0 1010
2 2 1345 3554 14 1 1010
2 2 1345 3555 01 0 1010
2 2 1345 4000 01 0 1010
2 2 1345 4001 14 0 1010
2 2 1345 4002 12 1 1010
2 2 1345 4003 15 0 1010
2 2 1345 4004 11 0 1010
2 2 1345 4005 12 1 1010
2 2 1345 4010 15 1 1010
2 2 1345 4011 03 1 1010
2 2 1345 4012 13 1 1010
2 2 1345 4013 05 1 1010
2 2 1345 4014 00 0 1010
2 2 1345 4015 10 0 1010
2 2 1345 4020 10 0 1010
2 2 1345 4021 15 1 1010
2 2 1345 4022 02 0 1010
2 2 1345 4023 04 0 1010
2 2 1345 4024 13 0 1010
2 2 1345 4025 04 1 1010
2 2 1345 4030 13 0 1010
2 2 1345 4031 00 0 1010
2 2 1345 4032 03 0 1010
2 2 1345 4033 05 1 1010
2 2 1345 4034 14 0 1010
2 2 1345 4035 00 0 1010
2 2 1345 4040 11 1 1010
2 2 1345 4041 10 0 1010
2 2 1345 4042 00 1 1010
2 2 1345 4043 13 1 1010
2 2 1345 4044 00 1 1010
2 2 1345 4045 01 1 1010
2 2 1345 4050 12 1 1010
2 2 1345 4051 11 0 1010
2 2 1345 4052 05 1 1010
2 2 1345 4053 04 0 1010
2 2 1345 4054 12 0 1010
2 2 1345 4055 04 1 1010
2 2 1345 4100 12 1 1010
2 2 1345 4101 10 1 1010
2 2 1345 4102 01 0 1010
2 2 1345 4103 00 1 1010
2 2 1345 4104 03 1 1010
2 2 1345 4105 11 1 1010
2 2 1345 4110 01 0 1010
2 2 1345 4111 11 0 1010
2 2 1345 4112 03 1 1010
2 2 1345 4113 01 0 1010
2 2 1345 4114 05 1 1010
2 2 1345 4115 14 0 1010
2 2 1345 4120 11 0 1010
2 2 1345 4121 14 0 1010
2 2 1345 4122 15 0 1010
2 2 1345 4123 02 1 1010
2 2 1345 4124 10 1 1010
2 2 1345 4125 02 1 1010
2 2 1345 4130 04 0 1010
2 2 1345 4131 10 0 1010
2 2 1345 4132 00 0 1010
2 2 1345 4133 14 1 1010
2 2 1345 4134 14 0 1010
2 2 1345 4135 15 0 1010
2 2 1345 4140 01 1 1010
2 2 1345 4141 05 1 1010
2 2 1345 4142 00 1 1010
2 2 1345 4143 02 1 1010
2 2 1345 4144 12 0 1010
2 2 1345 4145 02 1 1010
2 2 1345 4150 02 0 1010
2 2 1345 4151 10 0 1010
2 2 1345 4152 12 1 1010
2 2 1345 4153 12 0 1010
2 2 1345 4154 05 0 1010
2 2 1345 4155 15 0 1010
2 2 1345 4200 15 1 1010
2 2 1345 4201 11 1 1010
2 2 1345 4202 03 1 1010
2 2 1345 4203 04 1 1010
2 2 1345 4204 00 0 1010
2 2 1345 4205 02 1 1010
2 2 1345 4210 10 1 1010
2 2 1345 4211 05 0 1010
2 2 1345 4212 03 0 1010
2 2 1345 4213 12 1 1010
2 2 1345 4214 00 0 1010
2 2 1345 4215 04 1 1010
2 2 1345 4220 10 0 1010
2 2 1345 4221 15 0 1010
2 2 1345 4222 14 0 1010
2 2 1345 4223 11 0 1010
2 2 1345 4224 02 0 1010
2 2 1345 4225 03 1 1010
2 2 1345 4230 12 1 1010
2 2 1345 4231 02 1 1010
2 2 1345 4232 12 0 1010
2 2 1345 4233 15 0 1010
2 2 1345 4234 03 1 1010
2 2 1345 4235 01 0 1010
2 2 1345 4240 03 1 1010
2 2 1345 4241 13 0 1010
2 2 1345 4242 12 0 1010
2 2 1345 4243 12 1 1010
2 2 1345 4244 13 0 1010
2 2 1345 4245 11 0 1010
2 2 1345 4250 01 0 1010
2 2 1345 4251 13 1 1010
2 2 1345 4252 11 1 1010
2 2 1345 4253 01 0 1010
2 2 1345 4254 11 0 1010
2 2 1345 4255 11 1 1010
2 2 1345 4300 00 1 1010
2 2 1345 4301 14 1 1010
2 2 1345 4302 13 0 1010
2 2 1345 4303 14 1 1010
2 2 1345 4304 00 0 1010
2 2 1345 4305 01 1 1010
2 2 1345 4310 12 1 1010
2 2 1345 4311 11 0 1010
2 2 1345 4312 04 1 1010
2 2 1345 4313 00 0 1010
2 2 1345 4314 05 0 1010
2 2 1345 4315 10 0 1010
2 2 1345 4320 12 0 1010
2 2 1345 4321 14 0 1010
2 2 1345 4322 11 0 1010
2 2 1345 4323 05 1 1010
2 2 1345 4324 10 0 1010
2 2 1345 4325 13 0 1010
2 2 1345 4330 05 1 1010
2 2 1345 4331 03 1 1010
2 2 1345 4332 04 0 1010
2 2 1345 4333 03 0 1010
2 2 1345 4334 03 1 1010
2 2 1345 4335 12 0 1010
2 2 1345 4340 04 1 1010
2 2 1345 4341 12 0 1010
2 2 1345 4342 11 0 1010
2 2 1345 4343 03 0 1010
2 2 1345 4344 04 0 1010
2 2 1345 4345 01 1 1010
2 2 1345 4350 10 0 1010
2 2 1345 4351 12 0 1010
2 2 1345 4352 14 0 1010
2 2 1345 4353 00 0 1010
2 2 1345 4354 13 1 1010
2 2 1345 4355 14 1 1010
2 2 1345 4400 15 0 1010
2 2 1345 4401 03 0 1010
2 2 1345 4402 13 0 1010
2 2 1345 4403 01 0 1010
2 2 1345 4404 11 0 1010
2 2 1345 4405 05 1 1010
2 2 1345 4410 12 1 1010
2 2 1345 4411 04 0 1010
2 2 1345 4412 03 0 1010
2 2 1345 4413 02 1 1010
2 2 1345 4414 13 1 1010
2 2 1345 4415 01 0 1010
2 2 1345 4420 01 1 1010
2 2 1345 4421 01 0 1010
2 2 1345 4422 10 0 1010
2 2 1345 4423 14 1 1010
2 2 1345 4424 15 1 1010
2 2 1345 4425 02 1 1010
2 2 1345 4430 00 0 1010
2 2 1345 4431 12 1 1010
2 2 1345 4432 11 0 1010
2 2 1345 4433 00 1 1010
2 2 1345 4434 04 1 1010
2 2 1345 4435 11 0 1010
2 2 1345 4440 00 0 1010
2 2 1345 4441 05 1 1010
2 2 1345 4442 13 1 1010
2 2 1345 4443 02 0 1010
2 2 1345 4444 01 1 1010
2 2 1345 4445 14 1 1010
2 2 1345 4450 01 1 1010
2 2 1345 4451 01 0 1010
2 2 1345 4452 15 0 1010
2 2 1345 4453 00 0 1010
2 2 1345 4454 10 0 1010
2 2 1345 4455 05 1 1010
2 2 1345 4500 02 0 1010
2 2 1345 4501 00 1 1010
2 2 1345 4502 04 0 1010
2 2 1345 4503 04 1 1010
2 2 1345 4504 11 1 1010
2 2 1345 4505 14 1 1010
2 2 1345 4510 13 0 1010
2 2 1345 4511 13 1 1010
2 2 1345 4512 13 0 1010
2 2 1345 4513 10 0 1010
2 2 1345 4514 00 1 1010
2 2 1345 4515 15 0 1010
2 2 1345 4520 04 1 1010
2 2 1345 4521 15 1 1010
2 2 1345 4522 15 1 1010
2 2 1345 4523 02 0 1010
2 2 1345 4524 14 0 1010
2 2 1345 4525 14 0 1010
2 2 1345 4530 13 0 1010
2 2 1345 4531 01 1 1010
2 2 1345 4532 04 0 1010
2 2 1345 4533 02 1 1010
2 2 1345 4534 00 1 1010
2 2 1345 4535 13 0 1010
2 2 1345 4540 05 0 1010
2 2 1345 4541 11 0 1010
2 2 1345 4542 03 1 1010
2 2 1345 4543 14 0 1010
2 2 1345 4544 03 0 1010
2 2 1345 4545 01 1 1010
2 2 1345 4550 01 0 1010
2 2 1345 4551 05 0 1010
2 2 1345 4552 05 0 1010
2 2 1345 4553 00 0 1010
2 2 1345 4554 02 0 1010
2 2 1345 4555 10 1 1010
2 2 1345 5000 05 0 1010
2 2 1345 5001 11 0 1010
2 2 1345 5002 02 1 1010
2 2 1345 5003 13 0 1010
2 2 1345 5004 02 0 1010
2 2 1345 5005 14 1 1010
2 2 1345 5010 10 0 1010
2 2 1345 5011 03 0 1010
2 2 1345 5012 14 1 1010
2 2 1345 5013 14 1 1010
2 2 1345 5014 03 0 1010
2 2 1345 5015 04 1 1010
2 2 1345 5020 01 1 1010
2 2 1345 5021 12 1 1010
2 2 1345 5022 01 0 1010
2 2 1345 5023 14 1 1010
2 2 1345 5024 14 1 1010
2 2 1345 5025 13 1 1010
2 2 1345 5030 03 0 1010
2 2 1345 5031 11 1 1010
2 2 1345 5032 03 0 1010
2 2 1345 5033 04 0 1010
2 2 1345 5034 05 0 1010
2 2 1345 5035 13 1 1010
2 2 1345 5040 15 1 1010
2 2 1345 5041 12 0 1010
2 2 1345 5042 05 1 1010
2 2 1345 5043 01 1 1010
2 2 1345 5044 04 1 1010
2 2 1345 5045 14 0 1010
2 2 1345 5050 13 1 1010
2 2 1345 5051 15 1 1010
2 2 1345 5052 14 1 1010
2 2 1345 5053 03 1 1010
2 2 1345 5054 12 0 1010
2 2 1345 5055 05 1 1010
2 2 1345 5100 14 1 1010
2 2 1345 5101 01 0 1010
2 2 1345 5102 02 0 1010
2 2 1345 5103 05 0 1010
2 2 1345 5104 12 0 1010
2 2 1345 5105 10 0 1010
2 2 1345 5110 04 1 1010
2 2 1345 5111 11 0 1010
2 2 1345 5112 12 1 1010
2 2 1345 5113 05 0 1010
2 2 1345 5114 11 1 1010
2 2 1345 5115 01 0 1010
2 2 1345 5120 02 0 1010
2 2 1345 5121 11 1 1010
2 2 1345 5122 01 0 1010
2 2 1345 5123 11 0 1010
2 2 1345 5124 13 1 1010
2 2 1345 5125 14 0 1010
2 2 1345 5130 10 0 1010
2 2 1345 5131 14 1 1010
2 2 1345 5132 14 1 1010
2 2 1345 5133 05 1 1010
2 2 1345 5134 05 0 1010
2 2 1345 5135 02 0 1010
2 2 1345 5140 01 1 1010
2 2 1345 5141 11 0 1010
2 2 1345 5142 12 0 1010
2 2 1345 5143 01 1 1010
2 2 1345 5144 04 1 1010
2 2 1345 5145 05 0 1010
2 2 1345 5150 05 1 1010
2 2 1345 5151 11 1 1010
2 2 1345 5152 15 0 1010
2 2 1345 5153 15 0 1010
2 2 1345 5154 10 1 1010
2 2 1345 5155 03 1 1010
2 2 1345 5200 13 0 1010
2 2 1345 5201 14 1 1010
2 2 1345 5202 01 0 1010
2 2 1345 5203 14 1 1010
2 2 1345 5204 14 0 1010
2 2 1345 5205 10 1 1010
2 2 1345 5210 05 1 1010
2 2 1345 5211 15 1 1010
2 2 1345 5212 10 0 1010
2 2 1345 5213 00 0 1010
2 2 1345 5214 01 0 1010
2 2 1345 5215 12 1 1010
2 2 1345 5220 01 1 1010
2 2 1345 5221 13 0 1010
2 2 1345 5222 12 0 1010
2 2 1345 5223 05 0 1010
2 2 1345 5224 04 0 1010
2 2 1345 5225 12 1 1010
2 2 1345 5230 03 1 1010
2 2 1345 5231 13 0 1010
2 2 1345 5232 11 1 1010
2 2 1345 5233 13 0 1010
2 2 1345 5234 01 0 1010
2 2 1345 5235 00 1 1010
2 2 1345 5240 01 1 1010
2 2 1345 5241 01 0 1010
2 2 1345 5242 01 0 1010
2 2 1345 5243 03 0 1010
2 2 1345 5244 13 0 1010
2 2 1345 5245 01 1 1010
2 2 1345 5250 14 0 1010
2 2 1345 5251 12 0 1010
2 2 1345 5252 13 1 1010
2 2 1345 5253 11 0 1010
2 2 1345 5254 13 0 1010
2 2 1345 5255 10 1 1010
2 2 1345 5300 14 1 1010
2 2 1345 5301 10 0 1010
2 2 1345 5302 02 1 1010
2 2 1345 5303 13 1 1010
2 2 1345 5304 15 0 1010
2 2 1345 5305 15 0 1010
2 2 1345 5310 05 0 1010
2 2 1345 5311 10 0 1010
2 2 1345 5312 05 1 1010
2 2 1345 5313 01 1 1010
2 2 1345 5314 10 0 1010
2 2 1345 5315 02 0 1010
2 2 1345 5320 01 0 1010
2 2 1345 5321 14 1 1010
2 2 1345 5322 00 0 1010
2 2 1345 5323 10 0 1010
2 2 1345 5324 14 1 1010
2 2 1345 5325 01 0 1010
2 2 1345 5330 01 1 1010
2 2 1345 5331 11 1 1010
2 2 1345 5332 13 0 1010
2 2 1345 5333 12 1 1010
2 2 1345 5334 15 0 1010
2 2 1345 5335 12 0 1010
2 2 1345 5340 12 0 1010
2 2 1345 5341 00 0 1010
2 2 1345 5342 13 0 1010
2 2 1345 5343 11 1 1010
2 2 1345 5344 00 1 1010
2 2 1345 5345 13 1 1010
2 2 1345 5350 11 0 1010
2 2 1345 5351 04 0 1010
2 2 1345 5352 03 0 1010
2 2 1345 5353 04 0 1010
2 2 1345 5354 01 0 1010
2 2 1345 5355 10 1 1010
2 2 1345 5400 03 0 1010
2 2 1345 5401 14 1 1010
2 2 1345 5402 13 1 1010
2 2 1345 5403 02 0 1010
2 2 1345 5404 12 0 1010
2 2 1345 5405 15 0 1010
2 2 1345 5410 00 1 1010
2 2 1345 5411 04 0 1010
2 2 1345 5412 05 0 1010
2 2 1345 5413 03 1 1010
2 2 1345 5414 13 0 1010
2 2 1345 5415 10 1 1010
2 2 1345 5420 03 0 1010
2 2 1345 5421 11 1 1010
2 2 1345 5422 04 1 1010
2 2 1345 5423 15 1 1010
2 2 1345 5424 01 1 1010
2 2 1345 5425 10 1 1010
2 2 1345 5430 13 0 1010
2 2 1345 5431 10 1 1010
2 2 1345 5432 11 1 1010
2 2 1345 5433 14 0 1010
2 2 1345 5434 11 0 1010
2 2 1345 5435 14 0 1010
2 2 1345 5440 02 0 1010
2 2 1345 5441 01 1 1010
2 2 1345 5442 05 0 1010
2 2 1345 5443 04 0 1010
2 2 1345 5444 11 0 1010
2 2 1345 5445 15 1 1010
2 2 1345 5450 15 0 1010
2 2 1345 5451 00 1 1010
2 2 1345 5452 12 1 1010
2 2 1345 5453 00 0 1010
2 2 1345 5454 01 0 1010
2 2 1345 5455 11 1 1010
2 2 1345 5500 02 0 1010
2 2 1345 5501 04 1 1010
2 2 1345 5502 03 1 1010
2 2 1345 5503 12 0 1010
2 2 1345 5504 05 0 1010
2 2 1345 5505 04 1 1010
2 2 1345 5510 14 1 1010
2 2 1345 5511 05 0 1010
2 2 1345 5512 01 0 1010
2 2 1345 5513 02 1 1010
2 2 1345 5514 13 1 1010
2 2 1345 5515 04 0 1010
2 2 1345 5520 01 1 1010
2 2 1345 5521 10 0 1010
2 2 1345 5522 13 1 1010
2 2 1345 5523 15 0 1010
2 2 1345 5524 15 0 1010
2 2 1345 5525 13 0 1010
2 2 1345 5530 03 1 1010
2 2 1345 5531 02 1 1010
2 2 1345 5532 01 0 1010
2 2 1345 5533 15 0 1010
2 2 1345 5534 11 1 1010
2 2 1345 5535 05 0 1010
2 2 1345 5540 01 0 1010
2 2 1345 5541 00 0 1010
2 2 1345 5542 02 1 1010
2 2 1345 5543 01 0 1010
2 2 1345 5544 04 0 1010
2 2 1345 5545 04 0 1010
2 2 1345 5550 10 0 1010
2 2 1345 5551 14 1 1010
2 2 1345 5552 12 1 1010
2 2 1345 5553 00 1 1010
2 2 1345 5554 13 0 1010
2 2 1345 5555 00 0 1010
7 5 44241103502433322503353200322320420 24440335414540132340511502333432434 121142 0 10432432010143221403142032034113240
7 5 05010253301320523542150304002051313 43445010112415423112150100121105253 104430 6 20413143021204301432043123024112430
7 5 50255504433044011402052220055145325 53252031421534235314205101120133340 253420 1 43021032140143230124142032130432104
7 5 42332212334050415153545533523113450 52204212034411340540335151221211255 312405 2 43210032141304240231031242304112430
7 5 01055042345323135134100404210534221 22553434543535521231342123420000230 100440 4 42301024312130412403034210214301423
7 5 42135123203521242243400042504112015 45030150123213133433224023553345535 050315 3 14320412031340241230403122013414320
7 5 01104204130051510021450350522433300 03533104423033100422021035014330244 232525 6 04132142033021424103314022310440321
7 5 34300044410243330402453135100301213 15150113102540435223410224533140140 121033 0 40321123044023112403312041240323014
7 5 14312003053105303511513153045440514 41031100334305453414031435041004244 303244 0 03412402132413032410413200132404312
7 5 52551352354541414053224255152254431 20224252452403310115530340440421011 033231 4 24013034212413013240124304210340132
7 5 55135332002112531442354454355213142 40551441011111104542525423353035511 430520 4 23140014322301410423324010412341023
7 5 11450132021241111121201413225222013 11201240544520505123013352343031102 230411 3 14320403210431202413103420413220431
7 5 20525233004235050122432145054035220 35044434554053203340151004345402355 050501 0 21340012342034114320042132403123041
7 5 01224115354020011452212404104005433 02151430153315144504152055120054223 003304 5 01243130243201404213123044123013204
7 5 22120033304222341023540004513200412 20525313534003051505511325353440125 333221 0 02431304124031214023041232034140123
7 5 15202440122120420223354510311455231 51455115552455010303005305531232225 210021 3 01234120433241014203403120214342031
7 5 53100522021104044120125313501524331 30144033524205051245454530445433002 101222 0 02143013424012312430302410324141032
7 5 24512104402151500203403502554010111 34012111140213011311405112120213502 110132 5 43012321403421030124241303401214320
7 5 50152511210551235030354342333344530 44025322420321055451440514055251530 032530 5 32410103244120321043241030324140123
7 5 43513425153533013134540221021044203 24313201055440231341355314405513002 302102 1 01243314024021302341234014231043201
7 5 03530113040303354032250111514435552 02235225430203245135223233302331524 140034 5 43021213040312430412134023012401243
7 5 53105344140120133143004251205155110 15310022341223152253132024011112241 310505 0 12340034123214020431102341423032014
7 5 40210344550435321021412024201042455 31405204113151530012522044540210301 022100 3 43201214300314224031320410342103421
7 5 25440140404255514413234354240242355 52311321242240354331334255424333254 120403 6 40132103423204141203324013124020413
7 5 15555542130333522421514230215534404 34115250435100512434524322435345142 424430 4 20431043123124024013021432410334120
7 5 00255405305125343222142144030114204 55041443001503521554011344115240041 432405 0 31024302142403130421230413041203142
7 5 21501200105204315301221024045332240 40151105111121510351435311411035505 121201 6 32410320412301431240342101204303142
7 5 51255212355220344045033502401113003 12112352044153104020412135504230041 403001 0 03124134203012412034213401342014203
7 5 55121554214310402554225255012323530 32153503323120421044334205323244204 040541 5 03124140323420112043140321032434120
7 5 05010333305140520021213552015425115 11423220145415041121325445541154020 131000 6 14032402311032401324013423140230142
7 5 35152523410340332524530354532045332 25034404503431154415032443400334423 113322 4 01324314204213023041130244123034210
7 5 35053141135115524054151343331115243 30234330400242014350320344014154433 413004 0 42301014320234120341341203140220314
7 5 20541325425535112503004425114330453 53431550050342425553432431142134215 104233 0 14302042134301224031134204032130421
7 5 24105300344121034410404405355210345 13511321505201250130420333301413212 124210 3 34021432014032132140423100341213420
7 5 20205345204350455500510500240205543 12153220511015035414021320501002454 421123 2 12304124303204132041413201230431204
7 5 31415410302223113031050051401414525 54215541425314455341412305455544420 410322 0 41023042133102412430140321243013420
7 5 24033042011335120045034235211142430 25551543212023313443151224002134254 410221 0 43120032410214314032201433120424310
7 5 42344205305235225412330355143254212 10350343451450051042042510152234311 222311 2 24013130421240321340143204320112034
7 5 00345243205220053312331332530133015 13425103555301010542315334010401121 340531 2 10243201344013223014043214301223401
7 5 01053202355323025411135523332110424 40200212023413453531550452143520400 112041 2 23041320140124321034130244123024310
7 5 03423245543234344551254212112330154 20013015153305550303231221031443131 043502 5 14023201434123003412401322340114320
7 5 24051244501233041001130430105203152 52410240455331330512121001403024014 014514 0 24310123040341224103104231032432140
7 5 01551205350320034453434004303244421 42541112423420535510241441245115415 041242 6 34210430120312403124321044203114302
7 5 35552104042303041343425313014321223 54211212250233554514321402540045222 142105 1 04231102340213434012140233042131402
7 5 42401435140431540555530411050411125 04401402253053143040542121424201110 323543 3 34201143024132030421024313210410324
7 5 43521041532151343424354224115513405 22050225201545203303535200452311405 324500 1 13204104324102304123134201432042130
7 5 32323541213442431121252250400240423 03350240332352533301430154434431020 241330 6 32401320413120412034012431402334120
7 5 50401005115322313123520013035433135 05254420451234050123550035132205500 231442 6 14302230141234003142014320412303142
7 5 43021040215504313054324502242010533 44344200305355354430030445055010355 020505 5 03421024133214020143421304102314032
7 5 15513502310441231422555323031442003 42113554125303104535444402155455153 201031 3 03124430214012324130431200213430214
7 5 44101531152405411501021033233452132 04444442021001310051130522313013445 451305 6 03214340214301221340230142301414032
7 5 44023100103031501535011333445113012 30553144220300125130101355153320111 432522 2 30421024132310434012134023012412043
7 5 21215513523042124045443314010115305 50150022150011334052424015344254310 013430 5 42130321041320423410203144031234120
7 5 25451345055203542122114102544530304 23532504555251551143554514544132215 343223 6 04321413204213013420310244203141230
7 5 55125431002525252215531425511115021 25004013521221320441300400132050523 344412 5 23410201343021440231103242034121304
7 5 02542334130515451522303025234210053 34144234432032510355523042403544025 342231 4 40213032141430243201124032013402413
7 5 01045521131520535135005452452011020 22542423310500244105411352534452032 431335 3 42103134202301442103403120413230124
7 5 43111502500035551530353530304220001 12121233142503554230315303131251304 032132 0 31042124302340114302234104130230412
7 5 32512403401524232511214520242040535 32420531435025032435543124111433022 402120 3 41032234011204323104104230234114320
7 5 21124245235421454400422210355454130 25040153303345031112051041555535023 121215 3 21403431021403242013024313402112043
7 5 31210230433543550551051204431014053 00430541422120525542055100410413255 420043 4 02413431021034230421203143240123104
7 5 00445310135451010352220035504422351 02551012024402411245344034545432103 402132 2 30241023143124034012213044013224130
7 5 02525411453544242324124125203321450 25124433305424444013545250302015452 250005 5 24031243102134002314340214021330124
7 5 15023512453233011113502315413210422 13140151123515352115015140424253243 121204 6 23401321044302103421210433402131420
7 5 15421043304015325122050314225420321 32141011330522325001302150125221504 130114 1 20431213043024113042241031240324130
7 5 45535411202352244144033212501204424 03151535344543440034120313414155532 343401 6 30142403120324104213301242103424310
7 5 43114443053532404245110043013052451 52541350350110015543505344341033004 233521 5 32014320141342002314123401032423401
7 5 44242021514110301240404545114451115 13541115253543210031053050442315323 111044 3 02134320141203414302012434031202431
7 5 44332441554541253345350221543304413 53523105012303234541244540051320214 130500 0 43012321404230141032210343142012043
7 5 55514312211011220224310210410332351 30110105030145413153143223201453500 413202 6 30421102341203442301021343410223410
7 5 34550103121154124150241012042533231 53000515245142013443555332504542203 112534 5 42130410323241014230413020142334120
7 5 01520313431515021510420440500352022 43055300141033123024000442051325040 210403 5 34210412300214332104120430231412340
7 5 23210535303313141421021310313413201 35254040323405203204121141253504033 130533 6 02341410231042303241023140341231204
7 5 52104121222025404404535251033404555 15421101255335242044301015120102105 123444 4 12403213040124330421421304231034021
7 5 23413503502155003441530231205130351 50222534241403324040340544245505411 343511 0 21034142031423014203042130214314032
7 5 14431201332255120114040444202325102 42340505141351442541542411310301050 021410 1 42013102340123402134204311204331420
7 5 45204155315002141230203324344551011 25425322354013243253243231443410544 243535 3 01243103422410324031023144130224031
7 5 11242154310515144432131055150432520 15243035131251252322302535403101235 330013 3 31204243104201314032120433102443021
7 5 41335220330331005525135215020504451 00330101153314033412434515305051100 451404 3 40231410320413243021102431340234120
7 5 14232435551024041053110434502511520 04302254225550431013444311100332414 300004 4 23104043123104240213402312301413042
7 5 35233450153231324513111101343104232 41454122233221310222230322113141140 133225 2 23140104320432134012210343012443102
7 5 11400423541222001345232424100432150 31233122501011443153323535544503145 404111 0 41302243102403112034304211403224031
7 5 20242120513205000331121442134114552 25123555234410525341312334555352150 134025 0 03421321404312010324430120413241230
7 5 40505314012155350134354000243313453 34202132145101403542510424131555310 400114 6 40231401232341031240230144230102431
7 5 23134302031135011055042440042153041 45233233210540413401103212432023142 340202 5 42013403214302130421013423104241032
7 5 13125425322103330013254323554232434 12504044040432301232213203215113003 022505 4 12430102434231031204032410314210432
7 5 02144103322212224322335134230523303 23315333330055050431344242440123431 334303 3 02314134024302123410421304132010234
7 5 04015334010220115232103240324250434 32154314145312105511414113420155121 054532 4 02413314021430203412023144312012304
7 5 43302151154144033042320310220254244 34143503552412415542251041143253014 000012 6 34210130423021424310124300312430421
7 5 41524013020134215544342523451235530 21551350422430302135022242021150503 002041 5 12340123043024101342342104301221043
7 5 41433025142430501434434542350255522 44232103044151330120150422314543454 222221 2 31042403212410342301213400341212403
7 5 55451234003311534402205032241152504 40101320204502302003403034130241333 304402 2 12043231401342014320213404123042130
7 5 05553455510531133152305012314522331 05444403540130335344122414505245243 303040 3 42103204130423123140143204310202431
7 5 52553021552245134215451023414131412 12430310133441133222111020251012220 410311 6 32104143022041331024310421420310423
7 5 03313504352243342003122232155252113 45224232515143540013013155011055105 411142 6 30421401322134034021321402134042301
7 5 32242411505541533425142204150420123 41505510502514014450534303221510145 452321 6 14230401233124030142023140231402134
7 5 24245054434454250003420054320530423 22533105041455530003201052021144134 440300 1 02431403211032410324342014023124310
7 5 04242443420454455312551550420522501 51015540052411045034050242003414205 410503 3 04321123043120414230034120312421034
7 5 10205425331412453115520434120032453 45352350520554505433151344053504342 224502 4 03214201343214020341431201320423410
7 5 11010005450143544431243540422335254 05412533003422351210041505120051020 232324 1 20413042132041320314012341032431420
7 5 13104344101540235353001130343330250 04203153144252231444004024134530445 011024 2 31024034213120423410041324213002431
7 5 01010502243024255041444454440240123 14521315235115013012152521310221144 440122 2 21430324012143013402432102403143210
7 5 54040250244125115520251314254041432 51105035003154332255051452345140552 321312 6 04231204130243103241132404130240312
7 5 35144510443453244315554110400540245 53352524043303154020431525315022524 231133 2 43210310240412303241423101342020314
7 5 02131001454144412031341531143253523 00222031455230424210253011432432250 104321 5 23140123041203423014041320412340123
7 5 41301530304030511253003402104112453 41314133044225524235122403053535413 032041 5 30412203413140230412413201420304132
7 5 25540024335513445550343323455123043 03502403022301000205454323444102211 432434 6 01324014231204330241321040342123410
7 5 03451054222305203033244253405013024 13021432132222013245053532154230021 414131 2 23410031424102340123403122034110243
7 5 03454034122243334412433011514233311 05540251132425220104355424422215545 211545 1 03421132401423010342403122341042310
7 5 31531051410043545123244331110020412 24222253253451522345420230050421453 142512 0 13240023410123434012124032301434210
7 5 15043520540144004552245121443225343 14522535414410511423124103335332152 242444 4 21340041320143220143314024210313024
7 5 04501550552054413120430034355241301 40145414003154243304333453332320541 210504 2 02413214300321420341132403124043120
7 5 01453313430022452241534535331514152 33303013015240444334124041522500122 322112 6 20413240313041234201032141340202431
7 5 14404444214353340042205414014141150 52011340440125115504320130402412204 201243 0 23401431200213413240240313042110243
7 5 24342323212415005440054052421354242 51231052403032541200130500211120415 210102 1 43201102343241031402430214201314320
7 5 51225151220025552544253331550514115 54140140515444311534450100540305530 424413 6 32401304124201343012430120123403421
7 5 15153055431523034143103311435135551 13013303502544554421231532334542235 253145 5 24031324102014321304301241230410432
7 5 43120125225344542523353512131105054 54451121113424334054020023411131130 241505 6 10432104232310414230304211023403412
7 5 53403055223133033434131045055515554 20534445142324153021203331421205513 402323 1 23401103240312430412403210432110432
7 5 10204311541004040015242514000415011 50152222025144421205221041321252002 134342 2 23104214303204143210301423042142013
7 5 42534251144455304554402235313435355 43052014534355124515332045432153013 412434 5 32410320413240110423401234013242031
7 5 04223340135215412153110054532205140 51114322453214153452544505444310222 142513 2 31420320412431042130402133102440312
7 5 25450425554542052425350341344244421 25341515311543024020243033140331105 013313 3 01243021343204123140021343021412430
7 5 11241125340442505230350451212200531 05052353444230350201122452112110240 420443 4 14023314202341034120301423042130241
7 5 30323241350534124052102233341222214 45204411553134212204053434525333542 044305 3 10423230142013420314021431340203124
7 5 02545011225545321330051045141431321 31304514344051041550440350412011030 453222 3 02413104232304104213014233410220314
7 5 23140442334124425435043410324112153 03545305110402002354145121143124002 230442 5 14302013244031242031432103120432140
7 5 12500005032421442000412413523302053 32205014512054300121231103141230145 334504 2 21340134204321032014023141430242310
5 7 10415042515412444235410335031400231 24333130101255524451213330425402224 245315 3 52160432063541125406365340125312406
5 7 40432045125121201014411240101555325 12032433131211053301512035051530245 434134 4 40251632065314652301465432010564123
5 7 43241555554423402443553440224234534 04301245210105134512053510510032434 622225 0 65341203410256035162423165400563214
5 7 00032220402543044101445034154233433 44034053524303305435252543144132051 133444 0 63125041546320236140552014635642310
5 7 22421113154521523244301254204141241 34542232235251504244003142333412303 611205 2 20643511320564532416032104560216543
5 7 15030324232420525441042340115243331 51443524321030225402453421242113332 256150 1 20463155241063601243512405366253041
5 7 04022032122455535313015055501354153 12515224011435421355504104235131522 025255 1 43150626543201514302625310640165243
5 7 02430210030432243030450050254143025 00033203054423143503214201001105001 514361 3 10325641635240256304102541632561340
5 7 04211025215532414044245450515130301 45513313253313422005535115141101444 505160 2 30261542601354631540230415622453610
5 7 44125105014201333454452333222153331 15455301533005514424304252351542340 630560 1 43061522456301502341665421035432106
5 7 11135512013502422320000223412004254 52200350115404351412443113541342110 355223 3 21650434106253641205305162435031624
5 7 13355440255212420001143234445502055 54140225210450124050022300110515531 643320 2 46512306143520036251464201356230415
5 7 51150332101444521211031104541244220 22041405135515321421241335010331033 526242 0 24061533014562504632154160321640352
5 7 43444020355135504431143025151012410 40422050411415244423534134011155333 303001 3 54306212046315241305603562142106435
5 7 00405553222034234401325331150425203 21242114554255422333434451115314155 103213 0 06423154521306645031262035145423106
5 7 32342353330054400340335110252414224 04532023121132445052212511412014032 116510 0 60453121264053023516461045236451203
5 7 04344431020333022105425153221251012 41434354113340353043444030541144513 206034 3 23041562503416465301252603141056243
5 7 30430521303010325332240302512044504 35151223303115052135305105002522042 556404 3 56342103465102045612312304650315246
5 7 05550414442321124213301524445205433 15152315043043342340100153052001221 510533 2 03546121460253045213601624533615420
5 7 21232500111550200324232135151032044 41435213231554031503511354253310103 300360 1 63120540163425136425065321045632041
5 7 10201334045551202403414233355454011 05115553501353344334415540201531415 146120 4 15402366435102612405304516233152640
5 7 45444003511415521111415314300241250 51543133352112401342035144312150115 156520 2 23614054136250624015306245311450362
5 7 05255230120234454123315545335253314 04032124432011215542110134423542211 020150 3 13246504213056306152430654122546301
5 7 15555230032215130113552130215451012 20254522041052041133355214450501232 643424 2 01543626324105521460306532146420315
5 7 15020221041511204544411230012553335 00144554351203032242312041415030222 654040 3 36502140534126326410513204655410623
5 7 33314044253005335214203513142500453 32124555214541414205555410213132131 300431 4 52634101243506234610562354011253460
5 7 30513410325540414545530030432033332 53251011544304302354254212225443255 436114 3 14065230152364165420313562040456321
5 7 24450151303032222031112152253112124 12105511013545123041151213233155412 514440 0 60245135420613410362524056312456103
5 7 03011135005512132452213043344342351 01055054534540204145201455555133421 256042 2 56341023645102120453665213406213450
5 7 15221255414001412432452152211230320 01423303400435545153133533030440510 556332 3 30642516201435204153614350622536140
5 7 14455352053232341322225230131231331 14021010522321452513152303054054423 002231 3 41023562451306203456145216303061254
5 7 52305351023141353442143443153115424 41155315102323111021451551355330313 344301 3 14503625201436432165002165344210635
5 7 30555443321344232030532104110551550 14033014112152112130155012253353520 102102 4 10365240623154263105445306125301462
5 7 31543205210341044134220054451503353 03041024042235015521310350420324341 301325 3 20465315420163465130256032410316245
5 7 04453253525253322241310451112022222 53054503523253404532022400124551344 215034 3 64302515420136512346023615406341520
5 7 01151331552232142045530220340511424 53420355441353324040052352001023104 641032 4 24365105162403516304243061526312450
5 7 13033335200125323343343013502044454 55031131335143444445052543231253301 200225 1 45021633510462524601350436210612354
5 7 41243100304030124020415225013144223 12214145415310120222230510242411510 520203 3 36504212361405103462541635200561324
5 7 05020022205552525314145155433433351 24351103304134131525312104104024241 633200 0 42015365246103165234002134652413065
5 7 31032143440514434043542034244020225 04522402531431004040220250122501520 050231 1 63521405436201043526126043152041536
5 7 12224452234540324114403152325530210 32145212211444013440123154320310340 535120 4 63012546402315415260312435065623401
5 7 40035033215511043353322424330154531 01052035330025324300200250250031034 045404 4 13246053150624546103245013622406315
5 7 42542111453043005335012115425550003 01100425200034524150111111120404542 610211 4 51320640563241643105210235644653021
5 7 20013121531350154515002223512012200 42415105310532522303304100202301351 402555 3 41506321365024042631562045135206314
5 7 10325141144055525454014015542143242 50514154451253102524443254213112333 350550 2 32516041254630021436554120630362145
5 7 21353130511453215240515211352154450 21110541100210201331102130053110055 333430 4 31205460462153201346523056415241306
5 7 34434304330320452244010233103251544 03041215011015515213552141523010135 015534 1 26451304052136403216512436502314506
5 7 24124330021513242443331513315523330 43143315133114142153131344212351532 011004 2 20631541365240136250432614055123406
5 7 52334445034401034443214422555211133 20102304205434322451151455224301355 046255 4 06425130613524156234016302455310246
5 7 55345512025435502034001005352002105 05343114224342433510530142501225002 055064 2 32651404635201530624113560244361520
5 7 03155110445454404442131055400021013 22133521410154213102450053354431143 422301 4 60154233162054235401620345611453062
5 7 42531101100345555320003123210235544 20045330542202314012320050223000544 654121 4 36125401543062315640225406312410536
5 7 00551130414100355105302153114531555 02550034334245250123412502435404333 232032 3 43526100453621360451250623413421560
5 7 10035435525544245020010452522310220 43041534555540302541403233205000443 542235 0 14620354251036312546045310263254061
5 7 31105205014412543440200114434445230 11155424431152330223545151150025550 424444 0 26510344526031063542131504266024153
5 7 41404323444241400512033205333011022 00112244143421102151144152415114142 335524 1 23014565346102051426336541205316402
5 7 11545252015344455553324233331143102 21432455203052021124445155205332550 256103 0 52304161450263203461512345060351246
5 7 15012051524545104124021021043525103 35304323452250045421054321300032103 026561 2 62301453041256164253015462304620531
5 7 25522255410412243340215425252331415 12301151404113022232245350251312332 331064 0 05241634162305235610463024513541206
5 7 31301301514523141255550351031344301 10243051353044250240545024510240215 520330 2 64052136402315301546212053645620143
5 7 53234320333452541340134532500521412 52422120214230203253052340453354031 345431 4 04513622051463520163423640514536201
5 7 20015035533413553015301141524055030 44125240023225511334424453134120342 012102 3 41302650542361430621512604354012635
5 7 05422504004205240050045115455500255 14040200105213442012310453231353003 306542 1 12405364156023612350431625400624513
5 7 52154105014511250345303155510102543 33023252524123153100404145341324031 025363 2 61045321354026123054616325406410532
5 7 53502423234032501032311430420233552 45421514151034020505310212452310334 320262 0 63521406524013102563402531466401253
5 7 04315411501104414213313315253301345 55350533332134513314312041432244544 002151 3 16423505346012241560356240315301624
5 7 41540015002243124401025431054055125 14441535050354454330023015404024100 152405 4 63540212563104124356005234164210536
5 7 55112242245400241010214421401245154 45515323314542244034421253403424433 234550 2 10653423215604056132456043125234610
5 7 02025532214440554002420331135001422 32203540053304301321534013251003104 056441 0 23054613406251034526136520413245016
5 7 01500320213011000301052402113211544 41224552254325544311023211453341201 503102 0 43612502465310235146034162054623501
5 7 22101302353033503524030200120440522 30003302354235415325542035403254202 242002 2 05346125614320153240620135646312045
5 7 13550024323014344535402250502535442 52421451445253451030244025140155221 633142 4 25630146432150653410226153400261345
5 7 54432453233455345545442044333513103 21553211330014132503541304433003000 012112 2 20614536305241504162301342562640135
5 7 32040552105442043105521510450423125 51505450331552023143314431544025204 620531 2 64210531025346026514303256416250314
5 7 01344413534343245031144350502044534 21241323055151324313555154112214404 611204 2 30265142315604021463561543200632415
5 7 44212112242520313531302413401335302 43320000110243315155554524500530252 321315 3 10463521056342423510652603412345610
5 7 45155253545024353524335341533312534 15310345014432415514131035430234535 110260 4 46325105032416016452310325640165234
5 7 51244050040340314443415201550244023 01151224341244124542341552212314421 225145 1 26103451245306356401205432162163504
5 7 22443533210513310255245333303251050 41005032553155140400010215105400025 446045 3 24360152563401203154643106250542361
5 7 43003140420233214032215533021333512 50213543221531334003403100304512403 601010 0 10634524230651013624534120565164302
5 7 01352132551521514404243024112131034 55342220012444211135443034123325434 343510 0 61520434561320645031214250366143205
5 7 52135315032543552335401134510202000 00335432324050250500531025222503500 153134 3 14065326452013301625420563145026431
5 7 33244213234012033025423100012430232 43145501202555011322151145101513511 155514 2 16054324632015642310534512604653012
5 7 04323355415011355251214522433441125 03400401300023512032435421131452213 016262 0 52013645132406526031416240353521046
5 7 35435553025512403513551432410105432 33404322444300415021135224121012453 315115 3 31502463245160046251350126341305624
5 7 22345100200045202431434415454205104 11523532423530331050412524122215033 033225 4 15603246301542036452124350613041256
5 7 53502434335412230433021210455052013 50520552130355225242134343520324034 610133 2 52603410132546601425310263541065432
5 7 54141031112055214155051051521120522 21555450543352510413421035555224052 056505 4 34061524326150450613245360120361245
5 7 02153433244413251520411404134212541 34513321240310000242213341253052312 431411 1 21504362456310625410342031650413562
5 7 40443525213350515113415052150050353 22255511422303525042522135530353023 442031 3 36205141634520503421603561246105423
5 7 03454540025554241451433421355034422 40445003433233412532150213441411113 303132 4 64213506214503153204613465022605341
5 7 04344434122344543023251233240034114 31453503000144113532210535130451141 233103 3 12564301056423643052145601233510264
5 7 12100410445130222534324444102443343 11500154113125522023053131541303033 632055 0 21054366154320364201560213540361245
5 7 25000423251354154010541010230105034 51101342443041003144523425232254404 113401 0 36425105302146214306503126450213546
5 7 34233124312255430103153141430110155 54002541251515515104414223030533302 001515 0 64120350152634324650140531265346102
5 7 21154112335222015241533040533210441 53312412323230351435123510511422034 110020 2 10254633025146453612053621401654023
5 7 31535030244522001025050421404441552 20051234220012113522255253000013413 331500 2 21605346510342540321605631242054316
5 7 22454311254521304404004152144240301 35430253334413300230131032154032000 523411 1 54312063260154160423552401633045216
5 7 51145321314354000441002231320513125 42453434414243220352301140321001500 014213 4 56140321624350146025362413505612340
5 7 00554244212314050224204035454300440 53255520225540313130312445120443554 605262 2 26450311236504130465246053126530412
5 7 04132231033334503341151340045003114 01221310015114044134530251411135242 130503 4 20365141064532405612316523046342105
5 7 50501521313124022413143134305513525 15413523325403355122411042040003431 604543 3 62435102360154031465214025365302641
5 7 30052445422433040315324234155500131 42314505443302414542300452045402423 130462 0 40126350136245604531212564304302561
5 7 51015342352002140025300155015243432 51314351124324550215535141151014350 102145 0 56032144162305560432131624054153206
5 7 52002230215142520121542253325503344 01420542051540325515454152505011153 344031 2 12503644235610542360163425015164032
5 7 00244135100331110034552434203410523 32540135240552411043210001035455431 640153 1 13065420412563146025346250130342615
5 7 02354513012403244325522315233104112 42134400341304202140042134331130325 330053 4 16052344021653013562442105636541302
5 7 44144141053345223424013434211020020 12235030143405513353204405552052114 653465 1 23541605160324513046265140236105324
5 7 25535330340531302230142211222154154 10032330425150355043403224052321211 233260 3 43526103024651541302663401253264501
5 7 14343004203455501025554154503511305 23120031332313510315204225303440334 542015 0 50416232043165523460123541603021456
5 7 10305035402102340251500305314513442 40123441232341332215342030445413523 134301 3 56103240365241056321431206543502164
5 7 53424054221142455042142424444344100 33040400332400320343453211302005344 230464 4 61403524610325635401210542630413526
5 7 35503154231253312355410004411125135 55252342103403344021142552435555543 336143 1 46321053520461340256135210461543602
5 7 05525335342000000355404143315030440 14034123053004240410033103052241333 605422 3 52014636132540410235652634100215643
5 7 10335244223203102301123224231125102 54005531242401040430052425341441233 250013 2 41306525620341154360232015645462301
5 7 24440351142210311215254044542344212 03250032442325543103411555245432114 244113 3 13642501063542461530223016456514203
5 7 24422004523324104441121531542201101 14200013453025111131042131004230224 226524 0 01246530561432432510601425364502316
5 7 24555244300301510535353505145025151 32234255521504154115550143420550453 142043 2 26143502604153250614361254301435026
5 7 20310300230421331215131252444034424 00404100055243125515003310405231120 244040 3 41263053216405503246131562406310425
5 7 43304411354453354145311554510035153 52350043325030450130543032410503324 101163 0 36412501206453421563054026311035624
5 7 34115415343152350015232154104155442 00153015135422534253403055112155052 021212 2 52306414352601130526464215034015362
5 7 15303330404132501502051555101405203 50255241030021024222305141143445344 602100 3 04325614302165245630154210366342501
5 7 42303413305210310142223455105535444 42530314131433255153335011141410023 342354 0 46210532605134035641205461321426035
5 7 22042001541342335034144500045540444 51421131530520043150350325521400315 305464 3 35614200514362651342043201653154206
5 7 34503021355333233434324510555532332 40351322110454540445322142520525234 625422 3 41023562305461350126441350622316540
5 7 14025012514440305201104515512402502 33241555043251452005002201041320022 505363 0 15024636041235416520326530413415062
5 7 33343154040101402154513453522134552 31520120451405141512455513314511352 255021 0 12634051506234134265030154260421536
5 7 50523305131412124300454014341144245 21542140020034405104343531021243252 001001 1 15234063210546063125403145264320615`; }
  function evidenceLines() { return `0000 00 00 21 00 0 0 00 55 12 6
0000 00 00 52 00 0 0 00 55 12 6
0011 11 11 21 11 0 2 10 23 12 6
0011 11 11 52 11 0 2 10 23 12 6
0022 22 22 21 22 0 2 20 11 12 6
0022 22 22 52 22 0 2 20 00 12 6
0033 33 33 21 33 0 2 30 21 12 6
0033 33 33 52 33 0 2 30 25 12 6
0044 44 44 21 44 0 2 40 11 12 6
0044 44 44 52 44 0 2 40 33 12 6
0055 55 55 21 55 0 2 50 33 12 6
0055 55 55 52 55 0 2 50 00 12 6
0001 01 01 21 01 0 1 10 23 12 6
0001 01 01 52 01 0 1 10 23 12 6
0010 10 10 21 10 0 1 00 23 12 6
0012 12 12 52 12 0 2 20 45 12 6
0023 23 23 21 23 0 2 30 53 12 6
0023 23 23 52 23 0 2 30 51 12 6
0032 32 32 21 32 0 2 20 15 12 6
0034 34 34 52 34 0 2 40 14 12 6
0045 45 45 21 45 0 2 50 23 12 6
0045 45 45 52 45 0 2 50 50 12 6
0054 54 54 21 54 0 2 40 13 12 6
0050 50 50 52 50 0 1 00 10 12 6
0002 02 02 21 02 0 1 20 00 12 6
0002 02 02 52 02 0 1 20 00 12 6
0014 14 14 21 14 0 2 10 41 12 6
0013 13 13 52 13 0 2 10 02 12 6
0020 20 20 21 20 0 1 20 53 12 6
0024 24 24 52 24 0 2 20 51 12 6
0035 35 35 21 35 0 2 30 34 12 6
0035 35 35 52 35 0 2 30 30 12 6
0041 41 41 21 41 0 2 10 43 12 6
0040 40 40 52 40 0 1 00 42 12 6
0053 53 53 21 53 0 2 30 05 12 6
0051 51 51 52 51 0 2 10 05 12 6
0003 03 03 21 03 0 1 30 34 12 6
0003 03 03 52 03 0 1 30 30 12 6
0015 15 15 21 15 0 2 50 45 12 6
0014 14 14 52 14 0 2 40 45 12 6
0021 21 21 21 21 0 2 20 41 12 6
0025 25 25 52 25 0 2 20 40 12 6
0034 34 34 21 34 0 2 40 52 12 6
0030 30 30 52 30 0 1 00 41 12 6
0040 40 40 21 40 0 1 00 21 12 6
0041 41 41 52 41 0 2 10 52 12 6
0052 52 52 21 52 0 2 20 34 12 6
0052 52 52 52 52 0 2 20 03 12 6
0004 04 04 21 04 0 1 40 04 12 6
0004 04 04 52 04 0 1 40 04 12 6
0012 12 12 21 12 0 2 20 45 12 6
0015 15 15 52 15 0 2 50 45 12 6
0025 25 25 21 25 0 2 50 02 12 6
0020 20 20 52 20 0 1 00 02 12 6
0030 30 30 21 30 0 1 00 51 12 6
0031 31 31 52 31 0 2 10 42 12 6
0043 43 43 21 43 0 2 30 30 12 6
0042 42 42 52 42 0 2 20 20 12 6
0051 51 51 21 51 0 2 10 50 12 6
0053 53 53 52 53 0 2 30 54 12 6
0005 05 05 21 05 0 1 00 22 12 6
0005 05 05 52 05 0 1 00 22 12 6
0013 13 13 21 13 0 2 10 05 12 6
0010 10 10 52 10 0 1 10 21 12 6
0024 24 24 21 24 0 2 40 35 12 6
0021 21 21 52 21 0 2 10 35 12 6
0031 31 31 21 31 0 2 10 34 12 6
0032 32 32 52 32 0 2 20 30 12 6
0042 42 42 21 42 0 2 40 24 12 6
0043 43 43 52 43 0 2 40 54 12 6
0050 50 50 21 50 0 1 00 31 12 6
0054 54 54 52 54 0 2 40 05 12 6
1100 11 11 21 11 0 2 11 22 12 6
1100 11 11 52 11 0 2 11 55 12 6
1111 00 00 21 00 0 0 01 23 12 6
1111 22 22 52 22 0 0 21 45 12 6
1122 44 44 21 33 2 0 41 20 12 6
1122 33 33 52 33 0 2 31 51 12 6
1133 55 55 21 22 2 0 51 52 12 6
1133 44 44 52 44 0 2 41 41 12 6
1144 22 22 21 55 2 0 21 13 12 6
1144 55 55 52 55 0 2 51 34 12 6
1155 33 33 21 44 2 0 31 13 12 6
1155 00 00 52 00 0 2 01 10 12 6
1101 10 10 21 10 0 1 01 22 12 6
1101 12 12 52 12 0 1 21 55 12 6
1110 01 01 21 01 0 1 01 55 12 6
1112 23 23 52 23 0 1 21 51 12 6
1123 45 45 21 32 2 0 41 53 12 6
1123 34 34 52 34 0 2 31 40 12 6
1132 54 54 21 23 2 0 51 52 12 6
1134 45 45 52 45 0 2 41 40 12 6
1145 23 23 21 54 2 0 21 30 12 6
1145 50 50 52 50 0 2 51 04 12 6
1154 32 32 21 45 2 0 31 40 12 6
1150 01 01 52 01 0 2 01 13 12 6
1102 14 14 21 13 1 1 11 51 12 6
1102 13 13 52 13 0 2 11 52 12 6
1114 02 02 21 05 1 0 21 01 12 6
1113 24 24 52 24 0 1 41 23 12 6
1120 41 41 21 31 1 1 41 20 12 6
1124 35 35 52 35 0 2 31 51 12 6
1135 53 53 21 24 2 0 31 34 12 6
1135 40 40 52 40 0 2 01 03 12 6
1141 20 20 21 50 1 0 21 03 12 6
1140 51 51 52 51 0 2 51 14 12 6
1153 35 35 21 42 2 0 31 05 12 6
1151 02 02 52 02 0 1 01 21 12 6
1103 15 15 21 12 1 1 11 33 12 6
1103 14 14 52 14 0 2 11 00 12 6
1115 03 03 21 04 1 0 31 45 12 6
1114 25 25 52 25 0 1 51 34 12 6
1121 40 40 21 30 1 0 41 14 12 6
1125 30 30 52 30 0 2 31 13 12 6
1134 52 52 21 25 2 0 51 23 12 6
1130 41 41 52 41 0 2 41 20 12 6
1140 21 21 21 51 1 1 11 51 12 6
1141 52 52 52 52 0 1 21 42 12 6
1152 34 34 21 43 2 0 31 13 12 6
1152 03 03 52 03 0 2 01 10 12 6
1104 12 12 21 15 1 1 11 00 12 6
1104 15 15 52 15 0 2 11 22 12 6
1112 04 04 21 03 1 0 01 53 12 6
1115 20 20 52 20 0 1 21 54 12 6
1125 43 43 21 34 2 0 31 41 12 6
1120 31 31 52 31 0 2 11 35 12 6
1130 51 51 21 21 1 1 51 42 12 6
1131 42 42 52 42 0 1 41 05 12 6
1143 25 25 21 52 2 0 51 23 12 6
1142 53 53 52 53 0 2 31 54 12 6
1151 30 30 21 40 1 0 01 13 12 6
1153 04 04 52 04 0 2 41 21 12 6
1105 13 13 21 14 1 1 11 21 12 6
1105 10 10 52 10 0 2 11 22 12 6
1113 05 05 21 02 1 0 51 40 12 6
1110 21 21 52 21 0 1 11 00 12 6
1124 42 42 21 35 2 0 41 00 12 6
1121 32 32 52 32 0 1 31 44 12 6
1131 50 50 21 20 1 0 01 52 12 6
1132 43 43 52 43 0 2 31 41 12 6
1142 24 24 21 53 2 0 41 51 12 6
1143 54 54 52 54 0 2 41 42 12 6
1150 31 31 21 41 1 1 11 24 12 6
1154 05 05 52 05 0 2 51 54 12 6
2200 22 22 21 22 0 2 22 22 12 6
2200 22 22 52 22 0 2 22 22 12 6
2211 33 33 21 44 2 0 32 13 12 6
2211 33 33 52 33 0 2 32 13 12 6
2222 00 00 21 00 0 0 02 41 12 6
2222 44 44 52 44 0 0 42 35 12 6
2233 11 11 21 55 2 0 12 40 12 6
2233 55 55 52 55 0 2 52 14 12 6
2244 55 55 21 11 2 0 52 01 12 6
2244 00 00 52 00 0 2 02 13 12 6
2255 44 44 21 33 2 0 42 31 12 6
2255 11 11 52 11 0 2 12 32 12 6
2201 23 23 21 24 1 1 32 00 12 6
2201 23 23 52 23 0 2 32 44 12 6
2210 32 32 21 42 1 1 22 12 12 6
2212 34 34 52 34 0 1 42 14 12 6
2223 01 01 21 05 1 0 12 53 12 6
2223 45 45 52 45 0 1 52 02 12 6
2232 10 10 21 50 1 0 02 12 12 6
2234 50 50 52 50 0 2 02 52 12 6
2245 54 54 21 13 2 0 52 51 12 6
2245 01 01 52 01 0 2 02 04 12 6
2254 45 45 21 31 2 0 52 50 12 6
2250 12 12 52 12 0 2 22 05 12 6
2202 20 20 21 20 0 1 22 11 12 6
2202 24 24 52 24 0 1 22 15 12 6
2214 35 35 21 41 2 0 32 40 12 6
2213 35 35 52 35 0 2 32 04 12 6
2220 02 02 21 02 0 1 22 44 12 6
2224 40 40 52 40 0 1 02 31 12 6
2235 14 14 21 53 2 0 12 15 12 6
2235 51 51 52 51 0 2 52 52 12 6
2241 53 53 21 14 2 0 32 25 12 6
2240 02 02 52 02 0 2 22 20 12 6
2253 41 41 21 35 2 0 42 30 12 6
2251 13 13 52 13 0 2 12 04 12 6
2203 21 21 21 25 1 1 12 00 12 6
2203 25 25 52 25 0 2 52 44 12 6
2215 34 34 21 43 2 0 42 41 12 6
2214 30 30 52 30 0 2 02 05 12 6
2221 03 03 21 04 1 0 02 01 12 6
2225 41 41 52 41 0 1 42 43 12 6
2234 15 15 21 51 2 0 52 14 12 6
2230 52 52 52 52 0 2 22 54 12 6
2240 52 52 21 12 1 1 52 04 12 6
2241 03 03 52 03 0 2 02 42 12 6
2252 40 40 21 30 1 0 02 13 12 6
2252 14 14 52 14 0 1 42 54 12 6
2204 25 25 21 21 1 1 22 31 12 6
2204 20 20 52 20 0 2 22 33 12 6
2212 30 30 21 40 1 0 02 01 12 6
2215 31 31 52 31 0 2 12 22 12 6
2225 04 04 21 03 1 0 42 41 12 6
2220 42 42 52 42 0 1 22 13 12 6
2230 12 12 21 52 1 1 22 54 12 6
2231 53 53 52 53 0 2 32 44 12 6
2243 51 51 21 15 2 0 52 12 12 6
2242 04 04 52 04 0 1 02 53 12 6
2251 43 43 21 34 2 0 32 41 12 6
2253 15 15 52 15 0 2 52 11 12 6
2205 24 24 21 23 1 1 22 30 12 6
2205 21 21 52 21 0 2 22 34 12 6
2213 31 31 21 45 2 0 32 23 12 6
2210 32 32 52 32 0 2 32 23 12 6
2224 05 05 21 01 1 0 02 41 12 6
2221 43 43 52 43 0 1 42 13 12 6
2231 13 13 21 54 2 0 12 40 12 6
2232 54 54 52 54 0 1 52 14 12 6
2242 50 50 21 10 1 0 52 15 12 6
2243 05 05 52 05 0 2 02 34 12 6
2250 42 42 21 32 1 1 22 21 12 6
2254 10 10 52 10 0 2 02 34 12 6
3300 33 33 21 33 0 2 33 33 12 6
3300 33 33 52 33 0 2 33 33 12 6
3311 22 22 21 55 2 0 23 45 12 6
3311 44 44 52 44 0 2 43 01 12 6
3322 55 55 21 11 2 0 53 35 12 6
3322 55 55 52 55 0 2 53 35 12 6
3333 44 44 21 44 0 0 43 15 12 6
3333 00 00 52 00 0 0 03 52 12 6
3344 00 00 21 00 0 2 03 03 12 6
3344 11 11 52 11 0 2 13 14 12 6
3355 11 11 21 22 2 0 13 05 12 6
3355 22 22 52 22 0 2 23 10 12 6
3301 32 32 21 35 1 1 23 55 12 6
3301 34 34 52 34 0 2 43 55 12 6
3310 23 23 21 53 1 1 23 32 12 6
3312 45 45 52 45 0 2 43 34 12 6
3323 54 54 21 14 1 0 53 05 12 6
3323 50 50 52 50 0 1 53 42 12 6
3332 45 45 21 41 1 0 53 21 12 6
3334 01 01 52 01 0 1 13 41 12 6
3345 01 01 21 02 1 1 03 02 12 6
3345 12 12 52 12 0 2 13 15 12 6
3354 10 10 21 20 1 1 13 05 12 6
3350 23 23 52 23 0 2 23 42 12 6
3302 35 35 21 31 1 1 53 00 12 6
3302 35 35 52 35 0 2 53 11 12 6
3314 20 20 21 50 1 1 03 23 12 6
3313 40 40 52 40 0 1 03 45 12 6
3320 53 53 21 13 1 1 53 01 12 6
3324 51 51 52 51 0 2 53 43 12 6
3335 41 41 21 42 1 0 43 34 12 6
3335 02 02 52 02 0 1 03 30 12 6
3341 02 02 21 05 1 1 23 43 12 6
3340 13 13 52 13 0 2 33 04 12 6
3353 14 14 21 24 1 0 43 54 12 6
3351 24 24 52 24 0 2 43 54 12 6
3303 34 34 21 34 0 1 43 55 12 6
3303 30 30 52 30 0 1 03 55 12 6
3315 21 21 21 52 2 0 23 00 12 6
3314 41 41 52 41 0 2 43 22 12 6
3321 52 52 21 15 2 0 23 22 12 6
3325 52 52 52 52 0 2 23 22 12 6
3334 40 40 21 40 0 1 03 43 12 6
3330 03 03 52 03 0 1 33 00 12 6
3340 03 03 21 03 0 2 03 04 12 6
3341 14 14 52 14 0 2 13 11 12 6
3352 15 15 21 21 2 0 13 50 12 6
3352 25 25 52 25 0 2 23 54 12 6
3304 30 30 21 30 0 2 33 33 12 6
3304 31 31 52 31 0 2 33 33 12 6
3312 25 25 21 51 2 0 53 34 12 6
3315 42 42 52 42 0 2 23 34 12 6
3325 51 51 21 12 2 0 53 20 12 6
3320 53 53 52 53 0 2 53 40 12 6
3330 43 43 21 43 0 1 43 52 12 6
3331 04 04 52 04 0 1 03 52 12 6
3343 04 04 21 04 0 1 03 51 12 6
3342 15 15 52 15 0 2 13 53 12 6
3351 12 12 21 25 2 0 13 50 12 6
3353 20 20 52 20 0 1 23 54 12 6
3305 31 31 21 32 1 1 33 01 12 6
3305 32 32 52 32 0 2 33 02 12 6
3313 24 24 21 54 1 0 23 02 12 6
3310 43 43 52 43 0 2 43 24 12 6
3324 50 50 21 10 1 1 03 35 12 6
3321 54 54 52 54 0 2 43 13 12 6
3331 42 42 21 45 1 0 23 45 12 6
3332 05 05 52 05 0 1 53 02 12 6
3342 05 05 21 01 1 1 53 12 12 6
3343 10 10 52 10 0 1 03 20 12 6
3350 13 13 21 23 1 1 33 41 12 6
3354 21 21 52 21 0 2 13 13 12 6
4400 44 44 21 44 0 2 44 30 12 6
4400 44 44 52 44 0 2 44 31 12 6
4411 55 55 21 22 2 0 54 03 12 6
4411 55 55 52 55 0 2 54 20 12 6
4422 11 11 21 55 2 0 14 35 12 6
4422 00 00 52 00 0 2 04 24 12 6
4433 00 00 21 00 0 2 04 34 12 6
4433 11 11 52 11 0 2 14 25 12 6
4444 33 33 21 33 0 0 34 04 12 6
4444 22 22 52 22 0 0 24 15 12 6
4455 22 22 21 11 2 0 24 42 12 6
4455 33 33 52 33 0 2 34 43 12 6
4401 45 45 21 42 1 1 44 13 12 6
4401 45 45 52 45 0 2 44 10 12 6
4410 54 54 21 24 1 1 44 45 12 6
4412 50 50 52 50 0 2 04 45 12 6
4423 10 10 21 50 1 1 04 02 12 6
4423 01 01 52 01 0 2 14 13 12 6
4432 01 01 21 05 1 1 04 05 12 6
4434 12 12 52 12 0 1 14 10 12 6
4445 32 32 21 31 1 0 34 51 12 6
4445 23 23 52 23 0 1 24 53 12 6
4454 23 23 21 13 1 0 34 14 12 6
4450 34 34 52 34 0 2 44 21 12 6
4402 41 41 21 45 1 1 44 22 12 6
4402 40 40 52 40 0 2 44 33 12 6
4414 53 53 21 23 1 0 54 31 12 6
4413 51 51 52 51 0 2 54 33 12 6
4420 14 14 21 54 1 1 44 35 12 6
4424 02 02 52 02 0 1 24 24 12 6
4435 02 02 21 01 1 1 04 54 12 6
4435 13 13 52 13 0 2 14 44 12 6
4441 35 35 21 32 1 0 54 51 12 6
4440 24 24 52 24 0 1 44 53 12 6
4453 20 20 21 10 1 1 04 42 12 6
4451 35 35 52 35 0 2 54 43 12 6
4403 40 40 21 40 0 2 04 11 12 6
4403 41 41 52 41 0 2 14 12 12 6
4415 52 52 21 21 2 0 54 10 12 6
4414 52 52 52 52 0 1 54 01 12 6
4421 15 15 21 52 2 0 54 43 12 6
4425 03 03 52 03 0 2 34 34 12 6
4434 03 03 21 03 0 1 04 33 12 6
4430 14 14 52 14 0 2 14 34 12 6
4440 34 34 21 34 0 1 44 12 12 6
4441 25 25 52 25 0 1 54 04 12 6
4452 21 21 21 15 2 0 14 43 12 6
4452 30 30 52 30 0 2 04 12 12 6
4404 43 43 21 43 0 1 44 03 12 6
4404 42 42 52 42 0 1 44 02 12 6
4412 51 51 21 25 2 0 14 22 12 6
4415 53 53 52 53 0 2 34 40 12 6
4425 12 12 21 51 2 0 14 20 12 6
4420 04 04 52 04 0 2 04 35 12 6
4430 04 04 21 04 0 2 44 21 12 6
4431 15 15 52 15 0 2 54 30 12 6
4443 30 30 21 30 0 1 34 51 12 6
4442 20 20 52 20 0 1 24 53 12 6
4451 25 25 21 12 2 0 24 11 12 6
4453 31 31 52 31 0 2 34 24 12 6
4405 42 42 21 41 1 1 44 00 12 6
4405 43 43 52 43 0 2 44 11 12 6
4413 50 50 21 20 1 1 04 01 12 6
4410 54 54 52 54 0 2 44 25 12 6
4424 13 13 21 53 1 0 14 32 12 6
4421 05 05 52 05 0 2 04 14 12 6
4431 05 05 21 02 1 1 04 34 12 6
4432 10 10 52 10 0 2 14 25 12 6
4442 31 31 21 35 1 0 34 30 12 6
4443 21 21 52 21 0 1 24 20 12 6
4450 24 24 21 14 1 1 24 32 12 6
4454 32 32 52 32 0 1 34 03 12 6
5500 55 55 21 55 0 2 55 24 12 6
5500 55 55 52 55 0 2 55 21 12 6
5511 44 44 21 33 2 0 45 35 12 6
5511 00 00 52 00 0 2 05 32 12 6
5522 33 33 21 44 2 0 35 23 12 6
5522 11 11 52 11 0 2 15 21 12 6
5533 22 22 21 11 2 0 25 54 12 6
5533 22 22 52 22 0 2 25 43 12 6
5544 11 11 21 22 2 0 15 20 12 6
5544 33 33 52 33 0 2 35 54 12 6
5555 00 00 21 00 0 0 05 05 12 6
5555 44 44 52 44 0 0 45 43 12 6
5501 54 54 21 53 1 1 55 11 12 6
5501 50 50 52 50 0 2 55 33 12 6
5510 45 45 21 35 1 1 55 54 12 6
5512 01 01 52 01 0 2 15 50 12 6
5523 32 32 21 41 2 0 25 00 12 6
5523 12 12 52 12 0 2 25 44 12 6
5532 23 23 21 14 2 0 25 15 12 6
5534 23 23 52 23 0 2 25 30 12 6
5545 10 10 21 20 1 0 05 40 12 6
5545 34 34 52 34 0 1 45 44 12 6
5554 01 01 21 02 1 0 05 30 12 6
5550 45 45 52 45 0 1 45 00 12 6
5502 53 53 21 54 1 1 55 52 12 6
5502 51 51 52 51 0 2 55 50 12 6
5514 41 41 21 32 2 0 15 22 12 6
5513 02 02 52 02 0 2 25 45 12 6
5520 35 35 21 45 1 1 55 14 12 6
5524 13 13 52 13 0 2 35 35 12 6
5535 20 20 21 10 1 0 25 30 12 6
5535 24 24 52 24 0 1 25 34 12 6
5541 14 14 21 23 2 0 45 11 12 6
5540 35 35 52 35 0 2 55 34 12 6
5553 02 02 21 01 1 0 25 34 12 6
5551 40 40 52 40 0 1 05 01 12 6
5503 52 52 21 51 1 1 25 35 12 6
5503 52 52 52 52 0 2 25 35 12 6
5515 40 40 21 30 1 0 05 01 12 6
5514 03 03 52 03 0 2 35 24 12 6
5521 34 34 21 43 2 0 35 24 12 6
5525 14 14 52 14 0 1 15 24 12 6
5534 21 21 21 12 2 0 25 50 12 6
5530 25 25 52 25 0 2 25 40 12 6
5540 15 15 21 25 1 1 55 01 12 6
5541 30 30 52 30 0 2 05 13 12 6
5552 03 03 21 04 1 0 05 14 12 6
5552 41 41 52 41 0 1 45 24 12 6
5504 51 51 21 52 1 1 55 11 12 6
5504 53 53 52 53 0 2 55 33 12 6
5512 43 43 21 34 2 0 45 10 12 6
5515 04 04 52 04 0 1 05 34 12 6
5525 30 30 21 40 1 0 35 35 12 6
5520 15 15 52 15 0 2 15 14 12 6
5530 25 25 21 15 1 1 25 53 12 6
5531 20 20 52 20 0 2 25 41 12 6
5543 12 12 21 21 2 0 15 13 12 6
5542 31 31 52 31 0 2 35 30 12 6
5551 04 04 21 03 1 0 45 24 12 6
5553 42 42 52 42 0 1 25 21 12 6
5505 50 50 21 50 0 1 55 11 12 6
5505 54 54 52 54 0 1 55 33 12 6
5513 42 42 21 31 2 0 45 10 12 6
5510 05 05 52 05 0 2 05 34 12 6
5524 31 31 21 42 2 0 35 52 12 6
5521 10 10 52 10 0 2 15 53 12 6
5531 24 24 21 13 2 0 45 52 12 6
5532 21 21 52 21 0 2 15 42 12 6
5542 13 13 21 24 2 0 15 12 12 6
5543 32 32 52 32 0 2 35 31 12 6
5550 05 05 21 05 0 1 55 55 12 6
5554 43 43 52 43 0 1 35 53 12 6
0100 01 01 21 01 0 1 11 10 12 6
0100 01 01 52 01 0 1 11 12 12 6
0111 10 10 21 10 0 1 01 55 12 6
0111 12 12 52 12 0 1 21 55 12 6
0122 24 24 21 23 1 1 20 55 12 6
0122 23 23 52 23 0 2 20 55 12 6
0133 35 35 21 32 1 1 51 22 12 6
0133 34 34 52 34 0 2 41 22 12 6
0144 42 42 21 45 1 1 40 45 12 6
0144 45 45 52 45 0 2 40 43 12 6
0155 53 53 21 54 1 1 31 03 12 6
0155 50 50 52 50 0 2 01 00 12 6
0101 00 00 21 00 0 0 00 45 12 6
0101 02 02 52 02 0 0 00 45 12 6
0110 11 11 21 11 0 2 10 43 12 6
0112 13 13 52 13 0 2 10 40 12 6
0123 25 25 21 22 1 1 51 04 12 6
0123 24 24 52 24 0 2 41 03 12 6
0132 34 34 21 33 1 1 41 23 12 6
0134 35 35 52 35 0 2 51 23 12 6
0145 43 43 21 44 1 1 40 54 12 6
0145 40 40 52 40 0 2 40 01 12 6
0154 52 52 21 55 1 1 21 23 12 6
0150 51 51 52 51 0 2 11 34 12 6
0102 04 04 21 03 1 0 00 10 12 6
0102 03 03 52 03 0 1 00 12 12 6
0114 12 12 21 15 1 1 10 43 12 6
0113 14 14 52 14 0 2 10 40 12 6
0120 21 21 21 21 0 2 20 14 12 6
0124 25 25 52 25 0 2 20 02 12 6
0135 33 33 21 34 1 1 31 14 12 6
0135 30 30 52 30 0 2 01 51 12 6
0141 40 40 21 40 0 1 40 02 12 6
0140 41 41 52 41 0 2 40 05 12 6
0153 55 55 21 52 1 1 50 02 12 6
0151 52 52 52 52 0 1 50 40 12 6
0103 05 05 21 02 1 0 51 21 12 6
0103 04 04 52 04 0 1 41 25 12 6
0115 13 13 21 14 1 1 10 03 12 6
0114 15 15 52 15 0 2 10 25 12 6
0121 20 20 21 20 0 1 20 52 12 6
0125 20 20 52 20 0 2 20 52 12 6
0134 32 32 21 35 1 1 21 05 12 6
0130 31 31 52 31 0 2 11 04 12 6
0140 41 41 21 41 0 2 11 40 12 6
0141 42 42 52 42 0 1 21 41 12 6
0152 54 54 21 53 1 1 50 22 12 6
0152 53 53 52 53 0 2 50 22 12 6
0104 02 02 21 05 1 0 00 24 12 6
0104 05 05 52 05 0 1 00 23 12 6
0112 14 14 21 13 1 1 41 34 12 6
0115 10 10 52 10 0 2 01 35 12 6
0125 23 23 21 24 1 1 20 30 12 6
0120 21 21 52 21 0 2 20 15 12 6
0130 31 31 21 31 0 2 30 43 12 6
0131 32 32 52 32 0 1 30 04 12 6
0143 45 45 21 42 1 1 51 45 12 6
0142 43 43 52 43 0 2 31 43 12 6
0151 50 50 21 50 0 1 50 12 12 6
0153 54 54 52 54 0 2 50 20 12 6
0105 03 03 21 04 1 0 31 24 12 6
0105 00 00 52 00 0 1 01 21 12 6
0113 15 15 21 12 1 1 10 11 12 6
0110 11 11 52 11 0 2 10 13 12 6
0124 22 22 21 25 1 1 20 04 12 6
0121 22 22 52 22 0 1 20 03 12 6
0131 30 30 21 30 0 1 30 50 12 6
0132 33 33 52 33 0 2 30 43 12 6
0142 44 44 21 43 1 1 41 42 12 6
0143 44 44 52 44 0 2 41 43 12 6
0150 51 51 21 51 0 2 11 31 12 6
0154 55 55 52 55 0 2 51 05 12 6
1000 10 10 21 10 0 1 00 32 12 6
1200 12 12 52 12 0 2 22 34 12 6
1011 01 01 21 01 0 1 01 11 12 6
1211 23 23 52 23 0 1 21 13 12 6
1022 42 42 21 32 1 1 20 55 12 6
1222 34 34 52 34 0 1 42 41 12 6
1033 53 53 21 23 1 1 51 02 12 6
1233 45 45 52 45 0 2 41 12 12 6
1044 24 24 21 54 1 1 21 42 12 6
1244 50 50 52 50 0 2 51 45 12 6
1055 35 35 21 45 1 1 50 15 12 6
1255 01 01 52 01 0 2 12 11 12 6
1001 11 11 21 11 0 2 10 53 12 6
1201 13 13 52 13 0 2 32 45 12 6
1010 00 00 21 00 0 0 01 55 12 6
1212 24 24 52 24 0 0 21 51 12 6
1023 43 43 21 33 1 1 30 04 12 6
1223 35 35 52 35 0 2 52 40 12 6
1032 52 52 21 22 1 1 51 52 12 6
1234 40 40 52 40 0 2 41 40 12 6
1045 25 25 21 55 1 1 21 51 12 6
1245 51 51 52 51 0 2 51 02 12 6
1054 34 34 21 44 1 1 31 03 12 6
1250 02 02 52 02 0 2 01 22 12 6
1002 12 12 21 12 0 2 11 35 12 6
1202 14 14 52 14 0 1 11 01 12 6
1014 04 04 21 04 0 1 40 11 12 6
1213 25 25 52 25 0 1 52 13 12 6
1020 40 40 21 30 1 0 41 21 12 6
1224 30 30 52 30 0 2 31 25 12 6
1035 55 55 21 25 1 1 50 11 12 6
1235 41 41 52 41 0 2 12 52 12 6
1041 21 21 21 51 1 1 21 23 12 6
1240 52 52 52 52 0 2 51 54 12 6
1053 33 33 21 43 1 1 31 03 12 6
1251 03 03 52 03 0 2 01 22 12 6
1003 13 13 21 13 0 2 30 50 12 6
1203 15 15 52 15 0 2 52 53 12 6
1015 05 05 21 05 0 1 01 25 12 6
1214 20 20 52 20 0 1 21 51 12 6
1021 41 41 21 31 1 1 10 14 12 6
1225 31 31 52 31 0 2 12 04 12 6
1034 54 54 21 24 1 1 51 54 12 6
1230 42 42 52 42 0 2 41 42 12 6
1040 20 20 21 50 1 0 21 23 12 6
1241 53 53 52 53 0 2 51 54 12 6
1052 32 32 21 42 1 1 20 23 12 6
1252 04 04 52 04 0 1 42 31 12 6
1004 14 14 21 14 0 2 11 10 12 6
1204 10 10 52 10 0 2 11 12 12 6
1012 02 02 21 02 0 1 20 53 12 6
1215 21 21 52 21 0 1 12 54 12 6
1025 45 45 21 35 1 1 50 21 12 6
1220 32 32 52 32 0 2 22 52 12 6
1030 50 50 21 20 1 0 00 41 12 6
1231 43 43 52 43 0 2 32 31 12 6
1043 23 23 21 53 1 1 30 50 12 6
1242 54 54 52 54 0 1 42 43 12 6
1051 31 31 21 41 1 1 31 03 12 6
1253 05 05 52 05 0 2 01 22 12 6
1005 15 15 21 15 0 2 11 24 12 6
1205 11 11 52 11 0 2 11 50 12 6
1013 03 03 21 03 0 1 01 21 12 6
1210 22 22 52 22 0 1 21 44 12 6
1024 44 44 21 34 1 1 41 40 12 6
1221 33 33 52 33 0 2 31 30 12 6
1031 51 51 21 21 1 1 10 54 12 6
1232 44 44 52 44 0 1 42 42 12 6
1042 22 22 21 52 1 1 20 55 12 6
1243 55 55 52 55 0 2 52 00 12 6
1050 30 30 21 40 1 0 31 51 12 6
1254 00 00 52 00 0 2 01 44 12 6
2300 23 23 21 23 0 2 22 14 12 6
2300 23 23 52 23 0 2 22 50 12 6
2311 32 32 21 45 2 0 32 33 12 6
2311 34 34 52 34 0 2 32 35 12 6
2322 05 05 21 01 1 0 53 25 12 6
2322 45 45 52 45 0 1 53 25 12 6
2333 14 14 21 54 1 0 43 05 12 6
2333 50 50 52 50 0 1 03 13 12 6
2344 50 50 21 10 1 1 03 10 12 6
2344 01 01 52 01 0 2 13 35 12 6
2355 41 41 21 32 2 0 13 34 12 6
2355 12 12 52 12 0 2 23 33 12 6
2301 22 22 21 25 1 1 22 50 12 6
2301 24 24 52 24 0 2 22 01 12 6
2310 33 33 21 43 1 1 33 51 12 6
2312 35 35 52 35 0 2 53 02 12 6
2323 04 04 21 04 0 0 02 40 12 6
2323 40 40 52 40 0 0 42 30 12 6
2332 15 15 21 51 2 0 12 10 12 6
2334 51 51 52 51 0 2 52 53 12 6
2345 51 51 21 12 2 0 13 55 12 6
2345 02 02 52 02 0 2 23 03 12 6
2354 40 40 21 30 1 1 42 11 12 6
2350 13 13 52 13 0 2 12 25 12 6
2302 25 25 21 21 1 1 22 50 12 6
2302 25 25 52 25 0 2 22 01 12 6
2314 30 30 21 40 1 1 32 15 12 6
2313 30 30 52 30 0 1 32 15 12 6
2320 03 03 21 03 0 1 33 30 12 6
2324 41 41 52 41 0 1 13 30 12 6
2335 11 11 21 52 2 0 12 03 12 6
2335 52 52 52 52 0 2 52 15 12 6
2341 52 52 21 15 2 0 52 01 12 6
2340 03 03 52 03 0 2 02 43 12 6
2353 44 44 21 34 1 0 42 00 12 6
2351 14 14 52 14 0 2 12 44 12 6
2303 24 24 21 24 0 1 22 01 12 6
2303 20 20 52 20 0 1 22 05 12 6
2315 31 31 21 42 2 0 13 15 12 6
2314 31 31 52 31 0 2 13 51 12 6
2321 02 02 21 05 1 0 23 54 12 6
2325 42 42 52 42 0 1 23 54 12 6
2334 10 10 21 50 1 1 03 35 12 6
2330 53 53 52 53 0 2 33 32 12 6
2340 53 53 21 13 1 1 52 35 12 6
2341 04 04 52 04 0 2 02 32 12 6
2352 45 45 21 31 2 0 42 50 12 6
2352 15 15 52 15 0 2 12 54 12 6
2304 20 20 21 20 0 2 22 32 12 6
2304 21 21 52 21 0 2 22 34 12 6
2312 35 35 21 41 2 0 32 23 12 6
2315 32 32 52 32 0 2 32 44 12 6
2325 01 01 21 02 1 0 02 05 12 6
2320 43 43 52 43 0 1 42 44 12 6
2330 13 13 21 53 1 1 33 45 12 6
2331 54 54 52 54 0 2 43 15 12 6
2343 54 54 21 14 1 0 52 13 12 6
2342 05 05 52 05 0 2 02 54 12 6
2351 42 42 21 35 2 0 23 00 12 6
2353 10 10 52 10 0 1 03 44 12 6
2305 21 21 21 22 1 1 22 23 12 6
2305 22 22 52 22 0 2 22 23 12 6
2313 34 34 21 44 1 0 43 22 12 6
2310 33 33 52 33 0 2 33 45 12 6
2324 00 00 21 00 0 1 02 52 12 6
2321 44 44 52 44 0 1 42 03 12 6
2331 12 12 21 55 2 0 23 00 12 6
2332 55 55 52 55 0 2 53 12 12 6
2342 55 55 21 11 2 0 53 01 12 6
2343 00 00 52 00 0 1 03 43 12 6
2350 43 43 21 33 1 1 42 15 12 6
2354 11 11 52 11 0 2 12 23 12 6
3200 32 32 21 32 0 2 33 14 12 6
3400 34 34 52 34 0 2 33 23 12 6
3211 23 23 21 54 2 0 32 04 12 6
3411 45 45 52 45 0 2 54 13 12 6
3222 50 50 21 10 1 0 53 25 12 6
3422 50 50 52 50 0 2 53 25 12 6
3233 41 41 21 45 1 0 43 45 12 6
3433 01 01 52 01 0 1 03 04 12 6
3244 05 05 21 01 1 1 52 42 12 6
3444 12 12 52 12 0 1 24 05 12 6
3255 14 14 21 23 2 0 13 43 12 6
3455 23 23 52 23 0 2 23 14 12 6
3201 33 33 21 34 1 1 33 41 12 6
3401 35 35 52 35 0 2 33 01 12 6
3210 22 22 21 52 1 1 22 31 12 6
3412 40 40 52 40 0 2 04 31 12 6
3223 51 51 21 15 2 0 53 31 12 6
3423 51 51 52 51 0 2 53 15 12 6
3232 40 40 21 40 0 0 43 31 12 6
3434 02 02 52 02 0 0 03 31 12 6
3245 04 04 21 03 1 1 03 20 12 6
3445 13 13 52 13 0 2 13 43 12 6
3254 15 15 21 21 2 0 13 50 12 6
3450 24 24 52 24 0 2 23 53 12 6
3202 30 30 21 30 0 1 02 41 12 6
3402 30 30 52 30 0 2 04 01 12 6
3214 25 25 21 51 2 0 52 54 12 6
3413 41 41 52 41 0 2 14 54 12 6
3220 52 52 21 12 1 1 53 52 12 6
3424 52 52 52 52 0 1 53 52 12 6
3235 44 44 21 43 1 0 43 31 12 6
3435 03 03 52 03 0 1 03 32 12 6
3241 03 03 21 04 1 1 03 42 12 6
3440 14 14 52 14 0 2 13 05 12 6
3253 11 11 21 25 2 0 13 23 12 6
3451 25 25 52 25 0 2 23 32 12 6
3203 31 31 21 35 1 1 33 14 12 6
3403 31 31 52 31 0 2 33 23 12 6
3215 24 24 21 53 2 0 42 44 12 6
3414 42 42 52 42 0 1 24 00 12 6
3221 53 53 21 14 2 0 53 33 12 6
3425 53 53 52 53 0 2 53 11 12 6
3234 45 45 21 41 1 0 43 30 12 6
3430 04 04 52 04 0 1 03 33 12 6
3240 02 02 21 02 0 2 22 25 12 6
3441 15 15 52 15 0 2 54 55 12 6
3252 10 10 21 20 1 0 02 43 12 6
3452 20 20 52 20 0 2 04 00 12 6
3204 35 35 21 31 1 1 52 00 12 6
3404 32 32 52 32 0 1 24 01 12 6
3212 20 20 21 50 1 0 23 03 12 6
3415 43 43 52 43 0 2 43 23 12 6
3225 54 54 21 13 2 0 42 30 12 6
3420 54 54 52 54 0 2 44 30 12 6
3230 42 42 21 42 0 1 22 53 12 6
3431 05 05 52 05 0 1 54 53 12 6
3243 01 01 21 05 1 1 03 42 12 6
3442 10 10 52 10 0 2 13 05 12 6
3251 13 13 21 24 2 0 32 03 12 6
3453 21 21 52 21 0 2 14 45 12 6
3205 34 34 21 33 1 1 33 50 12 6
3405 33 33 52 33 0 2 33 50 12 6
3213 21 21 21 55 2 0 12 02 12 6
3410 44 44 52 44 0 2 44 24 12 6
3224 55 55 21 11 2 0 52 44 12 6
3421 55 55 52 55 0 2 54 03 12 6
3231 43 43 21 44 1 0 43 10 12 6
3432 00 00 52 00 0 1 03 51 12 6
3242 00 00 21 00 0 1 03 13 12 6
3443 11 11 52 11 0 2 13 21 12 6
3250 12 12 21 22 1 1 22 41 12 6
3454 22 22 52 22 0 1 24 13 12 6
4500 45 45 21 45 0 2 44 04 12 6
4500 45 45 52 45 0 2 44 04 12 6
4511 54 54 21 23 2 0 45 34 12 6
4511 50 50 52 50 0 2 05 31 12 6
4522 13 13 21 54 2 0 14 15 12 6
4522 01 01 52 01 0 2 04 04 12 6
4533 02 02 21 01 1 1 25 51 12 6
4533 12 12 52 12 0 2 25 42 12 6
4544 31 31 21 32 1 0 15 53 12 6
4544 23 23 52 23 0 1 35 54 12 6
4555 20 20 21 10 1 0 05 40 12 6
4555 34 34 52 34 0 1 45 15 12 6
4501 44 44 21 43 1 1 45 50 12 6
4501 40 40 52 40 0 2 05 54 12 6
4510 55 55 21 25 1 1 55 30 12 6
4512 51 51 52 51 0 2 15 24 12 6
4523 12 12 21 51 2 0 14 41 12 6
4523 02 02 52 02 0 2 04 32 12 6
4532 03 03 21 04 1 1 35 05 12 6
4534 13 13 52 13 0 2 35 10 12 6
4545 30 30 21 30 0 0 34 24 12 6
4545 24 24 52 24 0 0 24 32 12 6
4554 21 21 21 12 2 0 15 40 12 6
4550 35 35 52 35 0 2 55 44 12 6
4502 43 43 21 44 1 1 44 20 12 6
4502 41 41 52 41 0 2 44 34 12 6
4514 51 51 21 22 2 0 15 55 12 6
4513 52 52 52 52 0 2 25 51 12 6
4520 15 15 21 55 1 1 55 22 12 6
4524 03 03 52 03 0 2 35 30 12 6
4535 00 00 21 00 0 1 04 14 12 6
4535 14 14 52 14 0 1 14 04 12 6
4541 34 34 21 33 1 0 34 10 12 6
4540 25 25 52 25 0 1 24 33 12 6
4553 22 22 21 11 2 0 24 05 12 6
4551 30 30 52 30 0 2 34 44 12 6
4503 42 42 21 41 1 1 44 13 12 6
4503 42 42 52 42 0 2 44 01 12 6
4515 50 50 21 20 1 0 05 30 12 6
4514 53 53 52 53 0 2 35 24 12 6
4521 14 14 21 53 2 0 45 25 12 6
4525 04 04 52 04 0 1 45 23 12 6
4534 01 01 21 02 1 1 04 55 12 6
4530 15 15 52 15 0 2 14 45 12 6
4540 35 35 21 35 0 1 34 24 12 6
4541 20 20 52 20 0 1 24 32 12 6
4552 23 23 21 14 2 0 35 12 12 6
4552 31 31 52 31 0 2 15 23 12 6
4504 41 41 21 42 1 1 44 20 12 6
4504 43 43 52 43 0 2 44 34 12 6
4512 53 53 21 24 2 0 35 55 12 6
4515 54 54 52 54 0 1 45 51 12 6
4525 10 10 21 50 1 0 05 11 12 6
4520 05 05 52 05 0 2 55 02 12 6
4530 05 05 21 05 0 2 04 40 12 6
4531 10 10 52 10 0 2 14 02 12 6
4543 32 32 21 31 1 0 25 03 12 6
4542 21 21 52 21 0 1 15 13 12 6
4551 24 24 21 13 2 0 24 33 12 6
4553 32 32 52 32 0 2 34 22 12 6
4505 40 40 21 40 0 1 05 02 12 6
4505 44 44 52 44 0 1 45 12 12 6
4513 52 52 21 21 2 0 25 03 12 6
4510 55 55 52 55 0 2 55 13 12 6
4524 11 11 21 52 2 0 14 01 12 6
4521 00 00 52 00 0 2 04 41 12 6
4531 04 04 21 03 1 1 45 35 12 6
4532 11 11 52 11 0 2 15 20 12 6
4542 33 33 21 34 1 0 34 02 12 6
4543 22 22 52 22 0 1 24 14 12 6
4550 25 25 21 15 1 1 55 54 12 6
4554 33 33 52 33 0 2 35 52 12 6
5400 54 54 21 54 0 2 44 13 12 6
5000 50 50 52 50 0 1 00 34 12 6
5411 45 45 21 32 2 0 45 03 12 6
5011 01 01 52 01 0 2 05 40 12 6
5422 31 31 21 45 2 0 14 10 12 6
5022 12 12 52 12 0 2 20 05 12 6
5433 20 20 21 10 1 1 25 23 12 6
5033 23 23 52 23 0 2 25 21 12 6
5444 13 13 21 23 1 0 15 14 12 6
5044 34 34 52 34 0 2 35 32 12 6
5455 02 02 21 01 1 0 05 31 12 6
5055 45 45 52 45 0 1 45 05 12 6
5401 55 55 21 52 1 1 55 12 12 6
5001 51 51 52 51 0 2 55 11 12 6
5410 44 44 21 34 1 1 45 03 12 6
5012 02 02 52 02 0 2 05 40 12 6
5423 30 30 21 40 1 1 04 00 12 6
5023 13 13 52 13 0 2 30 44 12 6
5432 21 21 21 15 2 0 14 00 12 6
5034 24 24 52 24 0 2 40 11 12 6
5445 12 12 21 21 2 0 24 53 12 6
5045 35 35 52 35 0 2 50 54 12 6
5454 03 03 21 03 0 0 34 04 12 6
5050 40 40 52 40 0 0 00 44 12 6
5402 51 51 21 55 1 1 14 13 12 6
5002 52 52 52 52 0 2 20 34 12 6
5414 43 43 21 33 1 0 45 55 12 6
5013 03 03 52 03 0 2 05 51 12 6
5420 34 34 21 44 1 1 44 15 12 6
5024 14 14 52 14 0 2 40 30 12 6
5435 22 22 21 11 2 0 25 35 12 6
5035 25 25 52 25 0 2 25 15 12 6
5441 15 15 21 22 2 0 54 22 12 6
5040 30 30 52 30 0 1 00 50 12 6
5453 00 00 21 00 0 1 04 04 12 6
5051 41 41 52 41 0 1 10 44 12 6
5403 50 50 21 50 0 2 55 31 12 6
5003 53 53 52 53 0 2 55 12 12 6
5415 42 42 21 31 2 0 45 44 12 6
5014 04 04 52 04 0 2 05 02 12 6
5421 35 35 21 42 2 0 54 31 12 6
5025 15 15 52 15 0 2 50 13 12 6
5434 23 23 21 13 1 0 25 13 12 6
5030 20 20 52 20 0 1 25 51 12 6
5440 14 14 21 24 1 1 44 45 12 6
5041 31 31 52 31 0 2 10 40 12 6
5452 01 01 21 05 1 0 05 33 12 6
5052 42 42 52 42 0 1 45 11 12 6
5404 53 53 21 53 0 1 34 01 12 6
5004 54 54 52 54 0 2 40 03 12 6
5412 41 41 21 35 2 0 45 42 12 6
5015 05 05 52 05 0 2 05 03 12 6
5425 32 32 21 41 2 0 35 00 12 6
5020 10 10 52 10 0 1 15 41 12 6
5430 24 24 21 14 1 1 25 14 12 6
5031 21 21 52 21 0 2 25 31 12 6
5443 10 10 21 20 1 1 04 50 12 6
5042 32 32 52 32 0 2 20 03 12 6
5451 05 05 21 02 1 0 05 04 12 6
5053 43 43 52 43 0 1 45 44 12 6
5405 52 52 21 51 1 1 24 20 12 6
5005 55 55 52 55 0 2 50 23 12 6
5413 40 40 21 30 1 1 04 03 12 6
5010 00 00 52 00 0 1 00 40 12 6
5424 33 33 21 43 1 0 34 43 12 6
5021 11 11 52 11 0 2 10 03 12 6
5431 25 25 21 12 2 0 54 42 12 6
5032 22 22 52 22 0 2 20 04 12 6
5442 11 11 21 25 2 0 15 25 12 6
5043 33 33 52 33 0 2 35 53 12 6
5450 04 04 21 04 0 1 05 40 12 6
5054 44 44 52 44 0 1 45 00 12 6
0200 02 02 21 02 0 1 22 22 12 6
0200 02 02 52 02 0 1 22 22 12 6
0211 13 13 21 14 1 1 10 22 12 6
0211 13 13 52 13 0 2 10 44 12 6
0222 20 20 21 20 0 1 02 15 12 6
0222 24 24 52 24 0 1 42 15 12 6
0233 31 31 21 35 1 1 30 00 12 6
0233 35 35 52 35 0 2 30 11 12 6
0244 45 45 21 41 1 1 40 44 12 6
0244 40 40 52 40 0 2 40 44 12 6
0255 54 54 21 53 1 1 42 11 12 6
0255 51 51 52 51 0 2 12 12 12 6
0201 03 03 21 04 1 0 32 23 12 6
0201 03 03 52 03 0 1 32 23 12 6
0210 12 12 21 12 0 2 10 23 12 6
0212 14 14 52 14 0 1 10 45 12 6
0223 21 21 21 25 1 1 20 01 12 6
0223 25 25 52 25 0 2 20 45 12 6
0232 30 30 21 30 0 1 30 23 12 6
0234 30 30 52 30 0 2 30 21 12 6
0245 44 44 21 43 1 1 40 54 12 6
0245 41 41 52 41 0 2 40 01 12 6
0254 55 55 21 51 1 1 52 25 12 6
0250 52 52 52 52 0 2 22 23 12 6
0202 00 00 21 00 0 0 02 45 12 6
0202 04 04 52 04 0 0 42 40 12 6
0214 15 15 21 11 1 1 10 20 12 6
0213 15 15 52 15 0 2 10 40 12 6
0220 22 22 21 22 0 2 20 02 12 6
0224 20 20 52 20 0 2 20 40 12 6
0235 34 34 21 33 1 1 30 23 12 6
0235 31 31 52 31 0 2 30 21 12 6
0241 43 43 21 44 1 1 32 32 12 6
0240 42 42 52 42 0 2 22 33 12 6
0253 51 51 21 55 1 1 50 02 12 6
0251 53 53 52 53 0 2 50 40 12 6
0203 01 01 21 05 1 0 00 15 12 6
0203 05 05 52 05 0 1 00 14 12 6
0215 14 14 21 13 1 1 42 52 12 6
0214 10 10 52 10 0 2 02 52 12 6
0221 23 23 21 24 1 1 32 43 12 6
0225 21 21 52 21 0 2 12 42 12 6
0234 35 35 21 31 1 1 52 50 12 6
0230 32 32 52 32 0 2 22 54 12 6
0240 42 42 21 42 0 2 40 52 12 6
0241 43 43 52 43 0 2 40 03 12 6
0252 50 50 21 50 0 1 02 52 12 6
0252 54 54 52 54 0 1 42 50 12 6
0204 05 05 21 01 1 0 52 12 12 6
0204 00 00 52 00 0 1 02 15 12 6
0212 10 10 21 10 0 1 10 30 12 6
0215 11 11 52 11 0 2 10 30 12 6
0225 24 24 21 23 1 1 20 22 12 6
0220 22 22 52 22 0 2 20 20 12 6
0230 32 32 21 32 0 2 30 51 12 6
0231 33 33 52 33 0 2 30 42 12 6
0243 41 41 21 45 1 1 40 04 12 6
0242 44 44 52 44 0 1 40 15 12 6
0251 53 53 21 54 1 1 32 33 12 6
0253 55 55 52 55 0 2 52 34 12 6
0205 04 04 21 03 1 0 00 20 12 6
0205 01 01 52 01 0 1 00 24 12 6
0213 11 11 21 15 1 1 10 42 12 6
0210 12 12 52 12 0 2 10 05 12 6
0224 25 25 21 21 1 1 20 05 12 6
0221 23 23 52 23 0 2 20 43 12 6
0231 33 33 21 34 1 1 30 01 12 6
0232 34 34 52 34 0 1 30 05 12 6
0242 40 40 21 40 0 1 40 05 12 6
0243 45 45 52 45 0 2 40 10 12 6
0250 52 52 21 52 0 2 22 33 12 6
0254 50 50 52 50 0 2 02 34 12 6
1400 14 14 21 14 0 2 11 10 12 6
1300 13 13 52 13 0 2 11 12 12 6
1411 05 05 21 02 1 0 01 54 12 6
1311 24 24 52 24 0 1 21 50 12 6
1422 41 41 21 35 2 0 41 11 12 6
1322 35 35 52 35 0 2 31 15 12 6
1433 50 50 21 20 1 1 51 14 12 6
1333 40 40 52 40 0 1 41 50 12 6
1444 23 23 21 53 1 0 34 24 12 6
1344 51 51 52 51 0 2 13 50 12 6
1455 32 32 21 41 2 0 24 34 12 6
1355 02 02 52 02 0 2 23 01 12 6
1401 15 15 21 12 1 1 11 50 12 6
1301 14 14 52 14 0 2 11 40 12 6
1410 04 04 21 04 0 1 01 00 12 6
1312 25 25 52 25 0 1 21 24 12 6
1423 40 40 21 30 1 1 41 11 12 6
1323 30 30 52 30 0 1 31 15 12 6
1432 51 51 21 25 2 0 51 31 12 6
1334 41 41 52 41 0 2 41 05 12 6
1445 22 22 21 51 2 0 24 12 12 6
1345 52 52 52 52 0 2 23 35 12 6
1454 33 33 21 43 1 0 31 21 12 6
1350 03 03 52 03 0 2 01 35 12 6
1402 11 11 21 15 1 1 14 25 12 6
1302 15 15 52 15 0 2 53 25 12 6
1414 03 03 21 03 0 0 34 15 12 6
1313 20 20 52 20 0 0 03 14 12 6
1420 44 44 21 34 1 1 41 34 12 6
1324 31 31 52 31 0 2 31 14 12 6
1435 52 52 21 21 2 0 51 55 12 6
1335 42 42 52 42 0 2 41 41 12 6
1441 25 25 21 52 2 0 54 13 12 6
1340 53 53 52 53 0 2 33 11 12 6
1453 30 30 21 40 1 1 04 00 12 6
1351 04 04 52 04 0 2 43 23 12 6
1403 10 10 21 10 0 2 04 31 12 6
1303 10 10 52 10 0 1 03 31 12 6
1415 02 02 21 01 1 0 24 51 12 6
1314 21 21 52 21 0 1 13 41 12 6
1421 45 45 21 32 2 0 54 44 12 6
1325 32 32 52 32 0 2 23 31 12 6
1434 53 53 21 23 1 0 51 24 12 6
1330 43 43 52 43 0 2 41 54 12 6
1440 24 24 21 54 1 1 21 01 12 6
1341 54 54 52 54 0 2 51 22 12 6
1452 31 31 21 45 2 0 31 00 12 6
1352 05 05 52 05 0 2 01 23 12 6
1404 13 13 21 13 0 1 34 53 12 6
1304 11 11 52 11 0 2 13 54 12 6
1412 01 01 21 05 1 0 14 04 12 6
1315 22 22 52 22 0 1 23 25 12 6
1425 42 42 21 31 2 0 41 30 12 6
1320 33 33 52 33 0 2 31 04 12 6
1430 54 54 21 24 1 1 51 53 12 6
1331 44 44 52 44 0 2 41 43 12 6
1443 20 20 21 50 1 1 21 01 12 6
1342 55 55 52 55 0 2 51 10 12 6
1451 35 35 21 42 2 0 31 24 12 6
1353 00 00 52 00 0 1 01 32 12 6
1405 12 12 21 11 1 1 24 03 12 6
1305 12 12 52 12 0 2 23 00 12 6
1413 00 00 21 00 0 1 04 52 12 6
1310 23 23 52 23 0 1 33 55 12 6
1424 43 43 21 33 1 0 41 22 12 6
1321 34 34 52 34 0 2 31 22 12 6
1431 55 55 21 22 2 0 51 30 12 6
1332 45 45 52 45 0 2 41 33 12 6
1442 21 21 21 55 2 0 21 11 12 6
1343 50 50 52 50 0 1 51 33 12 6
1450 34 34 21 44 1 1 31 12 12 6
1354 01 01 52 01 0 2 01 12 12 6
2000 20 20 21 20 0 1 22 02 12 6
2400 24 24 52 24 0 2 22 02 12 6
2011 31 31 21 41 1 1 10 50 12 6
2411 35 35 52 35 0 2 54 51 12 6
2022 02 02 21 02 0 1 20 43 12 6
2422 40 40 52 40 0 1 04 15 12 6
2033 13 13 21 53 1 1 30 05 12 6
2433 51 51 52 51 0 2 14 13 12 6
2044 54 54 21 14 1 1 52 05 12 6
2444 02 02 52 02 0 1 02 44 12 6
2055 45 45 21 35 1 1 50 33 12 6
2455 13 13 52 13 0 2 34 34 12 6
2001 21 21 21 21 0 2 10 34 12 6
2401 25 25 52 25 0 2 54 30 12 6
2010 30 30 21 40 1 0 00 25 12 6
2412 30 30 52 30 0 2 04 41 12 6
2023 03 03 21 03 0 1 02 15 12 6
2423 41 41 52 41 0 1 42 53 12 6
2032 12 12 21 52 1 1 20 42 12 6
2434 52 52 52 52 0 1 24 10 12 6
2045 55 55 21 15 1 1 50 33 12 6
2445 03 03 52 03 0 2 34 25 12 6
2054 44 44 21 34 1 1 42 11 12 6
2450 14 14 52 14 0 2 12 50 12 6
2002 22 22 21 22 0 2 20 55 12 6
2402 20 20 52 20 0 2 04 53 12 6
2014 34 34 21 44 1 1 40 30 12 6
2413 31 31 52 31 0 2 14 30 12 6
2020 00 00 21 00 0 0 02 55 12 6
2424 42 42 52 42 0 0 42 53 12 6
2035 15 15 21 55 1 1 12 52 12 6
2435 53 53 52 53 0 2 52 42 12 6
2041 51 51 21 11 1 1 10 10 12 6
2440 04 04 52 04 0 2 44 55 12 6
2053 43 43 21 33 1 1 30 25 12 6
2451 15 15 52 15 0 2 54 31 12 6
2003 23 23 21 23 0 2 30 10 12 6
2403 21 21 52 21 0 2 14 10 12 6
2015 35 35 21 45 1 1 32 30 12 6
2414 32 32 52 32 0 1 32 30 12 6
2021 01 01 21 01 0 1 10 10 12 6
2425 43 43 52 43 0 1 34 05 12 6
2034 14 14 21 54 1 1 40 14 12 6
2430 54 54 52 54 0 2 44 54 12 6
2040 50 50 21 10 1 0 52 53 12 6
2441 05 05 52 05 0 2 02 00 12 6
2052 42 42 21 32 1 1 42 42 12 6
2452 10 10 52 10 0 2 12 10 12 6
2004 24 24 21 24 0 2 40 50 12 6
2404 22 22 52 22 0 1 24 55 12 6
2012 32 32 21 42 1 1 32 45 12 6
2415 33 33 52 33 0 2 32 00 12 6
2025 05 05 21 05 0 1 50 31 12 6
2420 44 44 52 44 0 1 44 11 12 6
2030 10 10 21 50 1 0 12 01 12 6
2431 55 55 52 55 0 2 52 11 12 6
2043 53 53 21 13 1 1 30 41 12 6
2442 00 00 52 00 0 2 04 44 12 6
2051 41 41 21 31 1 1 42 40 12 6
2453 11 11 52 11 0 2 12 12 12 6
2005 25 25 21 25 0 2 50 20 12 6
2405 23 23 52 23 0 2 34 24 12 6
2013 33 33 21 43 1 1 30 22 12 6
2410 34 34 52 34 0 2 44 45 12 6
2024 04 04 21 04 0 1 40 04 12 6
2421 45 45 52 45 0 1 54 45 12 6
2031 11 11 21 51 1 1 10 55 12 6
2432 50 50 52 50 0 2 04 45 12 6
2042 52 52 21 12 1 1 52 34 12 6
2443 01 01 52 01 0 2 02 23 12 6
2050 40 40 21 30 1 0 42 40 12 6
2454 12 12 52 12 0 1 12 12 12 6
3500 35 35 21 35 0 2 55 24 12 6
3500 35 35 52 35 0 2 55 40 12 6
3511 24 24 21 53 2 0 45 00 12 6
3511 40 40 52 40 0 2 05 14 12 6
3522 53 53 21 14 2 0 35 51 12 6
3522 51 51 52 51 0 2 15 52 12 6
3533 42 42 21 41 1 0 43 13 12 6
3533 02 02 52 02 0 1 03 21 12 6
3544 01 01 21 02 1 1 15 15 12 6
3544 13 13 52 13 0 2 35 30 12 6
3555 10 10 21 20 1 0 13 12 12 6
3555 24 24 52 24 0 1 23 25 12 6
3501 34 34 21 33 1 1 45 02 12 6
3501 30 30 52 30 0 2 05 04 12 6
3510 25 25 21 55 1 1 23 42 12 6
3512 41 41 52 41 0 2 43 04 12 6
3523 52 52 21 11 2 0 25 05 12 6
3523 52 52 52 52 0 2 25 42 12 6
3532 43 43 21 44 1 0 43 41 12 6
3534 03 03 52 03 0 1 03 04 12 6
3545 00 00 21 00 0 1 03 20 12 6
3545 14 14 52 14 0 1 13 53 12 6
3554 11 11 21 22 2 0 13 24 12 6
3550 25 25 52 25 0 2 23 31 12 6
3502 33 33 21 34 1 1 33 42 12 6
3502 31 31 52 31 0 2 33 02 12 6
3514 21 21 21 52 2 0 23 10 12 6
3513 42 42 52 42 0 2 43 10 12 6
3520 55 55 21 15 1 1 53 10 12 6
3524 53 53 52 53 0 2 53 05 12 6
3535 40 40 21 40 0 0 43 54 12 6
3535 04 04 52 04 0 0 03 54 12 6
3541 04 04 21 03 1 1 45 50 12 6
3540 15 15 52 15 0 2 55 05 12 6
3553 12 12 21 21 2 0 25 45 12 6
3551 20 20 52 20 0 2 05 10 12 6
3503 32 32 21 31 1 1 33 42 12 6
3503 32 32 52 32 0 2 33 02 12 6
3515 20 20 21 50 1 0 05 34 12 6
3514 43 43 52 43 0 2 35 30 12 6
3521 54 54 21 13 2 0 53 33 12 6
3525 54 54 52 54 0 1 53 31 12 6
3534 41 41 21 42 1 0 43 13 12 6
3530 05 05 52 05 0 1 03 21 12 6
3540 05 05 21 05 0 2 55 04 12 6
3541 10 10 52 10 0 2 05 11 12 6
3552 13 13 21 24 2 0 35 55 12 6
3552 21 21 52 21 0 2 15 55 12 6
3504 31 31 21 32 1 1 15 35 12 6
3504 33 33 52 33 0 2 35 35 12 6
3512 23 23 21 54 2 0 35 43 12 6
3515 44 44 52 44 0 1 45 03 12 6
3525 50 50 21 10 1 0 53 40 12 6
3520 55 55 52 55 0 2 53 34 12 6
3530 45 45 21 45 0 1 55 44 12 6
3531 00 00 52 00 0 1 05 01 12 6
3543 02 02 21 01 1 1 25 31 12 6
3542 11 11 52 11 0 2 15 33 12 6
3551 14 14 21 23 2 0 45 21 12 6
3553 22 22 52 22 0 2 25 34 12 6
3505 30 30 21 30 0 1 05 53 12 6
3505 34 34 52 34 0 1 45 51 12 6
3513 22 22 21 51 2 0 23 52 12 6
3510 45 45 52 45 0 2 43 52 12 6
3524 51 51 21 12 2 0 53 35 12 6
3521 50 50 52 50 0 2 53 13 12 6
3531 44 44 21 43 1 0 45 20 12 6
3532 01 01 52 01 0 1 15 43 12 6
3542 03 03 21 04 1 1 35 31 12 6
3543 12 12 52 12 0 2 25 33 12 6
3550 15 15 21 25 1 1 55 44 12 6
3554 23 23 52 23 0 2 35 01 12 6
4100 41 41 21 41 0 2 44 43 12 6
4000 40 40 52 40 0 1 44 42 12 6
4111 50 50 21 20 1 0 54 40 12 6
4011 51 51 52 51 0 2 54 41 12 6
4122 14 14 21 53 2 0 14 15 12 6
4022 02 02 52 02 0 2 04 04 12 6
4133 05 05 21 02 1 1 04 43 12 6
4033 13 13 52 13 0 2 14 04 12 6
4144 32 32 21 35 1 0 34 42 12 6
4044 24 24 52 24 0 1 24 44 12 6
4155 23 23 21 14 2 0 24 55 12 6
4055 35 35 52 35 0 2 34 50 12 6
4101 40 40 21 40 0 1 44 05 12 6
4001 41 41 52 41 0 2 44 13 12 6
4110 51 51 21 21 1 1 54 02 12 6
4012 52 52 52 52 0 2 54 21 12 6
4123 15 15 21 52 2 0 14 30 12 6
4023 03 03 52 03 0 2 04 20 12 6
4132 04 04 21 03 1 1 04 05 12 6
4034 14 14 52 14 0 2 14 10 12 6
4145 33 33 21 34 1 0 31 20 12 6
4045 25 25 52 25 0 1 50 33 12 6
4154 22 22 21 15 2 0 21 55 12 6
4050 30 30 52 30 0 1 00 50 12 6
4102 44 44 21 43 1 1 41 50 12 6
4002 42 42 52 42 0 2 20 51 12 6
4114 52 52 21 25 2 0 21 33 12 6
4013 53 53 52 53 0 2 30 25 12 6
4120 11 11 21 51 1 1 11 05 12 6
4024 04 04 52 04 0 2 40 44 12 6
4135 03 03 21 04 1 1 31 53 12 6
4035 15 15 52 15 0 2 50 54 12 6
4141 30 30 21 30 0 0 34 13 12 6
4040 20 20 52 20 0 0 24 00 12 6
4153 25 25 21 12 2 0 24 12 12 6
4051 31 31 52 31 0 2 34 01 12 6
4103 45 45 21 42 1 1 51 41 12 6
4003 43 43 52 43 0 2 30 40 12 6
4115 53 53 21 24 2 0 31 30 12 6
4014 54 54 52 54 0 2 40 34 12 6
4121 10 10 21 50 1 0 01 25 12 6
4025 05 05 52 05 0 2 50 23 12 6
4134 02 02 21 05 1 1 21 10 12 6
4030 10 10 52 10 0 1 00 05 12 6
4140 31 31 21 31 0 1 11 44 12 6
4041 21 21 52 21 0 1 10 45 12 6
4152 24 24 21 13 2 0 24 51 12 6
4052 32 32 52 32 0 2 34 50 12 6
4104 42 42 21 45 1 1 44 50 12 6
4004 44 44 52 44 0 2 44 51 12 6
4112 54 54 21 23 2 0 41 33 12 6
4015 55 55 52 55 0 2 50 35 12 6
4125 13 13 21 54 2 0 31 03 12 6
4020 00 00 52 00 0 1 00 15 12 6
4130 01 01 21 01 0 2 04 15 12 6
4031 11 11 52 11 0 2 14 51 12 6
4143 35 35 21 32 1 0 34 52 12 6
4042 22 22 52 22 0 1 24 02 12 6
4151 20 20 21 10 1 0 24 34 12 6
4053 33 33 52 33 0 2 34 23 12 6
4105 43 43 21 44 1 1 31 23 12 6
4005 45 45 52 45 0 2 50 35 12 6
4113 55 55 21 22 2 0 54 33 12 6
4010 50 50 52 50 0 1 54 25 12 6
4124 12 12 21 55 2 0 21 30 12 6
4021 01 01 52 01 0 2 10 20 12 6
4131 00 00 21 00 0 1 04 02 12 6
4032 12 12 52 12 0 2 14 14 12 6
4142 34 34 21 33 1 0 41 13 12 6
4043 23 23 52 23 0 1 30 00 12 6
4150 21 21 21 11 1 1 11 55 12 6
4054 34 34 52 34 0 2 40 50 12 6
5300 53 53 21 53 0 2 33 13 12 6
5100 51 51 52 51 0 2 11 10 12 6
5311 42 42 21 35 2 0 45 20 12 6
5111 02 02 52 02 0 1 05 43 12 6
5322 35 35 21 41 2 0 53 10 12 6
5122 13 13 52 13 0 2 31 05 12 6
5333 24 24 21 14 1 0 43 32 12 6
5133 24 24 52 24 0 2 41 32 12 6
5344 10 10 21 20 1 1 03 20 12 6
5144 35 35 52 35 0 2 51 54 12 6
5355 01 01 21 02 1 0 05 05 12 6
5155 40 40 52 40 0 1 45 43 12 6
5301 52 52 21 55 1 1 55 30 12 6
5101 52 52 52 52 0 1 55 33 12 6
5310 43 43 21 33 1 1 33 34 12 6
5112 03 03 52 03 0 2 31 14 12 6
5323 34 34 21 44 1 0 43 44 12 6
5123 14 14 52 14 0 2 41 33 12 6
5332 25 25 21 11 2 0 53 05 12 6
5134 25 25 52 25 0 2 51 43 12 6
5345 11 11 21 22 2 0 13 34 12 6
5145 30 30 52 30 0 2 01 22 12 6
5354 00 00 21 00 0 1 03 15 12 6
5150 41 41 52 41 0 1 11 34 12 6
5302 55 55 21 51 1 1 53 10 12 6
5102 53 53 52 53 0 2 31 35 12 6
5314 40 40 21 30 1 1 45 52 12 6
5113 04 04 52 04 0 2 05 52 12 6
5320 33 33 21 43 1 1 33 33 12 6
5124 15 15 52 15 0 2 51 15 12 6
5335 21 21 21 12 2 0 13 51 12 6
5135 20 20 52 20 0 2 01 45 12 6
5341 12 12 21 25 2 0 23 00 12 6
5140 31 31 52 31 0 2 11 12 12 6
5353 04 04 21 04 0 0 43 15 12 6
5151 42 42 52 42 0 0 21 34 12 6
5303 54 54 21 54 0 1 55 24 12 6
5103 54 54 52 54 0 2 55 24 12 6
5315 41 41 21 32 2 0 13 32 12 6
5114 05 05 52 05 0 2 51 35 12 6
5321 32 32 21 45 2 0 35 04 12 6
5125 10 10 52 10 0 2 15 42 12 6
5334 20 20 21 10 1 1 03 24 12 6
5130 21 21 52 21 0 2 11 24 12 6
5340 13 13 21 23 1 1 33 23 12 6
5141 32 32 52 32 0 1 21 51 12 6
5352 05 05 21 01 1 0 53 15 12 6
5152 43 43 52 43 0 1 31 34 12 6
5304 50 50 21 50 0 2 55 45 12 6
5104 55 55 52 55 0 2 55 41 12 6
5312 45 45 21 31 2 0 45 05 12 6
5115 00 00 52 00 0 2 05 25 12 6
5325 31 31 21 42 2 0 35 02 12 6
5120 11 11 52 11 0 2 15 41 12 6
5330 23 23 21 13 1 1 25 02 12 6
5131 22 22 52 22 0 1 25 14 12 6
5343 14 14 21 24 1 0 43 13 12 6
5142 33 33 52 33 0 2 31 30 12 6
5351 02 02 21 05 1 0 23 54 12 6
5153 44 44 52 44 0 1 41 52 12 6
5305 51 51 21 52 1 1 55 01 12 6
5105 50 50 52 50 0 2 55 40 12 6
5313 44 44 21 34 1 0 45 34 12 6
5110 01 01 52 01 0 2 05 14 12 6
5324 30 30 21 40 1 1 03 40 12 6
5121 12 12 52 12 0 1 21 04 12 6
5331 22 22 21 15 2 0 25 54 12 6
5132 23 23 52 23 0 2 25 54 12 6
5342 15 15 21 21 2 0 15 25 12 6
5143 34 34 52 34 0 2 35 53 12 6
5350 03 03 21 03 0 1 05 30 12 6
5154 45 45 52 45 0 1 45 12 12 6
0300 03 03 21 03 0 1 33 03 12 6
0300 03 03 52 03 0 1 33 03 12 6
0311 12 12 21 15 1 1 23 13 12 6
0311 14 14 52 14 0 2 43 15 12 6
0322 25 25 21 21 1 1 53 22 12 6
0322 25 25 52 25 0 2 53 22 12 6
0333 34 34 21 34 0 1 30 43 12 6
0333 30 30 52 30 0 1 30 44 12 6
0344 40 40 21 40 0 2 40 21 12 6
0344 41 41 52 41 0 2 40 23 12 6
0355 51 51 21 52 1 1 50 55 12 6
0355 52 52 52 52 0 2 50 55 12 6
0301 02 02 21 05 1 0 23 01 12 6
0301 04 04 52 04 0 1 43 01 12 6
0310 13 13 21 13 0 2 33 01 12 6
0312 15 15 52 15 0 2 53 23 12 6
0323 24 24 21 24 0 1 20 05 12 6
0323 20 20 52 20 0 1 20 05 12 6
0332 35 35 21 31 1 1 30 55 12 6
0334 31 31 52 31 0 2 30 55 12 6
0345 41 41 21 42 1 1 13 45 12 6
0345 42 42 52 42 0 2 23 45 12 6
0354 50 50 21 50 0 2 03 54 12 6
0350 53 53 52 53 0 2 33 50 12 6
0302 05 05 21 01 1 0 00 41 12 6
0302 05 05 52 05 0 1 00 40 12 6
0314 10 10 21 10 0 2 03 24 12 6
0313 10 10 52 10 0 1 03 20 12 6
0320 23 23 21 23 0 2 33 10 12 6
0324 21 21 52 21 0 2 13 10 12 6
0335 31 31 21 32 1 1 13 04 12 6
0335 32 32 52 32 0 2 23 00 12 6
0341 42 42 21 45 1 1 40 21 12 6
0340 43 43 52 43 0 2 40 23 12 6
0353 54 54 21 54 0 1 50 35 12 6
0351 54 54 52 54 0 2 50 02 12 6
0303 04 04 21 04 0 0 00 51 12 6
0303 00 00 52 00 0 0 00 52 12 6
0315 11 11 21 12 1 1 13 24 12 6
0314 11 11 52 11 0 2 13 20 12 6
0321 22 22 21 25 1 1 20 40 12 6
0325 22 22 52 22 0 2 20 30 12 6
0334 30 30 21 30 0 2 30 03 12 6
0330 33 33 52 33 0 2 30 14 12 6
0340 43 43 21 43 0 2 40 03 12 6
0341 44 44 52 44 0 2 40 14 12 6
0352 55 55 21 51 1 1 53 21 12 6
0352 55 55 52 55 0 2 53 30 12 6
0304 00 00 21 00 0 1 03 12 12 6
0304 01 01 52 01 0 1 13 15 12 6
0312 15 15 21 11 1 1 53 24 12 6
0315 12 12 52 12 0 2 23 20 12 6
0325 21 21 21 22 1 1 13 42 12 6
0320 23 23 52 23 0 2 33 43 12 6
0330 33 33 21 33 0 2 30 30 12 6
0331 34 34 52 34 0 2 30 31 12 6
0343 44 44 21 44 0 1 43 21 12 6
0342 45 45 52 45 0 2 53 23 12 6
0351 52 52 21 55 1 1 23 51 12 6
0353 50 50 52 50 0 1 03 53 12 6
0305 01 01 21 02 1 0 13 25 12 6
0305 02 02 52 02 0 1 23 25 12 6
0313 14 14 21 14 0 1 43 42 12 6
0310 13 13 52 13 0 2 33 05 12 6
0324 20 20 21 20 0 2 03 31 12 6
0321 24 24 52 24 0 2 43 32 12 6
0331 32 32 21 35 1 1 23 04 12 6
0332 35 35 52 35 0 2 53 00 12 6
0342 45 45 21 41 1 1 53 44 12 6
0343 40 40 52 40 0 1 03 45 12 6
0350 53 53 21 53 0 2 33 31 12 6
0354 51 51 52 51 0 2 13 05 12 6
1500 15 15 21 15 0 2 55 23 12 6
1400 14 14 52 14 0 2 44 23 12 6
1511 04 04 21 03 1 0 01 54 12 6
1411 25 25 52 25 0 1 21 50 12 6
1522 43 43 21 34 2 0 41 24 12 6
1422 30 30 52 30 0 2 31 23 12 6
1533 52 52 21 21 2 0 25 33 12 6
1433 41 41 52 41 0 2 14 00 12 6
1544 21 21 21 52 2 0 21 34 12 6
1444 52 52 52 52 0 1 51 01 12 6
1555 30 30 21 40 1 0 31 02 12 6
1455 03 03 52 03 0 2 01 24 12 6
1501 14 14 21 13 1 1 45 33 12 6
1401 15 15 52 15 0 2 54 35 12 6
1510 05 05 21 05 0 1 55 11 12 6
1412 20 20 52 20 0 1 04 13 12 6
1523 42 42 21 31 2 0 41 43 12 6
1423 31 31 52 31 0 2 31 35 12 6
1532 53 53 21 24 2 0 35 51 12 6
1434 42 42 52 42 0 1 24 44 12 6
1545 20 20 21 50 1 0 05 51 12 6
1445 53 53 52 53 0 2 34 02 12 6
1554 31 31 21 42 2 0 15 41 12 6
1450 04 04 52 04 0 2 44 35 12 6
1502 13 13 21 14 1 1 11 51 12 6
1402 10 10 52 10 0 2 11 52 12 6
1514 01 01 21 02 1 0 01 43 12 6
1413 21 21 52 21 0 1 21 03 12 6
1520 45 45 21 35 1 1 55 50 12 6
1424 32 32 52 32 0 1 24 43 12 6
1535 50 50 21 20 1 0 51 44 12 6
1435 43 43 52 43 0 2 41 33 12 6
1541 24 24 21 53 2 0 21 03 12 6
1440 54 54 52 54 0 2 51 23 12 6
1553 32 32 21 41 2 0 31 44 12 6
1451 05 05 52 05 0 2 01 14 12 6
1503 12 12 21 11 1 1 25 21 12 6
1403 11 11 52 11 0 2 14 52 12 6
1515 00 00 21 00 0 0 01 31 12 6
1414 22 22 52 22 0 0 21 04 12 6
1521 44 44 21 33 2 0 41 02 12 6
1425 33 33 52 33 0 2 31 42 12 6
1534 51 51 21 22 2 0 51 01 12 6
1430 44 44 52 44 0 2 41 15 12 6
1540 25 25 21 55 1 1 55 55 12 6
1441 55 55 52 55 0 2 54 45 12 6
1552 33 33 21 44 2 0 35 10 12 6
1452 00 00 52 00 0 2 04 13 12 6
1504 11 11 21 12 1 1 11 53 12 6
1404 12 12 52 12 0 1 11 54 12 6
1512 03 03 21 04 1 0 01 02 12 6
1415 23 23 52 23 0 1 21 21 12 6
1525 40 40 21 30 1 0 05 01 12 6
1420 34 34 52 34 0 2 44 21 12 6
1530 55 55 21 25 1 1 51 00 12 6
1431 45 45 52 45 0 2 41 22 12 6
1543 22 22 21 51 2 0 25 54 12 6
1442 50 50 52 50 0 2 04 05 12 6
1551 34 34 21 43 2 0 45 23 12 6
1453 01 01 52 01 0 2 14 51 12 6
1505 10 10 21 10 0 1 11 15 12 6
1405 13 13 52 13 0 2 11 14 12 6
1513 02 02 21 01 1 0 01 52 12 6
1410 24 24 52 24 0 1 21 55 12 6
1524 41 41 21 32 2 0 15 00 12 6
1421 35 35 52 35 0 2 54 44 12 6
1531 54 54 21 23 2 0 51 43 12 6
1432 40 40 52 40 0 2 41 00 12 6
1542 23 23 21 54 2 0 35 33 12 6
1443 51 51 52 51 0 2 14 22 12 6
1550 35 35 21 45 1 1 31 41 12 6
1454 02 02 52 02 0 1 01 35 12 6
2100 21 21 21 21 0 2 11 14 12 6
2500 25 25 52 25 0 2 55 13 12 6
2111 30 30 21 40 1 0 01 13 12 6
2511 30 30 52 30 0 2 05 13 12 6
2122 04 04 21 03 1 0 02 50 12 6
2522 41 41 52 41 0 1 42 05 12 6
2133 15 15 21 52 2 0 51 31 12 6
2533 52 52 52 52 0 2 25 35 12 6
2144 52 52 21 15 2 0 21 40 12 6
2544 03 03 52 03 0 2 35 12 12 6
2155 43 43 21 34 2 0 42 54 12 6
2555 14 14 52 14 0 1 12 02 12 6
2101 20 20 21 20 0 1 01 52 12 6
2501 20 20 52 20 0 2 05 52 12 6
2110 31 31 21 41 1 1 32 42 12 6
2512 31 31 52 31 0 2 32 15 12 6
2123 05 05 21 02 1 0 02 32 12 6
2523 42 42 52 42 0 1 42 32 12 6
2132 14 14 21 53 2 0 12 12 12 6
2534 53 53 52 53 0 2 52 52 12 6
2145 53 53 21 14 2 0 31 44 12 6
2545 04 04 52 04 0 1 45 41 12 6
2154 42 42 21 35 2 0 21 23 12 6
2550 15 15 52 15 0 2 55 24 12 6
2102 24 24 21 23 1 1 22 15 12 6
2502 21 21 52 21 0 2 22 52 12 6
2114 32 32 21 45 2 0 21 03 12 6
2513 32 32 52 32 0 2 25 20 12 6
2120 01 01 21 01 0 1 02 13 12 6
2524 43 43 52 43 0 1 42 54 12 6
2135 13 13 21 54 2 0 12 25 12 6
2535 54 54 52 54 0 1 52 22 12 6
2141 50 50 21 10 1 0 52 03 12 6
2540 05 05 52 05 0 2 02 45 12 6
2153 45 45 21 32 2 0 51 54 12 6
2551 10 10 52 10 0 2 05 02 12 6
2103 25 25 21 22 1 1 22 52 12 6
2503 22 22 52 22 0 2 22 03 12 6
2115 33 33 21 44 2 0 31 14 12 6
2514 33 33 52 33 0 2 35 53 12 6
2121 00 00 21 00 0 0 01 24 12 6
2525 44 44 52 44 0 0 45 21 12 6
2134 12 12 21 55 2 0 12 51 12 6
2530 55 55 52 55 0 2 52 00 12 6
2140 51 51 21 11 1 1 11 03 12 6
2541 00 00 52 00 0 2 05 45 12 6
2152 44 44 21 33 2 0 42 35 12 6
2552 11 11 52 11 0 2 12 35 12 6
2104 22 22 21 25 1 1 21 24 12 6
2504 23 23 52 23 0 2 35 22 12 6
2112 34 34 21 43 2 0 32 45 12 6
2515 34 34 52 34 0 1 32 00 12 6
2125 03 03 21 04 1 0 31 31 12 6
2520 45 45 52 45 0 1 55 11 12 6
2130 11 11 21 51 1 1 12 32 12 6
2531 50 50 52 50 0 2 52 33 12 6
2143 55 55 21 12 2 0 52 03 12 6
2542 01 01 52 01 0 2 02 45 12 6
2151 40 40 21 30 1 0 01 20 12 6
2553 12 12 52 12 0 2 25 33 12 6
2105 23 23 21 24 1 1 31 30 12 6
2505 24 24 52 24 0 1 45 34 12 6
2113 35 35 21 42 2 0 32 11 12 6
2510 35 35 52 35 0 2 32 12 12 6
2124 02 02 21 05 1 0 02 12 12 6
2521 40 40 52 40 0 1 42 01 12 6
2131 10 10 21 50 1 0 01 00 12 6
2532 51 51 52 51 0 2 15 44 12 6
2142 54 54 21 13 2 0 52 40 12 6
2543 02 02 52 02 0 2 02 45 12 6
2150 41 41 21 31 1 1 42 34 12 6
2554 13 13 52 13 0 2 12 01 12 6
3400 34 34 21 34 0 2 33 03 12 6
3000 30 30 52 30 0 1 33 03 12 6
3411 25 25 21 52 2 0 54 04 12 6
3011 41 41 52 41 0 2 10 25 12 6
3422 51 51 21 15 2 0 14 43 12 6
3022 52 52 52 52 0 2 20 30 12 6
3433 40 40 21 40 0 1 43 34 12 6
3033 03 03 52 03 0 1 03 30 12 6
3444 03 03 21 03 0 1 03 00 12 6
3044 14 14 52 14 0 2 13 12 12 6
3455 12 12 21 21 2 0 13 51 12 6
3055 25 25 52 25 0 2 23 52 12 6
3401 35 35 21 32 1 1 54 12 12 6
3001 31 31 52 31 0 2 10 25 12 6
3410 24 24 21 54 1 1 23 02 12 6
3012 42 42 52 42 0 2 43 15 12 6
3423 50 50 21 10 1 1 53 50 12 6
3023 53 53 52 53 0 2 53 53 12 6
3432 41 41 21 45 1 0 43 53 12 6
3034 04 04 52 04 0 1 03 42 12 6
3445 02 02 21 01 1 1 24 41 12 6
3045 15 15 52 15 0 2 50 42 12 6
3454 13 13 21 23 1 0 13 01 12 6
3050 20 20 52 20 0 1 23 13 12 6
3402 31 31 21 35 1 1 33 03 12 6
3002 32 32 52 32 0 2 33 14 12 6
3414 23 23 21 53 1 0 23 45 12 6
3013 43 43 52 43 0 2 43 05 12 6
3420 54 54 21 14 1 1 53 05 12 6
3024 54 54 52 54 0 2 53 10 12 6
3435 42 42 21 41 1 0 24 55 12 6
3035 05 05 52 05 0 1 50 55 12 6
3441 05 05 21 02 1 1 54 00 12 6
3040 10 10 52 10 0 1 00 12 12 6
3453 10 10 21 20 1 1 04 54 12 6
3051 21 21 52 21 0 2 10 54 12 6
3403 30 30 21 30 0 2 04 25 12 6
3003 33 33 52 33 0 2 30 41 12 6
3415 22 22 21 51 2 0 23 13 12 6
3014 44 44 52 44 0 2 43 20 12 6
3421 55 55 21 12 2 0 54 22 12 6
3025 55 55 52 55 0 2 50 22 12 6
3434 43 43 21 43 0 0 43 43 12 6
3030 00 00 52 00 0 0 03 00 12 6
3440 04 04 21 04 0 2 03 15 12 6
3041 11 11 52 11 0 2 13 23 12 6
3452 11 11 21 25 2 0 13 53 12 6
3052 22 22 52 22 0 2 23 51 12 6
3404 33 33 21 33 0 1 34 44 12 6
3004 34 34 52 34 0 2 40 45 12 6
3412 21 21 21 55 2 0 14 21 12 6
3015 45 45 52 45 0 2 50 45 12 6
3425 52 52 21 11 2 0 53 52 12 6
3020 50 50 52 50 0 1 53 50 12 6
3430 44 44 21 44 0 1 44 44 12 6
3031 01 01 52 01 0 1 10 01 12 6
3443 00 00 21 00 0 2 03 52 12 6
3042 12 12 52 12 0 2 13 50 12 6
3451 15 15 21 22 2 0 54 52 12 6
3053 23 23 52 23 0 2 30 50 12 6
3405 32 32 21 31 1 1 33 12 12 6
3005 35 35 52 35 0 2 33 25 12 6
3413 20 20 21 50 1 1 23 41 12 6
3010 40 40 52 40 0 1 43 04 12 6
3424 53 53 21 13 1 0 34 54 12 6
3021 51 51 52 51 0 2 10 54 12 6
3431 45 45 21 42 1 0 43 23 12 6
3032 02 02 52 02 0 1 03 24 12 6
3442 01 01 21 05 1 1 14 23 12 6
3043 13 13 52 13 0 2 30 51 12 6
3450 14 14 21 24 1 1 13 14 12 6
3054 24 24 52 24 0 2 23 24 12 6
4000 40 40 21 40 0 1 44 25 12 6
4100 41 41 52 41 0 2 44 20 12 6
4011 51 51 21 21 1 1 54 24 12 6
4111 52 52 52 52 0 1 54 31 12 6
4022 12 12 21 52 1 1 14 05 12 6
4122 03 03 52 03 0 2 04 10 12 6
4033 03 03 21 03 0 2 30 43 12 6
4133 14 14 52 14 0 2 41 44 12 6
4044 34 34 21 34 0 1 40 25 12 6
4144 25 25 52 25 0 1 51 53 12 6
4055 25 25 21 15 1 1 50 01 12 6
4155 30 30 52 30 0 2 01 13 12 6
4001 41 41 21 41 0 2 10 42 12 6
4101 42 42 52 42 0 1 21 43 12 6
4010 50 50 21 20 1 0 54 24 12 6
4112 53 53 52 53 0 2 54 31 12 6
4023 13 13 21 53 1 1 30 53 12 6
4123 04 04 52 04 0 2 41 54 12 6
4032 02 02 21 02 0 2 04 22 12 6
4134 15 15 52 15 0 2 14 33 12 6
4045 35 35 21 35 0 1 50 42 12 6
4145 20 20 52 20 0 1 01 43 12 6
4054 24 24 21 14 1 1 24 02 12 6
4150 31 31 52 31 0 2 34 43 12 6
4002 42 42 21 42 0 2 20 51 12 6
4102 43 43 52 43 0 2 31 52 12 6
4014 54 54 21 24 1 1 40 41 12 6
4113 54 54 52 54 0 2 41 42 12 6
4020 10 10 21 50 1 0 14 50 12 6
4124 05 05 52 05 0 2 04 55 12 6
4035 05 05 21 05 0 2 04 43 12 6
4135 10 10 52 10 0 2 14 44 12 6
4041 31 31 21 31 0 1 10 45 12 6
4140 21 21 52 21 0 1 11 44 12 6
4053 23 23 21 13 1 1 24 42 12 6
4151 32 32 52 32 0 1 34 11 12 6
4003 43 43 21 43 0 2 30 44 12 6
4103 44 44 52 44 0 2 41 45 12 6
4015 55 55 21 25 1 1 54 12 12 6
4114 55 55 52 55 0 2 54 12 12 6
4021 11 11 21 51 1 1 14 30 12 6
4125 00 00 52 00 0 2 04 12 12 6
4034 04 04 21 04 0 2 40 22 12 6
4130 11 11 52 11 0 2 11 33 12 6
4040 30 30 21 30 0 0 00 21 12 6
4141 22 22 52 22 0 0 21 34 12 6
4052 22 22 21 12 1 1 20 32 12 6
4152 33 33 52 33 0 2 31 24 12 6
4004 44 44 21 44 0 2 44 25 12 6
4104 45 45 52 45 0 2 44 30 12 6
4012 52 52 21 22 1 1 54 11 12 6
4115 50 50 52 50 0 2 54 13 12 6
4025 15 15 21 55 1 1 14 23 12 6
4120 01 01 52 01 0 2 04 32 12 6
4030 00 00 21 00 0 1 00 30 12 6
4131 12 12 52 12 0 1 21 22 12 6
4043 33 33 21 33 0 1 30 21 12 6
4142 23 23 52 23 0 1 31 34 12 6
4051 21 21 21 11 1 1 24 32 12 6
4153 34 34 52 34 0 2 34 24 12 6
4005 45 45 21 45 0 2 44 20 12 6
4105 40 40 52 40 0 2 44 25 12 6
4013 53 53 21 23 1 1 30 24 12 6
4110 51 51 52 51 0 2 11 31 12 6
4024 14 14 21 54 1 1 40 42 12 6
4121 02 02 52 02 0 1 21 43 12 6
4031 01 01 21 01 0 2 04 30 12 6
4132 13 13 52 13 0 2 14 22 12 6
4042 32 32 21 32 0 1 34 20 12 6
4143 24 24 52 24 0 1 24 52 12 6
4050 20 20 21 10 1 0 24 32 12 6
4154 35 35 52 35 0 2 34 03 12 6
5200 52 52 21 52 0 2 22 42 12 6
5200 52 52 52 52 0 2 22 43 12 6
5211 43 43 21 34 2 0 45 42 12 6
5211 03 03 52 03 0 2 05 04 12 6
5222 30 30 21 40 1 0 02 50 12 6
5222 14 14 52 14 0 1 42 54 12 6
5233 21 21 21 15 2 0 25 45 12 6
5233 25 25 52 25 0 2 25 05 12 6
5244 15 15 21 21 2 0 15 03 12 6
5244 30 30 52 30 0 2 35 45 12 6
5255 04 04 21 03 1 0 42 31 12 6
5255 41 41 52 41 0 1 12 05 12 6
5201 53 53 21 54 1 1 55 04 12 6
5201 53 53 52 53 0 2 55 41 12 6
5210 42 42 21 32 1 1 22 53 12 6
5212 04 04 52 04 0 1 42 53 12 6
5223 31 31 21 45 2 0 35 24 12 6
5223 15 15 52 15 0 2 15 21 12 6
5232 20 20 21 10 1 0 02 44 12 6
5234 20 20 52 20 0 2 02 00 12 6
5245 14 14 21 23 2 0 15 34 12 6
5245 31 31 52 31 0 2 35 12 12 6
5254 05 05 21 01 1 0 52 23 12 6
5250 42 42 52 42 0 1 22 24 12 6
5202 50 50 21 50 0 1 02 15 12 6
5202 54 54 52 54 0 1 42 30 12 6
5214 45 45 21 31 2 0 45 14 12 6
5213 05 05 52 05 0 2 05 31 12 6
5220 32 32 21 42 1 1 22 12 12 6
5224 10 10 52 10 0 2 02 01 12 6
5235 24 24 21 13 2 0 42 51 12 6
5235 21 21 52 21 0 2 12 55 12 6
5241 13 13 21 24 2 0 32 55 12 6
5240 32 32 52 32 0 2 22 50 12 6
5253 01 01 21 05 1 0 12 41 12 6
5251 43 43 52 43 0 1 32 02 12 6
5203 51 51 21 55 1 1 12 21 12 6
5203 55 55 52 55 0 2 52 25 12 6
5215 44 44 21 33 2 0 42 53 12 6
5214 00 00 52 00 0 2 02 53 12 6
5221 33 33 21 44 2 0 35 32 12 6
5225 11 11 52 11 0 2 15 10 12 6
5234 25 25 21 11 2 0 52 44 12 6
5230 22 22 52 22 0 2 22 00 12 6
5240 12 12 21 22 1 1 15 32 12 6
5241 33 33 52 33 0 2 35 24 12 6
5252 00 00 21 00 0 0 05 35 12 6
5252 44 44 52 44 0 0 45 02 12 6
5204 55 55 21 51 1 1 55 15 12 6
5204 50 50 52 50 0 2 55 30 12 6
5212 40 40 21 30 1 0 02 50 12 6
5215 01 01 52 01 0 2 12 52 12 6
5225 34 34 21 43 2 0 42 01 12 6
5220 12 12 52 12 0 2 22 43 12 6
5230 22 22 21 12 1 1 22 25 12 6
5231 23 23 52 23 0 2 32 22 12 6
5243 11 11 21 25 2 0 12 55 12 6
5242 34 34 52 34 0 1 42 50 12 6
5251 03 03 21 04 1 0 05 41 12 6
5253 45 45 52 45 0 1 45 02 12 6
5205 54 54 21 53 1 1 55 30 12 6
5205 51 51 52 51 0 2 55 14 12 6
5213 41 41 21 35 2 0 45 43 12 6
5210 02 02 52 02 0 2 05 04 12 6
5224 35 35 21 41 2 0 52 34 12 6
5221 13 13 52 13 0 2 32 15 12 6
5231 23 23 21 14 2 0 25 51 12 6
5232 24 24 52 24 0 1 25 55 12 6
5242 10 10 21 20 1 0 02 11 12 6
5243 35 35 52 35 0 2 52 34 12 6
5250 02 02 21 02 0 1 05 33 12 6
5254 40 40 52 40 0 1 45 04 12 6
0400 04 04 21 04 0 1 00 11 12 6
0400 04 04 52 04 0 1 00 11 12 6
0411 15 15 21 12 1 1 10 42 12 6
0411 15 15 52 15 0 2 10 43 12 6
0422 21 21 21 25 1 1 14 24 12 6
0422 20 20 52 20 0 2 04 22 12 6
0433 30 30 21 30 0 2 30 51 12 6
0433 31 31 52 31 0 2 30 50 12 6
0444 43 43 21 43 0 1 40 11 12 6
0444 42 42 52 42 0 1 40 13 12 6
0455 52 52 21 51 1 1 24 23 12 6
0455 53 53 52 53 0 2 34 25 12 6
0401 05 05 21 02 1 0 54 52 12 6
0401 05 05 52 05 0 1 54 53 12 6
0410 14 14 21 14 0 2 44 23 12 6
0412 10 10 52 10 0 2 04 45 12 6
0423 20 20 21 20 0 2 04 32 12 6
0423 21 21 52 21 0 2 14 33 12 6
0432 31 31 21 35 1 1 14 23 12 6
0434 32 32 52 32 0 1 24 23 12 6
0445 42 42 21 41 1 1 40 45 12 6
0445 43 43 52 43 0 2 40 45 12 6
0454 53 53 21 53 0 1 50 02 12 6
0450 54 54 52 54 0 2 50 03 12 6
0402 01 01 21 05 1 0 00 04 12 6
0402 00 00 52 00 0 1 00 04 12 6
0414 13 13 21 13 0 1 34 53 12 6
0413 11 11 52 11 0 2 14 54 12 6
0420 24 24 21 24 0 2 20 02 12 6
0424 22 22 52 22 0 1 20 40 12 6
0435 32 32 21 31 1 1 30 02 12 6
0435 33 33 52 33 0 2 30 13 12 6
0441 45 45 21 42 1 1 40 34 12 6
0440 44 44 52 44 0 2 40 35 12 6
0453 50 50 21 50 0 2 04 20 12 6
0451 55 55 52 55 0 2 54 35 12 6
0403 00 00 21 00 0 1 00 30 12 6
0403 01 01 52 01 0 1 00 31 12 6
0415 12 12 21 11 1 1 10 15 12 6
0414 12 12 52 12 0 1 10 14 12 6
0421 25 25 21 22 1 1 20 52 12 6
0425 23 23 52 23 0 2 20 52 12 6
0434 33 33 21 33 0 1 34 21 12 6
0430 34 34 52 34 0 2 44 25 12 6
0440 44 44 21 44 0 2 40 40 12 6
0441 45 45 52 45 0 2 40 40 12 6
0452 51 51 21 55 1 1 50 52 12 6
0452 50 50 52 50 0 2 50 52 12 6
0404 03 03 21 03 0 0 34 15 12 6
0404 02 02 52 02 0 0 24 15 12 6
0412 11 11 21 15 1 1 10 05 12 6
0415 13 13 52 13 0 2 10 05 12 6
0425 22 22 21 21 1 1 24 25 12 6
0420 24 24 52 24 0 2 44 20 12 6
0430 34 34 21 34 0 2 44 33 12 6
0431 35 35 52 35 0 2 54 34 12 6
0443 40 40 21 40 0 2 04 43 12 6
0442 40 40 52 40 0 2 04 42 12 6
0451 55 55 21 52 1 1 54 30 12 6
0453 51 51 52 51 0 2 14 04 12 6
0405 02 02 21 01 1 0 24 21 12 6
0405 03 03 52 03 0 1 34 20 12 6
0413 10 10 21 10 0 2 10 14 12 6
0410 14 14 52 14 0 2 10 10 12 6
0424 23 23 21 23 0 1 34 31 12 6
0421 25 25 52 25 0 2 54 10 12 6
0431 35 35 21 32 1 1 30 05 12 6
0432 30 30 52 30 0 2 30 10 12 6
0442 41 41 21 45 1 1 40 22 12 6
0443 41 41 52 41 0 2 40 24 12 6
0450 54 54 21 54 0 2 44 24 12 6
0454 52 52 52 52 0 1 24 32 12 6
1200 12 12 21 12 0 2 22 40 12 6
1500 15 15 52 15 0 2 55 31 12 6
1211 03 03 21 04 1 0 32 13 12 6
1511 20 20 52 20 0 1 05 10 12 6
1222 40 40 21 30 1 0 41 42 12 6
1522 31 31 52 31 0 2 31 34 12 6
1233 51 51 21 25 2 0 12 35 12 6
1533 42 42 52 42 0 2 25 34 12 6
1244 25 25 21 51 2 0 52 05 12 6
1544 53 53 52 53 0 2 35 12 12 6
1255 34 34 21 43 2 0 42 01 12 6
1555 04 04 52 04 0 1 45 25 12 6
1201 13 13 21 14 1 1 11 11 12 6
1501 10 10 52 10 0 2 11 13 12 6
1210 02 02 21 02 0 1 01 02 12 6
1512 21 21 52 21 0 1 21 21 12 6
1223 41 41 21 35 2 0 12 51 12 6
1523 32 32 52 32 0 2 25 51 12 6
1232 50 50 21 20 1 0 51 52 12 6
1534 43 43 52 43 0 2 41 40 12 6
1245 24 24 21 53 2 0 42 12 12 6
1545 54 54 52 54 0 1 45 35 12 6
1254 35 35 21 41 2 0 31 20 12 6
1550 05 05 52 05 0 2 01 52 12 6
1202 10 10 21 10 0 1 11 03 12 6
1502 11 11 52 11 0 2 11 20 12 6
1214 05 05 21 01 1 0 01 24 12 6
1513 22 22 52 22 0 1 21 54 12 6
1220 42 42 21 32 1 1 41 31 12 6
1524 33 33 52 33 0 2 31 00 12 6
1235 54 54 21 23 2 0 42 11 12 6
1535 44 44 52 44 0 1 45 52 12 6
1241 23 23 21 54 2 0 32 15 12 6
1540 55 55 52 55 0 2 55 13 12 6
1253 31 31 21 45 2 0 12 44 12 6
1551 00 00 52 00 0 2 05 14 12 6
1203 11 11 21 15 1 1 11 42 12 6
1503 12 12 52 12 0 2 11 42 12 6
1215 04 04 21 03 1 0 01 13 12 6
1514 23 23 52 23 0 1 21 10 12 6
1221 43 43 21 34 2 0 41 20 12 6
1525 34 34 52 34 0 1 31 20 12 6
1234 55 55 21 21 2 0 52 22 12 6
1530 45 45 52 45 0 2 55 50 12 6
1240 22 22 21 52 1 1 21 21 12 6
1541 50 50 52 50 0 2 51 51 12 6
1252 30 30 21 40 1 0 31 32 12 6
1552 01 01 52 01 0 2 01 03 12 6
1204 15 15 21 11 1 1 52 14 12 6
1504 13 13 52 13 0 2 35 10 12 6
1212 00 00 21 00 0 0 02 41 12 6
1515 24 24 52 24 0 0 45 05 12 6
1225 44 44 21 33 2 0 42 23 12 6
1520 35 35 52 35 0 2 55 21 12 6
1230 52 52 21 22 1 1 22 13 12 6
1531 40 40 52 40 0 2 05 54 12 6
1243 21 21 21 55 2 0 21 44 12 6
1542 51 51 52 51 0 2 51 35 12 6
1251 33 33 21 44 2 0 32 42 12 6
1553 02 02 52 02 0 2 25 10 12 6
1205 14 14 21 13 1 1 11 21 12 6
1505 14 14 52 14 0 1 11 22 12 6
1213 01 01 21 05 1 0 01 13 12 6
1510 25 25 52 25 0 1 21 10 12 6
1224 45 45 21 31 2 0 52 42 12 6
1521 30 30 52 30 0 2 05 33 12 6
1231 53 53 21 24 2 0 51 43 12 6
1532 41 41 52 41 0 2 41 34 12 6
1242 20 20 21 50 1 0 21 11 12 6
1543 52 52 52 52 0 2 51 33 12 6
1250 32 32 21 42 1 1 31 32 12 6
1554 03 03 52 03 0 2 01 03 12 6
2500 25 25 21 25 0 2 55 40 12 6
2000 20 20 52 20 0 1 00 15 12 6
2511 34 34 21 43 2 0 45 35 12 6
2011 31 31 52 31 0 2 10 32 12 6
2522 03 03 21 04 1 0 35 53 12 6
2022 42 42 52 42 0 1 20 51 12 6
2533 12 12 21 51 2 0 25 05 12 6
2033 53 53 52 53 0 2 30 13 12 6
2544 51 51 21 12 2 0 52 45 12 6
2044 04 04 52 04 0 2 02 40 12 6
2555 40 40 21 30 1 0 05 45 12 6
2055 15 15 52 15 0 2 50 13 12 6
2501 24 24 21 23 1 1 45 25 12 6
2001 21 21 52 21 0 2 10 20 12 6
2510 35 35 21 45 1 1 32 43 12 6
2012 32 32 52 32 0 2 32 03 12 6
2523 02 02 21 01 1 0 02 52 12 6
2023 43 43 52 43 0 1 42 52 12 6
2532 13 13 21 54 2 0 35 04 12 6
2034 54 54 52 54 0 2 40 45 12 6
2545 50 50 21 10 1 0 52 44 12 6
2045 05 05 52 05 0 2 02 41 12 6
2554 41 41 21 32 2 0 15 22 12 6
2050 10 10 52 10 0 1 00 30 12 6
2502 23 23 21 24 1 1 22 25 12 6
2002 22 22 52 22 0 2 22 20 12 6
2514 31 31 21 42 2 0 32 41 12 6
2013 33 33 52 33 0 2 32 10 12 6
2520 05 05 21 05 0 1 02 54 12 6
2024 44 44 52 44 0 1 42 00 12 6
2535 10 10 21 50 1 0 12 30 12 6
2035 55 55 52 55 0 2 52 34 12 6
2541 54 54 21 13 2 0 52 51 12 6
2040 00 00 52 00 0 1 02 04 12 6
2553 42 42 21 31 2 0 25 12 12 6
2051 11 11 52 11 0 2 10 20 12 6
2503 22 22 21 21 1 1 25 03 12 6
2003 23 23 52 23 0 2 30 42 12 6
2515 30 30 21 40 1 0 05 35 12 6
2014 34 34 52 34 0 2 40 32 12 6
2521 04 04 21 03 1 0 02 05 12 6
2025 45 45 52 45 0 1 42 44 12 6
2534 11 11 21 52 2 0 12 43 12 6
2030 50 50 52 50 0 1 52 12 12 6
2540 55 55 21 15 1 1 55 05 12 6
2041 01 01 52 01 0 2 10 10 12 6
2552 43 43 21 34 2 0 42 31 12 6
2052 12 12 52 12 0 2 12 05 12 6
2504 21 21 21 22 1 1 15 31 12 6
2004 24 24 52 24 0 2 40 33 12 6
2512 33 33 21 44 2 0 32 13 12 6
2015 35 35 52 35 0 2 32 54 12 6
2525 00 00 21 00 0 0 02 05 12 6
2020 40 40 52 40 0 0 42 44 12 6
2530 15 15 21 55 1 1 55 04 12 6
2031 51 51 52 51 0 2 10 45 12 6
2543 52 52 21 11 2 0 52 15 12 6
2042 02 02 52 02 0 2 02 51 12 6
2551 44 44 21 33 2 0 42 32 12 6
2053 13 13 52 13 0 2 12 30 12 6
2505 20 20 21 20 0 1 22 12 12 6
2005 25 25 52 25 0 2 22 12 12 6
2513 32 32 21 41 2 0 25 13 12 6
2010 30 30 52 30 0 1 00 54 12 6
2524 01 01 21 02 1 0 15 31 12 6
2021 41 41 52 41 0 1 10 33 12 6
2531 14 14 21 53 2 0 12 55 12 6
2032 52 52 52 52 0 2 52 45 12 6
2542 53 53 21 14 2 0 52 33 12 6
2043 03 03 52 03 0 2 02 35 12 6
2550 45 45 21 35 1 1 55 32 12 6
2054 14 14 52 14 0 2 40 30 12 6
3000 30 30 21 30 0 1 00 03 12 6
3100 31 31 52 31 0 2 11 03 12 6
3011 21 21 21 51 1 1 10 05 12 6
3111 42 42 52 42 0 1 21 10 12 6
3022 52 52 21 12 1 1 53 45 12 6
3122 53 53 52 53 0 2 53 00 12 6
3033 43 43 21 43 0 1 30 00 12 6
3133 04 04 52 04 0 1 41 12 12 6
3044 04 04 21 04 0 2 03 40 12 6
3144 15 15 52 15 0 2 13 41 12 6
3055 15 15 21 25 1 1 50 30 12 6
3155 20 20 52 20 0 2 01 03 12 6
3001 31 31 21 31 0 2 10 52 12 6
3101 32 32 52 32 0 1 21 53 12 6
3010 20 20 21 50 1 0 23 20 12 6
3112 43 43 52 43 0 2 43 43 12 6
3023 53 53 21 13 1 1 30 13 12 6
3123 54 54 52 54 0 2 41 04 12 6
3032 42 42 21 42 0 1 43 35 12 6
3134 05 05 52 05 0 1 03 31 12 6
3045 05 05 21 05 0 2 03 14 12 6
3145 10 10 52 10 0 2 13 31 12 6
3054 14 14 21 24 1 1 13 35 12 6
3150 21 21 52 21 0 2 23 30 12 6
3002 32 32 21 32 0 2 33 52 12 6
3102 33 33 52 33 0 2 33 53 12 6
3014 24 24 21 54 1 1 23 05 12 6
3113 44 44 52 44 0 2 43 10 12 6
3020 50 50 21 10 1 0 53 24 12 6
3124 55 55 52 55 0 2 53 44 12 6
3035 45 45 21 45 0 1 50 24 12 6
3135 00 00 52 00 0 1 01 21 12 6
3041 01 01 21 01 0 2 03 34 12 6
3140 11 11 52 11 0 2 13 35 12 6
3053 13 13 21 23 1 1 13 41 12 6
3151 22 22 52 22 0 1 23 03 12 6
3003 33 33 21 33 0 2 30 51 12 6
3103 34 34 52 34 0 2 41 55 12 6
3015 25 25 21 55 1 1 50 22 12 6
3114 45 45 52 45 0 2 51 44 12 6
3021 51 51 21 11 1 1 53 11 12 6
3125 50 50 52 50 0 2 53 00 12 6
3034 44 44 21 44 0 1 43 43 12 6
3130 01 01 52 01 0 1 03 00 12 6
3040 00 00 21 00 0 1 00 04 12 6
3141 12 12 52 12 0 1 21 11 12 6
3052 12 12 21 22 1 1 13 54 12 6
3152 23 23 52 23 0 2 23 52 12 6
3004 34 34 21 34 0 2 40 44 12 6
3104 35 35 52 35 0 2 51 45 12 6
3012 22 22 21 52 1 1 23 53 12 6
3115 40 40 52 40 0 2 43 54 12 6
3025 55 55 21 15 1 1 53 24 12 6
3120 51 51 52 51 0 2 53 44 12 6
3030 40 40 21 40 0 0 43 44 12 6
3131 02 02 52 02 0 0 03 01 12 6
3043 03 03 21 03 0 2 03 33 12 6
3142 13 13 52 13 0 2 13 23 12 6
3051 11 11 21 21 1 1 10 34 12 6
3153 24 24 52 24 0 2 41 01 12 6
3005 35 35 21 35 0 2 33 30 12 6
3105 30 30 52 30 0 2 33 31 12 6
3013 23 23 21 53 1 1 23 53 12 6
3110 41 41 52 41 0 2 43 54 12 6
3024 54 54 21 14 1 1 53 01 12 6
3121 52 52 52 52 0 1 53 11 12 6
3031 41 41 21 41 0 1 43 32 12 6
3132 03 03 52 03 0 1 03 35 12 6
3042 02 02 21 02 0 2 20 40 12 6
3143 14 14 52 14 0 2 41 02 12 6
3050 10 10 21 20 1 0 00 02 12 6
3154 25 25 52 25 0 2 51 14 12 6
4300 43 43 21 43 0 2 44 21 12 6
4200 42 42 52 42 0 2 44 31 12 6
4311 52 52 21 25 2 0 54 21 12 6
4211 53 53 52 53 0 2 54 42 12 6
4322 15 15 21 51 2 0 14 01 12 6
4222 04 04 52 04 0 1 04 11 12 6
4333 04 04 21 04 0 1 04 51 12 6
4233 15 15 52 15 0 2 14 42 12 6
4344 30 30 21 30 0 1 34 55 12 6
4244 20 20 52 20 0 1 24 51 12 6
4355 21 21 21 12 2 0 13 03 12 6
4255 31 31 52 31 0 2 12 42 12 6
4301 42 42 21 45 1 1 23 15 12 6
4201 43 43 52 43 0 2 32 04 12 6
4310 53 53 21 23 1 1 54 53 12 6
4212 54 54 52 54 0 1 54 54 12 6
4323 14 14 21 54 1 0 14 53 12 6
4223 05 05 52 05 0 2 04 54 12 6
4332 05 05 21 01 1 1 53 13 12 6
4234 10 10 52 10 0 2 02 54 12 6
4345 31 31 21 32 1 0 13 03 12 6
4245 21 21 52 21 0 1 12 13 12 6
4354 20 20 21 10 1 1 24 35 12 6
4250 32 32 52 32 0 2 34 05 12 6
4302 45 45 21 41 1 1 53 10 12 6
4202 44 44 52 44 0 1 42 11 12 6
4314 50 50 21 20 1 1 54 05 12 6
4213 55 55 52 55 0 2 54 22 12 6
4320 13 13 21 53 1 1 14 45 12 6
4224 00 00 52 00 0 2 04 44 12 6
4335 01 01 21 02 1 1 13 33 12 6
4235 11 11 52 11 0 2 12 23 12 6
4341 32 32 21 35 1 0 23 22 12 6
4240 22 22 52 22 0 1 22 35 12 6
4353 24 24 21 14 1 0 43 42 12 6
4251 33 33 52 33 0 2 32 11 12 6
4303 44 44 21 44 0 1 44 00 12 6
4203 45 45 52 45 0 2 44 01 12 6
4315 51 51 21 22 2 0 13 14 12 6
4214 50 50 52 50 0 2 02 05 12 6
4321 12 12 21 55 2 0 14 50 12 6
4225 01 01 52 01 0 2 04 55 12 6
4334 00 00 21 00 0 2 03 33 12 6
4230 12 12 52 12 0 2 22 34 12 6
4340 33 33 21 33 0 1 33 33 12 6
4241 23 23 52 23 0 1 32 23 12 6
4352 25 25 21 11 2 0 24 54 12 6
4252 34 34 52 34 0 1 34 52 12 6
4304 40 40 21 40 0 2 44 03 12 6
4204 40 40 52 40 0 2 44 02 12 6
4312 55 55 21 21 2 0 53 44 12 6
4215 51 51 52 51 0 2 12 02 12 6
4325 11 11 21 52 2 0 13 01 12 6
4220 02 02 52 02 0 2 22 11 12 6
4330 03 03 21 03 0 2 04 15 12 6
4231 13 13 52 13 0 2 14 51 12 6
4343 34 34 21 34 0 0 43 21 12 6
4242 24 24 52 24 0 0 42 51 12 6
4351 22 22 21 15 2 0 23 35 12 6
4253 35 35 52 35 0 2 52 25 12 6
4305 41 41 21 42 1 1 13 14 12 6
4205 41 41 52 41 0 2 12 14 12 6
4313 54 54 21 24 1 0 54 01 12 6
4210 52 52 52 52 0 2 54 25 12 6
4324 10 10 21 50 1 1 14 24 12 6
4221 03 03 52 03 0 2 04 33 12 6
4331 02 02 21 05 1 1 04 35 12 6
4232 14 14 52 14 0 1 14 30 12 6
4342 35 35 21 31 1 0 34 40 12 6
4243 25 25 52 25 0 1 24 40 12 6
4350 23 23 21 13 1 1 33 01 12 6
4254 30 30 52 30 0 2 02 41 12 6
5100 51 51 21 51 0 2 55 24 12 6
5300 53 53 52 53 0 2 55 21 12 6
5111 40 40 21 30 1 0 01 14 12 6
5311 04 04 52 04 0 2 43 10 12 6
5122 34 34 21 43 2 0 35 10 12 6
5322 15 15 52 15 0 2 15 05 12 6
5133 25 25 21 12 2 0 51 01 12 6
5333 20 20 52 20 0 1 03 10 12 6
5144 12 12 21 25 2 0 21 44 12 6
5344 31 31 52 31 0 2 13 02 12 6
5155 03 03 21 04 1 0 31 14 12 6
5355 42 42 52 42 0 1 23 30 12 6
5101 50 50 21 50 0 1 55 25 12 6
5301 54 54 52 54 0 2 55 20 12 6
5110 41 41 21 31 1 1 11 24 12 6
5312 05 05 52 05 0 2 53 21 12 6
5123 35 35 21 42 2 0 35 23 12 6
5323 10 10 52 10 0 1 15 22 12 6
5132 24 24 21 13 2 0 25 55 12 6
5334 21 21 52 21 0 2 25 50 12 6
5145 13 13 21 24 2 0 31 40 12 6
5345 32 32 52 32 0 2 23 44 12 6
5154 02 02 21 05 1 0 05 01 12 6
5350 43 43 52 43 0 1 45 41 12 6
5102 54 54 21 53 1 1 41 40 12 6
5302 55 55 52 55 0 2 53 45 12 6
5114 42 42 21 35 2 0 21 02 12 6
5313 00 00 52 00 0 1 03 43 12 6
5120 31 31 21 41 1 1 11 05 12 6
5324 11 11 52 11 0 2 13 44 12 6
5135 23 23 21 14 2 0 25 12 12 6
5335 22 22 52 22 0 2 25 50 12 6
5141 10 10 21 20 1 0 15 15 12 6
5340 33 33 52 33 0 2 35 35 12 6
5153 05 05 21 02 1 0 05 14 12 6
5351 44 44 52 44 0 1 45 30 12 6
5103 55 55 21 52 1 1 55 25 12 6
5303 50 50 52 50 0 1 55 20 12 6
5115 43 43 21 34 2 0 31 01 12 6
5314 01 01 52 01 0 2 13 24 12 6
5121 30 30 21 40 1 0 35 13 12 6
5325 12 12 52 12 0 2 15 02 12 6
5134 22 22 21 15 2 0 21 13 12 6
5330 23 23 52 23 0 2 33 51 12 6
5140 11 11 21 21 1 1 11 45 12 6
5341 34 34 52 34 0 2 43 40 12 6
5152 04 04 21 03 1 0 05 20 12 6
5352 45 45 52 45 0 1 45 25 12 6
5104 52 52 21 55 1 1 55 54 12 6
5304 51 51 52 51 0 2 55 52 12 6
5112 44 44 21 33 2 0 45 41 12 6
5315 02 02 52 02 0 2 05 05 12 6
5125 33 33 21 44 2 0 31 53 12 6
5320 13 13 52 13 0 2 33 52 12 6
5130 21 21 21 11 1 1 25 11 12 6
5331 24 24 52 24 0 2 25 34 12 6
5143 15 15 21 22 2 0 15 05 12 6
5342 35 35 52 35 0 2 35 14 12 6
5151 00 00 21 00 0 0 01 32 12 6
5353 40 40 52 40 0 0 03 03 12 6
5105 53 53 21 54 1 1 55 11 12 6
5305 52 52 52 52 0 2 55 15 12 6
5113 45 45 21 32 2 0 45 43 12 6
5310 03 03 52 03 0 2 05 04 12 6
5124 32 32 21 45 2 0 35 34 12 6
5321 14 14 52 14 0 2 15 15 12 6
5131 20 20 21 10 1 0 25 34 12 6
5332 25 25 52 25 0 2 25 31 12 6
5142 14 14 21 23 2 0 15 51 12 6
5343 30 30 52 30 0 1 35 04 12 6
5150 01 01 21 01 0 1 11 53 12 6
5354 41 41 52 41 0 1 13 52 12 6
0500 05 05 21 05 0 1 00 55 12 6
0500 05 05 52 05 0 1 00 55 12 6
0511 14 14 21 13 1 1 10 15 12 6
0511 10 10 52 10 0 2 10 11 12 6
0522 23 23 21 24 1 1 35 00 12 6
0522 21 21 52 21 0 2 15 44 12 6
0533 32 32 21 31 1 1 30 31 12 6
0533 32 32 52 32 0 2 30 35 12 6
0544 41 41 21 42 1 1 40 55 12 6
0544 43 43 52 43 0 2 40 00 12 6
0555 50 50 21 50 0 1 05 43 12 6
0555 54 54 52 54 0 1 45 42 12 6
0501 04 04 21 03 1 0 00 05 12 6
0501 00 00 52 00 0 1 00 05 12 6
0510 15 15 21 15 0 2 10 23 12 6
0512 11 11 52 11 0 2 10 45 12 6
0523 22 22 21 21 1 1 25 44 12 6
0523 22 22 52 22 0 2 25 45 12 6
0532 33 33 21 34 1 1 35 45 12 6
0534 33 33 52 33 0 2 35 40 12 6
0545 40 40 21 40 0 1 40 01 12 6
0545 44 44 52 44 0 1 40 12 12 6
0554 51 51 21 52 1 1 15 23 12 6
0550 55 55 52 55 0 2 55 34 12 6
0502 03 03 21 04 1 0 35 14 12 6
0502 01 01 52 01 0 1 15 13 12 6
0514 11 11 21 12 1 1 15 22 12 6
0513 12 12 52 12 0 2 25 22 12 6
0520 25 25 21 25 0 2 20 41 12 6
0524 23 23 52 23 0 2 20 35 12 6
0535 30 30 21 30 0 1 05 45 12 6
0535 34 34 52 34 0 1 45 40 12 6
0541 44 44 21 43 1 1 45 42 12 6
0540 45 45 52 45 0 2 55 41 12 6
0553 52 52 21 51 1 1 25 34 12 6
0551 50 50 52 50 0 2 05 31 12 6
0503 02 02 21 01 1 0 00 34 12 6
0503 02 02 52 02 0 1 00 30 12 6
0515 10 10 21 10 0 1 05 15 12 6
0514 13 13 52 13 0 2 35 11 12 6
0521 24 24 21 23 1 1 20 52 12 6
0525 24 24 52 24 0 1 20 52 12 6
0534 31 31 21 32 1 1 30 03 12 6
0530 35 35 52 35 0 2 30 14 12 6
0540 45 45 21 45 0 2 40 15 12 6
0541 40 40 52 40 0 2 40 30 12 6
0552 53 53 21 54 1 1 35 34 12 6
0552 51 51 52 51 0 2 15 31 12 6
0504 01 01 21 02 1 0 15 50 12 6
0504 03 03 52 03 0 1 35 54 12 6
0512 13 13 21 14 1 1 10 22 12 6
0515 14 14 52 14 0 1 10 22 12 6
0525 20 20 21 20 0 1 05 30 12 6
0520 25 25 52 25 0 2 55 15 12 6
0530 35 35 21 35 0 2 55 51 12 6
0531 30 30 52 30 0 2 05 42 12 6
0543 42 42 21 41 1 1 25 30 12 6
0542 41 41 52 41 0 2 15 20 12 6
0551 54 54 21 53 1 1 50 43 12 6
0553 52 52 52 52 0 2 50 42 12 6
0505 00 00 21 00 0 0 05 32 12 6
0505 04 04 52 04 0 0 45 32 12 6
0513 12 12 21 11 1 1 25 51 12 6
0510 15 15 52 15 0 2 55 55 12 6
0524 21 21 21 22 1 1 15 44 12 6
0521 20 20 52 20 0 2 05 45 12 6
0531 34 34 21 33 1 1 45 42 12 6
0532 31 31 52 31 0 2 15 05 12 6
0542 43 43 21 44 1 1 40 20 12 6
0543 42 42 52 42 0 2 40 25 12 6
0550 55 55 21 55 0 2 55 05 12 6
0554 53 53 52 53 0 2 35 43 12 6
1300 13 13 21 13 0 2 33 20 12 6
1000 10 10 52 10 0 1 00 54 12 6
1311 02 02 21 05 1 0 01 01 12 6
1011 21 21 52 21 0 1 21 23 12 6
1322 45 45 21 31 2 0 41 05 12 6
1022 32 32 52 32 0 2 31 45 12 6
1333 54 54 21 24 1 0 51 20 12 6
1033 43 43 52 43 0 2 41 23 12 6
1344 20 20 21 50 1 1 21 41 12 6
1044 54 54 52 54 0 2 51 30 12 6
1355 31 31 21 42 2 0 31 11 12 6
1055 05 05 52 05 0 2 01 15 12 6
1301 12 12 21 15 1 1 23 44 12 6
1001 11 11 52 11 0 2 10 40 12 6
1310 03 03 21 03 0 1 01 03 12 6
1012 22 22 52 22 0 1 21 22 12 6
1323 44 44 21 34 1 0 43 43 12 6
1023 33 33 52 33 0 2 30 34 12 6
1332 55 55 21 21 2 0 51 21 12 6
1034 44 44 52 44 0 2 41 24 12 6
1345 21 21 21 52 2 0 13 05 12 6
1045 55 55 52 55 0 2 50 25 12 6
1354 30 30 21 40 1 1 31 34 12 6
1050 00 00 52 00 0 1 01 02 12 6
1302 15 15 21 11 1 1 11 25 12 6
1002 12 12 52 12 0 2 11 25 12 6
1314 00 00 21 00 0 1 03 03 12 6
1013 23 23 52 23 0 1 30 22 12 6
1320 43 43 21 33 1 1 41 40 12 6
1024 34 34 52 34 0 2 31 30 12 6
1335 51 51 21 22 2 0 51 01 12 6
1035 45 45 52 45 0 2 41 24 12 6
1341 22 22 21 55 2 0 23 53 12 6
1040 50 50 52 50 0 1 00 41 12 6
1353 34 34 21 44 1 0 31 25 12 6
1051 01 01 52 01 0 2 01 53 12 6
1303 14 14 21 14 0 1 11 13 12 6
1003 13 13 52 13 0 2 11 10 12 6
1315 01 01 21 02 1 0 13 21 12 6
1014 24 24 52 24 0 1 40 55 12 6
1321 42 42 21 35 2 0 23 22 12 6
1025 35 35 52 35 0 2 50 50 12 6
1334 50 50 21 20 1 1 03 23 12 6
1030 40 40 52 40 0 1 00 20 12 6
1340 23 23 21 53 1 1 21 14 12 6
1041 51 51 52 51 0 2 51 31 12 6
1352 35 35 21 41 2 0 31 45 12 6
1052 02 02 52 02 0 2 01 15 12 6
1304 10 10 21 10 0 2 03 14 12 6
1004 14 14 52 14 0 2 40 10 12 6
1312 05 05 21 01 1 0 01 03 12 6
1015 25 25 52 25 0 1 21 22 12 6
1325 41 41 21 32 2 0 41 43 12 6
1020 30 30 52 30 0 1 31 34 12 6
1330 53 53 21 23 1 1 33 50 12 6
1031 41 41 52 41 0 2 10 43 12 6
1343 24 24 21 54 1 0 43 32 12 6
1042 52 52 52 52 0 2 20 21 12 6
1351 32 32 21 45 2 0 31 05 12 6
1053 03 03 52 03 0 2 01 43 12 6
1305 11 11 21 12 1 1 13 52 12 6
1005 15 15 52 15 0 2 50 55 12 6
1313 04 04 21 04 0 0 43 03 12 6
1010 20 20 52 20 0 0 00 22 12 6
1324 40 40 21 30 1 1 41 34 12 6
1021 31 31 52 31 0 2 31 01 12 6
1331 52 52 21 25 2 0 51 35 12 6
1032 42 42 52 42 0 2 41 02 12 6
1342 25 25 21 51 2 0 53 10 12 6
1043 53 53 52 53 0 2 30 14 12 6
1350 33 33 21 43 1 1 33 12 12 6
1054 04 04 52 04 0 2 40 22 12 6
2400 24 24 21 24 0 2 22 10 12 6
2100 21 21 52 21 0 2 22 54 12 6
2411 35 35 21 42 2 0 54 52 12 6
2111 32 32 52 32 0 1 21 00 12 6
2422 01 01 21 05 1 0 02 41 12 6
2122 43 43 52 43 0 1 42 35 12 6
2433 10 10 21 50 1 1 04 54 12 6
2133 54 54 52 54 0 2 41 02 12 6
2444 53 53 21 13 1 0 52 50 12 6
2144 05 05 52 05 0 2 02 03 12 6
2455 42 42 21 31 2 0 24 22 12 6
2155 10 10 52 10 0 2 01 20 12 6
2401 25 25 21 22 1 1 54 52 12 6
2101 22 22 52 22 0 1 21 52 12 6
2410 34 34 21 44 1 1 44 43 12 6
2112 33 33 52 33 0 2 31 11 12 6
2423 00 00 21 00 0 1 02 21 12 6
2123 44 44 52 44 0 1 42 23 12 6
2432 11 11 21 55 2 0 12 30 12 6
2134 55 55 52 55 0 2 52 30 12 6
2445 52 52 21 11 2 0 52 22 12 6
2145 00 00 52 00 0 2 02 52 12 6
2454 43 43 21 33 1 0 34 03 12 6
2150 11 11 52 11 0 2 11 42 12 6
2402 21 21 21 25 1 1 14 11 12 6
2102 23 23 52 23 0 2 31 15 12 6
2414 33 33 21 43 1 0 32 11 12 6
2113 34 34 52 34 0 2 32 55 12 6
2420 04 04 21 04 0 1 02 04 12 6
2124 45 45 52 45 0 1 42 45 12 6
2435 12 12 21 51 2 0 12 21 12 6
2135 50 50 52 50 0 2 52 20 12 6
2441 55 55 21 12 2 0 52 30 12 6
2140 01 01 52 01 0 2 02 20 12 6
2453 40 40 21 30 1 1 04 03 12 6
2151 12 12 52 12 0 1 21 42 12 6
2403 20 20 21 20 0 2 04 32 12 6
2103 24 24 52 24 0 2 41 32 12 6
2415 32 32 21 41 2 0 32 11 12 6
2114 35 35 52 35 0 2 32 55 12 6
2421 05 05 21 02 1 0 54 33 12 6
2125 40 40 52 40 0 1 01 34 12 6
2434 13 13 21 53 1 0 12 13 12 6
2130 51 51 52 51 0 2 52 51 12 6
2440 54 54 21 14 1 1 52 24 12 6
2141 02 02 52 02 0 1 02 54 12 6
2452 41 41 21 35 2 0 14 50 12 6
2152 13 13 52 13 0 2 31 54 12 6
2404 23 23 21 23 0 1 34 13 12 6
2104 25 25 52 25 0 2 51 11 12 6
2412 31 31 21 45 2 0 32 01 12 6
2115 30 30 52 30 0 2 32 22 12 6
2425 02 02 21 01 1 0 02 42 12 6
2120 41 41 52 41 0 1 42 33 12 6
2430 14 14 21 54 1 1 12 45 12 6
2131 52 52 52 52 0 1 52 00 12 6
2443 50 50 21 10 1 1 52 14 12 6
2142 03 03 52 03 0 2 02 52 12 6
2451 45 45 21 32 2 0 54 35 12 6
2153 14 14 52 14 0 2 41 00 12 6
2405 22 22 21 21 1 1 22 53 12 6
2105 20 20 52 20 0 2 22 05 12 6
2413 30 30 21 40 1 1 32 00 12 6
2110 31 31 52 31 0 2 32 44 12 6
2424 03 03 21 03 0 0 34 12 12 6
2121 42 42 52 42 0 0 21 50 12 6
2431 15 15 21 52 2 0 12 32 12 6
2132 53 53 52 53 0 2 52 35 12 6
2442 51 51 21 15 2 0 52 14 12 6
2143 04 04 52 04 0 2 02 52 12 6
2450 44 44 21 34 1 1 44 22 12 6
2154 15 15 52 15 0 2 51 20 12 6
3100 31 31 21 31 0 2 11 02 12 6
3200 32 32 52 32 0 2 22 10 12 6
3111 20 20 21 50 1 0 23 30 12 6
3211 43 43 52 43 0 2 43 33 12 6
3122 54 54 21 13 2 0 41 04 12 6
3222 54 54 52 54 0 1 42 41 12 6
3133 45 45 21 42 1 0 51 42 12 6
3233 05 05 52 05 0 1 52 02 12 6
3144 02 02 21 05 1 1 03 10 12 6
3244 10 10 52 10 0 2 13 25 12 6
3155 13 13 21 24 2 0 13 11 12 6
3255 21 21 52 21 0 2 23 20 12 6
3101 30 30 21 30 0 1 33 53 12 6
3201 33 33 52 33 0 2 33 53 12 6
3110 21 21 21 51 1 1 23 30 12 6
3212 44 44 52 44 0 1 43 33 12 6
3123 55 55 21 12 2 0 51 31 12 6
3223 55 55 52 55 0 2 52 15 12 6
3132 44 44 21 43 1 0 41 53 12 6
3234 00 00 52 00 0 1 02 42 12 6
3145 03 03 21 04 1 1 03 32 12 6
3245 11 11 52 11 0 2 13 30 12 6
3154 12 12 21 25 2 0 13 42 12 6
3250 22 22 52 22 0 2 23 15 12 6
3102 34 34 21 33 1 1 33 13 12 6
3202 34 34 52 34 0 1 33 10 12 6
3114 22 22 21 55 2 0 21 03 12 6
3213 45 45 52 45 0 2 52 11 12 6
3120 51 51 21 11 1 1 53 23 12 6
3224 50 50 52 50 0 2 53 21 12 6
3135 43 43 21 44 1 0 43 35 12 6
3235 01 01 52 01 0 1 03 35 12 6
3141 00 00 21 00 0 1 01 05 12 6
3240 12 12 52 12 0 2 22 14 12 6
3153 15 15 21 22 2 0 13 32 12 6
3251 23 23 52 23 0 2 23 05 12 6
3103 35 35 21 32 1 1 51 12 12 6
3203 35 35 52 35 0 2 52 11 12 6
3115 23 23 21 54 2 0 31 21 12 6
3214 40 40 52 40 0 2 02 44 12 6
3121 50 50 21 10 1 0 53 43 12 6
3225 51 51 52 51 0 2 53 01 12 6
3134 42 42 21 45 1 0 21 50 12 6
3230 02 02 52 02 0 1 22 51 12 6
3140 01 01 21 01 0 2 03 10 12 6
3241 13 13 52 13 0 2 13 25 12 6
3152 14 14 21 23 2 0 13 52 12 6
3252 24 24 52 24 0 1 23 53 12 6
3104 32 32 21 35 1 1 33 54 12 6
3204 30 30 52 30 0 2 33 54 12 6
3112 24 24 21 53 2 0 23 15 12 6
3215 41 41 52 41 0 2 43 12 12 6
3125 53 53 21 14 2 0 53 43 12 6
3220 52 52 52 52 0 2 53 01 12 6
3130 41 41 21 41 0 1 11 23 12 6
3231 03 03 52 03 0 1 32 40 12 6
3143 05 05 21 02 1 1 51 44 12 6
3242 14 14 52 14 0 1 42 45 12 6
3151 10 10 21 20 1 0 01 40 12 6
3253 25 25 52 25 0 2 52 04 12 6
3105 33 33 21 34 1 1 33 20 12 6
3205 31 31 52 31 0 2 33 43 12 6
3113 25 25 21 52 2 0 23 53 12 6
3210 42 42 52 42 0 2 43 51 12 6
3124 52 52 21 15 2 0 53 53 12 6
3221 53 53 52 53 0 2 53 51 12 6
3131 40 40 21 40 0 0 43 01 12 6
3232 04 04 52 04 0 0 03 13 12 6
3142 04 04 21 03 1 1 03 23 12 6
3243 15 15 52 15 0 2 13 51 12 6
3150 11 11 21 21 1 1 11 33 12 6
3254 20 20 52 20 0 2 02 31 12 6
4200 42 42 21 42 0 2 44 30 12 6
4300 43 43 52 43 0 2 44 31 12 6
4211 53 53 21 24 2 0 32 34 12 6
4311 54 54 52 54 0 2 43 22 12 6
4222 10 10 21 50 1 0 02 04 12 6
4322 05 05 52 05 0 2 53 12 12 6
4233 01 01 21 05 1 1 04 12 12 6
4333 10 10 52 10 0 1 14 53 12 6
4244 35 35 21 31 1 0 34 14 12 6
4344 21 21 52 21 0 1 24 03 12 6
4255 24 24 21 13 2 0 24 22 12 6
4355 32 32 52 32 0 2 34 31 12 6
4201 43 43 21 44 1 1 32 05 12 6
4301 44 44 52 44 0 2 43 05 12 6
4210 52 52 21 22 1 1 54 53 12 6
4312 55 55 52 55 0 2 54 54 12 6
4223 11 11 21 55 2 0 14 35 12 6
4323 00 00 52 00 0 1 04 10 12 6
4232 00 00 21 00 0 1 02 42 12 6
4334 11 11 52 11 0 2 13 05 12 6
4245 34 34 21 33 1 0 34 02 12 6
4345 22 22 52 22 0 1 24 14 12 6
4254 25 25 21 11 2 0 52 44 12 6
4350 33 33 52 33 0 2 33 42 12 6
4202 40 40 21 40 0 1 44 32 12 6
4302 45 45 52 45 0 2 44 33 12 6
4214 55 55 21 21 2 0 52 52 12 6
4313 50 50 52 50 0 1 03 55 12 6
4220 12 12 21 52 1 1 22 13 12 6
4324 01 01 52 01 0 2 13 00 12 6
4235 04 04 21 03 1 1 42 20 12 6
4335 12 12 52 12 0 2 23 35 12 6
4241 33 33 21 34 1 0 32 23 12 6
4340 23 23 52 23 0 1 33 55 12 6
4253 21 21 21 15 2 0 12 44 12 6
4351 34 34 52 34 0 2 43 42 12 6
4203 41 41 21 45 1 1 44 01 12 6
4303 40 40 52 40 0 1 44 10 12 6
4215 54 54 21 23 2 0 42 43 12 6
4314 51 51 52 51 0 2 13 44 12 6
4221 13 13 21 54 2 0 32 55 12 6
4325 02 02 52 02 0 2 23 50 12 6
4234 05 05 21 01 1 1 04 32 12 6
4330 13 13 52 13 0 2 14 24 12 6
4240 32 32 21 32 0 1 34 50 12 6
4341 24 24 52 24 0 1 24 52 12 6
4252 20 20 21 10 1 0 24 30 12 6
4352 35 35 52 35 0 2 34 20 12 6
4204 45 45 21 41 1 1 44 21 12 6
4304 41 41 52 41 0 2 44 24 12 6
4212 50 50 21 20 1 0 02 00 12 6
4315 52 52 52 52 0 2 23 24 12 6
4225 14 14 21 53 2 0 14 33 12 6
4320 03 03 52 03 0 2 04 13 12 6
4230 02 02 21 02 0 2 04 03 12 6
4331 14 14 52 14 0 2 14 13 12 6
4243 31 31 21 35 1 0 34 50 12 6
4342 25 25 52 25 0 1 24 52 12 6
4251 23 23 21 14 2 0 32 22 12 6
4353 30 30 52 30 0 1 03 31 12 6
4205 44 44 21 43 1 1 44 24 12 6
4305 42 42 52 42 0 2 44 32 12 6
4213 51 51 21 25 2 0 12 10 12 6
4310 53 53 52 53 0 2 33 14 12 6
4224 15 15 21 51 2 0 52 12 12 6
4321 04 04 52 04 0 2 43 01 12 6
4231 03 03 21 04 1 1 04 35 12 6
4332 15 15 52 15 0 2 14 30 12 6
4242 30 30 21 30 0 0 34 20 12 6
4343 20 20 52 20 0 0 24 52 12 6
4250 22 22 21 12 1 1 22 51 12 6
4354 31 31 52 31 0 2 13 53 12 6
5000 50 50 21 50 0 1 55 24 12 6
5400 54 54 52 54 0 2 55 21 12 6
5011 41 41 21 31 1 1 10 53 12 6
5411 05 05 52 05 0 2 54 54 12 6
5022 32 32 21 42 1 1 20 54 12 6
5422 10 10 52 10 0 2 04 54 12 6
5033 23 23 21 13 1 1 25 31 12 6
5433 21 21 52 21 0 2 25 13 12 6
5044 14 14 21 24 1 1 15 14 12 6
5444 32 32 52 32 0 1 35 32 12 6
5055 05 05 21 05 0 1 50 24 12 6
5455 43 43 52 43 0 1 34 32 12 6
5001 51 51 21 51 0 2 10 14 12 6
5401 55 55 52 55 0 2 54 32 12 6
5010 40 40 21 30 1 0 45 40 12 6
5412 00 00 52 00 0 2 05 00 12 6
5023 33 33 21 43 1 1 35 44 12 6
5423 11 11 52 11 0 2 15 33 12 6
5032 22 22 21 12 1 1 20 11 12 6
5434 22 22 52 22 0 1 24 55 12 6
5045 15 15 21 25 1 1 50 20 12 6
5445 33 33 52 33 0 2 34 25 12 6
5054 04 04 21 04 0 1 05 25 12 6
5450 44 44 52 44 0 1 45 33 12 6
5002 52 52 21 52 0 2 20 15 12 6
5402 50 50 52 50 0 2 04 12 12 6
5014 44 44 21 34 1 1 45 51 12 6
5413 01 01 52 01 0 2 05 55 12 6
5020 30 30 21 40 1 0 00 25 12 6
5424 12 12 52 12 0 1 24 23 12 6
5035 25 25 21 15 1 1 25 02 12 6
5435 23 23 52 23 0 2 25 40 12 6
5041 11 11 21 21 1 1 15 01 12 6
5440 34 34 52 34 0 2 35 41 12 6
5053 03 03 21 03 0 1 05 21 12 6
5451 45 45 52 45 0 1 45 20 12 6
5003 53 53 21 53 0 2 30 35 12 6
5403 51 51 52 51 0 2 14 35 12 6
5015 45 45 21 35 1 1 50 32 12 6
5414 02 02 52 02 0 1 24 35 12 6
5021 31 31 21 41 1 1 35 42 12 6
5425 13 13 52 13 0 2 15 35 12 6
5034 24 24 21 14 1 1 25 02 12 6
5430 24 24 52 24 0 2 25 40 12 6
5040 10 10 21 20 1 0 00 42 12 6
5441 35 35 52 35 0 2 54 03 12 6
5052 02 02 21 02 0 1 05 02 12 6
5452 40 40 52 40 0 1 45 40 12 6
5004 54 54 21 54 0 2 55 10 12 6
5404 52 52 52 52 0 1 55 14 12 6
5012 42 42 21 32 1 1 45 13 12 6
5415 03 03 52 03 0 2 05 14 12 6
5025 35 35 21 45 1 1 50 02 12 6
5420 14 14 52 14 0 2 44 41 12 6
5030 20 20 21 10 1 0 25 53 12 6
5431 25 25 52 25 0 2 25 41 12 6
5043 13 13 21 23 1 1 15 31 12 6
5442 30 30 52 30 0 2 35 25 12 6
5051 01 01 21 01 0 1 05 23 12 6
5453 41 41 52 41 0 1 45 30 12 6
5005 55 55 21 55 0 2 55 50 12 6
5405 53 53 52 53 0 2 55 54 12 6
5013 43 43 21 33 1 1 30 15 12 6
5410 04 04 52 04 0 2 44 33 12 6
5024 34 34 21 44 1 1 40 30 12 6
5421 15 15 52 15 0 2 54 12 12 6
5031 21 21 21 11 1 1 10 34 12 6
5432 20 20 52 20 0 2 04 31 12 6
5042 12 12 21 22 1 1 15 20 12 6
5443 31 31 52 31 0 2 35 25 12 6
5050 00 00 21 00 0 0 05 55 12 6
5454 42 42 52 42 0 0 45 53 12 6
34000410415152551203234211354001000 1223053 1223053 4403541 1154010 10 13 10533 2442253 280 140
30345410411351553214030502414123322 3424215 3424215 5525302 3424215 0 26 31503 2252252 280 140
11302235415430140321023233213155304 3353025 3353025 5024030 4024452 17 7 52033 4223031 280 140
11023045054040130540123451043235132 0303315 0303315 3452213 0303315 0 23 54144 0012455 280 140
33505214014525250044323323410443350 0145315 0145315 1251214 3542351 10 13 10533 4401121 280 140
33521204135434205250423521320450100 5555024 5555024 1201212 5555024 0 22 50313 5144514 280 140
14233011023103330143320304355030004 0045143 0045143 2452405 4001240 9 9 41222 4321500 280 140
13315301212052331251424141435453015 0450522 0450522 5052222 0450522 0 23 50413 4420214 280 140
30011305230100324411025503130315031 3244542 3244542 3422051 4543505 10 12 55011 2125315 280 140
31252435242350342545020113140323050 1454021 1454021 3043544 1454021 0 26 04152 3432155 280 140
54501513250253212515050255445232220 0232241 0232241 5550145 0202541 15 6 25500 4351024 280 140
50153333413333255033554013025244553 2351524 2351524 1342400 2351524 0 20 10355 2334044 280 140
01321453404252022432011341324325045 5504100 5504100 1212500 1240240 17 9 03225 4400210 280 140
01533303033521020404311011404224525 2043233 2043233 4142311 2043233 0 25 33010 1244550 280 140
10153410410311405015331001430425451 1130325 1130325 1331110 1100455 10 11 13401 1140252 280 140
12332030415014410353332523220433230 2104030 2104030 3552322 2104030 0 28 23441 2302551 280 140
01134015521552042135544213254321443 2013150 2013150 1435303 1413124 11 6 21550 0104205 280 140
01334415520031043150044342344222001 1414541 1414541 1542020 1414541 0 24 11350 5200011 280 140
53124553305220504312043033331011410 2032032 2032032 0130012 2042042 13 11 02414 2150005 280 140
51115153315420544053142023101235503 0031413 0031413 3030222 0031413 0 26 43505 1221223 280 140
43145531000010531514052535401034204 4122000 4122000 1354101 4215300 11 13 01105 1342140 280 140
42103101242414511415452215521220412 4341510 4341510 4215313 4341510 0 20 51143 2450434 280 140
41531110250001031422540544032232124 5241215 5241215 0411341 1135515 11 13 13433 3442153 280 140
40312520231455032434441003502230311 4250320 4250320 3514135 4250320 0 21 03151 2321141 280 140
30304503132251112522040040125025543 3041200 3041200 1301214 4001230 12 10 34143 1344024 280 140
31315023214220115442041214035401305 4355044 4355044 0134435 4355044 0 20 43433 2202224 280 140
30535405423430125315423401223550200 1040431 1040431 3113130 5430035 17 6 31504 0535012 280 140
31054015042205153055023312123531222 2213324 2213324 4103530 2213324 0 22 25500 4111035 280 140
15424043330324505544452315415341140 0354321 0354321 5005324 4353021 11 10 01231 3301132 280 140
14032313331435543140052414445142515 1222153 1222153 3520051 1222153 0 19 14211 0100254 280 140
10341255011431034341331134025333215 2105414 2105414 5503310 2532350 18 5 51154 5334112 280 140
12205115414205030004032032235151001 2022314 2022314 5424133 2022314 0 27 23040 2402233 280 140
33001255530351423312243002242221550 3212322 3212322 4012335 0552022 17 7 35513 2522242 280 140
33112455513524430333542011502225534 0341450 0341450 4501312 0341450 0 23 03153 1313034 280 140
10441433254043455025423003322240322 1233333 1233333 4411435 1133443 11 8 33534 4212041 280 140
12553403410514451131423005512212352 0422145 0422145 3555035 0422145 0 23 42454 4534015 280 140
21055501450015452051055144040320241 5101110 5101110 4152444 2201220 13 12 11015 4243441 280 140
25144111324510455253055302220351301 0345114 0345114 4021542 0345114 0 23 13051 3150311 280 140
02303110405224320224304010222221022 5253331 5253331 4312142 5514445 12 8 20542 5220523 280 140
02143340405532343322204015042225304 5400024 5400024 2515253 5400024 0 21 42402 5000051 280 140
20453323355403241102103031134121353 3254524 3254524 5244040 0254114 14 12 25233 5024011 280 140
24520253353005213310003332454012122 5551425 5551425 3053013 5551425 0 21 20022 2235400 280 140
22231303552313154202011245351232454 0522412 0522412 5321314 0555315 19 5 02532 3240215 280 140
22233223534101140355311533321553213 2534255 2534255 3035054 2534255 0 23 22452 5242252 280 140
02534451302345534154542313011151013 1204210 1204210 4511510 5530120 13 8 44053 5251352 280 140
02330301004405514214143054321144221 5150503 5150503 1305220 5150503 0 28 03243 1032221 280 140
21412050454024324534425354314214455 3335541 3335541 0133332 0005132 17 8 15045 4322111 280 140
25333030442445342053320344404344315 5441104 5441104 4431442 5441104 0 26 43053 2440211 280 140
53033220013341511105230100002502212 5413113 5413113 1411453 1013153 7 16 13043 4024043 280 140
51230040012514534034331150402054032 3512201 3512201 2534255 3512201 0 25 23050 2130532 280 140
43154243310335041424510231131251504 0524134 0524134 5311044 0514243 10 13 05004 0420523 280 140
42150123321135041211312120011531310 3425505 3425505 0412221 3425505 0 24 32314 4410000 280 140
01152301403404452434312422345505251 1331215 1331215 2332502 5442221 15 12 53340 4012034 280 140
01351421305212455120015450105541404 5145302 5145302 0110314 5145302 0 21 22042 1241502 280 140
52410143123323441134305535121251145 4301350 4301350 1403215 4405354 20 5 43335 1431314 280 140
52134353221124440422505333411531222 1030015 1030015 2051114 1030015 0 24 11155 2131040 280 140
05342510210143303314521030454412325 1505130 1505130 2522042 2131240 12 9 33045 1323023 280 140
05155410250430313324425124324402023 3540344 3540344 5321112 3540344 0 26 40114 5410522 280 140
20152105411551325523342234000205114 4133351 4133351 5033002 3540021 16 9 11510 0430104 280 140
24314545051313341105243122050244540 2123232 2123232 2514035 2123232 0 25 24514 1255135 280 140
04030151555242051003004440133502320 5130124 5130124 5520402 5504120 11 14 12220 3010455 280 140
04034521451115055444004510423551032 4424355 4424355 2052230 4424355 0 19 33154 3413305 280 140
34442152543210331501511221133440102 4443005 4443005 3122240 0040005 15 7 40553 4132045 280 140
30135202002042332312011552023014040 0435204 0435204 3451214 0435204 0 27 01323 4331335 280 140
50412052552030401013345500415435111 2452222 2452222 1551232 2451251 11 13 25525 3503540 280 140
54425312015552413352045110545030420 2405151 2405151 0044335 2405151 0 25 22445 2341040 280 140
21410031142135440531503030012305410 2333132 2333132 4203352 5333141 11 11 31421 3423020 280 140
25335551130340441221503333022302100 3444240 3444240 1422303 3444240 0 25 41203 2010531 280 140
20114015455404042152005030454233055 3425102 3425102 2124432 0022505 12 9 25351 1455015 280 140
24341315013204043112205451134303253 5454151 5454151 0302124 5454151 0 25 51013 2055501 280 140
42255014504133453521551432420241341 5555013 5555013 5315010 5112013 17 5 55434 5014551 280 140
43150124533010454411553020200224411 5040502 5040502 4320413 5040502 0 22 55424 3430244 280 140
42552523533221155253500425304210304 2022302 2022302 4334203 2351442 14 9 24104 1252013 280 140
43331543515241145224300424534345135 0355434 0355434 3513114 0355434 0 23 03414 1040345 280 140
40324010540502024521154550441050550 3042541 3042541 4104343 4402505 11 12 42403 5003251 280 140
41403000524522022030350130521205035 4430540 4430540 5344232 4430540 0 25 33204 2303204 280 140
01513501153413350334011252431403500 5320004 5320004 4432051 5324404 12 11 23555 0451005 280 140
01124221143232355212111544151305150 0534014 0534014 0300403 0534014 0 24 31521 5113451 280 140
14144133202544542521245154200040232 4411120 4411120 4041532 3025250 19 8 12201 5340145 280 140
13515353433345504422145202310040213 1002213 1002213 1044245 1002213 0 23 03155 1032334 280 140
11502245522412215154333205031530222 3303320 3303320 1212333 4343453 21 4 21212 2224515 280 140
11455525525414252224133421211424525 0020521 0020521 3155103 0020521 0 22 23135 3441112 280 140
41400051513040140423304250544541241 3204014 3204014 4323534 0134023 11 14 31354 1124235 280 140
40252451440255130352504334154505253 4434355 4434355 2350404 4434355 0 22 43454 5214552 280 140
10020350242243223143441504355411305 1240545 1240545 1332315 1540242 10 13 51335 5302535 280 140
12452510223442223430540352115051045 0050522 0050522 5101505 0050522 0 24 23501 2402133 280 140
14033233421101305331042133442004100 3551405 3551405 5454435 0521002 11 13 51034 1042252 280 140
13053353050252310510343414402421400 1550204 1550204 1530205 1550204 0 24 55103 4034242 280 140
04254323135513551525425010120111042 4415012 4415012 0415434 0312322 16 6 54055 4450510 280 140
04332033213412553524320513540131233 4031113 4031113 5511021 4031113 0 26 12233 4343412 280 140
20251105142235521251451254105514302 2004254 2004254 2055101 1043520 17 6 04410 4140334 280 140
24010425303133525525453155425530430 4532015 4532015 0321042 4532015 0 23 52514 5001242 280 140
41433242412142454241130311110203054 1151402 1151402 0315510 1211402 18 7 24414 4205003 280 140
40235452134350450453031324410241333 1302213 1302213 1555145 1302213 0 26 33025 5053545 280 140
25243104053124524110332130240050024 3545343 3545343 0412555 4532343 11 12 33340 4352330 280 140
20214104102103521331134401450052203 2102500 2102500 2054423 2102500 0 28 04430 2434334 280 140
02410545021202003431455041205023011 5434003 5434003 0314254 5404404 9 15 05105 0504342 280 140
02243135404350003125255401115405254 3332554 3332554 5441030 3332554 0 24 50231 2500524 280 140
50220403341245420342254321003122131 3004522 3004522 2052140 3304515 15 10 43512 0215351 280 140
54000553305142435303050321033222030 2040234 2040234 5223050 2040234 0 25 05050 3135153 280 140
43434301110441103211415054455152430 0542114 0542114 0142053 0135210 14 10 43210 4204043 280 140
42424201112135122153114302355352445 0031434 0031434 2500351 0031434 0 22 44450 3544403 280 140
45042050030232115045554031531001412 1311123 1311123 1540050 1325553 14 10 13530 4010343 280 140
45333050033201114542450042031241151 5224012 5224012 3154321 5224012 0 25 25133 2414153 280 140
22243311010335412031240143330131511 4202133 4202133 4312134 4531100 15 7 33143 4011004 280 140
22215321234420401143441352550154100 5023415 5023415 4004421 5023415 0 24 15323 0421225 280 140
05202421344345522441242342445430523 5500531 5500531 0451005 2530135 18 5 11352 1201033 280 140
05001151013400523342343023025034204 3410232 3410232 5035444 3410232 0 25 24325 5143540 280 140
11211401440302320100332320203514145 0435423 0435423 4025343 0401320 11 11 21044 3355254 280 140
11511431312320343450234505433500445 5521021 5521021 0021403 5521021 0 21 22004 2414154 280 140
35021012150225500211504520345350555 5452024 5452024 0320341 1352050 11 14 02321 4213440 280 140
35514052521121542213104442545133324 3145503 3145503 0145215 3145503 0 21 55454 1505452 280 140
25404530055123424345531554432150000 0354221 0354221 5133504 4453555 14 10 40250 0441240 280 140
20003130053143432223232354052521301 5405122 5405122 2410301 5405122 0 25 50530 5115505 280 140
35222223314021334542532413054405100 0343323 0343323 2134513 0040424 12 7 03343 0313143 280 140
35222223322341330230334234444412151 4115135 4115135 2033453 4115135 0 19 40033 1405021 280 140
31344035351130502035410210202023203 0540043 0540043 2523014 3540343 12 11 03254 0132511 280 140
32125445134001540315412102202405110 4152303 4152303 5143103 4152303 0 26 22302 3205340 280 140
54532105112525021523050452153530042 2155422 2155422 0425243 2555411 14 10 53353 2433044 280 140
50101135345345025412254435333512453 0232234 0232234 0234342 0232234 0 26 22150 0041055 280 140
42410130211235024051412513515035012 0043035 0043035 2554413 3044005 16 7 05420 5330540 280 140
43244140255002022531015310135455252 4452325 4452325 2521240 4452325 0 24 34344 4051114 280 140
11053112255305310052242324103320404 0402151 0402151 5423543 4342521 12 13 02550 3012341 280 140
11232452200220325224243040123342240 1555233 1555233 0035425 1555233 0 23 50522 0453002 280 140
30351334134453520315403451022451415 3411520 3411520 5152343 3322553 13 11 25413 5414145 280 140
31354304003255520530003024222144125 2111200 2111200 2535310 2111200 0 25 05353 4103101 280 140
54533525405444051215025150523011130 1343053 1343053 0011504 1344053 11 11 31342 0205450 280 140
50102455002553055120220405023110044 3053214 3053214 0241350 3053214 0 23 45555 5105020 280 140
11040122041145323212223214334423135 5401540 5401540 2445441 5432204 19 6 44201 3242414 280 140
11220402455123345005323443434432442 0411215 0411215 5222410 0411215 0 23 43421 2232123 280 140
31222003021043122125212205102101022 1003553 1003553 5541023 1003523 9 12 33230 5552104 280 140
32222013144341150451215050452511354 4014121 4014121 5455021 4014121 0 21 14551 5504044 280 140
52000100110544522005340030144440342 3133211 3133211 2352500 3203255 9 15 11141 5402500 280 140
52032100130310523104041255534441112 0404505 0404505 3330253 0404505 0 23 02151 3252422 280 140
10020203022145013543543020023544144 5020355 5020355 5120412 5420312 11 14 00422 5325450 280 140
12452043143042015040542034513545253 5554023 5554023 0523130 5554023 0 24 42355 3124253 280 140
01332343345124235524355513304510135 4212322 4212322 5031522 4211322 15 7 41230 4510141 280 140
01525533302040232400255532224521405 2520550 2520550 3514413 2520550 0 23 20530 2043254 280 140
01001055130212154110302345310052551 4310504 4310504 4255533 3310200 13 10 40125 2525210 280 140
01243225322024140222102150150050511 0441421 0441421 4051351 0441421 0 22 13102 5042310 280 140
13131402502202522120505200443353015 1130121 1130121 4430343 5243515 14 10 23044 5022033 280 140
10543502054022523002405005523355325 5401541 5401541 1125435 5401541 0 22 45245 2245001 280 140
03234323402413045131055301200435550 1532001 1532001 5350412 2235335 11 11 04423 0424035 280 140
03552453031515044013455131110425255 2432522 2432522 5402050 2432522 0 26 22054 0540540 280 140
44322325512033125425053423003400320 5031401 5031401 4553324 1441445 15 8 13432 0012152 280 140
44232155532145153342451400533034132 0330231 0330231 1310142 0330231 0 25 14115 3053032 280 140
01123335250412303325023442245541543 5503525 5503525 0154013 1503155 15 11 55203 5520123 280 140
01324025224014313335523334215504100 3054020 3054020 4133402 3054020 0 26 02344 1020143 280 140
31521323302354330305341351351022524 5304213 5304213 0014021 5430523 15 7 54343 2541250 280 140
32323003314533331315040023511213154 2402102 2402102 1304005 2402102 0 22 21033 1255242 280 140
05014431355514541101415355430504350 2503010 2503010 0111053 5204050 15 10 51335 5134440 280 140
05413431022535505110114223440544022 1254013 1254013 3013311 1254013 0 27 20025 2332134 280 140
21051453235200210525543111234351510 0145513 0145513 0434440 0131113 14 8 54055 3242445 280 140
25142453454444251414242144554251351 3015245 3015245 2204552 3015245 0 19 54424 0353141 280 140
33402441343115355421204115345241140 3340144 3340144 4434053 4400530 18 6 02430 5541150 280 140
33043431015405353010504103105213334 0200225 0200225 3143214 0200225 0 23 01334 2534254 280 140
01050534501513415032203202230010525 3124510 3124510 0504111 3124154 14 6 45115 5053130 280 140
01201234531155403514003513250014331 2325342 2325342 1211131 2325342 0 22 52210 5215230 280 140
53352340555224402151001113154534050 2524201 2524201 0000121 5520205 13 10 21422 0433323 280 140
51554020535055415451201315204543135 1120352 1120352 3012442 1120352 0 25 31544 0341112 280 140
23552211445121200021310431440424011 4400431 4400431 2125304 0440441 13 11 03345 5214225 280 140
23240441314000242405312504150434012 0414452 0414452 4403341 0414452 0 22 12532 0343301 280 140
23104331011153345330542201055133540 1342124 1342124 2125042 2442150 15 9 11512 2325111 280 140
23152021235335302441343115505325340 3532514 3532514 1042550 3532514 0 25 33032 5321502 280 140
50254050145045320212450102140515102 4254205 4254205 4514030 3114235 10 14 45305 2534113 280 140
54014050101504343303554154330552353 1030452 1030452 2120221 1030452 0 22 11325 0145145 280 140
32545341105205531520232030110130510 0000031 0000031 1554454 4000335 13 11 10424 0505452 280 140
34103001123144511400434321420155515 0502433 0502433 1010114 0502433 0 26 34440 1215223 280 140
35411550412144101425230131132500033 4354313 4354313 1112050 0423450 15 8 12145 2211313 280 140
35431440413553123202431141052052201 3022355 3022355 4125434 3022355 0 26 55534 3525550 280 140
44342442112255201505414500223334503 2550514 2550514 5130525 5220110 15 8 52222 3154535 280 140
44243522505050243111313245053330435 0142123 0142123 0332234 0142123 0 24 11103 4154531 280 140
34533405050235324233043211131555023 0032301 0032301 2401402 0045001 15 10 25233 1420045 280 140
30244015432405342155242222241451311 4224021 4224021 2543305 4224021 0 24 42104 5145054 280 140
15530132312555455250525533311404441 4543033 4543033 1003304 3533344 15 7 02050 4140325 280 140
14534552311001451334320105551303415 4324431 4324431 3411214 4324431 0 25 43344 0013243 280 140
05351022352443205244445530434542111 3220410 3220410 3441250 3150314 11 8 04332 3003554 280 140
05141252321110244152145120024504104 0420250 0420250 1313310 0420250 0 22 00125 0003343 280 140
52013130332215053310222040143311102 4255515 4255515 4043003 3511115 14 11 10111 3503455 280 140
52040450345454051123222402203320214 4354433 4354433 2022521 4354433 0 24 33034 3233321 280 140
01241031301100114515015055114232300 2023442 2023442 0124052 5324332 11 10 20402 2522340 280 140
01400341005503113254014301444304442 1345331 1345331 5210501 1345331 0 22 41344 1525505 280 140
21403422243240403421232023243432314 3200013 3200013 2510133 0500010 10 10 03334 3104411 280 140
25323202213041414105134331333004522 2051341 2051341 3215512 2051341 0 24 52113 0543222 280 140
04040530352411121533305404023014354 5420053 5420053 3323250 2424014 13 14 01014 1104231 280 140
04040520310420151445105244143112110 4052121 4052121 4553035 4052121 0 21 24444 1300312 280 140
15255341215505144453553555230222105 3530115 3530115 4002440 4204215 16 5 52324 0332555 280 140
14115221514254131323351313040202512 2305553 2305553 4050122 2305553 0 23 30302 5540200 280 140
35042153053531035200411310005542034 0105420 0105420 4332250 3502350 11 12 02215 5105530 280 140
35553453105433031005211034105501004 0302512 0302512 2252220 0302512 0 25 23555 1423011 280 140
13313054525342550413020132315130414 3203025 3203025 3515324 0533025 15 10 54225 0312424 280 140
10412054550405554012424351155322430 5502001 5502001 1431245 5502001 0 23 10115 1514032 280 140
01321505015133215212422052334022324 1215050 1215050 5351543 1521020 15 10 22101 1335120 280 140
01533225413340252522122414104152004 1152031 1152031 4021510 1152031 0 25 14521 1443203 280 140
42253041021310044022100252525530445 0052351 0052351 5523245 3351325 12 12 20115 3125414 280 140
43154021210012045331000240415513421 4243520 4243520 0142034 4243520 0 23 30325 5200014 280 140
52455034224154151234155115432555131 3530414 3530414 2155334 0534314 20 3 43515 3350010 280 140
52114244314241144543255330532013414 5244232 5244232 0231042 5244232 0 26 20404 0130450 280 140
31514312050241001413023454450203202 3320103 3320103 0140330 3023100 11 14 33001 4330012 280 140
32311552445445001534123325500241535 1532034 1532034 5352025 1532034 0 24 55002 5031110 280 140
54204202401220040425032033535155535 2343531 2343531 3312123 5344502 12 7 40002 3541445 280 140
50455022123001040430134323015355010 3021515 3021515 4541402 3021515 0 21 21004 1110222 280 140
15314005440115140251015314504313240 0022115 0022115 4310233 0411255 15 8 24003 3211144 280 140
14232305024232130401114232144212223 0114244 0114244 2253323 0114244 0 21 14042 1522202 280 140
33112024253323055254040540542442522 1402120 1402120 5121011 2301510 16 10 00432 5542515 280 140
33204524331030053200441004212152224 1115405 1115405 3243531 1115405 0 23 55422 3253012 280 140
24001353344334441132315424154122101 0345401 0345401 0032025 3031431 17 8 43140 4145304 280 140
21243123303154440421514032424013444 2035035 2035035 4425552 2035035 0 22 32022 1453143 280 140
33535530310251223550030504430521414 2330552 2330552 2354410 5433155 11 14 51555 5304554 280 140
33551510322102223120131015410505103 2242432 2242432 0401522 2242432 0 22 30025 4433505 280 140
32043305331503135121055251403200030 2242523 2242523 5144154 2131523 15 9 23133 2112023 280 140
34312205153354102332155223343435041 5232544 5232544 1332050 5232544 0 24 40512 2522013 280 140
04515241154040424031343310351043223 4444022 4444022 4325353 4430411 14 12 21344 2441314 280 140
04403231140515432321242331311250153 4000002 4000002 1401134 4000002 0 21 22553 0151324 280 140
30544402000125054443454313201414511 1245020 1245020 4125125 5131350 14 12 43405 5213105 280 140
31023252424325052515150352411351042 5105352 5105352 3303434 5105352 0 21 01220 1025410 280 140
53504045312523304245225201445141313 0311022 0311022 0315523 0315021 17 8 31043 2305114 280 140
51334145111011315455120240555301005 2051304 2051304 2013500 2051304 0 19 03451 0140341 280 140
53333101323344423215355520453103505 5240030 5240030 3141104 1540040 17 6 54215 4454103 280 140
51515351031231430423355521313251525 0503323 0503323 1141231 0503323 0 22 00135 2522354 280 140
31522020145503150005334335142434505 4224443 4224443 1305203 4524343 10 12 44552 0153243 280 140
32320150101344143204530034352114335 3210430 3210430 2554113 3210430 0 24 41330 2550554 280 140
12030424253322304443234313031204433 4155025 4155025 5505435 4151011 9 13 52150 0424001 280 140
15224214331035315040230023111524100 0203003 0203003 0051411 0203003 0 27 03252 1311503 280 140
11515550453223122521524321352035252 0454130 0454130 2153454 0424100 20 3 02235 5423421 280 140
11444140445154150133221102332415431 0343232 0343232 5132121 0343232 0 22 25224 2152133 280 140
40203135341144304124404331504414551 2440355 2440355 2524253 2443015 11 11 21524 5415031 280 140
41552525142512315223504235154400151 4540333 4540333 0410444 4540333 0 22 41034 3404120 280 140
55403102151553111404214143545413041 1232510 1232510 2123114 2105223 16 6 22015 5134151 280 140
55051212522234111340113512015052510 2211201 2211201 5121205 2211201 0 23 24415 5105522 280 140
45411034342245433253242425000323431 4050335 4050335 4304102 4414035 11 9 51013 0143520 280 140
45051424243545423052543211400355241 4322201 4322201 4442514 4322201 0 19 13212 1542433 280 140
03013054354021230225134251045242204 0103142 0103142 1322145 4544545 14 9 41420 1523340 280 140
03314404253432230322330532435214511 2422523 2422523 5421021 2422523 0 23 23514 3240240 280 140
23342354131524041240212241200353014 4413223 4413223 3431352 0314150 18 9 30545 5445020 280 140
23510124001102041323015001540311133 1310505 1310505 2140124 1310505 0 25 50042 3444414 280 140
43402504103405230112125001503215430 4554154 4554154 1142152 4553214 13 9 50223 1330044 280 140
42411534053014230535020523223442325 3301432 3301432 0244500 3301432 0 22 32322 1520245 280 140
20044534314211242140021442412220415 3455421 3455421 4315101 4352422 17 8 51410 4453512 280 140
24211324210041210110125300232224314 0220545 0220545 0301332 0220545 0 25 22332 5405203 280 140
11421535020215312200430213523231520 3250500 3250500 1134420 4224504 12 11 00115 5330410 280 140
11303235403205322252531445153453042 3020332 3020332 5302312 3020332 0 23 31222 3543234 280 140
21133154513131530512143512142002351 1055240 1055240 3145504 2055130 19 4 53111 2545532 280 140
25001104524143512025242511122422543 5551434 5551434 1210341 5551434 0 24 53220 4432355 280 140
13012253024511220050445010245545224 5551034 5551034 5301531 2515043 11 11 15341 2312455 280 140
10054053141014224202245312055503011 3150045 3150045 4503000 3150045 0 25 04535 2413523 280 140
52451040311435101252210401550451141 5210444 5210444 5343533 5214000 16 8 41141 0302032 280 140
52111530321235123011212535210440545 1135234 1135234 0035243 1135234 0 24 25101 3345253 280 140
12110534025231043250024545442533151 2325304 2325304 2524111 5022400 15 10 51351 0040300 280 140
15111454151355042223021422012032301 3532500 3532500 0341055 3532500 0 20 21551 2201421 280 140
13202521310132442452412532550341524 5241235 5241235 1013531 2131501 20 4 14400 5312444 280 140
10340411052551443015215304200304501 1024345 1024345 4555315 1024345 0 22 44004 5242511 280 140
03225232252355120043545512102225350 2403433 2403433 0454422 5000033 17 7 34252 4221032 280 140
03543122202304152113445105102220251 3541245 3541245 4023511 3541245 0 24 45341 3153211 280 140
11334514240221230023345022115130241 2435413 2435413 5445023 2331414 15 6 33003 4400244 280 140
11043314323353230041145343315322040 4311140 4311140 2525104 4311140 0 25 13020 0433540 280 140
34305010555003313240343214210041114 42225 42225 21430 05522 10 16 2214250 41423 210 105
30013012055421410323300434345440402 22310 22310 11205 22310 0 25 1512401 53020 210 105
21504324530112511550335415401051042 35001 35001 02541 02401 16 10 1054234 30513 210 105
25215342050132111410335405005253350 15101 15101 01350 15101 0 24 1154555 24203 210 105
11522143131312523415135250013040010 12443 12443 30255 11443 16 6 1412111 04424 210 105
11425134231055123301102050012241233 42322 42322 31535 42322 0 23 4520311 02141 210 105
40333241513404452205421111210113151 42111 42111 35135 45522 15 7 4251124 41405 210 105
41450213103033152311434041512010502 20502 20502 11155 20502 0 24 2433124 24501 210 105
25341355425404343214450234040533451 42024 42024 52444 01324 12 12 0051553 02255 210 105
20331353015001442220453424111033020 14012 14012 22204 14012 0 25 0402033 10025 210 105
30325211042212322544255451425321214 01303 01303 13530 05434 16 6 1442410 14311 210 105
31344250132255322010201401333025553 20551 20551 00424 20551 0 23 0052051 31120 210 105
54040112434202550224014211351220405 21540 21540 12433 55500 17 10 1220414 21313 210 105
50010115354352554001010331023324505 01504 01504 32435 01504 0 25 1152210 13243 210 105
34034552531500233150024451010011131 33035 33035 20533 00045 11 16 3412553 43035 210 105
30303552211432333231022121234011103 25401 25401 22024 25401 0 26 0301020 51411 210 105
32153532524025055533103141025443453 34235 34235 52001 34201 15 8 2205121 45455 210 105
34421510324151155513122441215242450 55331 55331 50105 55331 0 23 3453504 10025 210 105
50120312445050241352531015405404424 34432 34432 01340 44002 14 12 4351110 33252 210 105
54114322325432440025511545002504554 33024 33024 01540 33024 0 28 3432224 32201 210 105
00205101513040223510105023200001123 14110 14110 54411 20120 10 16 1051550 40415 210 105
00221123343151423203120513435001324 41005 41005 25344 41005 0 27 0452432 05404 210 105
04215143341130105015031345545515453 40004 40004 44232 33303 16 7 0334532 45255 210 105
04311134011102505412032525503314004 21100 21100 51534 21100 0 25 1032543 10423 210 105
12543321003122114223341153322134023 35351 35351 22501 42412 15 7 3545231 53552 210 105
15333344353222013323304133340230314 55502 55502 13432 55502 0 23 5333331 25030 210 105
20542125352432035024320211001234312 35422 35422 04123 41425 14 8 2001134 34242 210 105
24422153012110335511343301241330024 33232 33232 45555 33232 0 28 3405002 53340 210 105
25424501544221434351515213125150453 30425 30425 40220 00451 20 4 3240352 41540 210 105
20030541304310030051535213224454430 34120 34120 45232 34120 0 25 3341552 02140 210 105
21002231154104524225134300213221553 20425 20425 15424 20321 17 9 2425422 40341 210 105
25100231424052521044101530251125231 14314 14314 44220 14314 0 27 1430222 24405 210 105
40053102223304030441330041022532143 01225 01225 34311 01522 12 14 2014025 40120 210 105
41220121343310031500331151213134413 04341 04341 05342 04341 0 24 4214332 13240 210 105
13005030250512052053015435353025104 40053 40053 02351 03054 9 14 5025020 31204 210 105
10002033240551352010011015135020444 10412 10412 32323 10412 0 27 1451520 02134 210 105
24333442303443004424545440253314405 51525 51525 41351 51121 10 10 5353523 41355 210 105
21111443253010004554501240233513121 32332 32332 34403 32332 0 29 3315131 40034 210 105
52241354350414233104520233450433222 01244 01244 53441 42130 14 14 1100352 15440 210 105
52331354150412133214520023025333404 41402 41402 00504 41402 0 29 1011552 21534 210 105
54402053413451240433422505451254125 14335 14335 55132 10401 18 9 5310512 11525 210 105
50245051533020441120431525014550534 23155 23155 30030 23155 0 25 5452435 55554 210 105
30242525204152225532452431401554450 04203 04203 34342 00204 17 7 2015252 43513 210 105
31414522204032020104455121301150252 05501 05501 13452 05501 0 26 5545124 23005 210 105
21552303512332025350323325244110435 10102 10102 01145 20541 14 8 0431255 31033 210 105
25230313542352220343345105210112505 05033 05033 23550 05033 0 27 3502053 00501 210 105
42131441420253134144143015504121355 23323 23323 52241 50354 17 9 3032511 45113 210 105
43412440050233330445134325540125400 14550 14550 00403 14550 0 24 5040304 22034 210 105
43124522000342525455441000510220021 11030 11030 34231 51034 12 14 3545002 51222 210 105
42112523100305320045440550554124221 52545 52545 12025 52545 0 24 4300111 41044 210 105
41550143044533455304120201531215311 20103 20103 14525 23530 11 9 3240040 11551 210 105
40335134344540255134152301423314230 52000 52000 21231 52000 0 18 0112145 10432 210 105
13414425133044042044142144215250352 52123 52123 13001 51253 15 10 2300411 35534 210 105
10112433543150543502133014343454555 45225 45225 32211 45225 0 25 2454451 21112 210 105
55414110131325112554140431514223553 13410 13410 31444 50053 17 6 1151515 32554 210 105
55042112541033215341130301443023241 03224 03224 04411 03224 0 23 0351315 52150 210 105
50512310402254251345513031333314245 04213 04213 13403 43210 13 9 2023005 15342 210 105
54335325512201253201532251040413340 45130 45130 01250 45130 0 25 1314453 30104 210 105
35004044005020531220314254404001544 53133 53133 41025 14230 7 16 3502000 23251 210 105
35543045315403532225324004411101102 04015 04015 51523 04015 0 23 1404034 32224 210 105
14134242514513532125031050412335025 02431 02431 44311 41445 15 7 3151253 54324 210 105
13552210024524434452032230413135512 11124 11124 44533 11124 0 28 2221105 20142 210 105
50432015531504414153504413114132413 44215 44215 02400 33122 17 9 1012153 40421 210 105
54403011151431313522544413200034234 04150 04150 33023 04150 0 27 5524010 30001 210 105
34002102521434303505113103450202542 14441 14441 21410 23335 12 14 1202322 13232 210 105
30342121531345303123110343025102301 35205 35205 12232 35205 0 24 5311032 12112 210 105
12551443100530214303521453351312223 43001 43001 34342 40342 20 6 0053415 31243 210 105
15345442000512013430525303351115025 33235 33235 35543 33235 0 25 3001204 04200 210 105
42411241004013421002045435105243352 11113 11113 10044 22510 13 14 1524501 33141 210 105
43245213234130325100044205330142325 31145 31145 35514 31145 0 24 4244424 32103 210 105
02425435333451204345524510101244521 15250 15250 20450 55254 18 10 0322035 43350 210 105
02231425013020404244521110123044540 43135 43135 33125 43135 0 24 5522011 21112 210 105
15234341224005251515421142311211550 30333 30333 44432 34434 20 6 0251145 14103 210 105
14132304044122153535434022314511410 23311 23311 45532 23311 0 28 3403104 40400 210 105
45122120301103320020131404130301551 41154 41154 20055 02213 13 11 5501532 12444 210 105
45235152241121024220105154000201113 14241 14241 04144 14241 0 23 4402223 44555 210 105
13534030021220253031012230431012344 45145 45145 00131 42232 13 12 4535001 00240 210 105
10253033011505151232014450421015555 21055 21055 44341 21055 0 27 2105401 01315 210 105
20421315000131104343535535334202523 15145 15145 22124 15241 15 9 5104010 04402 210 105
24532323030154304242513155150502340 33242 33242 02033 33242 0 24 3530524 43252 210 105
51321144030404204031542203352004405 12324 12324 12240 51054 9 14 4142331 30412 210 105
53242131230404304035504103350104535 23551 23551 21400 23551 0 24 1133032 00202 210 105
24251345133150300341535330053040354 41553 41553 03522 31553 11 12 3145231 51320 210 105
21002302033230500310513530055241425 55212 55212 12501 55212 0 24 2130232 54324 210 105
00100025545115105105100004410525342 54143 54143 24435 13540 11 14 3411240 50114 210 105
00144023525342305542124244405320334 04214 04214 01523 04214 0 29 4300124 22343 210 105
54151154005322133452014243533313552 41250 41250 11322 02150 20 8 5552305 20511 210 105
50543140125101333021010313515110221 02200 02200 14452 02200 0 23 0210014 21250 210 105
45232515001542341224532311531534355 05003 05003 05112 45404 21 5 0421352 52400 210 105
45541535401403440132510031423130050 55145 55145 50514 55145 0 27 1021455 03305 210 105
01112011412235215105325421540150504 03130 03130 52350 40500 21 5 0252512 51312 210 105
01314013412231414425341021401154322 02551 02551 43022 02551 0 23 1533314 52011 210 105
12551113245042432525451550310552034 05054 05054 33152 35023 14 9 5311312 24425 210 105
15345110515445234154452030322352050 10020 10020 10510 10020 0 24 0404015 12251 210 105
30550321141242231213402553522021020 02550 02550 53013 01220 16 8 5111315 02403 210 105
31035344421545032255415153522525135 15053 15053 05545 15053 0 23 0034040 52050 210 105
22330024543000213223513533010250221 42201 42201 00144 42142 14 13 1204540 43445 210 105
22354022053124410301532103115254005 11133 11133 33425 11133 0 28 3453554 23114 210 105
30013205504131301500454212321322240 20322 20322 00044 10351 15 11 3115250 30412 210 105
31253244334001401131450412344422210 54134 54134 25323 54134 0 26 1313242 12351 210 105
34132124502531122343555014355030500 43025 43025 10142 30312 16 9 5030302 34435 210 105
30451154002030422323555454254531012 23042 23042 22505 23042 0 23 2453101 42344 210 105
51254424143533523200555320313443514 20250 20250 40340 54550 18 8 0013144 13142 210 105
53155432433515323435555140325242512 50200 50200 45442 50200 0 27 0443335 01454 210 105
05523344402455235201052534202134303 24435 24435 44523 54345 16 11 3103042 54233 210 105
05324301332141435204050444352030011 31312 31312 15211 31312 0 27 1542432 03320 210 105
12552501003301212015354240503030330 14401 14401 44143 54302 11 14 1332451 31150 210 105
15343541503312415201354030545131331 44011 44011 51145 44011 0 24 4455151 50351 210 105
50430303543515535534540240054105552 02342 02342 34040 32442 14 8 0430135 11513 210 105
54400313513501435332500300054505350 12030 12030 55424 12030 0 24 1451335 04235 210 105
23322453251041213035541001301325033 40200 40200 33530 44104 13 12 0530553 34234 210 105
23520454521252010035505021005320535 44025 44025 50414 44025 0 26 4354053 15025 210 105
21130025130253341522540253134505524 30202 30202 04454 40132 17 6 3034202 14001 210 105
25002023220233540320500353212005321 24123 24123 54041 24123 0 23 2152002 33025 210 105
44024511320053214212211420003233204 23142 23142 52402 24232 12 13 1302310 21405 210 105
44103534420055413303250440003133422 30501 30501 22041 30501 0 29 5145441 55045 210 105
11543042020353321313523333212021200 41535 41535 45102 02532 17 7 4122101 01215 210 105
11404043210311225410524353445325545 10142 10142 03413 10142 0 26 1124301 43244 210 105
30122520112522204515224342231554321 20143 20143 33514 20203 21 6 1541401 21441 210 105
31132520412022304403221352234250321 15205 15205 04255 15205 0 26 2142501 12500 210 105
20510141102210131530405433455315223 32231 32231 30351 32541 12 11 1330100 12001 210 105
24445135302251232335410003021114124 44225 44225 21004 44225 0 28 5005505 32440 210 105
53425222535034140451515321220525523 33032 33032 03345 30002 23 5 3342352 30022 210 105
51403222025454041153535131505020152 04021 04021 12304 04021 0 27 2243400 52452 210 105
04342010124024123252512413244333342 02530 02530 44531 01503 17 6 2014114 00441 210 105
04243012304150523410531043425033302 51112 51112 03253 51112 0 25 1441014 23141 210 105
35323240001502500155453143202115224 52442 52442 00251 11035 14 13 4215003 53421 210 105
35102212421435300105454103433014121 25331 25331 52133 25331 0 27 3005421 31210 210 105
14212541230440555003141513513140441 03425 03425 55452 33421 15 9 0412351 50512 210 105
13303505300453555421135243504541145 13505 13505 12141 13505 0 25 1333451 34435 210 105
05341343455114345011441002010343523 05041 05041 51555 35042 14 9 4155044 41444 210 105
05153300025343345313440552433342554 45445 45445 22533 45445 0 27 4455005 52540 210 105
12124550304355403045115420434100122 15453 15453 01251 25313 16 10 3335404 55354 210 105
15154554544254203343114030424100110 52255 52255 23554 52255 0 24 5245444 32411 210 105
54035151422052540333534414033034405 42312 42312 20250 31452 14 15 3143310 10334 210 105
50043144302441441450514414145530143 05324 05324 50224 05324 0 23 3020040 30455 210 105
33534555133044414511112500151044524 15051 15051 13545 22315 17 8 1345253 01244 210 105
33552555323150413251115400112344544 50454 50454 15120 50454 0 25 5033153 14334 210 105
41154533035035210502145253455211452 13325 13325 02105 14425 13 7 1331054 33233 210 105
40452515425455512051132053021211323 25342 25342 34522 25342 0 24 2501054 32403 210 105
33334524024204353220335112155422044 04220 04220 14113 43224 17 8 2445343 14412 210 105
33330521224350051014335102523522405 01244 01244 03003 01244 0 27 2100113 14253 210 105
14254431444013103412225531120014434 33510 33510 11055 40223 16 10 0555244 32225 210 105
13334421024130503043220021152413104 13130 13130 31354 13130 0 25 0513324 44551 210 105
31122341421243133144035550304400033 20004 20004 43001 14443 15 7 0412411 24013 210 105
32045304431544533222031430334200030 44212 44212 14551 44212 0 21 2554040 12033 210 105
55010340140251530555303230405544131 10234 10234 31141 53533 12 10 2125500 15311 210 105
55432303530232531033313420405144032 05110 05110 05223 05110 0 25 1332034 23320 210 105
12313552353211132425540342034244332 00051 00051 23532 03311 20 6 0134323 00251 210 105
15525552443444434211500442410044223 52453 52453 55151 52453 0 24 4350525 25213 210 105
02350101013445350444245105550124051 10101 10101 25554 54201 13 14 0444005 11425 210 105
02100123453012554444214455554521251 03251 03251 54454 03251 0 24 5424440 10002 210 105
01301113054101345211332122215052332 54245 54245 50212 20535 14 7 5022451 21422 210 105
01551110224055245535334342253552430 12401 12401 35013 12401 0 22 1405321 41200 210 105
13042400111214325340504513522514203 21113 21113 53131 52154 18 9 1425203 43035 210 105
10021412321513220330544323522313352 50330 50330 35201 50330 0 26 0220410 43333 210 105
55541503511330100404141524243553535 24530 24530 22221 10130 14 9 3223554 00005 210 105
55501545511042400404135214322351351 34443 34443 00315 34443 0 22 4344350 22442 210 105
32541201043243233303013535122533055 44214 44214 20214 00214 15 10 4040123 54203 210 105
34100243313422433314015025312333150 14412 14412 25355 14412 0 24 1025423 20220 210 105
25544111442525452020334043420440021 30012 30012 43205 34055 14 10 3342512 23113 210 105
20141111352020052004330453051541202 21504 21504 01345 21504 0 25 2143112 12055 210 105
52552213052244500555223445333000520 14253 14253 20314 20553 14 11 5241105 13143 210 105
52255254202215000535223215151200500 40101 40101 55345 40101 0 27 0245025 51403 210 105
51331021450555220123455215455010313 43214 43214 54014 03214 19 8 2141313 04254 210 105
53251025310535024303451355013012240 53554 53554 13040 53554 0 24 5103452 32512 210 105
00433035245240521504253354503132515 51104 51104 00320 52230 17 8 5502500 22310 210 105
00430031045212525215203244535134122 41333 41333 32141 41333 0 25 4424500 42231 210 105
44303432334440414124204540122431005 03121 03121 41043 04522 10 12 2005430 31152 210 105
44211422014441213500245250144032522 02345 02345 22112 02345 0 25 4050401 22451 210 105
35155254443341305044240412003234011 15553 15553 55001 22514 15 8 3533545 11340 210 105
35014200553305205443212002423030350 30552 30552 04343 30552 0 23 2053354 13040 210 105
02535325222441525414400023350440331 01525 01525 24045 45121 14 10 5350455 53234 210 105
02331341522155420014412453352241454 00214 00214 40242 00214 0 27 2430113 52311 210 105
50044424435301532055332002444424234 03043 03043 54115 30043 12 11 3552234 40211 210 105
54201432005125434302334232151521034 05051 05051 53405 05051 0 24 1302101 35223 210 105
32140415500015025432404520324523110 32505 32505 45211 45235 13 11 2042312 51131 210 105
34412403350010020020411540352323141 35353 35353 42100 35353 0 26 5512004 54234 210 105
50340250535212425144325153341535325 45112 45112 33252 41121 17 6 1324354 15441 210 105
54545205035255120414341223305435104 50355 50355 00402 50355 0 25 5255504 03241 210 105
51552300304041321054141244532432222 20544 20544 10335 20133 14 11 4323102 25041 210 105
53551312014110325145135004545334040 44001 44001 45111 44001 0 26 1545511 42331 210 105
31034003051210221043313014405112420 15233 15233 44004 55534 12 15 3503003 42414 210 105
32510003351512325153321154412115452 25411 25411 00523 25411 0 25 1013231 30415 210 105
00541102245030535335324333200534040 41453 41453 24025 02414 11 9 4533310 04542 210 105
00545121325453235153342233435430333 01214 01214 50453 01214 0 22 0143410 30042 210 105
11013432100142443114255042015344331 11455 11455 44303 15055 16 10 1234241 35333 210 105
11254422230103142142201112431544221 52505 52505 51040 52505 0 25 5234541 20222 210 105
22250534245044444505205525525222115 41513 41513 25312 01514 17 7 4434252 52034 210 105
22205514045444444501244305522222525 14253 14253 05153 14253 0 23 1040052 51204 210 105
23103213513345352240135104552040315 35023 35023 45041 45050 19 5 0055131 11140 210 105
23155254043302252332102304513441432 31311 31311 35533 31311 0 24 3403541 34503 210 105
13134205001402120454530440000332022 55014 55014 21144 21453 9 18 0253351 21435 210 105
10545244501304324525512150000334332 24115 24115 02044 24115 0 29 1301545 53215 210 105
03353343113411003150332120413500023 00032 00032 43400 00045 11 11 0303043 30002 210 105
03425300213041503230334340414400025 31350 31350 31410 31350 0 23 1133303 14540 210 105
31003121522110524103455400124400540 52050 52050 54032 12320 14 9 0243423 31330 210 105
32525151432501221320451450140400544 01155 01155 20412 01155 0 26 5120235 43245 210 105
50353202243301203511432434410242200 41501 41501 14412 41141 14 9 5202223 33140 210 105
54550240453312403131422534405143114 45410 45410 45133 45410 0 24 4523405 00101 210 105
14405111050424140223535431002425415 50410 50410 01041 54314 15 10 0510155 22054 210 105
13121111220434141520513201245420015 20501 20501 03221 20501 0 24 1052221 02413 210 105
32005212033400120300445430040215552 52524 52524 22334 52120 12 14 2340000 30130 210 105
34354255433034024145445200040214511 33223 33223 33240 33223 0 27 2434345 14231 210 105
45000435124145425343512554235235040 44441 44441 54545 40435 19 8 4231044 22055 210 105
45302425114021320335531504301235551 20142 20142 25350 20142 0 25 2230044 02211 210 105
45035233455100154320452410155105351 22450 22450 11011 22450 15 9 2315424 51530 210 105
45355235155332150322455110111305141 24340 24340 22151 24340 0 22 2535324 34052 210 105
02443553003301554030541150500231251 10414 10414 13214 54450 10 17 4424434 43453 210 105
02210551323312050041505130542032244 35354 35354 44055 35354 0 27 3530012 03531 210 105
04104412324125330425000124201215533 23403 23403 00425 53034 14 9 3300014 23323 210 105
04153401414010231540000104354114532 40033 40033 01501 40033 0 24 0033004 12122 210 105
40240403442511304233325341054153245 10023 10023 03054 54324 14 9 3133440 35311 210 105
41504414122045104350341451204351024 11531 11531 31354 11531 0 23 1312524 25325 210 105
52420454235054131425040010251245511 32212 32212 14530 32511 16 9 2502452 55451 210 105
52142450425430232400040000232345103 30040 30040 45200 30040 0 22 0300552 54524 210 105
21520251113310130412201313514010444 42250 42250 34141 35120 14 9 5035312 42424 210 105
25253204533321031522243523500312555 42350 42350 01310 42350 0 25 5340555 22331 210 105
02101341235204354200205444030140444 20423 20423 53501 13413 12 12 2202230 15300 210 105
02504304035202150454244204144341142 54455 54455 22154 54455 0 23 5451230 24210 210 105
35200352433202554305335144231335101 25412 25412 25104 52012 13 11 1513540 04444 210 105
35203352413433350342335144305435030 01325 01325 04344 01325 0 22 2352540 44554 210 105
04333340333330230032145550201543324 22113 22113 45421 21213 9 14 3401133 15234 210 105
04231303013331331203132330243342304 23140 23140 22105 23140 0 20 0513511 00251 210 105
24004012043400414131503235020330202 32450 32450 44412 31353 11 8 2530214 50110 210 105
21245014153034413555545005403131452 12544 12544 40122 12544 0 25 2223211 54323 210 105
40335552302512201420013232041134323 14422 14422 21230 10025 12 12 2331133 40121 210 105
41453552422042301032015342455130045 40222 40222 35420 40222 0 26 2011145 33450 210 105
55513415410102503300254114535234204 45530 45530 02111 05543 14 12 5153055 40422 210 105
55532403450121403434200124544130515 02555 02555 15552 02555 0 28 5334235 51005 210 105
05204432245035433210504324233545514 42003 42003 42303 31444 16 9 0311420 14435 210 105
05002422125455333431544034303145101 12401 12401 02033 12401 0 26 0113410 12110 210 105
00251511451342515353325342512441140 45132 45132 12534 05245 21 5 4551450 00110 210 105
00245534311014014220341452042140443 45053 45053 11240 45053 0 25 4421250 22143 210 105
40504244401253454414454015530231022 43041 43041 21224 43435 16 9 0424345 33152 210 105
41033215121530250230450035513032504 01442 01442 34434 01442 0 27 4224450 04305 210 105
44344555541554354030151152423102154 20120 20120 51103 54113 20 7 2514154 22344 210 105
44244555501450250041144112103202543 02331 02331 24412 02331 0 28 3032154 25443 210 105
05305212524404203525334055543341020 34322 34322 20435 00052 15 11 3430520 45342 210 105
05123255004411303105330405500540540 01154 01154 35121 01154 0 26 0150220 44150 210 105
31243321135331431540552511403024224 04235 04235 13341 00231 19 7 2051412 31020 210 105
32235344455153432340552231305021045 40414 40414 23541 40414 0 27 4531142 23231 210 105
50310332550123020054452304005543323 00254 00254 30522 33110 11 16 5201451 32514 210 105
54520334430143424204455454122342302 42133 42133 13204 42133 0 26 3022542 25031 210 105
03243320432125331221113454530235352 34213 34213 04452 40253 14 6 3050130 20514 210 105
03520343122550132220110144542135130 41252 41252 01324 41252 0 29 4245530 03525 210 105
14220312010024005143215424515554201 50240 50240 10204 53240 15 10 4220502 42115 210 105
13320322000025205530252414520350453 32213 32213 52544 32213 0 23 1113502 23011 210 105
13545104315140551552451245531340545 53455 53455 13531 53412 18 7 5432434 20252 210 105
10211125045300153551452315514341002 11311 11311 53144 11311 0 23 1131301 12351 210 105
12335442424525455530022003205520200 55145 55145 14301 51135 13 12 5101541 42130 210 105
15542443054550155510020023430224020 15310 15310 53025 15310 0 23 1043341 25332 210 105
02524512331310423445133325133224114 35045 35045 32132 05305 18 7 3542450 22105 210 105
02343531101052223332104035325021333 40301 40301 33035 40301 0 29 4032250 52431 210 105
25314222544334344504314142301324021 42322 42322 51030 42422 14 9 2140425 25141 210 105
20300222014231244500324102305121222 12130 12130 52042 12130 0 24 2142020 43323 210 105`; }
  // END GENERATED ORDER RECORDS
})();
