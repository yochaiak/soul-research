"""Private prospective audit of accumulation, originally run on Python 3.14."""
import json
import resource
import secrets
import sys
import time
from collections import Counter
from pathlib import Path
from random import Random
from comparators import scan, strong

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'soul-research/tools'))
from panel_math import (check, make_panel, coefficients, signature, challenge, measured,
                        history_masks, ordinary, score)
from panel import Worker, digest, inventory, note, ENGINE

NATIVE = ENGINE / 'target/release/soul'
FREEZE = HERE / 'registration.json'


def identity():
    original = json.loads((ROOT / 'soul-research/studies/budget/registration.json').read_text())
    check(original['primary']['revision'] == inventory(NATIVE), 'original engine or dependencies differ')
    files = ['protocol.md', 'study.py', 'comparators.py', 'independent.py', 'check_comparators.py']
    return dict(original=original['primary'], files={n:digest(HERE/n) for n in files},
                python=sys.version, trials=256)


def generate(seed):
    rng = Random(seed)
    degrees = [rng.choice([2, 3]) for _ in range(3)]

    def lesson(d):
        if rng.randrange(4) == 0:
            return make_panel(rng, d)
        bias, linear = rng.randrange(2), rng.randrange(1,128)
        return ''.join(str(bias ^ ((x & linear).bit_count() % 2)) for x in range(128))

    groups = [[lesson(d) for _ in range(9)] for d in degrees]
    used = {}
    for group in groups:
        for table in group:
            t = coefficients(table)
            used.setdefault(signature(t), []).append(t)
    return degrees, groups, used


def train(w, group):
    # Learn sees only light values in standard order. Record the actual intermediate masks.
    replies = w.batch(['learn '+table for table in group])
    masks = [int(r.split()[-1]) for r in replies]
    check(replies == [f'ok {i+1} {v}' for i,v in enumerate(masks)], 'learn receipt')
    packet = w.send('export', bytes([1,7,9,masks[-1]]).hex())
    return masks, packet


def environment(seed, degree, used):
    truth, xs, rejects = challenge(seed,degree,'primary',used)
    return truth, [[x,int(truth[x])] for x in xs[:32]], rejects


def predict(workers, obs, masks, learned, oracle):
    a,b,_,c,cold = workers
    pred = {name:w.predict(obs) for name,w in zip(('donor','imported','distractor','cold'),(a,b,c,cold))}
    b.send('reset')
    b.send('restore')
    pred['own'] = b.predict(obs)
    status = {k:v[1] for k,v in pred.items()}
    ranks = {k:v[0] for k,v in pred.items()}
    timers = {}
    def fit(key, prior):
        (ranks[key],status[key]), timers[key] = measured(ordinary,obs,prior)
    donor = masks[0]
    own = masks[1][-1]
    fit('first', donor[:1])
    fit('third', donor[2:3])
    fit('learned', [learned])
    fit('public', [6,10])
    fit('fallback', donor[-1:] if donor[-1] != 2 else [6,10])
    fit('invert', [own ^ 12] if own != 2 else [6,10])
    fit('pair_first',[6])
    if not ranks['pair_first']:
        initial = timers['pair_first']
        fit('pair_first',[10])
        timers['pair_first'] = [u+v for u,v in zip(initial,timers['pair_first'])]
    alternatives, timers['support_and_map'] = measured(strong,obs)
    status.update(alternatives)
    # This separately labeled information ceiling is the only call told the target family.
    fit('oracle',[oracle])
    for data in (status,ranks):
        check(data['imported']==data['donor']==data['learned'], 'readout or transfer mismatch')
    check(all(len(s)==128 and set(s)<=set('01?') for s in status.values()),'invalid decisions')
    return status, ranks, timers


