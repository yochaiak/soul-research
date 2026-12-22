"""Generate finite guarded terminal programs using only learned laws and exposure."""

import json
from pathlib import Path
from time import perf_counter_ns

from build import LIMITS, compile_motion, emit_ledger
from fusion import acquire_recipes
from verify import grade_domain_and_ledger, learn_all
from verify_chain import SCALE, rows


def encode(word):
    key = 1
    for pulse in word:
        key = key*33+pulse+16
    assert key<1<<32
    return key


def pack(value):
    terms,shift = value
    if len(terms)==3:
        return f'Affine {{ c: {list(terms)}, shift: {shift} }}'
    return f'Quad {{ constant: {terms[0]}, terms: {list(terms[1:])}, shift: {shift} }}'


def emit(path,recipes):
    with (path/'recipes.rs').open('w') as out:
        print('static RECIPES: &[Recipe] = &[',file=out)
        for r,_ in recipes:
            print(f'    Recipe {{ key: {encode(r.word)}, len: {len(r.word)}, ',file=out)
            print(f'        first: {pack(r.first)}, second: {pack(r.second)}, heat: {pack(r.heat)},',file=out)
            print(f'        supply: {r.supply}, events: {r.events},',file=out)
            residue = ', '.join(f'{key}: {value}' for key,value in vars(r.residue).items())
            print(f'        residue: Congruence {{ {residue} }},',file=out)
            print(f'        cuts: &{list(r.cuts)},',file=out)
            print('    },',file=out)
        print('];',file=out)
    with (path/'audit_origins.rs').open('w') as out:
        print('static AUDIT_ORIGINS: &[&[(i64,i64)]] = &[',file=out)
        for _,sources in recipes:
            print(f'    &{sorted(sources)},',file=out)
        print('];',file=out)


def main():
    law,acquisition = learn_all()
    grade_domain_and_ledger(law)
    path = Path.cwd()
    cells = compile_motion(law,acquisition,path)
    emit_ledger(path,axes=(law.first,law.second),cuts=law.cuts,
                polynomials=law.polynomials,flags=law.event_flags,invariant=law.energy_invariant,
                limits=LIMITS,scope=1,command_limit=16,resident_bound=2*SCALE,feature_gain=1)
    begin = perf_counter_ns()
    recipes,receipt = acquire_recipes(law,rows('exposure.csv'))
    acquired_ns = perf_counter_ns()-begin
    start = perf_counter_ns()
    emit(path,sorted(recipes,key=lambda item: (encode(item[0].word),-len(item[1]))))
    emitted_ns = perf_counter_ns()-start
    print(json.dumps(dict(compiledContactCells=cells,acquired=receipt,localAcquisitionNs=acquired_ns,
                          localRustTableEmissionNs=emitted_ns),indent=2))


if __name__=='__main__':
    main()
