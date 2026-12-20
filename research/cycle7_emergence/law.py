"""One reversible contact everywhere; no objective, mode or directional branch."""
from itertools import permutations

P = tuple(permutations(range(3)))


def table(nonabelian):
    if nonabelian:
        return tuple(tuple(P.index(tuple(a[k] for k in b)) for b in P) for a in P)
    return tuple(tuple((a + b) % 6 for b in range(6)) for a in range(6))


def pass_path(field, path, cargo, mul):
    """Update the actual medium in place according to T(c,r)=(cr,c)."""
    for index in path:
        resident = field[index]
        field[index] = cargo
        cargo = mul[cargo][resident]
    return cargo


def undo_path(field, path, outlet, mul):
    """Mathematical inverse, requiring the previous exterior output."""
    cargo = outlet
    for index in reversed(path):
        incoming = field[index]
        inverse = mul[incoming].index(0)
        field[index] = mul[inverse][cargo]
        cargo = incoming
    return cargo


def row_path(width, y):
    return tuple(y * width + j for j in range(width))


def column_path(width, height, x):
    return tuple(y * width + x for y in range(height))
