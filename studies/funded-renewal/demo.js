(() => {
  const fixture = globalThis.renewalFixture;
  const initial = fixture.initial_reserve;
  const loss = fixture.issue_loss;
  const credit = fixture.confirmed_credit;
  const units = ticks => String(ticks / fixture.ticks_per_unit).replace('-', '−');
  const element = id => document.getElementById(id);
  const reserve = element('reserve');
  const bar = element('reserve-bar');
  const floor = element('floor');
  const counter = element('step-count');
  const eventCopy = element('event');
  const previous = element('previous');
  const next = element('next');
  const reset = element('reset');
  let step = 0;

  function replay() {
    let balance = initial;
    const pairs = new Map();
    for (const event of fixture.sample.slice(0, step)) {
      const state = pairs.get(event.pair);
      if (event.action === 'issue' && state === undefined && balance >= loss) {
        balance -= loss;
        pairs.set(event.pair, 'Awaiting evidence');
      } else if (event.action === 'confirm' && state === 'Awaiting evidence') {
        balance += credit;
        pairs.set(event.pair, 'Credited');
      } else if (event.action === 'revoke' && state === 'Awaiting evidence') {
        pairs.set(event.pair, 'Written off');
      }
    }
    return { balance, pairs };
  }

  function render() {
    const { balance, pairs } = replay();
    reserve.textContent = units(balance);
    bar.value = balance;
    bar.setAttribute('aria-valuetext', units(balance) + ' modeled units');
    floor.textContent = units(balance - initial);
    counter.textContent = 'Step ' + step + ' of ' + fixture.sample.length;
    eventCopy.textContent = step === 0
      ? 'Start with 16.5 units, enough to cover two adverse outcomes.'
      : fixture.sample[step - 1].description;
    for (const pair of ['A', 'B', 'C']) {
      element('pair-' + pair).textContent = pairs.get(pair) ?? 'Not issued';
    }
    next.disabled = step === fixture.sample.length;
    previous.disabled = step === 0;
    reset.disabled = step === 0;
  }

  next.addEventListener('click', () => {
    step += 1;
    render();
    if (next.disabled) previous.focus();
  });
  previous.addEventListener('click', () => {
    step -= 1;
    render();
    if (previous.disabled) next.focus();
  });
  reset.addEventListener('click', () => {
    step = 0;
    render();
    next.focus();
  });
  render();
})();
