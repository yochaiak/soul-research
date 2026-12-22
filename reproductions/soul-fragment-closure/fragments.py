"""Compose independently acquired SOUL fragments and pull back their scopes."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import count, islice
from math import ceil, prod

from parametric import Recipe, RESIDENT, combine, exact_scale, multiply, add, shape_of, shift, substitute
from recipe_scope import residue_system
from verify_chain import DOMAIN, apply

SPAN_LIMIT = 6
CAPACITY = 48


@dataclass(frozen=True)
class Fragment:
    shape: tuple
    first: tuple
    second: tuple
    heat: dict
    discarded: dict
    supplied: dict
    guards: tuple
    events: int

    @property
    def width(self):
        return len(self.shape)


def variable(i,n):
    return tuple(Q(j==i+1) for j in range(n+1))


def poly_pullback(polynomial,variables):
    result = {}
    for powers,c in polynomial.items():
        if not powers:
            row = {():Q(1)}
        elif len(powers)==1:
            row = {((j-1,) if j else ()):x for j,x in enumerate(variables[powers[0]]) if x}
        else:
            a,b = (variables[j] for j in powers)
            row = multiply(a,b)
        add(result,row,c)
    return result


def linear_pullback(coefficients,variables):
    row = combine(variables,coefficients[1:])
    return (row[0]+coefficients[0],*row[1:])


def verify_energy(fragment):
    a,b = variable(0,2+fragment.width),variable(1,2+fragment.width)
    identity = multiply(fragment.first,fragment.first)
    for terms,sign in ((multiply(fragment.second,fragment.second),1),
                       (fragment.heat,1),(fragment.discarded,1),(fragment.supplied,-1),
                       (multiply(a,a),-1),(multiply(b,b),-1)):
        add(identity,terms,sign)
    assert not identity


def atomic(law,shape):
    assert law.first[3]==law.second[3]==0
    assert tuple(law.energy_invariant)==(1,1,-1,1)
    regions = [law.contact.base]
    for knot,jump in law.contact.hinges:
        prior = regions[-1]
        regions.append(type(prior)(prior.slope+jump,prior.offset-jump*knot))
    bounds = (-DOMAIN,*map(ceil,law.cuts),DOMAIN+1)
    i,j = shape
    a,b,p = (variable(k,3) for k in range(3))
    dims = (p,a,b,(Q(0),)*4)
    x = combine(dims,law.first)
    u = shift(x,regions[i].slope,regions[i].offset)
    y = combine(dims+(u,),law.second)
    v = shift(y,regions[j].slope,regions[j].offset)
    values = p,x,y,u,v
    heat,discarded,supplied,remaining,observations = (substitute(poly,values) for poly in law.polynomials)
    first,second = tuple(l+r for l,r in zip(a,u,strict=True)),tuple(l+r for l,r in zip(b,v,strict=True))
    expect = multiply(first,first)
    add(expect,multiply(second,second))
    assert remaining==expect and observations=={():Q(1)}
    fragment = Fragment((shape,),first,second,heat,discarded,supplied,
                        ((x,bounds[i],bounds[i+1]),(y,bounds[j],bounds[j+1])),
                        law.event_flags[i]+law.event_flags[j])
    verify_energy(fragment)
    return fragment


def compose(left,right):
    """Exact composition rule without access to a physical law or any readout."""
    n = 2+left.width+right.width
    zero = (Q(0),)*right.width
    after_left = (left.first+zero,left.second+zero,
                  *(variable(i,n) for i in range(2+left.width,n)))
    first = linear_pullback(right.first,after_left)
    second = linear_pullback(right.second,after_left)
    heat,discarded,supplied = (dict(x) for x in (left.heat,left.discarded,left.supplied))
    for collected,inside in zip((heat,discarded,supplied),(right.heat,right.discarded,right.supplied),strict=True):
        add(collected,poly_pullback(inside,after_left))
    guards = tuple((f+zero,lo,hi) for f,lo,hi in left.guards) + tuple(
        (linear_pullback(f,after_left),lo,hi) for f,lo,hi in right.guards)
    fragment = Fragment(left.shape+right.shape,first,second,heat,discarded,supplied,guards,
                        left.events+right.events)
    verify_energy(fragment)
    return fragment


def lower(fragment):
    m = fragment.width
    bounds = (RESIDENT,RESIDENT)+(16,)*m
    merged = {}
    for form,lo,hi in fragment.guards:
        before,after = merged.get(form,(-DOMAIN,DOMAIN+1))
        merged[form] = max(lo,before),min(hi,after)
    conditions,cuts = [],[]
    for form,(lo,hi) in merged.items():
        if lo>=hi:
            raise ValueError('inconsistent region guards')
        n,k = exact_scale(form,(1,*bounds),2)
        modulus = 1<<(k+2)
        if any(v%modulus for v in n[3:]):
            raise ValueError('cannot project grid to the resident pair')
        conditions.append((n[:3],modulus))
        a,b = (lo<<k)-n[0],((hi-1)<<k)-n[0]
        if max(abs(a),abs(b),*(abs(v) for v in n[1:]))>=1<<63:
            raise ValueError('cannot pack the interval predicate')
        cuts.append((n[1:],a,b))
    region = residue_system(conditions,RESIDENT)
    c = fragment.supplied.get((2,2),Q(0))
    assert c.denominator==1 and fragment.supplied=={(i,i):c for i in range(2,2+m)}
    heat_terms = tuple(sorted(fragment.heat))
    heat,bits = exact_scale(tuple(fragment.heat[x] for x in heat_terms),
                            tuple(prod(bounds[i] for i in x) for x in heat_terms))
    first = exact_scale(fragment.first,(1,*bounds))
    second = exact_scale(fragment.second,(1,*bounds))
    if max(abs(x) for x in (*first[0],*second[0]))>=1<<63:
        raise ValueError('cannot pack final motion')
    return Recipe(m,fragment.shape,region,tuple(cuts),first,second,
                  (tuple(zip(heat_terms,heat,strict=True)),bits),int(c),fragment.events)


def exposed_fragments(law,observations):
    atoms,pairs,observed = {},{},set()
    exposure_words = [set() for _ in range(SPAN_LIMIT+1)]
    for _ in count():
        group = tuple(islice(observations,16))
        if not group:
            break
        assert len(group)==16 and all(i==row[3] for i,row in enumerate(group))
        signature = tuple(shape_of(law,row) for row in group)
        for i,(shape,row) in enumerate(zip(signature,group,strict=True)):
            if shape not in atoms:
                atoms[shape] = atomic(law,shape)
            left = atoms[shape]
            validate_example(left,group[i:i+1])
            if i and signature[i-1:i+1] not in pairs:
                before = atoms[signature[i-1]]
                key = signature[i-1:i+1]
                pairs[key] = compose(before,left)
                validate_example(pairs[key],group[i-1:i+1])
            for width in (4,6):
                if i+width<=len(group):
                    # The full-path ledger excludes already observed itineraries.
                    # No longer exposure window supplies symbolic coefficients.
                    observed.add(signature[i:i+width])
                    exposure_words[width].add(tuple(row[0] for row in group[i:i+width]))
    return atoms,pairs,observed,exposure_words


def value(poly,values):
    return sum(c*prod(values[i] for i in powers) for powers,c in poly.items())


def validate_example(fragment,group):
    vals = (group[0][1],group[0][2],*(row[0] for row in group))
    def affine(form):
        return form[0]+sum(w*x for w,x in zip(form[1:],vals,strict=True))
    assert all(affine(form)%4==0 and lo<=affine(form)<hi for form,lo,hi in fragment.guards)
    assert affine(fragment.first)==group[-1][1]+group[-1][4]
    assert affine(fragment.second)==group[-1][2]+group[-1][5]
    assert [value(poly,vals) for poly in (fragment.heat,fragment.discarded,fragment.supplied)] == [
        sum(r[j] for r in group) for j in (6,7,8)]
    assert fragment.events==sum(row[11] for row in group)


def discover(law,pairs,commands,observed):
    counts = Counter()
    pilot_pushes = 0
    for _ in count():
        words = tuple(islice(commands,16))
        if not words:
            break
        assert len(words)==16
        pilot_pushes += len(words)
        a=b=0
        predictions=[]
        for t,pulse in enumerate(words):
            u,v,_,_ = apply(law.first,law.second,law.contact,(pulse,a,b,t))
            # Read the inferred contact regions. The pilot receives words only.
            predictions.append(shape_of(law,(pulse,a,b,t,u)))
            a,b = a+u,b+v
        for i in range(len(words)):
            for width in (4,6):
                if i+width<=len(words):
                    sig = tuple(predictions[i:i+width])
                    if all(sig[j:j+2] in pairs for j in range(0,width,2)):
                        counts[sig] += 1
    programs = []
    reject = 0
    qualified = [(signature,n) for signature,n in counts.items() if n>=2 and signature not in observed]
    for signature,number in sorted(qualified,key=lambda entry:(-len(entry[0])*entry[1],entry[0])):
        fam = iter(pairs[signature[i:i+2]] for i in range(0,len(signature),2))
        candidate = next(fam)
        for child in fam:
            candidate = compose(candidate,child)
        try:
            program = lower(candidate)
        except ValueError:
            reject += 1
            continue
        programs.append(program)
        if len(programs)==CAPACITY:
            break
    return programs,dict(unlabeledPilotPushes=pilot_pushes,candidateSignatures=len(counts),
                                    recurringUnobservedSignatures=len(qualified),
                                    rejectedBounds=reject,emitted=len(programs))
