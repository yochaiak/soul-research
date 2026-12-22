"""Compose a learned SOUL itinerary while keeping its input commands free."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import count, islice
from math import ceil, lcm, prod

from projected import project
from recipe_scope import residue_system
from verify_chain import DOMAIN, SCALE

RESIDENT = 2*SCALE
CAPACITY = 48
MIN_WORD = 2
MAX_WORD = 6


def combine(forms, weights):
    return tuple(sum(w*x for w,x in zip(weights,column,strict=True))
                 for column in zip(*forms,strict=True))


def shift(form, slope, offset):
    return (slope*form[0]+offset,*(slope*x for x in form[1:]))


def multiply(left,right):
    result = {}
    for i,u in enumerate(left):
        if not u:
            continue
        for j,v in enumerate(right):
            if v:
                term = tuple(sorted(k-1 for k in (i,j) if k))
                result[term] = result.get(term,Q(0))+u*v
    return result


def add(target, source, scale=1):
    for term, coefficient in source.items():
        value = target.get(term,Q(0)) + scale*coefficient
        if value:
            target[term] = value
        else:
            target.pop(term,None)


def substitute(poly,vars):
    result = {}
    for term,coefficient in poly.terms:
        if not term:
            source = {():Q(1)}
        elif len(term)==1:
            source = {((i-1,) if i else ()):x for i,x in enumerate(vars[term[0]]) if x}
        else:
            source = multiply(vars[term[0]],vars[term[1]])
        add(result,source,coefficient)
    return result


def exact_scale(values, bounds, lattice_bits=0):
    den = lcm(*(Q(x).denominator for x in values))
    bits = den.bit_length()-1
    if den!=(1<<bits) or bits+lattice_bits>=126:
        raise ValueError('outside bounded dyadic compilation')
    coefficients = tuple(int(x*den) for x in values)
    if sum(abs(v)*b for v,b in zip(coefficients,bounds,strict=True))>=1<<127:
        raise ValueError('arithmetic bound too large')
    return coefficients,bits


@dataclass(frozen=True)
class Recipe:
    length: int
    shape: tuple
    residue: object
    guards: tuple
    first: tuple
    second: tuple
    heat: tuple
    supply_coefficient: int
    events: int


def compile_recipe(law,shape):
    assert law.first[3]==law.second[3]==0
    assert tuple(law.energy_invariant)==(1,1,-1,1)
    m = len(shape)
    bounds = (RESIDENT,RESIDENT)+(16,)*m
    init_a = (Q(0),Q(1),Q(0)) + (Q(0),)*m
    init_b = (Q(0),Q(0),Q(1)) + (Q(0),)*m
    a,b = init_a,init_b
    heat,discard,supply = {},{},{}
    events = 0
    cuts = law.cuts
    ranges = (-DOMAIN,*map(ceil,cuts),DOMAIN+1)
    regions = [law.contact.base]
    for knot, delta in law.contact.hinges:
        old = regions[-1]
        regions.append(type(old)(old.slope+delta,old.offset-delta*knot))
    forms = {}
    condition_list = []
    for i,(left,right) in enumerate(shape):
        pulse = tuple(Q(index==i+3) for index in range(m+3))
        dims = (pulse,a,b,(Q(0),)*(m+3))
        x = combine(dims,law.first)
        line = regions[left]
        u = shift(x,line.slope,line.offset)
        y = combine(dims+(u,),law.second)
        line = regions[right]
        v = shift(y,line.slope,line.offset)
        for z,cell in ((x,left),(y,right)):
            lo,hi = forms.get(z,(-DOMAIN,DOMAIN+1))
            forms[z] = max(lo,ranges[cell]),min(hi,ranges[cell+1])
        signals = pulse,x,y,u,v
        add(heat,substitute(law.polynomials[0],signals))
        add(discard,substitute(law.polynomials[1],signals))
        add(supply,substitute(law.polynomials[2],signals))
        a,b = combine((a,u),(1,1)),combine((b,v),(1,1))
        remaining_check = multiply(a,a)
        add(remaining_check,multiply(b,b))
        assert remaining_check==substitute(law.polynomials[3],signals)
        assert substitute(law.polynomials[4],signals)=={():Q(1)}
        events += law.event_flags[left]+law.event_flags[right]
    invariant = dict(heat)
    for term,sgn in ((discard,1),(remaining_check,1),(supply,-1),
                     (multiply(init_a,init_a),-1),(multiply(init_b,init_b),-1)):
        add(invariant,term,sgn)
    assert not invariant

    lower = []
    for form,(lo,hi) in forms.items():
        c,shift_bits = exact_scale(form,(1,*bounds),2)
        modulus = 1<<(shift_bits+2)
        if any(v%modulus for v in c[3:]):
            raise ValueError('command variables do not cancel from grid conditions')
        condition_list.append((c[:3],modulus))
        low = (lo<<shift_bits)-c[0]
        high = ((hi-1)<<shift_bits)-c[0]
        if max(abs(low),abs(high),*(abs(v) for v in c[1:]))>=1<<63:
            raise ValueError('parametric guard shape exceeds compact encoding')
        lower.append((c[1:],low,high))

    coefficient = supply.get((2,2),Q(0))
    assert coefficient.denominator==1 and 0<coefficient<=SCALE*SCALE
    assert supply=={(i+2,i+2):coefficient for i in range(m)}
    heat_terms = tuple(sorted(heat))
    h,hs = exact_scale(tuple(heat[t] for t in heat_terms),
                       tuple(prod(bounds[i] for i in t) for t in heat_terms))
    residue = residue_system(condition_list,RESIDENT)
    left = exact_scale(a,(1,*bounds))
    right = exact_scale(b,(1,*bounds))
    if max(abs(v) for v in (*left[0],*right[0]))>=1<<63:
        raise ValueError('output positions exceed compact encoding')
    return Recipe(m,shape,residue,tuple(lower),left,right,(tuple(zip(heat_terms,h,strict=True)),hs),int(coefficient),events)


def shape_of(law,row):
    x = project(law.first,row[:4])
    y = project(law.second,row[:5])
    return bisect_right(law.cuts,x),bisect_right(law.cuts,y)


def exact_on_source(recipe,chunk):
    a,b = chunk[0][1:3]
    values = (a,b,*(row[0] for row in chunk))
    assert recipe.residue.allows(a,b)
    assert all(lo<=sum(c*x for c,x in zip(coefficients,values,strict=True))<=hi
               for coefficients,lo,hi in recipe.guards)
    for i, form in enumerate((recipe.first,recipe.second)):
        x,bits = form
        expected = chunk[-1][1+i]+chunk[-1][4+i]
        assert x[0]+sum(c*v for c,v in zip(x[1:],values,strict=True))==expected<<bits
    polynomial,shift = recipe.heat
    heat = sum(c*prod(values[j] for j in term) for term,c in polynomial)
    assert heat == sum(row[6] for row in chunk)<<shift
    assert recipe.supply_coefficient * sum(row[0]**2 for row in chunk) == sum(row[8] for row in chunk)
    assert recipe.events==sum(row[-1] for row in chunk)


def acquire(law, raw_rows):
    opportunities = defaultdict(list)
    observed_words = [set() for _ in range(MAX_WORD+1)]
    iterator = iter(raw_rows)
    pushes = 0
    for channel in count():
        group = tuple(islice(iterator,16))
        if not group:
            break
        assert len(group)==16 and all(i==row[3] for i,row in enumerate(group))
        pushes += len(group)
        shapes = tuple(shape_of(law,row) for row in group)
        for i in range(len(group)):
            for length in range(MIN_WORD,min(MAX_WORD,len(group)-i)+1):
                sequence = group[i:i+length]
                word = tuple(row[0] for row in sequence)
                observed_words[length].add(word)
                opportunities[shapes[i:i+length]].append((channel,word,sequence))
    qualified = []
    for shape,examples in opportunities.items():
        policies = len({word for _,word,_ in examples})
        channels = len({j for j,_,_ in examples})
        if min(policies,channels)>=4:
            qualified.append((len(shape)*min(channels,policies),shape,examples))
    qualified.sort(key=lambda item: (-item[0],item[1]))
    programs = []
    rejected = 0
    for _,shape,examples in qualified:
        try:
            recipe = compile_recipe(law,shape)
        except ValueError:
            rejected += 1
            continue
        for _,_,span in examples:
            exact_on_source(recipe,span)
        programs.append(recipe)
        if len(programs)==CAPACITY:
            break
    return programs,observed_words,dict(exposurePushes=pushes,allObservedSignatures=len(opportunities),
                              recurringCommandDiverseSignatures=len(qualified),compiledSignatures=len(programs),
                              unrepresentableSignatures=rejected,maxCompiledLength=max(r.length for r in programs),
                              inputGridIndependentOfEveryCompiledCommand=True)
