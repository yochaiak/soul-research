'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const delivery = element('delivery');
const fee = element('fee');
const controls = element('controls');

function gcd(a, b) {
  return b === 0 ? a : gcd(b, a % b);
}

function fraction(numerator, denominator = 12) {
  const divisor = gcd(numerator, denominator);
  return denominator === divisor
    ? String(numerator / divisor)
    : `${numerator / divisor}/${denominator / divisor}`;
}

function render() {
  const biased = delivery.value === 'dependent';
  const units = Number(fee.value);
  const paidFee = units * 12;
  const pendingReport = biased ? 1 : 3;
  const endedReport = 6;
  const missing = 12 - pendingReport - endedReport;
  const missingReturn = 4 - pendingReport;
  const waitAfterMissing = missingReturn * 15;
  const maintainAfterMissing = missing * 4 + missingReturn * 4;
  const retainAfterMissing = maintainAfterMissing < waitAfterMissing;
  const afterInspect = pendingReport * 8 + Math.min(waitAfterMissing, maintainAfterMissing);
  const withInspection = afterInspect + paidFee;
  const cold = 4 * 15;
  const blind = 12 * 4 + 4 * 4;
  const saved = Math.min(cold, blind) - withInspection;

  text('fee-value', units);
  text('cold', fraction(cold));
  text('blind', fraction(blind));
  text('checked', fraction(withInspection));
  text('missing-posterior', fraction(missingReturn, missing));
  text('missing-action', retainAfterMissing ? 'Maintain' : 'Wait for query');
  text('delivery-note', biased
    ? 'A report arrives for one quarter of pending requests and three quarters of ended requests. Silence now favors a pending request.'
    : 'A report arrives for three quarters of both pending and ended requests. Silence leaves the prior probability unchanged.');
  text('decision', saved > 0
    ? `Check the queue. It saves ${fraction(saved)} of a work unit on average.`
    : saved === 0
      ? 'Checking and waiting for the query have the same expected cost.'
      : 'Wait for the query. Checking the queue costs more than it saves.');
}

controls.addEventListener('input', render);
render();
controls.disabled = false;
