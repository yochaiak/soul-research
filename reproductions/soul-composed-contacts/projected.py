"""Acquire a signed affine-hinge law in a projection inferred from observations."""

from collections import Counter, defaultdict
from fractions import Fraction
from math import gcd, lcm

from soul import compile_procedure, forced_intervals


def normal(points):
    """Return the primitive normal when the observed differences have codimension one."""
    points = iter(points)
    origin = next(points)
    width = len(origin)
    pivots = {}
    for point in points:
        row = [Fraction(x-a) for x,a in zip(point,origin,strict=True)]
        for i, existing in sorted(pivots.items()):
            if row[i]:
                row = [x-row[i]*y for x,y in zip(row,existing,strict=True)]
        i = next((i for i,x in enumerate(row) if x), None)
        if i is None:
            continue
        pivots[i] = [x/row[i] for x in row]
        if len(pivots) == width:
            return None
    if len(pivots) != width-1:
        return None
    free = next(i for i in range(width) if i not in pivots)
    direction = [Fraction(0)] * width
    direction[free] = Fraction(1)
    for i,row in sorted(pivots.items(),reverse=True):
        direction[i] = -sum(a*b for a,b in zip(row[i+1:],direction[i+1:],strict=True))
    denominator = lcm(*(v.denominator for v in direction))
    integers = [int(denominator*v) for v in direction]
    divisor = gcd(*integers)
    if next(v for v in integers if v) < 0:
        divisor = -divisor
    return tuple(v//divisor for v in integers)


def project(direction, point):
    return sum(a*x for a,x in zip(direction,point,strict=True))


def candidate_directions(observations):
    equal_responses = defaultdict(dict)
    for x,y in observations:
        equal_responses[y][x] = None
    support = Counter()
    for group in equal_responses.values():
        if len(group) < len(next(iter(group))):
            continue
        proposed = normal(group)
        if proposed is not None:
            support[proposed] += 1
    return support


def acquire(observations, *, prior=None, minimum_support=2):
    support = candidate_directions(observations)
    for direction in sorted(support, key=lambda x: (-support[x], x)):
        if support[direction] < minimum_support:
            break
        scalar = {}
        for x,y in observations:
            z = project(direction,x)
            if scalar.setdefault(z,y) != y:
                break
        else:
            if prior is not None:
                if all(prior(x)==y for x,y in scalar.items()):
                    return direction, prior, support[direction], len(scalar)
                continue
            coordinates = sorted((Fraction(x),Fraction(y)) for x,y in scalar.items())
            brackets, slopes = forced_intervals(coordinates)
            operator = compile_procedure(coordinates,slopes,1+len(brackets))
            if operator is not None:
                return direction, operator, support[direction], len(scalar)
    return None
