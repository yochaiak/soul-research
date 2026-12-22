"""Build command-parameterized programs from exposed SOUL trajectories."""

from math import ceil
import json
from pathlib import Path
from time import perf_counter_ns

from build import LIMITS, compile_motion, emit_ledger
from parametric import acquire, exact_scale, MAX_WORD
from verify import grade_domain_and_ledger, learn_all
from verify_chain import SCALE, rows


def word_key(word):
    key = 1
    for command in word:
        key = 33*key+command+16
    return key


def literal(n):
    return f'({n}_i128)' if n<0 else f'{n}_i128'


def term(coeff, variable):
    if coeff==1:
        return variable
    if coeff==-1:
        return f'-{variable}'
    return f'{literal(coeff)}*{variable}'


def linear(terms, names):
    return ' + '.join(term(c,v) for c,v in zip(terms,names,strict=True) if c) or '0_i128'


def quadratic(terms, names):
    groups = {}
    for powers,c in terms:
        first,*rest = [names[i] for i in powers] or ['1_i128']
        groups.setdefault(first,[]).append(term(c,rest[0]) if rest else literal(c))
    return ' + '.join(f'{v}*({" + ".join(parts)})' for v,parts in groups.items()) or '0_i128'


def render_block(out,number,recipe):
    names = ['a','b']+[f'p{i}' for i in range(MAX_WORD)]
    print(f'fn fused_{number}(vars: &[i128;8]) -> Option<(i128,i128,i128)> {{',file=out)
    for i,name in enumerate(names[:recipe.length+2]):
        print(f'    let {name}=vars[{i}];',file=out)
    for weights,lo,hi in recipe.guards:
        print(f'    if !({literal(lo)}..={literal(hi)}).contains(&({linear(weights,names[:len(weights)])})) {{ return None; }}',file=out)
    for name,form in (('a1',recipe.first),('b1',recipe.second)):
        c,s = form
        print(f'    let {name} = {literal(c[0])} + {linear(c[1:],names[:len(c)-1])};',file=out)
        if s:
            print(f'    if {name} & {literal((1<<s)-1)}!=0 {{ return None; }}',file=out)
            print(f'    let {name} = {name} >> {s};',file=out)
    poly,s = recipe.heat
    print(f'    let heat = {quadratic(poly,names)};',file=out)
    if s:
        print(f'    if heat & {literal((1<<s)-1)}!=0 {{ return None; }}',file=out)
        print(f'    let heat = heat >> {s};',file=out)
    print('    Some((a1,b1,heat))',file=out)
    print('}',file=out)


def emit(path, programs, words, law):
    supply_scales = {program.supply_coefficient for program in programs}
    scale, = supply_scales
    prefix_laws = [(law.contact.base.slope,law.contact.base.offset)]
    for knot,delta in law.contact.hinges:
        m,b = prefix_laws[-1]
        prefix_laws.append((m+delta,b-delta*knot))
    compiled_prefix = []
    for m,b in prefix_laws:
        (numerator,offset),bits = exact_scale((m,b),(4*SCALE,1),2)
        assert max(abs(numerator),abs(offset))<1<<63
        compiled_prefix.append((numerator,offset,bits))
    assert law.first[2:]==(0,0) and law.second[3]==0
    with (path/'programs.rs').open('w') as out:
        print(f'const SUPPLY_COEFFICIENT: i128 = {scale};',file=out)
        print(f'const FIRST_PROJECTION: [i64;2] = {list(law.first[:2])};',file=out)
        print(f'const SECOND_PROJECTION: [i64;4] = {list((*law.second[:3],law.second[4]))};',file=out)
        print(f'const DISPATCH_CUTS: &[i64] = &{[ceil(k) for k,_ in law.contact.hinges]};',file=out)
        print(f'const PREFIX_LINES: &[(i64,i64,u32)] = &{compiled_prefix};',file=out)
        order = sorted(programs,key=lambda r:(r.shape[0],-r.length))
        for number,r in enumerate(order):
            render_block(out,number,r)
        print('static RECIPES: &[Recipe] = &[',file=out)
        for number,r in enumerate(order):
            cls = len(prefix_laws)*r.shape[0][0]+r.shape[0][1]
            print(f'    Recipe {{ class: {cls}, length: {r.length}, events: {r.events},',file=out)
            residue = ', '.join(f'{key}: {value}' for key,value in vars(r.residue).items())
            print(f'        residue: Congruence {{ {residue} }}, evaluate: fused_{number} }},',file=out)
        print('];',file=out)
    with (path/'audit_words.rs').open('w') as out:
        print('const EXPOSURE_WORDS: &[&[u32]] = &[',file=out)
        for level in words:
            print(f'    &{sorted(map(word_key,level))},',file=out)
        print('];',file=out)


def main():
    law,observed = learn_all()
    grade_domain_and_ledger(law)
    path = Path.cwd()
    compile_motion(law,observed,path)
    emit_ledger(path,axes=(law.first,law.second),cuts=law.cuts,polynomials=law.polynomials,
                flags=law.event_flags,invariant=law.energy_invariant,limits=LIMITS,
                scope=1,command_limit=16,resident_bound=2*SCALE,feature_gain=1)
    start = perf_counter_ns()
    programs,words,acquisition = acquire(law,rows('exposure.csv'))
    acquire_ns = perf_counter_ns()-start
    start = perf_counter_ns()
    emit(path,programs,words,law)
    print(json.dumps(dict(acquisition=acquisition,exposureWordCounts=list(map(len,words)),
                          recipeLengths=[r.length for r in programs],
                          scopeBuildNanoseconds=acquire_ns,
                          serializationNanoseconds=perf_counter_ns()-start),indent=2))


if __name__=='__main__':
    main()
