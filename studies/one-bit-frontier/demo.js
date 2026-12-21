(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const model = (...args) => globalThis.OneBitStudy.frontier(...args);
  const chart = get('chart');
  const controls = get('controls');
  const formatPercent = x => `${(x * 100).toFixed(2)}%`;
  const show = (id, text) => { get(id).textContent = text; };

  function renderChart(selected, settings) {
    const { width, height } = chart.getBoundingClientRect();
    if (!width || !height) return;
    const pixelRatio = window.devicePixelRatio || 1;
    chart.width = Math.round(width * pixelRatio);
    chart.height = Math.round(height * pixelRatio);
    const ctx = chart.getContext('2d');
    if (!ctx) return;
    ctx.scale(pixelRatio, pixelRatio);
    const left = 43, right = width - 17, top = 19, bottom = height - 41;
    const max = Math.ceil((Math.max(selected.ceiling, selected.required) + 0.015) * 20) / 20;
    const x = rate => left + rate * 2 * (right - left);
    const y = confidence => bottom - (confidence - 0.5) * (bottom - top) / (max - 0.5);
    ctx.font = '11px system-ui, sans-serif';
    ctx.fillStyle = '#4b615a';
    ctx.strokeStyle = '#c8d5c7';
    for (let tick = 0; tick <= 3; tick += 1) {
      const probability = 0.5 + tick * (max - 0.5) / 3;
      const line = y(probability);
      ctx.beginPath(); ctx.moveTo(left, line); ctx.lineTo(right, line); ctx.stroke();
      ctx.textAlign = 'right'; ctx.fillText(`${Math.round(probability * 100)}%`, left - 6, line + 4);
    }
    ctx.textAlign = 'center';
    for (const rate of [0, 0.25, 0.5]) ctx.fillText(`${rate * 100}%`, x(rate), bottom + 15);
    ctx.fillText('Probability the bit is active', (left + right) / 2, bottom + 34);
    ctx.strokeStyle = '#96512e'; ctx.setLineDash([5, 4]);
    ctx.beginPath(); ctx.moveTo(left, y(selected.required)); ctx.lineTo(right, y(selected.required)); ctx.stroke();
    ctx.strokeStyle = '#17574b'; ctx.setLineDash([]); ctx.lineWidth = 2.5; ctx.beginPath();
    for (let tick = 0; tick <= 80; tick += 1) {
      const point = model(settings.hazard, tick / 80, settings.gain, settings.loss);
      if (tick === 0) ctx.moveTo(x(point.active), y(point.correct));
      else ctx.lineTo(x(point.active), y(point.correct));
    }
    ctx.stroke();
    if (selected.active > 0) {
      ctx.fillStyle = '#17574b'; ctx.beginPath();
      ctx.arc(x(selected.active), y(selected.correct), 4.5, 0, 2 * Math.PI); ctx.fill();
    }
  }

  function update() {
    const [n, d] = get('hazard').value.split('/').map(Number);
    const [gain, loss] = get('payoff').value.split(',').map(Number);
    const activation = Number(get('entry').value) / 64;
    const hazard = n / d;
    const selected = model(hazard, activation, gain, loss);
    show('entry-value', formatPercent(activation));
    show('active', formatPercent(selected.active));
    show('reliable', selected.active ? formatPercent(selected.correct) : 'No active decisions');
    const amount = Math.abs(selected.value).toFixed(5);
    show('value', `${Number(amount) ? (selected.value < 0 ? '−' : '+') : ''}${amount} per contact`);
    show('ceiling', formatPercent(selected.ceiling));
    show('required', formatPercent(selected.required));
    let decision = 'Abstain at this setting. The active bit does not justify the cost.';
    if (selected.value > 1e-12) decision = 'Act when the bit is active. The modeled value is positive.';
    else if (selected.ceiling <= selected.required) decision = `Abstain. The stationary limit is ${selected.ceiling < selected.required ? 'below' : 'at'} the required ${formatPercent(selected.required)}.`;
    else if (!selected.active) decision = 'The bit never activates at this setting.';
    show('policy-summary', decision);
    renderChart(selected, {hazard, gain, loss});
  }

  controls.addEventListener('input', update);
  controls.disabled = false;
  new ResizeObserver(update).observe(chart);
  update();
})();
