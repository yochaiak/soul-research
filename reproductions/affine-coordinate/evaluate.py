"""Run matched authority budgets, compatible shifts, and source-transfer failures."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns


parent = Path(__file__).resolve().parents[1]
dependency = parent / 'nonlinear-coordinate'
if not dependency.is_dir():
    dependency = parent / 'law-induction'
sys.path.insert(0, str(dependency))
from discover import induct, newton, polynomial, powers  # noqa: E402
from shift import (CERTIFICATE, Oracle, Unsupported, classify_parabolic, compiled_grid, grid_weights,
                   informative_axis, quadrant, transfer)  # noqa: E402


AFFINE = {
    'mix':(2, 3, -1, 2, -4, 3),
    'hidden-flat-first-axis':(3, -2, 0, -1, 5, -2),
    'reflected':(-6, 2, 3, -5, -7, 1),
}
METHODS = ('active-five','full-six','fixed-pivot','direct-grid','compiled-grid')


def outer_truth(z):
    return z*z*z+z+14


def source_truth(point):
    x, y = point
    return outer_truth(7*x+3*y*y)


def source_template():
    source = [((x,y),source_truth((x,y))) for x in range(-5,6) for y in range(-5,6)]
    started = perf_counter_ns()
    result = induct(source)
    assert result is not None
    (terms, weights), outer = result
    a = dict(zip(terms,weights))
    acquired = [0,a[1,0],a[0,1],a[2,0],a[1,1],a[0,2]]
    assert classify_parabolic(acquired)
    assert all(outer_truth(x) == polynomial(outer,x) for x in range(-2,3))
    return outer, perf_counter_ns()-started, len(source)


def hidden_coordinate(name, point):
    x, y = point
    a,b,c,d,u,v = AFFINE[name]
    assert a*d-b*c
    z = 7*(a*x+b*y+u)+3*(c*x+d*y+v)**2
    return z


def oracle(case, point):
    x, y = point
    if case in AFFINE:
        return outer_truth(hidden_coordinate(case,point))
    if case == 'irrelevant':
        return 3*x*x+5*y*y+7*x*y+2
    z = hidden_coordinate('mix',point)
    if case == 'wrong-rank-alias':
        return outer_truth(z+y*(y-1))
    if case == 'wrong-outer-alias':
        return outer_truth(z)+y*(y-1)*(y+1)*(1+x*x)
    raise AssertionError(case)


def positive_rows(seed):
    rng = Random(seed)
    return [(rng.randrange(8,33),rng.randrange(-33,-8)) for _ in range(96)]


def morphology_controls(outer, repeats):
    probes = positive_rows(69061)
    result = {}
    for case in ('irrelevant','wrong-rank-alias','wrong-outer-alias'):
        arm = {}
        for method in METHODS:
            if not method.endswith('-grid'):
                raw = Oracle(lambda p: oracle(case,p))
                try:
                    predict, _, _, acquired = transfer(raw,outer,method,trusted=True)
                except Unsupported:
                    acquired, wrong = len(raw.values), None
                else:
                    wrong = sum(predict(point) != oracle(case,point) for point in probes)
            else:
                acquired, wrong = None, None
            checked = Oracle(lambda p: oracle(case,p))
            predict, route, _, _ = transfer(checked,outer,method)
            assert all(predict(p) == oracle(case,p) for p in probes)
            assert len(checked.values) == len(CERTIFICATE)
            assert route != 'reused'
            arm[method] = {'conditionalObservations':acquired,
                           'conditionalHeldWrong':wrong,'fullCheckObservations':len(checked.values),
                           'fullCheckRoute':route,'heldOutputs':len(probes)}
        result[case] = arm
        timing = {method:[] for method in ('active-five','fixed-pivot','compiled-grid')}
        order = tuple(timing)
        expected = [oracle(case,point) for point in probes]
        for i in range(repeats):
            pivot = i % len(order)
            for method in order[pivot:]+order[:pivot]:
                authority = Oracle(lambda p: oracle(case,p))
                start = perf_counter_ns()
                predict, _, _, _ = transfer(authority,outer,method)
                assert [predict(point) for point in probes] == expected
                timing[method].append(perf_counter_ns()-start)
                assert len(authority.values) == 28
        result[case]['medianNs'] = {method:median(samples) for method,samples in timing.items()}
    assert result['wrong-rank-alias']['active-five']['conditionalHeldWrong'] == len(probes)
    assert result['wrong-rank-alias']['full-six']['conditionalHeldWrong'] is None
    assert result['wrong-outer-alias']['full-six']['conditionalHeldWrong'] == len(probes)
    assert result['irrelevant']['active-five']['conditionalHeldWrong'] is None
    return result


def recalibrate(coefficients, case, task):
    """Refit a changed cubic on four probes along the recovered parabolic axis."""
    oracle = Oracle(lambda point: polynomial(task,hidden_coordinate(case,point)))
    nx, ny = informative_axis(coefficients)
    q = quadrant(coefficients)
    points = [(i*nx,i*ny) for i in range(4)]
    coordinates = [q(p) for p in points]
    assert len(set(coordinates)) == len(points)
    output = newton(coordinates, [oracle(p) for p in points])
    assert tuple(output) == tuple(task)
    assert all(polynomial(output,q(p)) == polynomial(task,hidden_coordinate(case,p))
               for p in positive_rows(69061))
    return len(oracle.values)


def measure(case, method, authority, outer, trusted, held):
    started = perf_counter_ns()
    result, route, coefficients, acquisition = transfer(authority,outer,method,trusted)
    built = perf_counter_ns()
    actual = [result(point) for point,_ in held]
    assert actual == [value for _,value in held]
    total = perf_counter_ns()-started
    assert route == (method if method.endswith('-grid') else 'reused')
    if coefficients is not None:
        q = quadrant(coefficients)
        assert all(q(point) == hidden_coordinate(case,point) for point,_ in held)
    return {'elapsedNs':total,'fitAndCertificateNs':built-started,
            'authorityCalls':len(authority.values),'acquisitionCalls':acquisition,
            'heldOutputs':len(held),'route':route}


def report(repeats):
    outer, source_cost, source_rows = source_template()
    started = perf_counter_ns()
    grid_weights()
    grid_setup = perf_counter_ns()-started
    # Falsify grid-table mistakes on a random set of general degree-six
    # rational maps, independent of the product-of-polynomials fixtures.
    rng = Random(144037)
    for _ in range(20):
        terms = powers(6)
        coefficients = [Fraction(rng.randrange(-19,20), rng.randrange(1,12)) for _ in terms]
        truth = lambda p: sum(c*p[0]**a*p[1]**b for (a,b),c in zip(terms,coefficients))
        fitted = compiled_grid(Oracle(truth))
        assert all(fitted(p) == truth(p) for p in positive_rows(712783)[:12])
    controls = morphology_controls(outer,repeats)
    scenarios = {}
    for case in AFFINE:
        test = positive_rows(69061)
        held = [(point,oracle(case,point)) for point in test]
        scores = {}
        for trusted in (True,False):
            arms = {name:[] for name in METHODS if not trusted or not name.endswith('-grid')}
            names = tuple(arms)
            for k in range(repeats):
                rotation = k % len(names)
                for method in names[rotation:]+names[:rotation]:
                    receipts = Oracle(lambda p: oracle(case,p))
                    result = measure(case,method,receipts,outer,trusted,held)
                    arms[method].append(result)
            scores['conditional' if trusted else 'certified'] = {
                name:{'medianNs':median(row['elapsedNs'] for row in rows),
                      'authorityCalls':rows[0]['authorityCalls'],
                      'acquisitionCalls':rows[0]['acquisitionCalls'],
                      'runs':rows} for name,rows in arms.items()
            }
        candidate = Oracle(lambda p: oracle(case,p))
        _, _, coefficients, _ = transfer(candidate,outer,'active-five',trusted=True)
        scores['differentOuterResponseCalls'] = recalibrate(coefficients, case, (52,7,-4,3))
        assert scores['conditional']['active-five']['authorityCalls'] == 5
        assert scores['conditional']['full-six']['authorityCalls'] == 6
        assert all(row['authorityCalls'] == 28 for row in scores['certified'].values())
        assert scores['differentOuterResponseCalls'] == 4
        scenarios[case] = scores
    return {'source':{'observations':source_rows,'fitNs':source_cost,'outer':outer},
            'compiledGridSetupNs':grid_setup,
            'compiledGridIndependentRationalMaps':20,
            'runsPerArm':repeats,'scenarios':scenarios,'adversaries':controls}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats',type=int,default=24)
    print(json.dumps(report(parser.parse_args().repeats),indent=2))
