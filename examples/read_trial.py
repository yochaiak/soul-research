"""Print one one-based trial from the recorded follow-up. No new data."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('trial', type=int, help='Trial number, 1 through 256')
index = parser.parse_args().trial
if not 1 <= index <= 256:
    parser.error('Choose a trial from 1 to 256.')
path = Path(__file__).resolve().parents[1] / 'studies/learning/formal/trials.jsonl'
with path.open() as stream:
    row = json.loads(next(line for i, line in enumerate(stream,1) if i==index))
if row['i']+1 != index:
    raise SystemExit('Archive order changed.')
print('Trial', index, '· packet', row['packets'][0], '· 32 observations')
print('Condition  | completed | correct | wrong | withheld')
for key in ('matched','shift'):
    done,right,wrong,unknown = row['tests'][key]['scores']['imported']
    print(f'{key:10} | {str(bool(done)):9} | {right:7} | {wrong:5} | {unknown:8}')
