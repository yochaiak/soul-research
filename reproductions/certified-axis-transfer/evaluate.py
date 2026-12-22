"""Exact observed-context template screening with matched direct and frequency controls."""
import argparse
from fractions import Fraction
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import gcd, lcm
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from axis import (KNOTS, axis_candidates, axis_coordinate, axis_data, axis_values, compile_checks,
                  complete, complete_samples, cube, divide, known_cubic, predictor, response)


def prior_replay():
    here=Path(__file__).resolve()
    source=here.parents[1]/'cumulative-prerequisite-routing'
    sys.path.insert(0,str(source))
    spec=spec_from_file_location('certified_prior',source/'evaluate.py')
    prior=module_from_spec(spec)
    spec.loader.exec_module(prior)
    return prior


prior=prior_replay()
METHODS=('direct-grid','direct-specialized','direct-known-queries','frequency','frequency-backoff','myopic','portfolio',
         'signature-inversion','axis-reconstruction','axis-backoff','prefetched-axis','prefetched-backoff','compiled-axis')
SEEDS=(916879,728834)
X_POSITIONS=tuple(prior.CERTIFICATE.index((p,0)) for p in KNOTS)
Y_POSITIONS=tuple(prior.CERTIFICATE.index((0,p)) for p in KNOTS)
CROSS_POSITION=prior.CERTIFICATE.index((1,1))


def acquire():
    coeffs=[]
    elapsed=0
    for outer in prior.OUTERS:
        train=[((x,y),prior.polynomial(outer,7*x+3*y*y)) for x in range(-5,6) for y in range(-5,6)]
        start=perf_counter_ns()
        fit=prior.induct(train)
        assert fit is not None
        _, response=fit
        assert known_cubic(response)
        coeffs.append(tuple(map(int,response)))
        elapsed += perf_counter_ns()-start
    assert tuple(coeffs)==prior.OUTERS
    return tuple(coeffs),elapsed,3*121


def signature(data_x, data_y, template):
    if data_x is None or data_y is None or not (data_x[1][0] or data_y[1][0]):
        return False
    for _,(r6,r5,r4,r3,_) in (data_x,data_y):
        if not r6 and (r5 or r4):
            return False
        lead=r6 or r3
        if lead:
            target=divide(lead,template[3])
            if target is None or cube(target) is None:
                return False
    return True


def select(mode, authority, coefficients):
    x=axis_data(authority,0)
    y=axis_data(authority,1)
    tried=0
    if mode=='signature-inversion':
        for coeff in coefficients:
            if not signature(x,y,coeff):
                continue
            tried+=1
            f=lambda z: response(coeff,z)
            try:
                q=prior.active_completion(lambda point:prior.invert(f,authority(point)))
            except prior.Unsupported:
                continue
            if prior.classify_parabolic(q):
                q=tuple(int(v) if v.denominator==1 else v for v in q)
                result=predictor(coeff,q)
                if all(result(point)==authority(point) for point in prior.CERTIFICATE):
                    return result,tried
    else:
        for coeff,candidate in zip(coefficients,axis_candidates(x,y,coefficients),strict=True):
            if candidate is not None:
                tried+=1
                result=complete(authority,coeff,candidate,prior.CERTIFICATE)
                if result is not None:
                    return result,tried
    return None,tried


def select_prefetched(values,coefficients,checkers=None):
    x=axis_values(tuple(values[i] for i in X_POSITIONS))
    y=axis_values(tuple(values[i] for i in Y_POSITIONS))
    cross=values[CROSS_POSITION]
    tried=0
    for i,(template,candidate) in enumerate(zip(coefficients,axis_candidates(x,y,coefficients,verify_axis=False),strict=True)):
        if candidate is not None:
            tried+=1
            chosen=complete_samples(values,cross,template,candidate,prior.CERTIFICATE,
                                    checkers[i] if checkers else None)
            if chosen is not None:
                return chosen,tried
    return None,tried


