'use strict';

// Verified distributions before the first hub read. States run from
// (-1,-1,-1,-1) to (+1,+1,+1,+1), with the hub first.
const populations = {
  retained: [
    ['91/729', '361/5832', '361/5832', '83/1458', '361/5832', '83/1458', '83/1458', '109/5832',
      '13/324', '23/648', '23/648', '1/12', '23/648', '1/12', '1/12', '67/648'],
    ['67/648', '1/12', '1/12', '23/648', '1/12', '23/648', '23/648', '13/324',
      '109/5832', '83/1458', '83/1458', '361/5832', '83/1458', '361/5832', '361/5832', '91/729'],
  ],
  swapped: Array.from({length: 2}, () => [
    '1331/11664', '847/11664', '847/11664', '539/11664', '847/11664', '539/11664', '539/11664', '343/11664',
    '343/11664', '539/11664', '539/11664', '847/11664', '539/11664', '847/11664', '847/11664', '1331/11664',
  ]),
};

const spinBits = [8, 4, 2, 1];
const groupDenominator = 11664n;

function gcd(first, second) {
  let a = first < 0n ? -first : first;
  let b = second;
  while (b !== 0n) {
    [a, b] = [b, a % b];
  }
  return a;
}

function fractionDisplay(numerator, denominator) {
  const common = gcd(numerator, denominator);
  const reducedNumerator = numerator / common;
  const reducedDenominator = denominator / common;
  return reducedDenominator === 1n ? String(reducedNumerator) : `${reducedNumerator}/${reducedDenominator}`;
}

function decimal(numerator, denominator) {
  return Number(numerator) / Number(denominator);
}

function thermalRefresh(stateWeights, selectedBits) {
  const refreshed = new Array(16).fill(0n);
  for (let state = 0; state < stateWeights.length; state++) {
    const hub = state & 8 ? 1 : -1;
    const leafSum = [4, 2, 1].reduce((sum, bit) => sum + (state & bit ? 1 : -1), 0);
    for (const bit of selectedBits) {
      // The positive-spin probability is 1, 3, 6 or 8 ninths for local
      // fields -3, -1, 1 or 3. Each supplied spin is selected equally.
      const field = bit === 8 ? leafSum : hub;
      const ninths = [1n, 3n, 6n, 8n][(field + 3) / 2];
      refreshed[state | bit] += stateWeights[state] * ninths;
      refreshed[state & ~bit] += stateWeights[state] * (9n - ninths);
    }
  }
  return refreshed;
}

function hubNumerator(stateWeights) {
  return stateWeights.reduce((sum, weight, state) => sum + (state & 8 ? weight : -weight), 0n);
}

function evaluateSpinMemory(condition, refreshCount) {
  if (!Object.hasOwn(populations, condition) || !Number.isInteger(refreshCount) || refreshCount < 0 || refreshCount > 32) {
    throw new RangeError('Invalid spin model control');
  }
  let weights = populations[condition].map(group => group.map(value => {
    const [numerator, denominator] = value.split('/').map(BigInt);
    if (groupDenominator % denominator !== 0n) throw new Error('Incompatible spin fixture denominator');
    return numerator * (groupDenominator / denominator);
  }));
  weights = weights.map(group => thermalRefresh(group, [8]));
  let denominator = groupDenominator * 9n;
  for (let step = 0; step < refreshCount; step++) {
    weights = weights.map(group => thermalRefresh(group, spinBits));
    denominator *= 36n;
  }
  const [minus, plus] = weights.map(group => {
    if (group.reduce((sum, weight) => sum + weight, 0n) !== denominator) throw new Error('Invalid spin probability mass');
    return hubNumerator(group);
  });
  const contrast = plus - minus;
  const magnitude = contrast < 0n ? -contrast : contrast;
  return {
    minus: fractionDisplay(minus, denominator),
    plus: fractionDisplay(plus, denominator),
    contrast: fractionDisplay(contrast, denominator),
    minusDecimal: decimal(minus, denominator),
    plusDecimal: decimal(plus, denominator),
    contrastDecimal: decimal(contrast, denominator),
    balancedAccuracy: decimal(2n * denominator + magnitude, 4n * denominator),
  };
}

if (typeof module === 'object' && module.exports) module.exports = {evaluateSpinMemory};

if (typeof document !== 'undefined') {
  const get = id => document.getElementById(id);
  const refreshes = get('refreshes');
  const controls = get('condition-controls');
  const minusSign = value => value.replace(/^-/, '−');
  const displayDecimal = value => minusSign(value.toFixed(6));

  function render() {
    const condition = controls.querySelector(':checked').value;
    const value = evaluateSpinMemory(condition, Number(refreshes.value));
    get('step-label').textContent = refreshes.value;
    get('minus-exact').textContent = minusSign(value.minus);
    get('plus-exact').textContent = minusSign(value.plus);
    get('minus-decimal').textContent = displayDecimal(value.minusDecimal);
    get('plus-decimal').textContent = displayDecimal(value.plusDecimal);
    get('difference').textContent = displayDecimal(value.contrastDecimal);
    get('accuracy').textContent = `${(100 * value.balancedAccuracy).toFixed(2)}%`;
    const message = condition === 'swapped' ? 'The matched swap erases the hub signal in this model.'
      : Number(refreshes.value) === 0 ? 'The driven state contains a small hub signal.'
        : 'A finite number of refreshes leaves a residual hub signal.';
    const reading = get('reading');
    if (reading.textContent !== message) reading.textContent = message;
  }

  render();
  controls.disabled = false;
  refreshes.disabled = false;
  controls.addEventListener('change', render);
  refreshes.addEventListener('input', render);
}
