'use strict';

const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');
const maintain = element('maintain');
const rebuild = element('rebuild');
const commits = element('commits');
const returns = element('returns');

function worstRatio(upkeep, replacement, cutoff) {
  return [upkeep * cutoff + replacement, Math.min(upkeep * (cutoff + 1), replacement)];
}

function bestCutoff(upkeep, replacement) {
  const lower = Math.max(0, Math.floor(replacement / upkeep) - 1);
  const upper = Math.max(0, Math.ceil(replacement / upkeep) - 1);
  const [a, b] = worstRatio(upkeep, replacement, lower);
  const [c, d] = worstRatio(upkeep, replacement, upper);
  return a * d <= b * c ? lower : upper;
}

function gcd(a, b) {
  return b === 0 ? a : gcd(b, a % b);
}

function render() {
  const upkeep = Number(maintain.value);
  const replacement = Number(rebuild.value);
  const elapsed = Number(commits.value);
  const limit = bestCutoff(upkeep, replacement);
  const paid = Math.min(elapsed, limit) * upkeep;
  const returned = returns.checked;
  const [upper, lower] = worstRatio(upkeep, replacement, limit);
  const divisor = gcd(upper, lower);
  const ratio = `${upper / divisor}/${lower / divisor}`;
  text('maintain-number', upkeep);
  text('rebuild-number', replacement);
  text('commit-number', elapsed);
  text('cutoff', limit);
  text('cold', returned ? replacement : 0);
  text('retained', paid + (returned && elapsed > limit ? replacement : 0));
  text('oracle', returned ? Math.min(elapsed * upkeep, replacement) : 0);
  const action = elapsed > limit
    ? `The cutoff pays ${paid} for updates, then rebuilds.`
    : `The cutoff pays ${paid} for updates and the subtotal is current.`;
  text('consequence', returned
    ? `${action} Its worst-case ratio for a guaranteed return is ${ratio}.`
    : paid > 0
      ? `The cutoff spent ${paid} before the query disappeared. Advance knowledge would have cost zero, so the cost ratio has no finite bound.`
      : 'No query arrived. Both policies spent zero work on this history.');
}

controls.addEventListener('input', render);
element('reset').addEventListener('click', () => {
  maintain.value = maintain.defaultValue;
  rebuild.value = rebuild.defaultValue;
  commits.value = commits.defaultValue;
  returns.checked = returns.defaultChecked;
  render();
});
render();
controls.disabled = false;
