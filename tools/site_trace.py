"""Build the homepage figure from trial 131. No source or target is sampled."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
trial=json.loads((ROOT/'studies/learning/formal/trials.jsonl').read_text().splitlines()[130])
if trial['i']!=130 or trial['packets'][0]!='01070906':
    raise SystemExit('Unexpected record')
data={}
for name,env in trial['tests'].items():
    obs={x for x,y in env['obs']}
    cells=''.join('o' if i in obs else 'u' if y=='?' else 'c' if y==env['truth'][i] else 'w'
                  for i,y in enumerate(env['status']['imported']))
    if [cells.count(k) for k in 'ocwu'] != [32]+env['scores']['imported'][1:]:
        raise SystemExit('Score mismatch')
    data[name]=cells
source='const witness='+json.dumps(data,separators=(',',':'))+';\n'+(ROOT/'site/controls.js').read_text()
out=ROOT/'site/trace.js'
if '--check' in sys.argv:
    if source!=out.read_text():
        raise SystemExit('Home trace is stale')
else:
    out.write_text(source)
