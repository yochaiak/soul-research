"""Matched online controls over exact affine prerequisite attempts."""
import argparse
from itertools import permutations
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from policies import Adaptive, Fixed, Ordinary, optimal_order


here = Path(__file__).resolve()
public = here.parents[1]
for sibling in ('affine-coordinate','nonlinear-coordinate'):
    sys.path.insert(0, str(public/sibling))
from discover import induct, polynomial  # noqa: E402
from shift import (CERTIFICATE, Oracle, Unsupported, active_completion, classify_parabolic,
                   compiled_grid, grid_weights, invert, quadrant)  # noqa: E402


OUTERS = ((14,1,0,1),(-9,3,0,2),(5,2,0,3))
HOLDS = tuple((x,y) for x in range(8,12) for y in range(-11,-5))
PANEL_SIZE = 72
PATTERNS = (
    ((0,76),(1,9),(2,2),(3,7),(4,6)),
    ((1,51),(2,32),(0,2),(3,7),(4,8)),
    ((3,56),(4,26),(2,9),(0,6),(1,3)),
    ((2,68),(0,11),(1,7),(3,5),(4,9)),
    ((0,41),(2,38),(1,5),(3,6),(4,10)),
    ((4,45),(3,36),(1,9),(0,5),(2,5)),
)
WINDOWS = {
    'coherent':(0,0,0,0,0,0),
    'stationary':(0,0,0,0,0,0),
    'drifting':(0,1,2,3,4,1),
    'irrelevant-and-alias':(2,5,2,5,2,5),
}
METHODS = ('direct-grid','fixed','frequency','myopic','portfolio','frequency-backoff','portfolio-backoff')


def learn_templates():
    models=[]
    observation_count = 0
    charged = 0
    for outer in OUTERS:
        source = [((x,y), polynomial(outer,7*x+3*y*y))
                  for x in range(-5,6) for y in range(-5,6)]
        started = perf_counter_ns()
        model = induct(source)
        assert model is not None
        _, curve = model
        assert tuple(curve)==outer
        # Freeze a learned template's coefficients; no held labels are used.
        models.append(lambda z, coefficients=curve: polynomial(coefficients,z))
        charged += perf_counter_ns()-started
        observation_count += len(source)
    return models, charged, observation_count


def authority_value(latent, material, point):
    x, y = point
    a,b,c,d,ox,oy,alias = material
    if latent == 3:
        return 6*x*x+11*y*y-8*x*y+ox-2*oy
    a1 = a*x+b*y+ox
    b1 = c*x+d*y+oy
    answer = polynomial(OUTERS[alias if latent == 4 else latent],7*a1+3*b1*b1)
    if latent == 4:
        return answer + y*(y-1)*(y+1)*(1+x*x)
    return answer


def materials(rng):
    while True:
        a,b,c,d = (rng.randrange(-5,6) for _ in range(4))
        if a*d != b*c:
            return (a,b,c,d,rng.randrange(-6,7),rng.randrange(-7,8),rng.randrange(3))


def decode_source(source, point):
    return authority_value(source[0],source[1],point)


def generate(seed, panel, panel_size=PANEL_SIZE):
    rng = Random(seed)
    workload = []
    for phase,cfg in enumerate(WINDOWS[panel]):
        for _ in range(panel_size):
            key = rng.randrange(3)
            # Labels are deliberately opaque local contexts. They correlate with
            # the regime, neither naming nor proving an applicable prerequisite.
            if panel == 'coherent':
                # An ordinary workflow context stays associated with one
                # independently checked template, with occasional distractors.
                winner = (2,0,1)[key]
                latent = rng.choices((winner,3,4),(96,2,2))[0]
            elif panel == 'irrelevant-and-alias':
                winner=(2,0,1)[key]
                irrelevant,alias = ((48,44) if cfg == 2 else (25,67))
                latent=rng.choices((winner,3,4),(8,irrelevant,alias))[0]
            else:
                cases,weights = zip(*PATTERNS[(cfg+key) % len(PATTERNS)])
                latent = rng.choices(cases,weights)[0]
            source = (latent,materials(rng))
            held = tuple(decode_source(source,p) for p in HOLDS)
            workload.append((phase,key,source,held))
    return workload


def try_gate(authority, template):
    get = lambda p: invert(template,authority(p))
    try:
        coefficients = active_completion(get)
    except Unsupported:
        return None
    if not classify_parabolic(coefficients):
        return None
    q = quadrant(coefficients)
    predictor = lambda p: template(q(p))
    if all(predictor(p) == authority(p) for p in CERTIFICATE):
        return predictor


def oracle_for(source):
    return Oracle(lambda p:decode_source(source,p))