def trial(i, journal, dev, previous=None):
    def fresh(key):
        if previous is not None:
            return previous['history'] if key=='history' else previous['tests'][key]['seed']
        return 'smoke/'+str(i)+'/'+key if dev else secrets.token_hex(16)
    history = fresh('history')
    (degrees, groups, used), prep = measured(generate,history)
    expected, verification = measured(history_masks,groups)
    learned, scan_cost = measured(scan, groups[0])
    check(learned==expected[0], 'restricted scan')
    workers = []
    try:
        for _ in range(5):
            workers.append(Worker(NATIVE))
        a,b,src,c,cold = workers
        trained = [train(w,g) for w,g in zip(workers,groups)]
        masks = [t[0] for t in trained]
        packets = [t[1] for t in trained]
        check(masks==expected,'incorrect source mask')
        b.send('import '+packets[0])
        c.send('import '+packets[2])
        case = dict(i=i,history=history,degrees=degrees,sources=groups,prefix=masks,
                    packets=packets,commit=time.monotonic_ns())
        note(journal,{'before_draw':case})
        tests = {}
        for kind,degree in [('matched', degrees[0]), ('shift',5-degrees[0])]:
            if kind=='shift':
                for w in (a,b,c,cold):
                    w.send('reset')
                b.send('import '+packets[0])
                c.send('import '+packets[2])
            seed = fresh(kind)
            draw = time.monotonic_ns()
            (truth,obs,rejected),generation = measured(environment,seed,degree,used)
            status,ranks,timers = predict(workers,obs,masks,learned[-1],2|(1<<degree))
            seal = time.monotonic_ns()
            note(journal,dict(i=i,kind=kind,obs=obs,status=status,ranks=ranks,seal=seal))
            grades,grading = measured(lambda:{k:score(v,truth,[x for x,y in obs]) for k,v in status.items()})
            tests[kind] = dict(seed=seed,truth=truth,obs=obs,rejected=rejected,
                               status=status,ranks=ranks,scores=grades,draw=draw,seal=seal,
                               costs=dict(generation=generation,grading=grading,**timers))
        case.update(tests=tests,costs=dict(prep=prep,verify_sources=verification,scan=scan_cost,
                    workers=[w.close() for w in workers]))
        return case
    finally:
        for w in workers:
            if w.p.returncode is None:
                w.p.kill()
                w.p.wait()


def summary(cases):
    def totals(items):
        rows = [test['scores'] for test in items]
        if not rows:
            return {'n':0}
        return dict(n=len(rows), totals={k:[sum(v) for v in zip(*(r[k] for r in rows))] for k in rows[0]},
                    vs_imported={k:dict(wins=sum(r['imported'][0]>r[k][0] for r in rows),
                                       ties=sum(r['imported'][0]==r[k][0] for r in rows),
                                       losses=sum(r['imported'][0]<r[k][0] for r in rows)) for k in rows[0]})
    profiles = {}
    for k in (1,3,9):
        profiles[k] = sum(c['prefix'][0][k-1]!=2 for c in cases)
    def reveal(c):
        return next((i+1 for i,m in enumerate(c['prefix'][0]) if m!=2), 0)

    def strata(env):
        groups = dict(all=totals([c['tests'][env] for c in cases]))
        for f in ['batch','target_order','same_context','reveal']:
            strata = {}
            for c in cases:
                d = c['degrees'][0]
                key = dict(batch=1+c['i']//128, target_order=d if env=='matched' else 5-d,
                           same_context=int(d==c['degrees'][1]),reveal=reveal(c))[f]
                strata.setdefault(key, []).append(c['tests'][env])
            groups[f] = {k:totals(v) for k,v in strata.items()}
        return groups

    def add_times(rows):
        return {k:[sum(x) for x in zip(*(r[k] for r in rows))] for k in rows[0]}

    def worker(i):
        rows = [c['costs']['workers'][i] for c in cases]
        return dict(cpu_ns=sum(r['cpu_ns'] for r in rows),peak_rss_bytes=max(r['peak_rss_bytes'] for r in rows),
                    calls=sum(r['calls'] for r in rows),
                    roundtrip_ns={k:sum(r['ns'][k] for r in rows) for k in rows[0]['ns']})
    repeated = Counter(s for c in cases for g in c['sources'] for s in g)
    target_counts = Counter(t['truth'] for c in cases for t in c['tests'].values())
    n = len(cases)
    return dict(n=n, informative=profiles, matched=strata('matched'), shift=strata('shift'),
                extra_identical_sources=sum(repeated.values())-len(repeated),
                extra_identical_targets=sum(target_counts.values())-len(target_counts),
                rejected_targets=sum(len(t['rejected']) for c in cases for t in c['tests'].values()),
                workers={k:worker(i) for i,k in enumerate(['A','B','source_C','C','cold'])},
                source_ns=add_times([{k:v for k,v in c['costs'].items() if k!='workers'} for c in cases]),
                decisions_ns=add_times([t['costs'] for c in cases for t in c['tests'].values()]),
                native_history_labels=3*n*9*128,native_target_contacts=5*2*n*32,
                independent_scan_labels=n*9*64,logical_packet_bytes=2*n*4,import_bytes=4*n*4)

