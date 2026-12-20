"""Separate scalar group operations and exact causal-cone reconstruction."""
from itertools import permutations

PERM = tuple(permutations((0, 1, 2)))


def product(a, b, nonabelian):
    if nonabelian:
        x, y = PERM[a], PERM[b]
        return PERM.index((x[y[0]], x[y[1]], x[y[2]]))
    return (a + b) % 6


def encode(history, nonabelian, count=None):
    """Induction on relevant history length, without simulating initial field."""
    prefix = []
    for newest in history:
        next_prefix = [newest]
        for previous in prefix:
            newest = product(newest, previous, nonabelian)
            next_prefix.append(newest)
            if count is not None:
                count[0] += 1
        prefix = next_prefix
    return prefix


def decode(prefix, nonabelian):
    """Recover chronological history from any complete triangular prefix."""
    newest_first = []
    for target in prefix:
        known = encode([0] + list(reversed(newest_first)), nonabelian)[-1]
        oldest = next(a for a in range(6) if product(known, a, nonabelian) == target)
        newest_first.append(oldest)
    return list(reversed(newest_first))


def combine(tokens, nonabelian, cargo=0, count=None):
    for token in tokens:
        cargo = product(cargo, token, nonabelian)
        if count is not None:
            count[0] += 1
    return cargo


def conventional_all(histories, nonabelian):
    """Optimal causal-cone history pass, then ordinary grouped products."""
    ops = [0]
    rows = [encode(history, nonabelian, ops) for history in histories]
    answers = [combine(column, nonabelian, count=ops) for column in zip(*rows)]
    return rows, answers, ops[0]
