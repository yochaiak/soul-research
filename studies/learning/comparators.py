"""Conventional seven-switch controls. No Engine, generator, or seed inputs.

Source scan knows the upper degree bound. Target inference knows the two-family
distribution. It takes the observed settings as fixed and does not condition on
rejection of duplicates across tables, which would require extra side information.
"""
from functools import lru_cache
from math import comb


# Subsets of a term with up to three switches also have weight at most three.
_PROBES = tuple(x for x in range(128) if x.bit_count() <= 3)
_SUBSETS = tuple((1 << term.bit_count(), tuple(x for x in _PROBES if x & term == x))
                 for term in _PROBES if term)


def scan(tables):
    """Read exactly 64 labels per panel and report cumulative nonconstant orders."""
    masks, orders = [], 0
    for table in tables:
        labels = {x: int(table[x]) for x in _PROBES}
        for bit, subset in _SUBSETS:
            if sum(labels[x] for x in subset) % 2:
                orders |= bit
        masks.append(orders)
    return masks


@lru_cache(maxsize=None)
def _features(n, degrees):
    # Bit zero is reserved for a binary observation in an augmented equation.
    terms = [t for t in range(1 << n) if not t or t.bit_count() in degrees]
    rows = tuple(sum(1 << j for j, t in enumerate(terms, 1) if x & t == t)
                 for x in range(1 << n))
    return len(terms), rows


def _linear(n, degrees, obs):
    """Count all fits and those lighting each setting, allowing empty groups."""
    width, rows = _features(n, degrees)
    basis = {}

    def reduce_row(row):
        while row > 1:
            pivot = basis.get(row.bit_length())
            if pivot is None:
                break
            row ^= pivot
        return row

    for x, y in obs:
        residual = reduce_row(rows[x] | y)
        if residual == 1:
            return 0, [0] * len(rows)
        if residual:
            basis[residual.bit_length()] = residual
    count = 1 << (width - len(basis))
    # Every independent query halves the solutions. A dependent query is fixed.
    ones = [count // 2 if r > 1 else r * count for r in map(reduce_row, rows)]
    return count, ones


def _counts(n, obs):
    """Enforce nonempty singleton and interaction sets by inclusion-exclusion."""
    constant, c1 = _linear(n, (), obs)
    linear, l1 = _linear(n, (1,), obs)
    result = []
    for d in (2, 3):
        high, h1 = _linear(n, (d,), obs)
        full, f1 = _linear(n, (1, d), obs)
        fits = full - linear - high + constant
        ones = [f - l - h + c for f, l, h, c in zip(f1, l1, h1, c1)]
        population = 2 * ((1 << n) - 1) * ((1 << comb(n, d)) - 1)
        result.append((population, fits, ones))
    return result


def _decide(families):
    def status(total, ones):
        return ''.join('?' if not total or 0 < v < total else '1' if v else '0'
                       for v in ones)

    (p, a, u), (q, b, v) = families
    support = status(a + b, [i + j for i, j in zip(u, v)])
    # Equal family priors. Compare a/p and b/q exactly, including equal evidence.
    decision = support
    if a * q > b * p:
        decision = status(a, u)
    elif b * p > a * q:
        decision = status(b, v)
    return {'support': support, 'map_family': decision}


def strong(obs):
    """Return all-family unanimity and most-likely-family unanimity, 128 each.

    In case of a tied posterior use all surviving families. With no fits abstain
    everywhere. All predictors see the same data, including the order of rows.
    """
    return _decide(_counts(7, tuple(obs)))