def replay_identity(case):
    clean = {k:case[k] for k in ('i','history','degrees','sources','prefix','packets')}
    clean['tests'] = {k:{n:v for n,v in t.items() if n not in ('draw','seal','costs')}
                      for k,t in case['tests'].items()}
    clean['io'] = [r['io'] for r in case['costs']['workers']]
    return clean


def main(mode):
    check(mode in ('dev','freeze','formal','replay','check'),'mode')
    if mode=='freeze':
        check(json.loads((HERE/'dev/summary.json').read_text())['results']['n']==12,'development')
        with FREEZE.open('x') as out:
            note(out, identity())
        return
    dev = mode=='dev'
    if not dev:
        check(json.loads(FREEZE.read_text())==identity(),'frozen inventory changed')
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    formal = HERE/'formal'
    saved = []
    if mode in ('check','replay'):
        saved = [json.loads(line) for line in (formal/'trials.jsonl').read_text().splitlines()]
        recorded = json.loads((formal/'summary.json').read_text())
        check(recorded['freeze']==digest(FREEZE),'registration')
        check(len(saved)==256 and recorded['results']==json.loads(json.dumps(summary(saved))),'aggregate')
        journal = [json.loads(line) for line in (formal/'journal.jsonl').read_text().splitlines()]
        check(len(journal)==3*256,'journal length')
        for i,c in enumerate(saved):
            check(c['i']==i and journal[3*i]['before_draw']=={k:v for k,v in c.items()
                  if k not in ('tests','costs')},'commitment')
            previous = c['commit']
            for j,kind in enumerate(('matched','shift'),1):
                t = c['tests'][kind]
                check(previous<t['draw']<t['seal'],'draw timing')
                previous = t['seal']
                check(journal[3*i+j]==dict(i=i,kind=kind,obs=t['obs'],status=t['status'],
                                             ranks=t['ranks'],seal=t['seal']),'sealed predictions')
        if mode=='check':
            print('Verified inventory, journal, timings and aggregates')
            return
    dest = HERE/mode
    dest.mkdir()
    cases = []
    with (dest/'journal.jsonl').open('x') as journal, (dest/'trials.jsonl').open('x') as log:
        for i in range(12 if dev else 256):
            c = trial(i,journal,dev,saved[i] if saved else None)
            note(log,c)
            cases.append(c)
            if saved:
                check(replay_identity(c)==replay_identity(saved[i]),'native replay divergence')
    check(len({s for c in cases for s in (c['history'], c['tests']['matched']['seed'],
                 c['tests']['shift']['seed'])})==3*len(cases),'reused seed')
    result = summary(cases)
    if not dev:
        check(json.loads(FREEZE.read_text())==identity(),'inventory drift')
    total = dict(results=result,freeze=None if dev else digest(FREEZE),
                 wall_ns=time.perf_counter_ns()-start,evaluator_ns=time.process_time_ns()-cpu,
                 child_cpu_ns=round(1e9*(resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                          resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)),
                 peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (dest/'summary.json').open('x') as f:
        json.dump(total,f,indent=2)
        f.write('\n')
    print(mode,'completed',result['n'],'in',total['wall_ns']/1e9,'s')


if __name__=='__main__':
    main(sys.argv[1])
