"""Private prospective native panel. Standard library only."""
import argparse
import hashlib
import json
import os
import platform
import resource
import secrets
import subprocess
import sys
import time
import traceback
from pathlib import Path
from panel_math import (check, challenge, conventional, exhaustive, export, history_masks,
                        measured, prepare, coefficients, signature, equivalent,
                        draw, reference, Random)
from verify_transfer import audit_case, summary, schedule

BASE = Path(__file__).resolve().parents[1]
STORE = BASE / 'studies/transfer'
ENGINE = BASE.parent / 'soul-engine'


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(binary):
    files = list((BASE/'tools').glob('panel*.py')) + [BASE/'tools/verify_transfer.py',
             STORE/'protocol.md', ENGINE/'Cargo.toml', ENGINE/'Cargo.lock', binary]
    for folder in ('core','cli','wasm'):
        files.extend((ENGINE/folder/'src').rglob('*.rs'))
        files.append(ENGINE/folder/'Cargo.toml')
    wasm = ENGINE/'target/wasm32-unknown-unknown/release/soul_wasm.wasm'
    if wasm.is_file():
        files.append(wasm)
    return {str(p.relative_to(BASE.parent)): digest(p) for p in sorted(set(files))}


def note(f, value):
    f.write(dump(value)+'\n')
    f.flush()


class Worker:
    def __init__(self, binary):
        start = time.perf_counter_ns()
        self.p = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  cwd='/', env={}, text=True)
        self.timing = {'launch': time.perf_counter_ns()-start}
        self.io = hashlib.sha256()
        self.calls = 0

    def send(self, cmd, expect='ok'):
        result = self.batch([cmd])[0]
        if expect is not None:
            check(result == expect, f"{cmd[:25]} -> {result[:80]}, expected {expect}")
        return result

    def batch(self, lines):
        start = time.perf_counter_ns()
        text = ''.join(line+'\n' for line in lines)
        self.p.stdin.write(text)
        self.p.stdin.flush()
        responses = [self.p.stdout.readline() for _ in lines]
        elapsed = time.perf_counter_ns()-start
        label = lines[0].split()[0]
        self.timing[label] = self.timing.get(label, 0) + elapsed
        self.calls += len(lines)
        for line,response in zip(lines, responses):
            self.io.update((line+'\n'+response).encode())
            check(response.endswith('\n'), 'unexpected process exit')
        return [r[:-1] for r in responses]

    def learn(self, tables, masks):
        replies = self.batch(['learn '+table for table in tables])
        check(replies == [f'ok {i+1} {mask}' for i,mask in enumerate(masks)], f'learn {replies}')
        return self.send('export', export(masks[-1]))

    def predict(self, obs):
        replies = self.batch([f'observe {x} {y}' for x,y in obs])
        check(replies == ['ok']*len(obs), 'observation')
        ranks, status = self.send('predict', None).split()
        return [[] if ranks == '-' else list(map(int, ranks.split(','))), status]

    def close(self):
        self.p.stdin.close()
        pid, status, usage = os.wait4(self.p.pid, 0)
        self.p.returncode = os.waitstatus_to_exitcode(status)
        self.p.stdout.close()
        check(status == 0, 'worker exit')
        return dict(pid=pid, calls=self.calls, io=self.io.hexdigest(), ns=self.timing,
                    cpu_ns=round(1e9*(usage.ru_utime+usage.ru_stime)),
                    peak_rss_bytes=usage.ru_maxrss * (1 if sys.platform=='darwin' else 1024))