def adversarial_value(source, point):
    latent, matter=source
    x,y=point
    if latent==4:
        # Invisible to both axes and to the cross-sign discriminator at (1,1).
        return prior.authority_value(matter[-1],matter,point)+x*y*(x-1)*(y-1)
    return prior.authority_value(latent,matter,point)


def mixed_world(seed, mode, size=72):
    if mode in prior.WINDOWS:
        return prior.generate(seed,mode,size), prior.decode_source
    rng=Random(seed)
    work=[]
    for phase in range(6):
        for _ in range(size):
            key=rng.randrange(3)
            winner=(phase+key)%3
            label=rng.choices((winner,(winner+1)%3,3,4),(45,25,10,20))[0]
            src=(label,prior.materials(rng))
            work.append((phase,key,src,tuple(adversarial_value(src,p) for p in prior.HOLDS)))
    return work,adversarial_value


def with_query_points(work, seed, varying, authority):
    rng=Random(seed)
    pool=tuple((x,y) for x in range(-15,16) for y in range(-16,17) if (x,y) not in prior.CERTIFICATE)
    for phase,key,src,original in work:
        points=tuple(rng.sample(pool,len(prior.HOLDS))) if varying else prior.HOLDS
        held=tuple(authority(src,p) for p in points) if varying else original
        yield phase,key,src,points,held


def exact_ratio(n,d):
    q,r=divmod(n,d)
    return Fraction(n,d) if r else q


def linear_form(weights, denominator):
    parts=[f'({value}*v{i})' for i,value in weights if value]
    expression='+'.join(parts) if parts else '0'
    return expression if denominator==1 else f'exact_ratio({expression},{denominator})'


def compile_operator(expressions):
    parameters=','.join(f'v{i}' for i in range(len(prior.CERTIFICATE)))
    scope={'exact_ratio':exact_ratio,'__builtins__':{}}
    exec(f'def evaluate({parameters}):\n    return ({",".join(expressions)})',scope)
    return scope['evaluate']


def specialized_direct():
    """Compile general exact interpolation and Horner for unknown query positions."""
    weights=prior.grid_weights()
    materialize=compile_operator([linear_form(w,d) for w,d in weights])
    positions=tuple((a,d-a) for d in range(7) for a in range(d,-1,-1))
    index={p:i for i,p in enumerate(positions)}

    def horner(options, variable):
        result=options[-1]
        for op in reversed(options[:-1]):
            result=f'(({result})*{variable}+({op}))'
        return result

    rows=[horner([f'c[{index[(i,j)]}]' for j in range(7-i)],'y') for i in range(7)]
    scope={'__builtins__':{}}
    exec('def evaluate(x,y,c):\n    return '+horner(rows,'x'),scope)
    evaluate=scope['evaluate']

    def solve(get, samples=None):
        if samples is None:
            samples=tuple(get(p) for p in prior.CERTIFICATE)
        coeffs=materialize(*samples)
        return lambda point:evaluate(*point,coeffs)

    return solve


