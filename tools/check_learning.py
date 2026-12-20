"""Offline distribution check for the recorded follow-up. No sampling or fitting changes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parents[1] / 'studies/learning'
registration = base / 'registration.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if digest(registration) != '7e7a08d42534f80b50f077c16afb0d3d4921268f6b3151ef079797023969e7b5':
    raise SystemExit('Registration mismatch')
for name, expected in json.loads(registration.read_text())['files'].items():
    if digest(base / name) != expected:
        raise SystemExit('Changed input '+name)
for run in ('formal','replay'):
    subprocess.run([sys.executable,'-B','independent.py',run+'/trials.jsonl'],cwd=base,check=True)
    totals = json.loads((base/run/'summary.json').read_text())
    if totals['freeze'] != digest(registration):
        raise SystemExit('Wrong study')
    cases = [json.loads(s) for s in (base/run/'trials.jsonl').read_text().splitlines()]
    if [c['i'] for c in cases]!=list(range(256)):
        raise SystemExit('Incomplete trial list')
    for arm in ('matched','shift'):
        for key,row in totals['results'][arm]['all']['totals'].items():
            scores = [c['tests'][arm]['scores'][key] for c in cases]
            if [sum(a) for a in zip(*scores)] != row:
                raise SystemExit('Score disagreement '+arm+'/'+key)
    if run=='formal':
        recorded=cases
    else:
        for a,b in zip(recorded,cases):
            for key in ('sources','prefix','packets','degrees'):
                if a[key]!=b[key]:
                    raise SystemExit('Replayed history differs')
            for arm in ('matched','shift'):
                for key in ('truth','obs','status','ranks','scores'):
                    if a['tests'][arm][key]!=b['tests'][arm][key]:
                        raise SystemExit('Replayed outcome differs')
with tempfile.TemporaryDirectory() as folder:
    dest=Path(folder)
    for name in ('independent.py','view.html.in','build_view.py','formal/trials.jsonl'):
        (dest/name).parent.mkdir(exist_ok=True)
        (dest/name).write_bytes((base/name).read_bytes())
    subprocess.run([sys.executable,'-B','build_view.py'],cwd=dest,check=True)
    if digest(dest/'explore.html') != digest(base/'explore.html'):
        raise SystemExit('Replay differs from source')
print('Verified recorded learning audit, aggregates, replay and embedded data.')