def run_trial(binary, ident, mode, journal, seen, duplicates, replay=None):
    batch, direction, index, kind = ident
    def seed(phase):
        if replay:
            return replay[phase]
        if mode == 'formal':
            return secrets.token_hex(16)
        return 'dev42/' + dump(ident) + '/' + phase
    start = time.monotonic_ns()
    history_seed = seed('history_seed')
    (groups, used, rejects, degree), prep = measured(prepare, history_seed, direction, index)
    masks, acquisition = measured(history_masks, groups)
    names = ['A','B','source_C','C','cold','copy']
    workers = {}
    try:
        for name in names:
            workers[name] = Worker(binary)
        a, b, src, c, cold, copy = workers.values()
        if direction == 'B>A':
            a,b = b,a
        donor, orig, wrong = [w.learn(h, seq) for w,h,seq in zip((a,b,src),groups,masks)]
        b.send('import '+donor)
        c.send('import '+wrong)
        copy.send('import '+donor)
        committed = time.monotonic_ns()
        pre = dict(id=ident, history_seed=history_seed, exports=[donor,orig,wrong],
                   history_rejects=rejects, active=[donor,wrong,donor], committed_ns=committed)
        note(journal, {'commit':pre})
        target_seed = seed('target_seed')
        drawn = time.monotonic_ns()
        (truth,xs,redraw), generation = measured(challenge, target_seed,degree,kind,used)
        obs = [(x,int(truth[x])) for x in xs]
        results = {}
        for name,w in [('donor',a),('imported',b),('unrelated',c),('cold',cold),('clean_copy',copy)]:
            results[name] = w.predict(obs)
        for name, command in [('restored','restore'), ('replaced','import '+wrong),
                              ('reimported','import '+donor),('conflict','union '+orig),
                              ('original','restore')]:
            b.send('reset')
            b.send(command)
            results[name] = b.predict(obs)
        native = {name:w.close() for name,w in workers.items()}
        controls = conventional(obs,groups[0],masks[0][-1])
        results.update({key:val[0] for key,val in controls.items()})
        note(journal, {'id':ident,'predictions':results, 'observations':obs})
        sealed = time.monotonic_ns()
        case = dict(pre, target_seed=target_seed, target_rejects=redraw, drawn_ns=drawn,
                    sealed_ns=sealed, observations=obs, predictions=results,
                    costs=dict(history=prep, history_checker=acquisition, generator=generation,
                               comparisons={k:v[1] for k,v in controls.items()}, native=native,
                               through_seal_wall_ns=sealed-start))
        case = json.loads(dump(case))
        scores, grade = measured(audit_case,case,seen,duplicates)
        case['scores'] = scores
        case['costs']['independent_grade'] = grade
        return case
    finally:
        for w in workers.values():
            if w.p.returncode is None:
                w.p.kill()
                w.p.wait()


