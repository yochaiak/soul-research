import {openLegacyWasm} from './legacy.mjs';

const sha256 = 'eb4e064bab53b4ad26c4e6d415eb7379393f8d7ac9f288d71c84e4b328a027b7';
const element = id => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const controls = element('controls');

function shown(result) {
  return result.status === 'known' ? String(result.value) : 'Withheld';
}

async function loadRelease() {
  const response = await fetch('../../artifacts/soul_wasm.wasm');
  if (!response.ok) throw new Error('The stable module could not be loaded.');
  const bytes = await response.arrayBuffer();
  const actual = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const hex = Array.from(actual, byte => byte.toString(16).padStart(2, '0')).join('');
  if (hex !== sha256) throw new Error('The module did not match the stable release checksum.');
  return openLegacyWasm(bytes);
}

function activate(makeLearner) {
  let a, b, wire;
  const render = () => {
    for (const [name, learner] of [['a', a], ['b', b]]) {
      text(`${name}-zero`, shown(learner.predict(0)));
      text(`${name}-one`, shown(learner.predict(1)));
    }
  };
  const reset = () => {
    a = makeLearner();
    b = makeLearner();
    wire = undefined;
    text('b-profile', 'None');
    element('profile').hidden = true;
    element('observe').disabled = false;
    element('contradict').disabled = true;
    element('transfer').disabled = true;
    text('status', 'Stable module verified. Both learners are ready.');
    render();
  };
  const command = (id, action) => element(id).addEventListener('click', () => {
    try {
      action();
      render();
    } catch (error) {
      text('status', error.message);
    }
  });
  command('observe', () => {
    if (a.observe(0, 1).status !== 'ok') throw new Error('The Engine refused the observation.');
    element('observe').disabled = true;
    element('contradict').disabled = false;
    text('status', 'A accepted row 0 = 1. B still withholds its prediction.');
  });
  command('contradict', () => {
    if (a.observe(0, 0).status !== 'refused') throw new Error('Unexpected response to the duplicate.');
    text('status', 'The duplicate was refused. A still reports row 0 = 1.');
  });
  command('train', () => {
    const donor = makeLearner();
    for (let lesson = 0; lesson < 9; lesson++) {
      if (donor.learn(0xaaaaaaaa, 0xaaaaaaaa, 0xaaaaaaaa, 0xaaaaaaaa).status !== 'ok') {
        throw new Error('The donor refused a fixture lesson.');
      }
    }
    const profile = donor.profile();
    if (profile.status !== 'ok') throw new Error('The donor profile is unavailable.');
    wire = profile.wire;
    text('wire', wire);
    element('profile').hidden = false;
    element('transfer').disabled = false;
    text('status', 'Nine lessons produced a four-byte interaction profile.');
  });
  command('transfer', () => {
    if (b.load(wire, 0).status !== 'ok') throw new Error('B refused the donor profile.');
    text('b-profile', wire);
    element('transfer').disabled = true;
    text('status', 'B loaded the profile. Both displayed predictions are still withheld.');
  });
  command('reset', reset);
  reset();
  controls.disabled = false;
}

try {
  activate(await loadRelease());
} catch (error) {
  text('status', error.message);
}
