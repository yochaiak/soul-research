"""Condense deterministic counters and raw paired timings for distribution."""
import json
from pathlib import Path
from statistics import median
import sys


ALTERNATIVES=('direct-grid','direct-specialized','direct-known-queries','frequency','frequency-backoff','myopic','portfolio')


def summarize(source):
    receipt={key:value for key,value in source.items() if key!='panels'}
    panels={}
    for name,arms in source['panels'].items():
        prior=[]
        for arm in arms.values():
            phase_rows=arm['rows'][0]['phases']
            assert all(r['phases']==phase_rows for r in arm['rows']) or arm is arms.get('myopic') or arm is arms.get('portfolio')
            for row in arm['rows']:
                completed=sum(r[0]+r[2] for r in row['phases'])
                calls=sum(r[3] for r in row['phases'])
                assert completed==432 and calls==28*completed
        previous=min((m for m in ALTERNATIVES if m in arms),key=lambda m:arms[m]['coldMedianMs'])
        reference=arms[previous]['rows']
        for route,arm in arms.items():
            savings=[1-trial['exclusiveColdNs']/old['exclusiveColdNs']
                     for trial,old in zip(arm['rows'],reference,strict=True)]
            prior.append((route,dict(
                warmNs=[r['warmNs'] for r in arm['rows']],
                exclusiveColdNs=[r['exclusiveColdNs'] for r in arm['rows']],
                accepted=[sum(p[0] for p in r['phases']) for r in arm['rows']],
                attempts=[sum(p[1] for p in r['phases']) for r in arm['rows']],
                pairedColdSavingPct=round(100*median(savings),3),wins=sum(z>0 for z in savings),
            )))
        panels[name]=dict(strongestPreviousCold=previous,arms=dict(prior))
    receipt['panels']=panels
    return receipt


if __name__=='__main__':
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_text())),separators=(',',':')))