def smoke(binary):
    groups,used,_,_ = prepare('test', 'A>B', 0)
    masks = history_masks(groups)
    w = Worker(binary)
    good = w.learn(groups[0],masks[0])
    size=int(w.send('size',None))
    obs = [(x, int(groups[0][0][x])) for x in range(64)]
    expected = w.predict(obs)
    for bad in ('ff070906','01060906','01070806','01070980','01070907',
                good+'00', 'gg', 'ab'*257, '01070900', '01070901'):
        w.send('reset')
        w.send('import '+bad, 'error')
        w.send('export',good)
        check(w.predict(obs) == expected, 'mutated on malformed import')
    w.send('import '+export(10),'error')
    w.send('observe 127 0','error')
    w.send('reset')
    w.send('import '+export(6))
    w.send('union '+export(10))
    # Pair x0*x1 and triple x0*x1*x2 agree on exactly 112 settings.
    xs = Random(821).sample([x for x in range(128) if (x&3==3)==(x&7==7)],64)
    chosen=[(x,int((x&3==3) ^ bool(x&8))) for x in xs]
    pair, triple = [reference(chosen,[m])[1] for m in (6,10)]
    mismatch = [i for i in range(128) if pair[i]!=triple[i] and '?' not in (pair[i],triple[i])]
    conflict=w.predict(chosen)
    check(mismatch and all(conflict[1][x]=='?' for x in mismatch) and
          tuple(conflict)==reference(chosen,[6,10]),'unresolved alternatives')
    w.close()
    # Exercise duplicate rejection with known permuted coordinates.
    seen, rejected = {}, []
    table = draw(Random(43),2,seen,rejected)
    renamed = ''.join(table[((x<<1)&127) | (x>>6)] for x in range(128))
    terms=coefficients(renamed)
    check(renamed!=table and equivalent(terms,coefficients(table)), 'permutation guard')
    seen={signature(terms):[terms]}
    check(draw(Random(43),2,seen,rejected)!=table and rejected==[table], 'redraw guard')
    # Construct four disjoint histories of each kind. All produce identical bytes.
    for degree in (2,3,4):
        histories,_,_,_=prepare('witness','A>B',degree%2)
        history=histories[0 if degree<4 else 2]
        all_tables=set()
        for toggle in (0,1,2,4):
            changed=[''.join(str(int(y)^int(bool(x&toggle))) for x,y in enumerate(h))
                     for h in history]
            check(not set(changed)&all_tables, 'witness collision')
            all_tables.update(changed)
            seq=history_masks([changed])[0]
            z=Worker(binary)
            check(z.learn(changed,seq)==export(2 | (1<<degree)),'abstract bytes')
            z.close()
    z=Worker(binary)
    for invalid in ('0'*128,'1'*128,'0'*127+'1'):
        z.send('learn '+invalid, 'error')
    z.close()
    return dict(malformed=10, engine_bytes=size, explicit_disagreements=len(mismatch),
                disjoint_histories=12, forced_duplicate=1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['development','formal','replay','freeze'])
    p.add_argument('name')
    p.add_argument('--from-file',type=Path)
    p.add_argument('--binary', type=Path, default=ENGINE/'target/release/soul')
    args=p.parse_args()
    binary = args.binary.resolve()
    check(Path(args.name).name == args.name, 'invalid output name')
    path=STORE/args.name
    path.mkdir(exist_ok=False)
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    try:
        compiler=subprocess.check_output(['rustc','-Vv'],text=True).strip()
        meta = dict(version="transfer-receipt/1", mode=args.mode, compiler=compiler,
                    python=platform.python_version(), platform=platform.platform(),
                    cpu=platform.machine(), threads=1, revision=inventory(binary),
                    utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
        if args.mode=='freeze':
            (path/'freeze.json').write_text(dump(meta)+'\n')
            print(path/'freeze.json')
            return
        replay = None
        if args.mode in ('replay','formal'):
            frozen = json.loads(args.from_file.read_text())
            check(frozen['revision']==meta['revision'], 'revision mismatch')
            if args.mode=='formal':
                check(frozen['mode']=='freeze','freeze required')
                (args.from_file.parent/'consumed').open('x').close()
                meta['freeze']=digest(args.from_file)
            else:
                replay=frozen['cases']
        meta['small_cases'] = exhaustive()
        meta.update(smoke(binary))
        cases, seen, duplicates = [], {}, []
        with (path/'journal.jsonl').open('x') as journal, (path/'trials.jsonl').open('x') as out:
            note(journal,meta)
            ids = schedule(args.mode) if replay is None else [c['id'] for c in replay]
            for i,ident in enumerate(ids):
                case = run_trial(binary,ident,args.mode,journal,seen,duplicates,replay[i] if replay else None)
                if replay:
                    for k in ('exports','observations','predictions','scores'):
                        check(replay[i][k]==case[k], 'replay diverged')
                    for k,v in case['costs']['native'].items():
                        check(replay[i]['costs']['native'][k]['io']==v['io'], 'worker transcript')
                note(out,case)
                cases.append(case)
        report=summary(cases,args.mode if replay is None else frozen['mode'])
        meta['cross_trial_repeats']=duplicates
        check(meta['revision']==inventory(binary), 'changed during run')
        usage=resource.getrusage(resource.RUSAGE_SELF)
        meta.update(wall_ns=time.monotonic_ns()-start, parent_cpu_ns=time.process_time_ns()-cpu,
                    child_cpu_ns=round(1e9*sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])),
                    parent_peak_rss_bytes=usage.ru_maxrss*(1 if sys.platform=='darwin' else 1024))
        if replay:
            meta['replayed_mode']=frozen['mode']
        (path/'receipt.json').write_text(dump(dict(meta,cases=cases,summary=report))+'\n')
        (path/'summary.json').write_text(json.dumps(dict(meta,summary=report),indent=2)+'\n')
        print(path,report['pass'],len(cases),round(meta['wall_ns']/1e9,2))
        if not report['pass']:
            sys.exit(1)
    except Exception:
        (path/'FAILED.txt').write_text(traceback.format_exc())
        raise


if __name__ == '__main__':
    main()
