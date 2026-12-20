"""Check exported local browser receipts without running JavaScript or the Engine."""
from datetime import datetime
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from panel_math import coefficients, equivalent, signature, ordinary, check, score

ROOT = Path(__file__).resolve().parents[1]
FREEZE = ROOT/'studies/transfer/freeze-01/freeze.json'
CANDIDATE_WASM = 'eb4e064bab53b4ad26c4e6d415eb7379393f8d7ac9f288d71c84e4b328a027b7'
WASM_PATH = 'soul-engine/target/wasm32-unknown-unknown/release/soul_wasm.wasm'
KINDS = ('match','reverse','unrelated','ambiguous','invisible')
STEPS = ('removed','replacement','conflict','restored')
SOURCE_FILES = {'verifier':'demo/verifier.js','protocol':'studies/transfer/protocol.md',
                'session':'demo/session.js','generator':'demo/environment.js'}


def unique(pairs):
    obj = {}
    for k,v in pairs:
        check(k not in obj, 'duplicate JSON key '+k)
        obj[k]=v
    return obj


def compact(value):
    # Commitment inputs contain ASCII strings, booleans, small integers and
    # insertion-ordered objects with non-index keys. No floating point times.
    return json.dumps(value, separators=(',',':'), ensure_ascii=False, allow_nan=False)


def binding(values):
    return hashlib.sha256(compact(values).encode('utf-8')).hexdigest()


def integer(x, stop):
    return type(x) is int and 0 <= x < stop


