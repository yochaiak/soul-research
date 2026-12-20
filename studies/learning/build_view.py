"""Static, offline trial explorer. Use verified native outcomes, never fabricated interpolation."""
import json
from pathlib import Path
from independent import orders, regrade

HERE = Path(__file__).resolve().parent
records = []
for line in (HERE/'formal/trials.jsonl').read_text().splitlines():
    case = json.loads(line)
    regrade(case)
    case['orders'] = [orders(t).bit_length()-1 for t in case['sources'][0]]
    if case['i']!=len(records):
        raise ValueError('trial order')
    records.append(case)
if len(records)!=256:
    raise ValueError('trial count')
payload = json.dumps(records, separators=(',',':')).replace('<',r'\u003c')
(HERE/'explore.html').write_text((HERE/'view.html.in').read_text().replace('@@RECORDS@@',payload))
