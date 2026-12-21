"use strict";

const requested = Object.freeze([[1, 4], [0, 5], [1, 5], [0, 4], [0, 5]]);
const initial = Object.freeze([12n, -4n, 7n, 18n, 26n]);

function compare(a, b) {
  return a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || a[3] - b[3];
}

// A known interval joins two prefix positions in either direction.
function compose(left, right, count, receipts, launchCost) {
  const edges = Array.from({length: count + 1}, () => []);
  function join(a, b, value) {
    edges[a].push({from: a, to: b, value});
    edges[b].push({from: b, to: a, value: value === null ? null : -value});
  }
  for (const {from, to, value} of receipts.values()) join(from, to, value);
  for (let a = left; a < right; a++) {
    for (let b = a + 1; b <= right; b++) join(a, b, null);
  }

  const queue = [{at: left, score: [0, 0, 0, 0], path: []}];
  const settled = new Set();
  while (queue.length) {
    queue.sort((a, b) => compare(a.score, b.score));
    const {at, score, path} = queue.shift();
    if (settled.has(at)) continue;
    if (at === right) return path;
    settled.add(at);
    for (const edge of edges[at]) {
      if (settled.has(edge.to)) continue;
      const fresh = edge.value === null;
      const reads = fresh ? Math.abs(edge.to - edge.from) : 0;
      const launches = Number(fresh);
      queue.push({
        at: edge.to,
        score: [score[0] + reads + launchCost * launches, score[1] + reads,
          score[2] + launches, score[3] + 1],
        path: [...path, edge],
      });
    }
  }
  throw new Error("Every requested interval has a direct read.");
}

function sum(rows, left, right) {
  let total = 0n;
  for (let i = left; i < right; i++) total += rows[i];
  return total;
}

class Method {
  constructor(mode) {
    this.mode = mode;
    this.receipts = new Map();
    this.work = {rows: 0, launches: 0, old: 0, folds: 0};
  }

  answer(rows, left, right, launchCost) {
    const key = `${left},${right}`;
    const direct = {from: left, to: right, value: null};
    const path = this.mode === "path" ? compose(left, right, rows.length, this.receipts, launchCost)
      : [this.receipts.get(key) ?? direct];
    let total = 0n;
    const work = {rows: 0, launches: 0, old: 0, folds: path.length};
    for (const edge of path) {
      if (edge.value !== null) {
        work.old++;
        total += edge.value;
        continue;
      }
      const from = Math.min(edge.from, edge.to);
      const to = Math.max(edge.from, edge.to);
      const value = sum(rows, from, to);
      total += edge.from < edge.to ? value : -value;
      work.rows += to - from;
      work.launches++;
      if (this.mode !== "fresh") this.receipts.set(`${from},${to}`, {from, to, value});
    }
    for (const field of Object.keys(work)) this.work[field] += work[field];
    return {total, work, path};
  }
}

class Session {
  constructor() {
    this.rows = [...initial];
    this.version = 1;
    this.allowed = true;
    this.cursor = 0;
    this.methods = ["fresh", "cache", "path"].map(mode => new Method(mode));
  }

  forget() {
    for (const method of this.methods) method.receipts.clear();
  }

  replace() {
    this.version++;
    this.rows[1] += 3n;
    this.cursor = 0;
    this.forget();
  }

  revoke() {
    this.allowed = false;
    this.forget();
  }

  run(launchCost) {
    if (!Number.isInteger(launchCost) || launchCost < 0 || launchCost > 12) {
      throw new RangeError("Choose an integer launch price from 0 to 12.");
    }
    if (!this.allowed) return {state: "withheld"};
    if (this.cursor === requested.length) return {state: "done"};
    const [left, right] = requested[this.cursor++];
    const answers = this.methods.map(method => method.answer(this.rows, left, right, launchCost));
    if (answers.some(answer => answer.total !== answers[0].total)) {
      throw new Error("The interval results disagree.");
    }
    return {state: "answered", left, right, answers};
  }
}

function start(document) {
  const get = id => document.getElementById(id);
  let session = new Session();
  const range = (left, right) => right - left === 1 ? `row ${left + 1}` : `rows ${left + 1}–${right}`;
  const set = (id, value) => { get(id).textContent = value; };
  const launchCost = () => Number(get("launch-cost").value);

  function paint() {
    set("version", `Source v${session.version}`);
    set("grant", session.allowed ? "Access allowed" : "Access revoked");
    set("launch-price", launchCost());
    [...get("source").children].forEach((cell, i) => {
      cell.querySelector("strong").textContent = session.allowed ? String(session.rows[i]).replace("-", "−") : "—";
    });
    [...get("requests").children].forEach((item, i) => {
      item.classList.toggle("next", i === session.cursor);
      item.classList.toggle("answered", i < session.cursor);
      if (i === session.cursor) item.setAttribute("aria-current", "step");
      else item.removeAttribute("aria-current");
    });
    const next = requested[session.cursor];
    set("run", next ? `Request ${range(...next)}` : "Repeat requests");
    set("access", session.allowed ? "Revoke access" : "Grant access");
    [...get("totals").rows].forEach((row, i) => {
      const method = session.methods[i];
      const {rows, launches, old, folds} = method.work;
      [rows, launches, old, folds, method.receipts.size].forEach((value, j) => {
        row.cells[j + 1].textContent = value;
      });
    });
  }

  function announce(message) {
    set("event", message);
    get("route").replaceChildren();
  }

  function run() {
    if (session.cursor === requested.length) {
      session.cursor = 0;
      announce("The sequence is ready to repeat. Any remaining subtotals are still saved.");
      paint();
      return;
    }
    const result = session.run(launchCost());
    if (result.state === "withheld") {
      announce("Request withheld. No rows read and no subtotal returned.");
      return;
    }
    if (result.state !== "answered") return;
    const composed = result.answers[2];
    announce(`Sum for ${range(result.left, result.right)} is ${composed.total}. All three methods agree.`);
    for (const edge of composed.path) {
      const item = document.createElement("li");
      const label = range(Math.min(edge.from, edge.to), Math.max(edge.from, edge.to));
      const action = edge.from > edge.to ? "Subtract" : "Add";
      item.textContent = `${action} the subtotal for ${label} · ${edge.value === null ? "read now" : "reused"}`;
      get("route").append(item);
    }
    paint();
  }

  get("run").addEventListener("click", run);
  get("launch-cost").addEventListener("input", paint);
  get("forget").addEventListener("click", () => {
    session.forget();
    announce("Saved subtotals cleared. The next request must read its rows again.");
    paint();
  });
  get("replace").addEventListener("click", () => {
    session.replace();
    announce("Row 2 changed. Earlier subtotals were cleared and the sequence restarted.");
    paint();
  });
  get("access").addEventListener("click", () => {
    if (session.allowed) {
      session.revoke();
      announce("Access revoked. Saved subtotals were cleared.");
    } else {
      session.allowed = true;
      announce("Access granted. The next request uses the current source.");
    }
    paint();
  });
  get("reset").addEventListener("click", () => {
    session = new Session();
    get("launch-cost").value = 0;
    announce("Start with the first request to save a subtotal.");
    paint();
  });
  get("controls").disabled = false;
  paint();
}

if (typeof module !== "undefined") module.exports = {Session};
if (typeof document !== "undefined") start(document);
