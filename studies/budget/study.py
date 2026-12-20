"""The independent 32-setting extension. Never modifies the primary study."""
from pathlib import Path
import sys, json, secrets, time, resource
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'tools'))
from panel import Worker, digest, inventory, ENGINE, dump, note
from panel_math import check, prepare, export, history_masks, measured, challenge, ordinary, reference, score
from verify_transfer import paired, DIRECTIONS
BINARY = ENGINE/'target/release/soul'


def freeze():
    meta = json.loads((HERE.parent/'transfer/freeze-01/freeze.json').read_text())
    check(meta['revision']==inventory(BINARY),'primary inventory changed')
    return dict(primary=meta,script=digest(HERE/'study.py'),protocol=digest(HERE/'protocol.md'))


def evaluate(c, seen, repeats):
    b,d,i=c['id']
    groups,used,rejects,degree=prepare(c['h'],d,i)
    masks=[m[-1] for m in history_masks(groups[:2])]
    check(c['packets']==[export(m) for m in masks], 'transfer')
    truth,xs,rejected=challenge(c['t'],degree,'primary',used)
    for j,t in enumerate([h for g in groups for h in g]+[truth]):
        if t in seen:
            repeats.append([seen[t],c['id'],j])
        seen[t]=[c['id'],j]
    check(c['rejected']==rejects+rejected and c['commit_ns']<c['draw_ns']<c['sealed_ns'],'draw')
    rows=xs[:32]
    obs=[[x,int(truth[x])] for x in rows]
    check(c['obs']==obs,'contact order')
    p=list(reference(obs,masks[:1]))
    expected=dict(donor=p,imported=p,same_profile=p,original=list(reference(obs,masks[1:])),
                  cold=list(reference(obs,[254])),public=list(reference(obs,[6,10])))
    check(c['predictions']==expected,'prediction or rank')
    return {k:score(v[1],truth,rows) for k,v in expected.items()}


def trial(ident,dev,journal,seen,repeats):
    def seed(k):
        return 'secondary-dev'+dump(ident)+k if dev else secrets.token_hex(16)
    b,d,i=ident
    h=seed('h')
    (groups,used,rejects,degree),prep=measured(prepare,h,d,i)
    masks=history_masks(groups[:2])
    workers={k:Worker(BINARY) for k in ('A','B','cold')}
    a,r,cold=[workers[k] for k in (d[0],d[-1],'cold')]
    try:
        packets=[w.learn(g,m) for w,g,m in zip((a,r),groups,masks)]
        r.send('import '+packets[0])
        record=dict(id=ident,h=h,packets=packets,commit_ns=time.monotonic_ns())
        note(journal,record)
        t=seed('t')
        draw_ns=time.monotonic_ns()
        (truth,xs,rejected),gen=measured(challenge,t,degree,'primary',used)
        obs=[[x,int(truth[x])] for x in xs[:32]]
        pred=dict(donor=a.predict(obs),imported=r.predict(obs),cold=cold.predict(obs))
        r.send('reset')
        r.send('restore')
        pred['original']=r.predict(obs)
        native={k:w.close() for k,w in workers.items()}
        same,sp=measured(ordinary,obs,[masks[0][-1]])
        adaptive,ap=measured(ordinary,obs,[6,10])
        pred.update(same_profile=list(same),public=list(adaptive))
        note(journal,dict(id=ident,obs=obs,predictions=pred))
        record.update(predictions=pred,obs=obs,t=t,rejected=rejects+rejected,draw_ns=draw_ns,
                      sealed_ns=time.monotonic_ns(),costs=dict(native=native,prep=prep,generator=gen,
                                                              same=sp,adaptive=ap))
        scores,timing=measured(evaluate,record,seen,repeats)
        record['costs']['grade']=timing
        record['scores']=scores
        return record
    finally:
        for w in workers.values():
            if w.p.returncode is None:
                w.p.kill()
                w.p.wait()


def schedule(dev):
    return [[b,d,i] for b in (1,2) for d in DIRECTIONS for i in range(4 if dev else 64)]


def grade(cases,dev):
    check([c['id'] for c in cases]==schedule(dev),'incomplete')
    check(len(set(c[k] for c in cases for k in ('h','t')))==2*len(cases),'seed')
    def totals(data):
        return {k:[sum(v) for v in zip(*(c['scores'][k] for c in data))]
                for k in cases[0]['scores']}
    tests={}
    for b in (1,2):
        for d in DIRECTIONS:
            items=[c for c in cases if c['id'][:2]==[b,d]]
            test=paired(items,'public')
            test['passed']=test['wins']>test['losses'] and test['one_sided_exact']<=.05/4
            tests[str(b)+d]=test
    return dict(all=totals(cases),pairs=totals(cases[::2]),triples=totals(cases[1::2]),
                tests=tests,passed=all(t['passed'] for t in tests.values()) if not dev else None)


def main(mode):
    now=time.monotonic_ns()
    cpu=time.process_time_ns()
    f=HERE/'registration.json'
    if mode=='freeze':
        check(json.loads((HERE/'dev/summary.json').read_text())['size']==16,'development incomplete')
        with f.open('x') as out:
            note(out,freeze())
        return
    check(mode in ('verify','dev','formal'),'mode')
    dev=mode=='dev'
    if not dev:
        check(json.loads(f.read_text())==freeze(),'registration mismatch')
    root=HERE/('dev' if dev else 'formal')
    seen,repeats={},[]
    if mode=='verify':
        cases=[json.loads(line) for line in (root/'trials.jsonl').read_text().splitlines()]
        for c in cases:
            check(c['scores']==evaluate(c,seen,repeats),'scores')
        result=json.loads((root/'summary.json').read_text())
        check(result['summary']==grade(cases,False) and result['repeats']==repeats and
              result['manifest']==digest(f),'aggregate')
        print('Secondary independently verified',len(cases))
        return
    root.mkdir()
    cases=[]
    with (root/'journal.jsonl').open('x') as journal, (root/'trials.jsonl').open('x') as out:
        note(journal,freeze())
        for ident in schedule(dev):
            c=trial(ident,dev,journal,seen,repeats)
            note(out,c)
            cases.append(c)
    if not dev:
        check(json.loads(f.read_text())==freeze(),'drift')
    result=dict(summary=grade(cases,dev),size=len(cases),repeats=repeats,
                manifest=digest(f) if not dev else None,wall_ns=time.monotonic_ns()-now,
                cpu_ns=time.process_time_ns()-cpu,
                child_cpu_ns=round(sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])*1e9),
                rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(dump(result))


if __name__=='__main__':
    main(sys.argv[1])
