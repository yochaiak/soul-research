"""Adaptive affine transfer with a declared polynomial certification domain."""
from fractions import Fraction
from functools import cache
from math import gcd, lcm, prod

from discover import direct_runner, grid_interp, polynomial, powers


KNOTS = (0, 1, -1, 2, -2, 3, -3)
CERTIFICATE = tuple((x, y) for j, y in enumerate(KNOTS) for x in KNOTS[:7-j])
RANK2 = ((0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1))
INVERSE_LIMIT = 1 << 48


class Unsupported(ValueError):
    pass


def certified_increasing(coefficients):
    if len(coefficients) == 2:
        return coefficients[1] > 0
    if len(coefficients) == 4:
        _, linear, square, cube = coefficients
        return cube > 0 and square*square < 3*cube*linear
    return False


def invert(response, y):
    """Exact monotone inversion on the bounded integer coordinates."""
    origin = response(0)
    if y == origin:
        return 0
    low, high = ((0, 1) if y > origin else (-1, 0))
    while response(low) > y and -low < INVERSE_LIMIT:
        low *= 2
    while response(high) < y and high < INVERSE_LIMIT:
        high *= 2
    while low <= high:
        mid = (low + high) // 2
        value = response(mid)
        if value == y:
            return mid
        if value < y:
            low = mid + 1
        else:
            high = mid - 1
    raise Unsupported("response is outside the acquired integer image")


def active_completion(get):
    """Recover six quadratic coefficients using a certified rank-one prior."""
    f = get((0,0))
    xp, xm = get((1,0)), get((-1,0))
    a = Fraction(xp+xm-2*f,2)
    d = Fraction(xp-xm,2)
    yp = get((0,1))
    if a:
        b = get((1,1))-xp-yp+f
        c = Fraction(b*b,4*a)
        e = yp-c-f
    else:
        # On a rank-one symmetric Hessian a zero diagonal annihilates
        # that entire row. The other diagonal is the eligible pivot.
        b = 0
        ym = get((0,-1))
        c = Fraction(yp+ym-2*f,2)
        e = Fraction(yp-ym,2)
        if not c:
            raise Unsupported("rank-one pivot not found")
    return f,d,e,a,b,c


def full_quadratic(get):
    """Conventional exact template transfer using all six independent points."""
    f, xp, xm, yp, ym, joint = (get(p) for p in RANK2)
    return (f, Fraction(xp-xm,2), Fraction(yp-ym,2), Fraction(xp+xm-2*f,2),
            joint-xp-yp+f, Fraction(yp+ym-2*f,2))


def fixed_pivot_completion(get):
    """Conventional known-pivot Schur completion, with a six-point fallback."""
    f, xp, xm, yp, joint = (get(p) for p in RANK2[:4]+((1,1),))
    a = Fraction(xp+xm-2*f,2)
    if not a:
        return full_quadratic(get)
    b = joint-xp-yp+f
    c = Fraction(b*b,4*a)
    return f,Fraction(xp-xm,2),yp-c-f,a,b,c


def classify_parabolic(coefficients):
    _, d, e, a, b, c = coefficients
    if not (a or b or c) or b*b != 4*a*c:
        return False
    return (2*a*e-b*d if a else d) != 0


def informative_axis(coefficients):
    _, d, e, a, b, _ = coefficients
    if not classify_parabolic(coefficients):
        raise Unsupported("quadratic has no parabolic axis")
    if not a:
        return (1,0)
    x, y = Fraction(-b), Fraction(2*a)
    nx, ny = x.numerator*y.denominator, y.numerator*x.denominator
    factor = gcd(nx,ny)
    return nx//factor, ny//factor


def quadrant(coefficients):
    f,d,e,a,b,c = (int(v) if v.denominator == 1 else v for v in coefficients)

    def run(point):
        x, y = point
        return f + x*(d+a*x+b*y) + y*(e+c*y)

    return run


def polynomial_on_grid(receipts):
    model = grid_interp([(point,receipts(point)) for point in CERTIFICATE])
    if model is None:
        raise Unsupported("inconsistent degree-six certificate")
    return direct_runner(model)


@cache
def grid_weights():
    """Precompute exact triangular Newton-to-monomial interpolation."""
    terms = powers(6)
    index = {p:i for i,p in enumerate(CERTIFICATE)}
    basis = [(1,)]
    inverse = []
    for j,knot in enumerate(KNOTS):
        inverse.append(tuple(Fraction(1,prod(KNOTS[k]-KNOTS[l]
                                             for l in range(j+1) if l != k))
                             for k in range(j+1)))
        if j < 6:
            before = basis[-1]
            basis.append((-knot*before[0],)+tuple(before[i-1]-knot*before[i]
                                                  for i in range(1,len(before)))+(before[-1],))
    out = []
    for a,b in terms:
        row = [Fraction(0) for _ in CERTIFICATE]
        for i,j in terms:
            if a > i or b > j or not basis[i][a] or not basis[j][b]:
                continue
            scale = basis[i][a]*basis[j][b]
            for p,left in enumerate(inverse[i]):
                for q,right in enumerate(inverse[j]):
                    row[index[KNOTS[p],KNOTS[q]]] += scale*left*right
        divisor = lcm(*(v.denominator for v in row))
        weights = tuple((k,int(v*divisor)) for k,v in enumerate(row) if v)
        out.append((weights,divisor))
    return tuple(out)


def compiled_grid(receipts):
    values = [receipts(point) for point in CERTIFICATE]
    coefficients = []
    for weights,denominator in grid_weights():
        numerator = sum(values[i]*weight for i,weight in weights)
        if numerator % denominator:
            coefficients.append(Fraction(numerator,denominator))
        else:
            coefficients.append(numerator//denominator)
    return direct_runner((powers(6),tuple(coefficients)))


class Oracle:
    def __init__(self, execute):
        self.execute = execute
        self.values = {}

    def __call__(self, point):
        if point not in self.values:
            self.values[point] = self.execute(point)
        return self.values[point]


FITTERS = {'active-five':active_completion,'full-six':full_quadratic,
           'fixed-pivot':fixed_pivot_completion}


def transfer(authority, outer, method, trusted=False, expected_class=True):
    """Return exact prediction relative to the promised input class."""
    if method in ('direct-grid','compiled-grid'):
        run = compiled_grid if method == 'compiled-grid' else polynomial_on_grid
        return run(authority), method, None, len(authority.values)
    if trusted and (not expected_class or not certified_increasing(outer)):
        raise Unsupported("a trusted transfer needs the acquired usable contract")
    f = lambda q: polynomial(outer,q)
    q = None
    if certified_increasing(outer):
        get = lambda point: invert(f, authority(point))
        try:
            coefficients = FITTERS[method](get)
            if expected_class and not classify_parabolic(coefficients):
                raise Unsupported("wrong affine invariants")
            q = quadrant(coefficients)
        except Unsupported:
            if trusted:
                raise
    acquired = len(authority.values)
    if q is not None:
        predicted = lambda point: f(q(point))
        if trusted or all(predicted(point) == authority(point) for point in CERTIFICATE):
            return predicted, 'reused', coefficients, acquired
    return compiled_grid(authority), 'fallback-grid', None, acquired
