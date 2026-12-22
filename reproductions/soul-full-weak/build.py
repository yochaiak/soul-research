"""Compile one acquired full WEAK state machine and prove safe integer bounds."""

import json
from math import ceil, prod
from pathlib import Path
from types import SimpleNamespace

from lattice import compile_operator
from ledger import integral_squares
from projected import project
from run import rust_table
from soul import Line, Procedure
from verify import grade_domain_and_ledger, learn_all
from verify_chain import DOMAIN, SCALE, rows

VARIABLES = ('p','x','y','u','v')
LIMITS = (16,DOMAIN,DOMAIN,SCALE,SCALE)


def literal(x):
    return f'({x}_i128)' if x<0 else f'{x}_i128'


def sum_of_products(terms):
    return ' + '.join(' * '.join((literal(coefficient),*(VARIABLES[i] for i in powers)))
                      for powers,coefficient in terms) or '0_i128'


def native_expression(poly, limits):
    forms = integral_squares(poly)
    if forms is None:
        bound = sum(abs(c)*prod(limits[i] for i in powers) for powers,c in poly.terms)
        return sum_of_products(poly.terms), bound
    expressions = []
    bound = 0
    for form in forms:
        expression = sum_of_products(((i,),c) for i,c in enumerate(form) if c)
        expressions.append(f'({expression}).pow(2)')
        bound += sum(abs(c)*x for c,x in zip(form,limits,strict=True))**2
    return ' + '.join(expressions), bound


def compile_motion(law, acquisition, path):
    hinge = law.contact
    scaled = Procedure(Line(4*hinge.base.slope,hinge.base.offset),tuple((k/4,4*d) for k,d in hinge.hinges))
    evidence = {}
    for i,row in enumerate(rows('discovery.csv')):
        if i==acquisition['firstObservedPushes']:
            break
        raw = project(law.first,row[:4])
        assert raw%4==0
        evidence[raw//4] = row[4]
    n = 1 + len(scaled.hinges)
    proven = SimpleNamespace(operator=scaled,low=-DOMAIN//4,high=DOMAIN//4,
                             pieces_required=n,samples=evidence)
    program = compile_operator(proven,piece_limit=n,input_shift=2,scope=1)
    rust_table(path,[program])
    return len(program.cells)


def emit_ledger(path, *, axes, cuts, polynomials, flags, invariant, limits,
                scope, command_limit, resident_bound, feature_gain, boundary_labels=None):
    boundary_labels = {} if boundary_labels is None else boundary_labels
    switches = []
    for knot,before,after in zip(cuts,flags,flags[1:]):
        if before==after:
            continue
        start = ceil(knot)
        if knot in boundary_labels:
            assert start==knot and boundary_labels[knot] in (before,after)
            start += int(boundary_labels[knot]==before)
        switches.append((start,after))
    expressions = [native_expression(poly,limits) for poly in polynomials]
    maximum = max(bound for _,bound in expressions)
    invariant_bound = sum(map(abs,invariant))*16*maximum
    assert invariant_bound<(1<<127)
    with (path/'generated.rs').open('w') as out:
        for name,axis in zip(('FIRST_AXIS','SECOND_AXIS'),axes,strict=True):
            print(f'const {name}: [i64; {len(axis)}] = [{", ".join(map(str,axis))}];',file=out)
        print(f'pub const LAW_SCOPE: u64 = {scope};',file=out)
        print(f'const COMMAND_LIMIT: u64 = {command_limit};',file=out)
        print(f'const RESIDENT_BOUND: u64 = {resident_bound};',file=out)
        print(f'const FEATURE_GAIN: i128 = {feature_gain};',file=out)
        print(f'const ENERGY_INVARIANT: [i128;4] = [{", ".join(map(str,invariant))}];',file=out)
        print(f'const START_FLAG: i128 = {flags[0]};',file=out)
        print(f'const EVENT_SWITCHES: [(i64,i128); {len(switches)}] = [{", ".join(map(str,switches))}];',file=out)
        print('fn learned_ledger([p,x,y,u,v]: [i128;5]) -> [i128;5] { [',file=out)
        for expression,_ in expressions:
            print(f'    {expression},',file=out)
        print('] }',file=out)
    return dict(eventSwitches=len(switches),onePushLedgerIntermediateBound=maximum,
                sixteenPushLedgerIntermediateBound=16*maximum,energyInvariantIntermediateBound=invariant_bound)


def main():
    law,acquisition = learn_all()
    grade_domain_and_ledger(law)
    path = Path.cwd()
    cells = compile_motion(law,acquisition,path)
    evidence = emit_ledger(path,axes=(law.first,law.second),cuts=law.cuts,
                           polynomials=law.polynomials,flags=law.event_flags,invariant=law.energy_invariant,
                           limits=LIMITS,scope=1,command_limit=16,resident_bound=2*SCALE,feature_gain=1)
    print(json.dumps(dict(cells=cells,**evidence)))


if __name__=='__main__':
    main()
