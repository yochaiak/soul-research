// SPDX-License-Identifier: AGPL-3.0-only
"use strict";

// Masses are in 1/1024 units (a prior in sixteenths times a likelihood in sixty-fourths).
const DENOMINATOR = 1024;
const READINGS = 64;
const PRIOR = [14, 1, 1];
const HIT = 8;
const ORDINARY = 19;
const RENEW = 27;

// A changed revision separates the third case before turn two. A first
// inspection without a lookup leaves the first two cases indistinguishable.
function best(masses) {
  const [warm, stale, changing] = masses;
  const total = warm + stale + changing;
  const beginOrdinary = total * ORDINARY + changing * ORDINARY
    + Math.min((warm + stale) * ORDINARY, warm * HIT + stale * RENEW);
  const beginWithLookup = (warm + stale) * (2 * HIT)
    + stale * (RENEW - HIT) + changing * (RENEW + ORDINARY);
  return beginWithLookup < beginOrdinary
    ? {cost: beginWithLookup, first: "Try the catalog."}
    : {cost: beginOrdinary, first: "Inspect directly."};
}

function evaluate(detection, falseAlarm, fee) {
  if (![detection, falseAlarm].every(count => Number.isInteger(count) && count >= 0 && count <= READINGS)
      || !Number.isInteger(fee) || fee < 0 || fee > 16) {
    throw new RangeError("Choose admitted counts and a warning fee in sixteenths.");
  }
  const baseMass = PRIOR.map(count => count * READINGS);
  const likelihoods = [falseAlarm, falseAlarm, detection];
  const alertMass = PRIOR.map((count, index) => count * likelihoods[index]);
  const quietMass = baseMass.map((mass, index) => mass - alertMass[index]);
  const alert = best(alertMass);
  const quiet = best(quietMass);
  return {
    fixed: baseMass[0] * 2 * HIT + baseMass[1] * (RENEW + HIT) + baseMass[2] * 2 * RENEW,
    baseline: best(baseMass).cost,
    cue: alert.cost + quiet.cost + fee * (DENOMINATOR / 16),
    alert: alertMass.some(Boolean) ? alert.first : "This outcome has zero probability.",
    quiet: quietMass.some(Boolean) ? quiet.first : "This outcome has zero probability.",
  };
}

function fraction(value, denominator) {
  let a = Math.abs(value);
  let b = denominator;
  while (b !== 0) [a, b] = [b, a % b];
  return denominator === a ? String(value / a) : `${value / a}/${denominator / a}`;
}

function start(document) {
  const get = id => document.getElementById(id);
  const set = (id, value) => { get(id).textContent = value; };
  const fields = ["detection", "false-alarm", "fee"];

  function render() {
    const [detection, falseAlarm, fee] = fields.map(id => Number(get(id).value));
    set("detection-value", `${detection} of ${READINGS}`);
    set("false-alarm-value", `${falseAlarm} of ${READINGS}`);
    set("fee-value", `${fraction(fee, 16)} unit${fee === 16 ? "" : "s"}`);
    const result = evaluate(detection, falseAlarm, fee);
    for (const metric of ["fixed", "baseline", "cue"]) {
      set(`${metric}-cost`, fraction(result[metric], DENOMINATOR));
      set(`${metric}-decimal`, (result[metric] / DENOMINATOR).toFixed(3));
    }
    const difference = result.cue - result.baseline;
    const amount = fraction(Math.abs(difference), DENOMINATOR);
    const verdict = difference === 0 ? "The two optimal schedules tie after paying for the warning."
      : `The warning costs ${amount} ${difference < 0 ? "less" : "more"} than proceeding without it.`;
    set("verdict", verdict);
    set("alert-route", `Warning received. ${result.alert}`);
    set("quiet-route", `No warning. ${result.quiet}`);
  }

  function apply(detection, falseAlarm, fee) {
    get("detection").value = detection;
    get("false-alarm").value = falseAlarm;
    if (fee !== undefined) get("fee").value = fee;
    render();
  }

  for (const id of fields) get(id).addEventListener("input", render);
  get("perfect").addEventListener("click", () => apply(64, 0));
  get("reset").addEventListener("click", () => apply(48, 1, 4));
  get("controls").disabled = false;
  render();
}

if (typeof document !== "undefined") start(document);
if (typeof module !== "undefined") module.exports = {evaluate, fraction};
