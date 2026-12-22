"""Evaluate exact acquisition, changing tasks, and blind interventions."""
import argparse
from fractions import Fraction
import json
from random import Random
from statistics import median
from time import perf_counter_ns

from discover import (bivar, decompose, direct_runner, fit_output, grid_interp, identical, induct,
                      interp, powers, recover_coordinates, reduced_runner)


def latent(point, topology):
    x, y = point
    if topology == 'square':
        return 7*x+3*y*y
    if topology == 'cross':
        return 5*x*y+3*x*x-2*y+4*x
    if topology == 'changed':
        return 7*x+3*y*y+(x+1)*(x+2)
    raise ValueError(topology)


def oracle(point, topology, task):
    z = latent(point, topology)
    if task == 0:
        return z*(z*z+1)+14
    if task % 2:
        return (task+1)*z*z+z-13*task
    return z*(2*z*z+task)+(3*task-8)


def workload(topology, seed):
    rng = Random(seed)
    pool = [(x,y) for x in range(-7,8) for y in range(-7,8)]
    tasks = []
    for task in range(5):
        rng.shuffle(pool)
        count = 140 if task == 0 else 72
        training = [(p, oracle(p, topology, task)) for p in pool[:count]]
        # Interventions change one input while preserving the other, far
        # outside the original observation grid and on off-grid rationals.
        held = [(Fraction(3*rng.randint(-33,33)+1,3), Fraction(y,5)) for y in range(-19,20,3)]
        held += [(Fraction(x,7), Fraction(4*rng.randint(-28,28)+1,4)) for x in range(-32,32,5)]
        held += [(rng.randrange(12,27), rng.randrange(-27,-12)) for _ in range(275)]
        assert set(held).isdisjoint(pool)
        held = [(p, oracle(p, topology, task)) for p in held]
        tasks.append((training, held))
    return tasks


METHODS = ('lifted-reuse', 'decompose-reuse', 'dense-adaptive', 'grid-adaptive')


def run(method, tasks, topology):
    result = []
    shape = None
    for index,(train, held) in enumerate(tasks):
        acquired = perf_counter_ns()
        if method.endswith('-adaptive'):
            learned = grid_interp(train) if method == 'grid-adaptive' else interp(train)
            assert learned is not None
            predictor = direct_runner(learned)
        else:
            if not index:
                if method == 'lifted-reuse':
                    acquired_model = induct(train)
                else:
                    source = grid_interp(train)
                    assert source is not None
                    acquired_model = decompose(train, source)
                assert acquired_model is not None
                shape,out = acquired_model
            else:
                out = fit_output(train, shape)
            assert out is not None
            predictor = reduced_runner((shape,out))
        after_fit = perf_counter_ns()
        predicted = [predictor(point) for point,_ in held]
        evaluated = perf_counter_ns()
        assert predicted == [target for _,target in held], (method,index)
        # Separately grade the identity on a poised triangle of 28 locations
        # outside the learner. The mathematical identity assumes degree <= 6.
        expected = lambda p: oracle(p, topology, index)
        assert identical(predictor, expected, 6)
        graded = perf_counter_ns()
        result.append({'observationRows':len(train), 'heldRows':len(held),
                       'fitNs':after_fit-acquired, 'evaluateNs':evaluated-after_fit,
                       'verificationNs':graded-evaluated, 'chargedNs':graded-acquired})
    return result, shape


def controls():
    grid = [(x,y) for x in range(-5,6) for y in range(-5,6)]
    source = [(p, oracle(p,'square',0)) for p in grid]
    old = tuple(recover_coordinates(source,max_degree=1))
    fitted = induct(source)
    assert not old and fitted is not None
    shape, output = fitted
    held = [(x+1,y) for x,y in grid]
    drift = [(p, oracle(p,'changed',1)) for p in grid]
    assert fit_output(drift,shape) is None
    frozen = reduced_runner((shape,output))
    frozen_wrong = sum(frozen(p) != oracle(p,'changed',0) for p in held)
    assert frozen_wrong
    alias_line = [(p, oracle(p,'changed',1)) for p in grid if p[0] == -1]
    deceptive_result = fit_output(alias_line,shape)
    assert deceptive_result is not None
    deceptive = reduced_runner((shape,deceptive_result))
    blind = [(x,y) for x in [0,1,2,3,4] for y in range(-5,6)]
    blind_wrong = sum(deceptive(p) != oracle(p,'changed',1) for p in blind)
    assert blind_wrong == len(blind)
    assert not identical(deceptive,lambda p: oracle(p,'changed',1),6)
    disconnected = [((x,y), x*x+y*y) for x,y in grid]
    # Rotated/reflected equal outputs are benign for the quadratic form.
    assert induct(disconnected) is not None
    # Distinct labels produce no equal-response evidence for this learner.
    injective = [((x,y), 31*x+1000*y) for x,y in grid]
    assert induct(injective) is None and interp(injective) is not None
    even_link = [(p, (p[0]+p[1]**2)**2) for p in grid]
    conventional = decompose(even_link, grid_interp(even_link))
    assert induct(even_link) is None and conventional is not None
    assert identical(reduced_runner(conventional), lambda p: (p[0]+p[1]**2)**2, 6)
    return {'linearSearchFailed':not old,'driftRejectedOnFullGrid':True,
            'frozenFirstMapWrong':frozen_wrong,'frozenFirstMapEvaluated':len(held),
            'falseTransferTrainingRows':len(alias_line),'falseTransferWrong':blind_wrong,
            'falseTransferEvaluated':len(blind),'degreeSixCertificateRejectedFalseTransfer':True,
            'injectiveLearnerAbstains':True,'injectiveDirectFits':True,
            'manyToOneLinkLearnerAbstains':True,'manyToOneLinkConventionalDecomposes':True}


def summarize(options):
    result = {'controls':controls(), 'panels':{}}
    for topology in ('square','cross'):
        by_seed = {}
        for seed in (153397,190121):
            tasks = workload(topology,seed)
            records = {method:[] for method in METHODS}
            for repeat in range(options.repeats):
                rotation = repeat % len(METHODS)
                for method in METHODS[rotation:]+METHODS[:rotation]:
                    panel, shape = run(method,tasks,topology)
                    records[method].append(panel)
                    if shape is not None:
                        # Shape checks are external to run, with the known law
                        # explicitly held outside acquisition and evaluation.
                        terms,weights = shape
                        assert all(bivar(terms,weights,p) == latent(p,topology)
                                   for p in [(-6,3),(1,2),(8,19),(-19,-7)])
            grouped = {}
            for method,runs in records.items():
                grouped[method] = {
                    'rows':runs,
                    'medianSourceFitMs':median(r[0]['fitNs']/1e6 for r in runs),
                    'medianTransferFitMs':median(sum(t['fitNs'] for t in r[1:])/1e6 for r in runs),
                    'medianChargedMs':median(sum(t['chargedNs'] for t in r)/1e6 for r in runs),
                }
            by_seed[str(seed)] = grouped
        result['panels'][topology] = by_seed
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=6)
    print(json.dumps(summarize(parser.parse_args()),indent=2))
