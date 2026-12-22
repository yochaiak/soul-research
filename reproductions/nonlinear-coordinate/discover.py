"""Offline exact identification in rational two-input dynamics."""
from collections import defaultdict
from fractions import Fraction
from functools import cache
from math import gcd, lcm


@cache
def powers(degree):
    return tuple((a, total-a) for total in range(degree+1)
                 for a in range(total, -1, -1))


def lift(point, terms):
    x, y = point
    return tuple(x**a * y**b for a, b in terms)


def integer_normal(vector):
    multiplier = lcm(*(v.denominator for v in vector))
    values = tuple(int(v * multiplier) for v in vector)
    scale = gcd(*values)
    if next(v for v in values if v) < 0:
        scale = -scale
    return tuple(v // scale for v in values)


def simple(value):
    return value.numerator if value.denominator == 1 else value


class Rows:
    """Incremental echelon form over the rationals."""

    def __init__(self, width):
        self.width = width
        self.pivots = {}

    def add(self, values, output=0):
        row = list(values) + [output]
        for pivot, basis in self.pivots.items():
            factor = row[pivot]
            if factor:
                row[pivot:] = [v - factor*b for v, b in zip(row[pivot:], basis[pivot:])]
        for k, value in enumerate(row[:-1]):
            if value:
                div = Fraction(1, value)
                row[k:] = [v*div for v in row[k:]]
                self.pivots[k] = row
                return True
        return row[-1] == 0

    def backsolve(self, free=None):
        candidate = [Fraction(0)] * self.width
        if free is not None:
            candidate[free] = Fraction(1)
        for pivot, row in self.pivots.items().__reversed__():
            candidate[pivot] = row[-1] - sum(v*candidate[j]
                                            for j, v in enumerate(row[:-1]) if j != pivot and v)
        return tuple(candidate)


class Kernel:
    """Primitive integer elimination for the small homogeneous system."""

    def __init__(self, width):
        self.width = width
        self.pivots = {}

    def add(self, row):
        if all(v == 0 for v in row):
            return
        if any(isinstance(v,Fraction) for v in row):
            row = integer_normal(row)
        for k,basis in self.pivots.items():
            if row[k]:
                prior = row[k]
                row = tuple(basis[k]*a-prior*b for a,b in zip(row,basis))
                common = gcd(*row)
                if not common:
                    return
                row = tuple(x//common for x in row)
        for k,value in enumerate(row):
            if value:
                self.pivots[k] = row
                return

    def normal(self):
        free = next(i for i in range(self.width) if i not in self.pivots)
        vector = [Fraction(0)] * self.width
        vector[free] = Fraction(1)
        for k,row in reversed(self.pivots.items()):
            vector[k] = Fraction(-sum(c*vector[i] for i,c in enumerate(row) if i != k),row[k])
        return integer_normal(vector)


def recover_coordinates(source, max_degree=2):
    """Propose coordinates from equal outputs, with no supplied direction."""
    levels = defaultdict(list)
    for point, response in source:
        levels[response].append(point)
    for degree in range(1, max_degree+1):
        terms = powers(degree)[1:]
        rows = Kernel(len(terms))
        support = 0
        for group in levels.values():
            if len(group) < 2:
                continue
            support += 1
            origin = lift(group[0], terms)
            for point in group[1:]:
                rows.add(tuple(u-v for u, v in zip(lift(point, terms), origin)))
            if len(rows.pivots) == len(terms):
                break
            if len(rows.pivots) == len(terms)-1 and support >= 3:
                # Extra rows can reject this unique normal, but cannot find a
                # different one. Verify every source level with compiled Q.
                normal = rows.normal()
                coordinate = direct_runner((terms,normal))
                if all(all(coordinate(p) == coordinate(group[0]) for p in group[1:])
                       for group in levels.values() if len(group)>1):
                    yield terms, normal
                break


def polynomial(coefficients, value):
    out = 0
    for coefficient in reversed(coefficients):
        out = out * value + coefficient
    return out


def bivar(terms, coefficients, point):
    return sum(c*m for c, m in zip(coefficients, lift(point, terms)) if c)


def newton(nodes, values):
    result, basis = [Fraction(0)], [Fraction(1)]
    for node, value in zip(nodes, values):
        weight = Fraction(value-polynomial(result, node), polynomial(basis, node))
        result.extend([Fraction(0)] * (len(basis)-len(result)))
        result = [u+weight*v for u, v in zip(result, basis)]
        basis = [-node*basis[0]] + [basis[i-1]-node*basis[i] for i in range(1, len(basis))] + [basis[-1]]
    return tuple(map(simple, result))


def fit_output(source, shape, max_degree=3):
    coordinate = direct_runner(shape)
    pairs = {}
    for point, output in source:
        key = coordinate(point)
        if key in pairs and pairs[key] != output:
            return None
        pairs[key] = output
    # Newton interpolation on the distinct responding coordinates.
    nodes = list(pairs)
    if len(nodes) < max_degree + 2:
        return None
    result = newton(nodes[:max_degree+1], [pairs[node] for node in nodes[:max_degree+1]])
    if any(polynomial(result, key) != output for key, output in pairs.items()):
        return None
    return result[:max((i for i,c in enumerate(result) if c),default=0)+1]


def induct(source):
    for shape in recover_coordinates(source):
        output = fit_output(source, shape)
        if output is not None:
            return shape, output


def interp(source, max_degree=6):
    """Conventional degree-adaptive dense exact interpolation."""
    features = tuple((lift(point, powers(max_degree)), value) for point, value in source)
    for degree in range(max_degree+1):
        terms = powers(degree)
        width = len(terms)
        rows = Rows(width)
        for row, value in features:
            if not rows.add(row[:width], value):
                break
            if len(rows.pivots) == width:
                coefficients = tuple(map(simple, rows.backsolve()))
                if all(sum(c*m for c, m in zip(coefficients, row) if c) == y
                       for row, y in features):
                    return terms, coefficients
                break


def grid_interp(source, degree=6):
    """Conventional two-variable Newton interpolation on sufficient scanlines."""
    scanlines = defaultdict(list)
    for (x, y), response in source:
        scanlines[y].append((x,response))
    by_size = sorted(scanlines.items(), key=lambda line: len(line[1]), reverse=True)
    if len(by_size) < degree+1 or any(len(line) < degree+1-i
                                     for i,(_,line) in enumerate(by_size[:degree+1])):
        return interp(source, degree)
    coefficients = defaultdict(int)
    basis = [1]
    for i,(y, line) in enumerate(by_size[:degree+1]):
        x, response = zip(*line[:degree+1-i])
        old = direct_runner((tuple(coefficients), tuple(coefficients.values())))
        divisor = polynomial(basis,y)
        residual = [Fraction(v-old((u,y)),divisor) for u,v in zip(x,response)]
        for a,c in enumerate(newton(x,residual)):
            if c:
                for b,coefficient in enumerate(basis):
                    coefficients[a,b] += coefficient*c
        basis = [-y*basis[0]] + [basis[j-1]-y*basis[j] for j in range(1,len(basis))] + [basis[-1]]
    found = max((a+b for (a,b),c in coefficients.items() if c),default=0)
    model = powers(found), tuple(coefficients[term] for term in powers(found))
    result = direct_runner(model)
    if all(result(point) == value for point,value in source):
        return model


def decompose(source, direct):
    """Conventional exact functional decomposition from fitted coefficients.

    For degree 2k, take H = c q2**k and G = c k q2**(k-1) q1.
    The first two derivatives of H along a generic scanline determine q2
    normalized at a point; two values of G/H determine q1 in that scale.
    """
    if direct is None:
        return None
    terms, coefficients = direct
    degree = sum(terms[-1])
    if degree % 2 or degree < 4:
        return None
    k = degree // 2
    h = [sum(c for (a, b), c in zip(terms, coefficients) if a+b == degree and b == i)
         for i in range(degree+1)]
    g = [sum(c for (a, b), c in zip(terms, coefficients) if a+b == degree-1 and b == i)
         for i in range(degree)]
    t, u = [i for i in range(degree+2) if polynomial(h, i)][:2]
    value = polynomial(h, t)
    h1 = polynomial([i*c for i, c in enumerate(h) if i], t)
    h2 = polynomial([i*(i-1)*c for i, c in enumerate(h) if i >= 2], t)
    q2_prime = Fraction(h1, k*value)
    q2_quad = (Fraction(h2, k*value) - (k-1)*q2_prime**2)/2
    q2_linear = q2_prime-2*t*q2_quad
    q2_const = 1-q2_linear*t-q2_quad*t*t
    q2 = (q2_const, q2_linear, q2_quad)
    q1_at_t = Fraction(polynomial(g, t), k*value)
    q1_at_u = polynomial(q2, u)*Fraction(polynomial(g, u), k*polynomial(h, u))
    q1_slope = (q1_at_u-q1_at_t)/(u-t)
    shape = (powers(2)[1:], integer_normal((q1_at_t-t*q1_slope, q1_slope, *q2)))
    output = fit_output(source, shape)
    if output is not None:
        return shape, output


def direct_runner(model):
    """Compile sparse arithmetic into Horner evaluation with no Fraction on integral fits."""
    terms, coefficients = model
    by_a = defaultdict(dict)
    for (a, b), coefficient in zip(terms, coefficients):
        if coefficient:
            by_a[a][b] = coefficient
    groups = [tuple(by_a[a].get(b, 0) for b in range(max(by_a[a], default=0)+1))
              for a in range(max(by_a, default=0)+1)]

    def run(point):
        x, y = point
        out = 0
        for values in reversed(groups):
            out = out*x + polynomial(values, y)
        return out

    return run


def reduced_runner(pair):
    shape, output = pair
    coordinate = direct_runner(shape)
    return lambda point: polynomial(output, coordinate(point))


def identical(left, right, max_degree):
    if max_degree > 6:
        raise ValueError("outside supplied polynomial class")
    # A polynomial of total degree d is identified by d+1 rows of lengths
    # d+1, d, ..., 1, using distinct x and y coordinates (strip one factor
    # in y after each identically zero row).
    return all(left((x, y)) == right((x, y)) for y in range(max_degree+1)
               for x in range(max_degree+1-y))