def run(method, workload, templates, costs):
    stats = [[0,0,0,0] for _ in WINDOWS['drifting']]
    if method == 'direct-grid':
        policy = Ordinary()
    elif method == 'fixed':
        policy = Fixed()
    else:
        name,_,backoff = method.partition('-')
        policy = Adaptive(name,costs,bool(backoff))
    phase_ends = []
    previous = 0
    started = perf_counter_ns()
    for phase,key,source,held in workload:
        if phase != previous:
            phase_ends.append(perf_counter_ns()-started)
            previous = phase
        local = stats[phase]
        authority = oracle_for(source)
        results = []
        predictor = None
        for i in policy.choose(key):
            predictor = try_gate(authority,templates[i])
            results.append((i,predictor is not None))
            if predictor is not None:
                local[0] += 1
                break
            local[1] += 1
        if predictor is None:
            predictor = compiled_grid(authority)
            local[2] += 1
        assert tuple(predictor(p) for p in HOLDS) == held
        local[3] += len(authority.values)
        policy.record(key,results)
    total = perf_counter_ns()-started
    phase_ends.append(total)
    assert sum(s[3] for s in stats) == len(workload)*28
    return {'elapsedNs':total,'checkpointNs':phase_ends,'phaseRows':stats,'tasks':len(workload),
            'heldOutputs':len(workload)*len(HOLDS)}


def calibrate(templates):
    rng=Random(759109)
    cases=[(i%5,materials(rng)) for i in range(30)]
    failures=[[] for _ in templates]
    matches=[[] for _ in templates]
    direct = []
    observations = 0
    start=perf_counter_ns()
    for source in cases:
        held = tuple(decode_source(source,p) for p in HOLDS)
        for i,template in enumerate(templates):
            scope = oracle_for(source)
            now = perf_counter_ns()
            result = try_gate(scope,template)
            if result is None:
                failures[i].append(perf_counter_ns()-now)
            else:
                assert tuple(result(p) for p in HOLDS) == held and source[0] == i
                matches[i].append(perf_counter_ns()-now)
            observations += len(scope.values)
        scope = oracle_for(source)
        now = perf_counter_ns()
        result = compiled_grid(scope)
        assert tuple(result(p) for p in HOLDS) == held
        direct.append(perf_counter_ns()-now)
        observations += len(scope.values)
    costs=(tuple(median(row) for row in failures),tuple(median(row) for row in matches),median(direct))
    return costs, perf_counter_ns()-start, observations


def tree_controls():
    p, failure, success, direct = (0.30,0.30),(26,26),(50,50),100
    cost, chosen = optimal_order(p,failure,success,direct)
    assert chosen in ((0,1),(1,0)) and abs(cost-98.6)<1e-8
    rng = Random(33191)
    for _ in range(64):
        p = tuple(rng.randrange(1,20)/80 for _ in range(3))
        f = tuple(rng.randrange(10,70) for _ in range(3))
        s = tuple(rng.randrange(30,100) for _ in range(3))
        expected, _ = optimal_order(p,f,s,100)
        controls = []
        for size in range(4):
            for order in permutations(range(3),size):
                used = 0
                probability = 1
                price = 0
                for i in order:
                    price += p[i]*(used+s[i])
                    used += f[i]
                    probability -= p[i]
                controls.append(price+probability*(used+100))
        assert abs(expected-min(controls))<1e-8
    return {'singleAttemptCost':103.2,'twoAttemptCost':round(cost,1),'enumerationControls':64}


def report(repeats):
    controls=tree_controls()
    templates, acquire_ns, source_rows = learn_templates()
    started = perf_counter_ns()
    grid_weights()
    setup = perf_counter_ns()-started
    costs, calibration_ns, calibration_observations = calibrate(templates)
    summaries = {}
    extended = {}
    for seed in (189731,294781):
        for panel in WINDOWS:
            work = generate(seed,panel)
            methods = {m:[] for m in METHODS}
            for k in range(repeats):
                rotate = k%len(METHODS)
                for name in METHODS[rotate:]+METHODS[:rotate]:
                    methods[name].append(run(name,work,templates,costs))
            summaries[f'{seed}:{panel}'] = {
                method:{'medianMs':median(r['elapsedNs'] for r in rows)/1e6,'results':rows}
                for method,rows in methods.items()
            }
        longer = generate(seed+93037,'coherent',360)
        methods = {m:[] for m in METHODS}
        for k in range(repeats):
            rotate = k%len(METHODS)
            for name in METHODS[rotate:]+METHODS[:rotate]:
                methods[name].append(run(name,longer,templates,costs))
        totals = {}
        for name,rows in methods.items():
            extra = 0 if name == 'direct-grid' else acquire_ns
            if name in ('portfolio','myopic','portfolio-backoff'):
                extra += calibration_ns
            cumulative = [median(row['checkpointNs'][i]+extra for row in rows)/1e6 for i in range(6)]
            totals[name] = {'medianChargedCheckpointsMs':cumulative,
                            'extraSetupNs':extra,'results':rows}
        extended[str(seed+93037)] = totals
    return {'sourceFitNs':acquire_ns,'acquisitionRows':source_rows,'gridSetupNs':setup,
            'calibrationNs':calibration_ns,'calibrationObservations':calibration_observations,
            'calibratedCostsNs':costs,'treeControls':controls,'panels':summaries,
            'longHeldCoherent':extended}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=6)
    print(json.dumps(report(parser.parse_args().repeats),indent=2))
