"use strict";

const run = document.getElementById("run");
const status = document.getElementById("status");
const select = document.getElementById("calibration");
const controls = document.getElementById("controls");

function readFixture(exports) {
  const length = exports.fixture_word_count();
  if (length !== 846 || exports.fixture_word(0) !== 4) throw new Error("Unexpected fixture shape");
  let offset = 1;
  function integer() {
    let result = 0n;
    for (let i = 0; i < 4; i++) result |= BigInt(exports.fixture_word(offset++) >>> 0) << BigInt(32 * i);
    return BigInt.asIntN(128, result);
  }
  function pair() { return [integer(), integer()]; }
  function matrix() { return [integer(), integer(), integer(), integer()]; }
  const source = pair();
  for (let i = 0; i < 4; i++) matrix();
  const surfaces = [];
  for (let i = 0; i < 2; i++) {
    const transform = matrix();
    matrix();
    const target = pair();
    const outputs = [];
    const held = [];
    const proposals = [];
    for (let j = 0; j < 4; j++) {
      proposals.push(matrix());
      outputs.push(pair());
      held.push(Array.from({length: 7}, pair));
    }
    surfaces.push({transform, target, outputs, held, proposals, mimic: pair()});
  }
  if (offset !== 809 || exports.fixture_word(length) >>> 0 !== 0xffffffff) throw new Error("Unexpected fixture framing");
  return {length, source, surfaces};
}

function fraction([n, d]) { return d === 1n ? String(n) : `${n}/${d}`; }

function evaluate([a, b, c, d], [x, y]) {
  const n = a * x + b * y, denominator = c * x + d * y;
  if (!denominator) throw new Error("Undefined held point");
  let i = n, j = denominator;
  while (j) [i, j] = [j, i % j];
  if (denominator / i < 0n) i = -i;
  return [n / i, denominator / i];
}

function show({source, surfaces}) {
  const selected = Number(select.value);
  const {transform, target, outputs, mimic, held, proposals} = surfaces[selected];
  const [a, b, , d] = transform;
  const coordinates = document.getElementById("coordinates");
  coordinates.replaceChildren();
  for (const [label, value] of [["Donor query", fraction(source)], ["Affine map", `(${a}x + ${b}) / ${d}`], ["Transported query", fraction(target)]]) {
    const title = document.createElement("dt");
    const description = document.createElement("dd");
    title.textContent = label;
    description.textContent = value;
    coordinates.append(title, description);
  }
  const tbody = document.getElementById("outputs");
  tbody.replaceChildren();
  outputs.forEach((value, index) => {
    const row = tbody.insertRow();
    row.insertCell().textContent = String.fromCharCode(65 + index);
    row.insertCell().textContent = fraction(value);
  });
  const control = document.getElementById("control");
  const next = [target[0] + target[1], target[1]];
  control.textContent = selected === 0 ?
    `The open-set control agrees with operation A at the chosen query. One step later the mimic gives ${fraction(mimic)} and the mapped donor gives ${fraction(evaluate(proposals[0], next))} by exact evaluation of its coefficients.` :
    `Seven independent held outputs for operation A are ${held[0].map(fraction).join(", ")}.`;
}

let result;
run.addEventListener("click", async () => {
  run.disabled = true;
  status.textContent = "Running the fixture…";
  controls.hidden = true;
  try {
    const response = await fetch("calibrated-roster-example.wasm", {cache: "no-store"});
    if (!response.ok) throw new Error("Missing WebAssembly fixture");
    const {instance} = await WebAssembly.instantiate(await response.arrayBuffer());
    result = readFixture(instance.exports);
    show(result);
    controls.hidden = false;
    status.textContent = `${result.length} exact fixture words checked.`;
  } catch (error) {
    status.textContent = `The fixture could not run. ${error.message}`;
  } finally { run.disabled = false; }
});
select.addEventListener("change", () => { if (result) show(result); });
