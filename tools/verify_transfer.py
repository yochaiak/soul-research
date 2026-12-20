"""Recompute synthetic evidence and statistics from a private native transfer receipt."""
import json
import hashlib
import math
import sys
from pathlib import Path
from random import Random
from panel_math import check, challenge, exhaustive, export, history_masks, prepare, reference, score

DIRECTIONS = ('A>B','B>A')
CHALLENGES = ('reliable','reversed','unrelated','ambiguous','invisible')


def schedule(mode):
    primary = [[b,d,i,'primary'] for b in range(1,3) for d in DIRECTIONS
               for i in range(64 if mode == 'formal' else 3)]
    return primary+[[0,d,i,k] for k in CHALLENGES for d in DIRECTIONS
                    for i in range(4 if mode == 'formal' else 2)]


def audit_case(c, seen=None, duplicates=None):
    batch, direction, idx, kind = c['id']
    check(c['committed_ns'] < c['drawn_ns'] < c['sealed_ns'], 'events out of order')
    groups, used, rejects, d = prepare(c['history_seed'], direction, idx)
    check(rejects == c['history_rejects'], 'history redraws')
    masks = [row[-1] for row in history_masks(groups)]
    m, r, u = masks
    check(masks == [(1<<k)|2 for k in (d,5-d,4)], 'source families')
    packets = [export(x) for x in masks]
    check(c['exports']==packets and c['active']==[packets[0],packets[2],packets[0]],
          'noncanonical summary')
    target,xs,redraw = challenge(c['target_seed'],d,kind,used)
    if seen is not None:
        for j, table in enumerate([h for group in groups for h in group]+[target]):
            key=hashlib.sha256(table.encode()).hexdigest()
            location=[c['id'],j]
            if key in seen:
                duplicates.append([seen[key],location])
            seen[key]=location
    check(c['target_rejects']==redraw, 'target redraws')
    obs = [(x,int(target[x])) for x in xs]
    check(c['observations']==[list(pair) for pair in obs] and len(set(xs))==64,'observation order')
    cache = {}
    def solve(*masks):
        if masks not in cache:
            cache[masks] = list(reference(obs,masks))
        return cache[masks]
    minimum=next(ans for deg in range(8) if (ans:=solve((2<<deg)-2))[0])
    expected = dict(donor=solve(m), imported=solve(m), clean_copy=solve(m), unrelated=solve(u),
                    cold=solve(254), original=solve(r), restored=solve(r), replaced=solve(u),
                    reimported=solve(m), conflict=solve(m,r), public_families=solve(6,10),
                    same_profile=solve(m), minimum_degree=minimum, learned_bound=solve((2<<d)-2),
                    learned_profile=solve(m))
    check(c['predictions']==expected,
          'independent status/rank mismatch at '+str(c['id'])+' '+
          ','.join(k for k,v in expected.items() if c['predictions'].get(k)!=v))
    scores={k:score(v[1],target,xs) for k,v in expected.items()}
    for k in ('donor','clean_copy','reimported'):
        check(expected[k]==expected['imported'], 'transfer fidelity')
    check(scores['original']==scores['restored'] and scores['replaced']==scores['unrelated'],
          'recovery')
    if kind=='ambiguous':
        check(len(expected['conflict'][0])==2 and scores['conflict'][3]>0, 'ambiguous control')
    return scores


def paired(cases, control):
    diff=[c['scores']['imported'][0]-c['scores'][control][0] for c in cases]
    w,l=diff.count(1),diff.count(-1)
    n=len(diff)
    p=sum(math.comb(w+l,k) for k in range(w,w+l+1)) / (1 << (w+l))
    rng=Random(88391)
    means=sorted(sum(rng.choices(diff,k=n))/n for _ in range(10000))
    return dict(wins=w,losses=l,ties=n-w-l,gain=(w-l)/n,
                percentile95=[means[249],means[9749]],one_sided_exact=p,
                passed=w>l and p<=.05/12)


def summary(cases,mode):
    check([c['id'] for c in cases] == schedule(mode), 'incomplete or reordered schedule')
    check(len({c[k] for c in cases for k in ('history_seed','target_seed')}) == 2*len(cases),
          'repeated draw seed')
    def counts(cases):
        return {k:[sum(col) for col in zip(*(c['scores'][k] for c in cases))]
                for k in cases[0]['scores']}
    primary=[c for c in cases if c['id'][3]=='primary']
    by_group = {}
    passed=True
    for b in (1,2):
        for d in DIRECTIONS:
            trials=[c for c in primary if c['id'][:2]==[b,d]]
            comparisons={k:paired(trials,k) for k in ('original','cold','unrelated')}
            by_group[str(b)+d]=dict(totals=counts(trials),pairs=comparisons)
            passed &= all(pair['passed'] if mode=='formal' else pair['wins']>pair['losses']
                          for pair in comparisons.values())
    return {'pass':passed,'columns':['solved','correct','wrong','withheld'],
            'primary':counts(primary),'by_batch_direction':by_group,
            'challenges':{k:counts([c for c in cases if c['id'][3]==k]) for k in CHALLENGES}}


def verify(path):
    report=json.loads(Path(path).read_text())
    check(report['version']=='transfer-receipt/1', 'receipt type')
    check(report['small_cases']==exhaustive(),'qualification counts')
    if 'explicit_disagreements' in report:
        check(report['malformed']==10 and report['explicit_disagreements']==16 and
              report['disjoint_histories']==12 and report['forced_duplicate']==1,'smoke checks')
    else:
        check(report['mode']=='development' and report['malformed']==8,'early check')
    cases=report['cases']
    seen, duplicates = {}, []
    for c in cases:
        check(c['scores']==audit_case(c,seen,duplicates),'score mismatch')
    check(report.get('cross_trial_repeats',[])==duplicates,'repeat count')
    mode=report.get('replayed_mode',report['mode'])
    check(mode in ('formal','development'),'mode')
    result=summary(cases,mode)
    check(report['summary']==result,'summary mismatch')
    print('Verified native receipt',mode,len(cases),'cases. Criteria met:',result['pass'])


if __name__=='__main__':
    verify(sys.argv[1])