def stamp(s):
    check(isinstance(s,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z',s), 'UTC time')
    return datetime.strptime(s,'%Y-%m-%dT%H:%M:%S.%fZ')


def validate_terms(t,d):
    check(type(t) in (list,tuple) and t and all(integer(x,128) for x in t),
          'invalid monomial index')
    check(len(t)==len(set(t)), 'repeated monomial')
    check({x.bit_count() for x in t if x}=={1,d}, 'term family')


def check_tables(data, obs):
    histories=data['histories']
    check(type(histories) is list and len(histories)==3, 'three sources required')
    seen={}
    def duplicate(terms):
        bucket=seen.setdefault(signature(terms),[])
        if any(equivalent(terms,other) for other in bucket):
            return True
        bucket.append(terms)
        return False
    profiles=[]
    for group,d in zip(histories,(2,3,4)):
        check(type(group) is list and len(group)==9, 'nine histories per source')
        mask=0
        for table in group:
            check(type(table) is str,'history bits')
            terms=coefficients(table)
            validate_terms(terms,d)
            check(not duplicate(terms),'duplicate or relabeled history')
            for t in terms:
                if t:
                    mask |= 1 << t.bit_count()
        profiles.append(int.from_bytes(bytes((1,7,9,mask)),'big'))
    f=data['from']
    packets=[profiles[f],profiles[2],profiles[1-f]]
    check(compact(data['profiles'])==compact(profiles),'history profile')
    check(compact(data['packets'])==compact(packets),'role packets')
    kind=data['kind']
    d=4 if kind=='unrelated' else 3-f if kind=='reverse' else 2+f
    a=data['answer']
    check(type(a) is dict and set(a)=={'truth','terms','flip','rejected'},'answer schema')
    t=a['terms']
    validate_terms(t,d)
    check(type(a['rejected']) is list,'rejected draws')
    for v in a['rejected']:
        check(type(v) is list and all(integer(x,128) for x in v),'rejected terms')
        degree=max((x.bit_count() for x in v),default=0)
        check(degree in (2,3,4),'rejected family')
        validate_terms(v,degree)
        check(duplicate(v),'unexplained rejected draw')
    check(not duplicate(t),'target or relabel repeated')
    if kind=='ambiguous':
        higher=[term for term in t if term.bit_count()>1]
        check(len(higher)==1 and higher[0]&64 and all(x<64 for x,y in obs),
              'ambiguous panel must hide the seventh switch')
    flip=a['flip']
    if kind=='invisible':
        check(integer(flip,128) and flip not in {x for x,y in obs},'shift must be unobserved')
    else:
        check(flip is None,'undeclared shift')
    truth=''.join(str((sum((x&term)==term for term in t)+int(x==flip))%2)
                  for x in range(128))
    check(a['truth']==truth,'answer differs from reconstructed truth')
    check(all(int(truth[x])==y for x,y in obs),'incorrect measured light')
    return truth, [p&255 for p in packets]


def validate_costs(data):
    def duration(v):
        return type(v) in (float,int) and math.isfinite(v) and v>=0
    t=data['times']
    for key in ('generateMs','inspectMs','setupMs','handoffMs','drawMs','predictionAuditMs',
                'gradeMs','openToGradeMs'):
        check(duration(t[key]),'invalid duration '+key)
    check(type(t['train']) is list and len(t['train'])==3 and all(map(duration,t['train'])),
          'training durations')
    for ref,key in (('arms','inference'),('controls','controlMs')):
        check(all(duration(t[key][k]) for k in data[ref]),'missing method timings')
    mem=data['memory']
    check(type(mem['instanceBytes']) is int and mem['instanceBytes']>0 and
          type(mem['linearBytes']) is list and len(mem['linearBytes'])==6 and
          all(type(v) is int and v>=mem['instanceBytes'] and v%65536==0
              for v in mem['linearBytes']),'instance memory')
    check(type(data['postChecks']) is list,'post-check list')
    for item in data['postChecks']:
        check(item['name'] in STEPS and item['observations']==data['budget']
              and duration(item['ms']),'post-reveal replay fields')


def verify(data, wasm):
    check(type(data) is dict and data['schema']=='transfer-receipt/1' and
          data['mode']=='browser','expected browser transfer-receipt/1')
    f,k,b=data['from'],data['kind'],data['budget']
    check(integer(f,2) and k in KINDS and type(b) is int and b in (32,64),'direction, kind or budget')
    check(data['wasm']==data['revision']['wasm']==wasm,'unrecognized Wasm revision')
    for field,source in SOURCE_FILES.items():
        if field in data['revision']:
            expected=hashlib.sha256((ROOT/source).read_bytes()).hexdigest()
            check(data['revision'][field]==expected,'source hash mismatch for '+field)
    check(stamp(data['selectedAt'])<=stamp(data['sealedAt']),'seal precedes selection')
    commit=binding([wasm,data['histories'],data['profiles'],data['packets'],f,k,b,data['selectedAt']])
    check(data['commit']==commit,'profile commitment')
    obs=data['obs']
    check(type(obs) is list and len(obs)==b and
          all(type(p) is list and len(p)==2 and integer(p[0],128) and integer(p[1],2) for p in obs)
          and len({p[0] for p in obs})==b,'invalid observation budget or repeated row')
    check(data['digest']==binding([commit,obs,data['arms'],data['controls']]),'prediction digest')
    truth,(good,wrong,own)=check_tables(data,obs)
    cache={}
    def fit(*masks):
        if masks not in cache:
            ranks,labels=ordinary(obs,masks)
            cache[masks]={'ranks':ranks,'labels':labels}
        return cache[masks]
    expected=dict(donor=fit(good),imported=fit(good),wrong=fit(wrong),cold=fit(254),
                  original=fit(own),removed=fit(own),replacement=fit(wrong),
                  conflict=fit(good,own),restored=fit(good))
    degree=next(candidate for d in range(8) if (candidate:=fit((2<<d)-2))['ranks'])
    controls=dict(adaptive=fit(6,10),interpolation=fit(good),learned=fit(good),degree=degree)
    hidden=[x for x in range(128) if x not in {p[0] for p in obs}]
    check(compact(data['hidden'])==compact(hidden),'hidden complement')
    names=set(expected)|set(controls)
    check(set(data['scores'])==names,'score list')
    for group,ref in [('arms',expected),('controls',controls)]:
        check(type(data[group]) is dict and set(data[group])==set(ref),'missing or extra '+group)
        for method,expected_value in ref.items():
            actual=data[group][method]
            check(compact(actual)==compact(expected_value),'labels or rank for '+method)
            solved,correct,error,unknown=score(actual['labels'],truth,[p[0] for p in obs])
            item=dict(solved=bool(solved),correct=correct,wrong=error,unknown=unknown)
            check(compact(data['scores'][method])==compact(item),'incorrect score '+method)
    validate_costs(data)
    return dict(budget=b,kind=k,direction='B→A' if f else 'A→B',
                imported=data['scores']['imported'],adaptive=data['scores']['adaptive'])


def load(path):
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique,
                      parse_constant=lambda x:check(False,'nonfinite number'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt',type=Path,nargs='+')
    parser.add_argument('--wasm',type=Path,help='independently trusted build file instead of candidate hash')
    args=parser.parse_args()
    wasm=(hashlib.sha256(args.wasm.read_bytes()).hexdigest() if args.wasm else
          CANDIDATE_WASM)
    count=0
    for path in args.receipt:
        doc=load(path)
        records=doc if type(doc) is list else [doc]
        check(len(records)>0,'empty receipt list')
        for i,data in enumerate(records):
            try:
                result=verify(data,wasm)
            except (TypeError,ValueError,KeyError,IndexError,OverflowError) as exc:
                raise ValueError(f'{path.name} record {i+1}: {exc}') from exc
            count+=1
            print(compact(result))
    print(f'Checked {count} browser record(s). Agreement does not authenticate a session or its timing.')


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RecursionError) as exc:
        print('Rejected:',str(exc),file=sys.stderr)
        sys.exit(1)
