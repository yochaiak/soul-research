"""Assemble the self-contained lab from reviewed local inputs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'demo'
STUDIES = ROOT / 'studies'
TRANSFER = STUDIES / 'transfer'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(data):
    return json.dumps(data, separators=(',', ':'), sort_keys=True, allow_nan=False)


def verify_research_inputs(revision, root):
    # Frozen names carry a project prefix even when a checkout is renamed.
    prefix = 'soul-research/'
    for name, digest in revision.items():
        if not name.startswith(prefix):
            continue
        path = root / name.removeprefix(prefix)
        if (not path.is_relative_to(root) or path.resolve() != path
                or not path.is_file() or sha(path) != digest):
            raise ValueError('Registered input changed: ' + name)


def build(wasm, output):
    native = json.loads((TRANSFER / 'formal-01' / 'summary.json').read_text())
    frozen = json.loads((TRANSFER / 'freeze-01' / 'freeze.json').read_text())['revision']
    budget = json.loads((STUDIES / 'budget' / 'formal' / 'summary.json').read_text())
    if not native['summary']['pass'] or native['revision'] != frozen:
        raise ValueError('Primary qualification or freeze mismatch')
    verify_research_inputs(frozen, ROOT)
    if sha(wasm) != 'eb4e064bab53b4ad26c4e6d415eb7379393f8d7ac9f288d71c84e4b328a027b7':
        raise ValueError('Supply the path-remapped distribution module. A replacement needs separate validation.')
    identities = {'wasm':sha(wasm),'protocol':sha(TRANSFER / 'protocol.md'),
                  **{k:sha(DEMO / (f+'.js')) for k,f in [('verifier','verifier'),('generator','environment'),('session','session')]}}
    summary = dict(primary=native['summary']['primary'], challenges=native['summary']['challenges'],
                   seconds=round(native['wall_ns']/1e9,3),budget=budget['summary']['all'])
    # The later audit has its own draw and stays separate from live scores.
    audit = STUDIES / 'learning'
    followup = audit / 'formal/summary.json'
    reviewed = audit / 'retrospective/results.json'
    if (sha(followup) != '7cfb8540a5627e384120540aaa319eb40aa7a51c1b3d94d07bb13d6beae35d4a' or
            sha(reviewed) != 'a4746d375592be692d969a77e98ff47648cba3cccf4c59d222ce96a4568caf66'):
        raise ValueError('Learning audit differs from the reviewed outcomes')
    results = json.loads(followup.read_text())['results']
    summary['learning'] = {env:results[env]['all']['totals'] for env in ('matched','shift')}
    summary['pair_first'] = json.loads(reviewed.read_text())['matched']['32']['totals']['ordinary_pair_first']
    archive = json.loads((ROOT/'research/cycle9_generalization/challenge/audit-results.json').read_text())
    if archive['verified_statuses'] != 2160 or not archive['memory_replay_exact']:
        raise ValueError('Cycle 9 evidence mismatch')
    summary['cycle9']={key:{field:values[field] for field in ('counts','by_category','lifetime','peak_retained_python_bytes')}
                       for key,values in archive['methods'].items()}
    values = {'WASM':base64.b64encode(wasm.read_bytes()).decode('ascii'),
              'REVISION':compact(identities),'SUMMARY':compact(summary)}
    for key, file in [('CSS','styles.css'),('ENV','environment.js'),('VERIFIER','verifier.js'),
                      ('SESSION','session.js'),('ORDER','order.js'),('VIEW','view.js')]:
        text = (DEMO / file).read_text(encoding='utf-8')
        if '</script' in text.lower() or '</style' in text.lower() and key=='CSS':
            raise ValueError(file+' contains a closing tag')
        values[key] = text
    page = (DEMO / 'index.html').read_text(encoding='utf-8')
    for key, text in values.items():
        marker = '%%'+key+'%%'
        if page.count(marker)!=1:
            raise ValueError(marker)
        page = page.replace(marker,text)
    output.write_bytes(page.encode('utf-8'))
    print(output.name, output.stat().st_size, sha(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wasm', type=Path, default=ROOT / 'artifacts/soul_wasm.wasm')
    parser.add_argument('--out', type=Path, default=ROOT / 'soul-demo.html')
    args = parser.parse_args()
    build(args.wasm,args.out)