def direct_known_queries():
    """Compose interpolation and evaluation when held query positions are known."""
    weights=prior.grid_weights()
    monomials=tuple((a,d-a) for d in range(7) for a in range(d,-1,-1))
    assert weights[1] and len(monomials)==28
    shared=lcm(*(denominator for _,denominator in weights))
    integral=tuple(tuple((i,v*(shared//denom)) for i,v in weight) for weight,denom in weights)
    expressions=[]
    for x,y in prior.HOLDS:
        row=[0]*len(prior.CERTIFICATE)
        for (a,b),weight in zip(monomials,integral,strict=True):
            factor=x**a*y**b
            for i,v in weight:
                row[i]+=factor*v
        common=gcd(shared,*row)
        expressions.append(linear_form(tuple((j,value//common) for j,value in enumerate(row)),shared//common))
    return compile_operator(expressions)


class Backoff:
    """A stopped context still receives a bounded verified retry."""
    def __init__(self):
        self.state={}

    def eligible(self,key):
        state=self.state.setdefault(key,[0,0,0])  # consecutive failures, remaining skip, backoff power
        if state[1]:
            state[1]-=1
            return False
        return True

    def update(self,key,accepted):
        state=self.state[key]
        if accepted:
            state[:]=0,0,0
        else:
            state[0]+=1
            if state[0]>=2:
                state[0]=0
                state[1]=min(7 << state[2],28)
                state[2]=min(state[2]+1,2)


def run(method, workload, dispatch, coefficients, templates, costs, batched, specialized, checkers):
    rows=[[0,0,0,0] for _ in range(6)]  # accepted, attempted, direct, exact observations
    policy=prior.Adaptive(method.partition('-')[0],costs,method=='frequency-backoff') if method in (
        'frequency','frequency-backoff','myopic','portfolio') else None
    backoff=Backoff() if method in ('axis-backoff','prefetched-backoff') else None
    cube.cache_clear()
    checkpoints=[]
    previous=0
    started=perf_counter_ns()
    for phase,key,source,points,held in workload:
        if phase!=previous:
            checkpoints.append(perf_counter_ns()-started)
            previous=phase
        authority=prior.Oracle(lambda p:dispatch(source,p))
        chosen=None
        fetched=None
        attempts=0
        if policy is not None:
            outcomes=[]
            for i in policy.choose(key):
                chosen=prior.try_gate(authority,templates[i])
                attempts+=1
                outcomes.append((i,chosen is not None))
                if chosen is not None:
                    break
            policy.record(key,outcomes)
        elif method not in ('direct-grid','direct-known-queries','direct-specialized') and (backoff is None or backoff.eligible(key)):
            if method.startswith('prefetched-') or method=='compiled-axis':
                fetched=tuple(authority(p) for p in prior.CERTIFICATE)
                chosen,attempts=select_prefetched(fetched,coefficients,checkers if method=='compiled-axis' else None)
            else:
                chosen,attempts=select(method,authority,coefficients)
            if backoff is not None:
                backoff.update(key,chosen is not None)
        rows[phase][1]+=attempts
        if method=='direct-known-queries':
            actual=batched(*(authority(point) for point in prior.CERTIFICATE))
            rows[phase][2]+=1
        elif chosen is None:
            # The compiled arithmetic fallback is available to every adaptive arm.
            chosen=prior.compiled_grid(authority) if method=='direct-grid' else specialized(authority,fetched)
            rows[phase][2]+=1
        else:
            rows[phase][0]+=1
        if method=='direct-known-queries':
            assert actual==held
        else:
            assert all(chosen(p)==expected for p,expected in zip(points,held,strict=True))
        count=len(authority.values)
        assert count==28
        rows[phase][3]+=count
    elapsed=perf_counter_ns()-started
    checkpoints.append(elapsed)
    return dict(warmNs=elapsed,phases=rows,checkpoints=checkpoints)


def controls(coefficients):
    rng=Random(7223)
    line_checks=0
    for template in coefficients:
        for _ in range(80):
            c,d,a=(rng.randrange(-21,22) for _ in range(3))
            value=lambda point:prior.polynomial(template,c+d*point[0]+a*point[0]**2)
            exact=axis_coordinate(axis_data(value,0),template)
            assert exact==(a,d,c if (d or a) else None)
            line_checks+=1
    rejected=0
    for _ in range(64):
        source=(4,prior.materials(rng))
        authority=prior.Oracle(lambda p:adversarial_value(source,p))
        x,y=axis_data(authority,0),axis_data(authority,1)
        candidates=list(axis_candidates(x,y,coefficients))
        assert candidates[source[1][-1]] is not None
        for candidate,template in zip(candidates,coefficients,strict=True):
            if candidate is not None:
                assert complete(authority,template,candidate,prior.CERTIFICATE) is None
        assert select_prefetched(tuple(authority(p) for p in prior.CERTIFICATE),coefficients)[0] is None
        rejected+=1
    # A rational quadratic coordinate outside the declared integer reuse scope
    # still receives exact direct interpolation when the gate refuses it.
    from fractions import Fraction
    rational=prior.Oracle(lambda p:(Fraction(p[0],2)+p[1]**2)**3+14)
    out,_=select('axis-reconstruction',rational,coefficients)
    assert out is None and prior.compiled_grid(rational)((4,2))==230
    gate=Backoff()
    probes=0
    for _ in range(512):
        if gate.eligible('unchanged'):
            gate.update('unchanged',False)
            probes+=1
    assert probes<=6+2*((512+29)//30)
    skipped=0
    while not gate.eligible('unchanged'):
        skipped+=1
    assert skipped<=28
    gate.update('unchanged',True)
    assert gate.eligible('unchanged')
    return dict(axisCoefficientChecks=line_checks,axisAndCrossAliasesRejected=rejected,
                irrelevantProbesIn512=probes,runInToRecoveredRoute=skipped,
                rationalCoordinateFallsBackExactly=True)


def report(repeats):
    coefficients,acquisition,source=acquire()
    templates=tuple((lambda z, c=c:prior.polynomial(c,z)) for c in coefficients)
    start=perf_counter_ns()
    prior.grid_weights()
    setup=perf_counter_ns()-start
    start=perf_counter_ns()
    batched=direct_known_queries()
    known_setup=perf_counter_ns()-start
    start=perf_counter_ns()
    specialized=specialized_direct()
    specialized_setup=perf_counter_ns()-start
    start=perf_counter_ns()
    checkers=compile_checks(coefficients,prior.CERTIFICATE)
    checkers_setup=perf_counter_ns()-start
    # Independent control for rational coefficients on a broad six-degree map.
    rational=lambda p: Fraction(3,13)*p[0]**5*p[1]+Fraction(7,5)*p[1]**6+Fraction(1,3)*p[0]-1
    compiled=specialized(prior.Oracle(rational))
    assert all(compiled(p)==rational(p) for p in [(0,0),(9,-12),(Fraction(1,2),Fraction(-5,7))])
    costs,calibration,calibration_calls=prior.calibrate(templates)
    results={}
    output_count=0
    for seed in SEEDS:
        for mode in ('coherent','stationary','drifting','irrelevant-and-alias','axes-and-cross-alias'):
            base,dispatch=mixed_world(seed,mode)
            for varying in (False,True):
                tasks=tuple(with_query_points(base,seed+5179,varying,dispatch))
                output_count += len(tasks)*len(prior.HOLDS)
                methods=tuple(name for name in METHODS if not (varying and name=='direct-known-queries'))
                rows={name:[] for name in methods}
                for rep in range(repeats):
                    offset=rep%len(methods)
                    for name in methods[offset:]+methods[:offset]:
                        rows[name].append(run(name,tasks,dispatch,coefficients,templates,costs,batched,specialized,checkers))
                for name,arm in rows.items():
                    if name=='direct-known-queries':
                        paid=known_setup
                    elif name=='direct-grid':
                        paid=0
                    else:
                        paid=specialized_setup + (0 if name=='direct-specialized' else acquisition)
                    if name in ('myopic','portfolio'):
                        paid+=calibration
                    if name=='compiled-axis':
                        paid+=checkers_setup
                    for row in arm:
                        row['exclusiveColdNs']=row['warmNs']+paid
                geometry='varying' if varying else 'fixed'
                results[f'{seed}:{mode}:{geometry}']={name:dict(coldMedianMs=median(r['exclusiveColdNs'] for r in arm)/1e6,rows=arm)
                                                     for name,arm in rows.items()}
    return dict(controls=controls(coefficients),sourceObservations=source,sourceAcquisitionNs=acquisition,
                gridSetupNs=setup,knownQueriesSetupNs=known_setup,specializedSetupNs=specialized_setup,
                checkersSetupNs=checkers_setup,
                calibrationNs=calibration,calibrationObservations=calibration_calls,
                heldOutputsPerArmPerRepeat=output_count,repeats=repeats,panels=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=9)
    print(json.dumps(report(parser.parse_args().repeats),indent=2))
