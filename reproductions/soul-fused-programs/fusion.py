"""Compose acquired SOUL transitions into exact guarded terminal programs."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import count, islice
from math import ceil, lcm

from projected import project
from recipe_scope import Congruence,half_plane,irreplaceable_cuts,residue_system
from verify_chain import DOMAIN, SCALE

RESIDENT = 2*SCALE
BASIS_LIMITS = (1,RESIDENT,RESIDENT,RESIDENT**2,RESIDENT**2,RESIDENT**2)
ZERO = (Q(0),)*6
MIN_WORD = 2
MAX_WORD = 6
VARIANTS = 72


def affine_sum(forms, weights):
    return tuple(sum(w*term for term,w in zip(column,weights,strict=True))
                 for column in zip(*forms,strict=True))


def affine_product(u,v):
    a,b,c = u
    d,e,f = v
    return a*d, a*e+b*d, a*f+c*d, b*e, b*f+c*e, c*f


def add(u,v):
    return tuple(a+b for a,b in zip(u,v,strict=True))


def substitute(poly,vars):
    output = [Q(0)]*6
    for indices,constant in poly.terms:
        if not indices:
            output[0] += constant
        elif len(indices)==1:
            for i,v in enumerate(vars[indices[0]]):
                output[i] += constant*v
        else:
            u,v = (vars[i] for i in indices)
            for i,x in enumerate(affine_product(u,v)):
                output[i] += constant*x
    return tuple(output)


def signature(law, cuts, chunk):
    for row in chunk:
        x = project(law.first,row[:4])
        y = project(law.second,row[:5])
        yield bisect_right(cuts,x),bisect_right(cuts,y)


def lower(values, bounds, additional_shift=0):
    """Emit an exact signed power-of-two denominator with a word-size proof."""
    divisor = lcm(*(Q(v).denominator for v in values))
    shift = divisor.bit_length()-1
    if divisor!=1<<shift or shift+additional_shift>=127:
        raise ValueError('unsupported denominator')
    numerators = tuple(int(v*divisor) for v in values)
    if sum(abs(a)*b for a,b in zip(numerators,bounds,strict=True)) >= 1<<127:
        raise ValueError('unrepresentable intermediate')
    return numerators,shift


def eval_poly(values,a,b):
    return sum(x*y for x,y in zip(values,(1,a,b,a*a,a*b,b*b)[:len(values)],strict=True))


@dataclass(frozen=True)
class Recipe:
    word: tuple
    residue: Congruence
    cuts: tuple
    first: tuple
    second: tuple
    heat: tuple
    supply: int
    events: int
    shape: tuple


def synthesize(law, word, shape):
    assert law.first[3]==law.second[3]==0
    assert tuple(law.energy_invariant)==(1,1,-1,1)
    assert MIN_WORD<=len(word)<=MAX_WORD
    first,second = (Q(0),Q(1),Q(0)),(Q(0),Q(0),Q(1))
    heat = discard = supply = ZERO
    events = 0
    cuts = tuple(k for k,_ in law.contact.hinges)
    bounds = (-DOMAIN,*map(ceil,cuts),DOMAIN+1)
    regions = [law.contact.base]
    for knot,jump in law.contact.hinges:
        original = regions[-1]
        regions.append(type(original)(original.slope+jump,original.offset-jump*knot))
    guards = {}
    for pulse, (i,j) in zip(word,shape,strict=True):
        command = (Q(pulse),Q(0),Q(0))
        clock = (Q(0),)*3
        values = (command,first,second,clock)
        x = affine_sum(values,law.first)
        mx,cx = regions[i].slope,regions[i].offset
        u = (mx*x[0]+cx,mx*x[1],mx*x[2])
        y = affine_sum(values+(u,),law.second)
        my,cy = regions[j].slope,regions[j].offset
        v = (my*y[0]+cy,my*y[1],my*y[2])
        for form,cell in ((x,i),(y,j)):
            lo,hi = guards.get(form,(-DOMAIN,DOMAIN+1))
            guards[form] = max(lo,bounds[cell]), min(hi,bounds[cell+1])
        variables = command,x,y,u,v
        terms = [substitute(poly,variables) for poly in law.polynomials]
        heat,discard,supply = (add(total,current) for total,current in
                               zip((heat,discard,supply),terms[:3],strict=True))
        first,second = add(first,u),add(second,v)
        remaining,observations = terms[3:]
        assert remaining == add(affine_product(first,first),affine_product(second,second))
        assert observations == (1,0,0,0,0,0)
        events += law.event_flags[i]+law.event_flags[j]
    initial_remaining = (0,0,0,1,0,1)
    assert add(add(add(discard,heat),remaining),
               tuple(-x-y for x,y in zip(supply,initial_remaining,strict=True))) == ZERO
    assert not any(supply[1:]) and supply[0].denominator==1
    assert 0<=supply[0]<=len(word)*RESIDENT**2
    conditions,cuts = [],[]
    for form,(lo,hi) in guards.items():
        n,shift = lower(form,BASIS_LIMITS[:3],2)
        conditions.append((n,1<<(shift+2)))
        cuts.append(half_plane(form,Q(hi-1)))
        cuts.append(half_plane(tuple(-x for x in form),Q(-lo)))
    residue = residue_system(conditions,RESIDENT)
    reduced = irreplaceable_cuts(cuts,RESIDENT)
    final_first,final_second,final_heat = (lower(first,BASIS_LIMITS[:3]),
                                        lower(second,BASIS_LIMITS[:3]),lower(heat,BASIS_LIMITS))
    if any(not -(1<<63)<=v<1<<63 for v in (*final_first[0],*final_second[0],*final_heat[0][1:])):
        raise ValueError('outside compact affine encoding')
    return Recipe(word,residue,reduced,final_first,final_second,final_heat,int(supply[0]),events,shape)


def admit(form,a,b,grid=0):
    numerators, shift = form
    value = eval_poly(numerators,a,b)
    if value & ((1<<(shift+grid))-1):
        return None
    return value >> shift


def exact_on_source(recipe,chunk):
    a,b = chunk[0][1:3]
    assert recipe.residue.allows(a,b)
    assert all(u*a+v*b<=c for u,v,c in recipe.cuts)
    first = admit(recipe.first,a,b)
    second = admit(recipe.second,a,b)
    assert (first,second)==(chunk[-1][1]+chunk[-1][4],chunk[-1][2]+chunk[-1][5])
    assert admit(recipe.heat,a,b)==sum(row[6] for row in chunk)
    assert recipe.supply==sum(row[8] for row in chunk) and recipe.events==sum(row[-1] for row in chunk)


def acquire_recipes(law, raw_rows):
    """Collect reusable program shapes solely from completed native exposures."""
    indexed = defaultdict(list)
    cuts = law.cuts
    source_pushes = 0
    remaining = iter(raw_rows)
    for channel in count():
        group = tuple(islice(remaining,16))
        if not group:
            break
        assert len(group)==16 and all(i==row[3] for i,row in enumerate(group))
        source_pushes += len(group)
        for start in range(len(group)):
            for length in range(MIN_WORD,min(MAX_WORD,len(group)-start)+1):
                chunk = group[start:start+length]
                word = tuple(row[0] for row in chunk)
                shape = tuple(signature(law,cuts,chunk))
                indexed[word,shape].append((channel,chunk))
    ranked = []
    for (word,shape), examples in indexed.items():
        sources = len({i for i,_ in examples})
        if sources>=3:
            ranked.append((len(word)*sources,word,shape,examples))
    ranked.sort(key=lambda x:(-x[0],x[1],x[2]))
    recipes,refused = [],0
    for _,word,shape,examples in ranked:
        try:
            recipe = synthesize(law,word,shape)
        except ValueError:
            refused += 1
            continue
        for _,chunk in examples:
            exact_on_source(recipe,chunk)
        support = {chunk[0][1:3] for _,chunk in examples}
        recipes.append((recipe,support))
        if len(recipes)==VARIANTS:
            break
    return recipes,dict(observedPushes=source_pushes,observedWordAndRegionShapes=len(indexed),
                        recurringShapes=len(ranked),representabilityRefusals=refused,
                        retainedPrograms=len(recipes),distinctWords=len({r.word for r,_ in recipes}),
                        maxPlanarCuts=max((len(r.cuts) for r,_ in recipes),default=0),
                        totalPlanarCuts=sum(len(r.cuts) for r,_ in recipes))
