"""Acquire exact ledger updates from measured effects of one SOUL motion program."""

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations_with_replacement
from math import isqrt

from projected import normal
from verify_chain import apply

FIELDS = ('heat','discarded','supplied','remaining','observations')
QUADRATIC = ((),) + tuple((i,) for i in range(5)) + tuple(combinations_with_replacement(range(5),2))


@dataclass(frozen=True)
class Polynomial:
    terms: tuple[tuple[tuple[int,...],int], ...]

    def __call__(self, features):
        result = 0
        for powers, coefficient in self.terms:
            for index in powers:
                coefficient *= features[index]
            result += coefficient
        return result


def solve(rows, size, outputs):
    """Solve a batch of simultaneous exact readout laws on the same design."""
    pivots = {}
    conflicts = set()
    for raw, measured in rows:
        row = [Fraction(x) for x in (*raw,*measured)]
        for index, existing in sorted(pivots.items()):
            if row[index]:
                factor = row[index]
                row = [a-factor*b for a,b in zip(row,existing,strict=True)]
        index = next((j for j in range(size) if row[j]), None)
        if index is None:
            conflicts.update(j for j in range(outputs) if row[size+j])
        else:
            pivots[index] = [x/row[index] for x in row]
    if len(pivots)!=size:
        return len(pivots), {}
    answers = {}
    for j in range(outputs):
        if j in conflicts:
            continue
        values = [Fraction(0)] * size
        for i in reversed(range(size)):
            row = pivots[i]
            values[i] = row[size+j] - sum(row[k]*values[k] for k in range(i+1,size))
        answers[j] = values
    return len(pivots), answers


def monomials(point):
    return (1,*point,*(point[i]*point[j] for i,j in QUADRATIC[6:]))


def signed_regions(cuts, left, right):
    counts = [0] * (len(cuts)+1)
    counts[bisect_right(cuts,left)] += 1
    counts[bisect_right(cuts,right)] += 1
    return tuple(counts)


def squared(vector):
    return Polynomial(tuple(((i,j), a*b*(1 if i==j else 2))
                      for i,a in enumerate(vector) if a for j,b in enumerate(vector)
                      if i<=j and b))


def integral_squares(polynomial):
    """Extract integer linear factors from a quadratic when a pivot permits it."""
    if not polynomial.terms or any(len(p)!=2 for p,_ in polynomial.terms):
        return None
    remaining = dict(polynomial.terms)
    forms = []
    while remaining:
        diagonals = [(remaining.get((i,i),0), i) for i in range(5)]
        if any(c<0 for c,_ in diagonals):
            return None
        for c,i in sorted(diagonals):
            if c==0:
                continue
            a = isqrt(c)
            if a*a != c:
                continue
            entries = [divmod(remaining.get(tuple(sorted((i,j))),0),2*a)
                       for j in range(5)]
            if any(r for j,(_,r) in enumerate(entries) if j!=i):
                continue
            form = tuple(a if j==i else value for j,(value,_) in enumerate(entries))
            forms.append(form)
            for powers, coefficient in squared(form).terms:
                value = remaining.get(powers,0) - coefficient
                if value:
                    remaining[powers] = value
                else:
                    remaining.pop(powers,None)
            break
        else:
            return None
    return tuple(forms)


@dataclass(frozen=True)
class Ledger:
    first: tuple[int,...]
    second: tuple[int,...]
    contact: object
    polynomials: tuple[Polynomial,...]
    event_flags: tuple[int,...]
    energy_invariant: tuple[int,...]

    @property
    def cuts(self):
        return tuple(x for x,_ in self.contact.hinges)

    def push(self, context):
        a,b,z1,z2 = apply(self.first,self.second,self.contact,context)
        features = (context[0],z1,z2,a,b)
        readout = tuple(poly(features) for poly in self.polynomials)
        first_cell = bisect_right(self.cuts,z1)
        second_cell = bisect_right(self.cuts,z2)
        return a,b,*readout,self.event_flags[first_cell]+self.event_flags[second_cell]


def energy_invariant(observations):
    """Discover an invariant covector of the accumulated observable energy state."""
    energies = [(0,0,0,0)]
    heat = discarded = supplied = 0
    for row in observations:
        if row[3]==0:
            heat = discarded = supplied = 0
        heat += row[6]
        discarded += row[7]
        supplied += row[8]
        energies.append((heat,discarded,supplied,row[9]))
    return normal(energies)


def fit(first, second, contact, observations):
    cuts = tuple(x for x,_ in contact.hinges)
    rows = []
    event_rows = []
    for row in observations:
        a,b,z1,z2 = apply(first,second,contact,row[:4])
        assert (a,b)==row[4:6]
        rows.append((monomials((row[0],z1,z2,a,b)),row[6:-1]))
        event_rows.append((signed_regions(cuts,z1,z2),(row[-1],)))
    learned = {}
    ranks = []
    for width in (1,6,len(QUADRATIC)):
        rank, laws = solve(((x[:width],y) for x,y in rows),width,len(FIELDS))
        ranks.append(rank)
        for index, values in laws.items():
            if index not in learned and all(x.denominator==1 for x in values):
                learned[index] = Polynomial(tuple((m,int(x)) for m,x in zip(QUADRATIC[:width],values,strict=True) if x))
    rank, flags = solve(event_rows,len(cuts)+1,1)
    invariant = energy_invariant(observations)
    if (len(learned)!=len(FIELDS) or 0 not in flags or
            any(flag not in (0,1) for flag in flags[0]) or invariant is None):
        return None, dict(monomialRanks=ranks,eventDesignRank=rank,acquiredLedgerFields=len(learned))
    return Ledger(first,second,contact,tuple(learned[i] for i in range(len(FIELDS))),
                  tuple(map(int,flags[0])), invariant), dict(monomialRanks=ranks,eventDesignRank=rank)
