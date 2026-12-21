"""Independent literal and per-target oracles for bounded integral ledgers."""

from collections import defaultdict
from itertools import product
from random import Random


def literal_margins(vertex_count, edges, anchor):
    """Sum the incidences directly, independently of residual graph logic."""
    return tuple(
        sum(value for (tail, _), value in zip(edges, anchor, strict=True) if tail == v)
        - sum(value for (_, head), value in zip(edges, anchor, strict=True) if head == v)
        for v in range(vertex_count)
    )


def literal_worlds(vertex_count, edges, bounds):
    """Enumerate every integer ledger and group worlds by observable margins."""
    if len(edges) != len(bounds):
        raise ValueError("one bound per cell required")
    if any(not 0 <= lo <= hi for lo, hi in bounds):
        raise ValueError("expected integral nonnegative bounds")
    if any(not 0 <= tail < vertex_count or not 0 <= head < vertex_count or tail == head
           for tail, head in edges):
        raise ValueError("expected valid distinct edge endpoints")
    buckets = defaultdict(list)
    for anchor in product(*(range(lo, hi + 1) for lo, hi in bounds)):
        buckets[literal_margins(vertex_count, edges, anchor)].append(anchor)
    return dict(buckets)


def literal_mask(worlds):
    """One True precisely when every consistent world agrees about that cell."""
    if not worlds:
        raise ValueError("cannot infer a value from infeasible evidence")
    return tuple(len(set(values)) == 1 for values in zip(*worlds, strict=True))


def literal_directions(worlds, anchor):
    if anchor not in worlds:
        raise ValueError("anchor must be a world compatible with the observed evidence")
    return tuple(
        (max(values) > current, min(values) < current)
        for values, current in zip(zip(*worlds, strict=True), anchor, strict=True)
    )


def residual_directions(edges, bounds, anchor):
    """Independent exact search, once per movable direction per target."""
    arcs = []
    for (tail, head), (lo, hi), value in zip(edges, bounds, anchor, strict=True):
        if not lo <= value <= hi:
            raise ValueError("infeasible anchor for cell limits")
        arcs.append(((tail, head) if value < hi else None,
                     (head, tail) if lo < value else None))

    def reaches(start, finish, excluded_cell):
        pending = [start]
        visited = {start}
        while pending:
            current = pending.pop()
            for index, pair in enumerate(arcs):
                if index == excluded_cell:
                    continue
                for arc in pair:
                    if arc is not None and arc[0] == current and arc[1] not in visited:
                        if arc[1] == finish:
                            return True
                        visited.add(arc[1])
                        pending.append(arc[1])
        return False

    return tuple(
        (forward is not None and reaches(head, tail, index),
         backward is not None and reaches(tail, head, index))
        for index, ((tail, head), (forward, backward)) in enumerate(zip(edges, arcs, strict=True))
    )


def held_families(seed=2779397001):
    """Yield (name, vertex_count, edges, bounds), with no certificate labels."""
    square = ((0, 2), (0, 3), (1, 2), (1, 3))
    yield "empty-isolates", 6, (), ()
    yield "one-cell-with-isolates", 6, ((3, 2),), ((0, 2),)
    yield "square", 4, square, ((0, 2),) * 4
    yield "pinned-square", 4, square, ((1, 1),) + ((0, 2),) * 3
    yield "separate-components", 8, (*square, (5, 6)), ((0, 2),) * 5
    yield "seven-edge", 6, ((0, 3), (0, 4), (1, 4), (1, 5), (2, 5), (2, 3), (2, 4)), (
        (0, 2), (0, 1), (0, 3), (2, 3), (0, 2), (0, 1), (1, 2))

    rng = Random(seed)
    for panel in range(64):
        left, right = (rng.randrange(2, 4), rng.randrange(2, 4))
        n = left + right + rng.randrange(3)
        labels = rng.sample(range(n), n)
        edges = [(labels[u], labels[left + v]) for u in range(left) for v in range(right)
                 if rng.random() < 0.67]
        rng.shuffle(edges)
        bounds = []
        for _ in edges:
            low = rng.randrange(3)
            bounds.append((low, low + rng.randrange(3)))
        yield f"held-{panel:02d}", n, tuple(edges), tuple(bounds)


def explicit_controls():
    """Yield names and anchor controls with hand-checked direction labels."""
    square = ((0, 2), (0, 3), (1, 2), (1, 3))
    both = (True, True)
    increase = (True, False)
    decrease = (False, True)
    fixed = (False, False)
    yield "reciprocal-pair-is-not-circulation", 6, ((3, 2),), ((0, 2),), (1,), (fixed,)
    yield "scc-local-bridge-with-weak-alternative", 4, square, ((0, 2),) * 4, (1, 0, 0, 0), (fixed,) * 4
    yield "only-decrease-interior", 4, square, ((0, 2),) * 4, (1, 0, 0, 2), (
        decrease, increase, increase, decrease)
    yield "only-increase-interior", 4, square, ((0, 2),) * 4, (1, 2, 2, 0), (
        increase, decrease, decrease, increase)
    yield "full-residual-square", 4, square, ((0, 2),) * 4, (1, 1, 1, 1), (both,) * 4
    yield "pinned-cell-with-scc-endpoints", 4, square, ((1, 1),) + ((0, 2),) * 3, (1, 1, 1, 1), (fixed,) * 4


def check_oracles():
    for name, n, edges, bounds, anchor, expected in explicit_controls():
        worlds = literal_worlds(n, edges, bounds)[literal_margins(n, edges, anchor)]
        if literal_directions(worlds, anchor) != expected or residual_directions(edges, bounds, anchor) != expected:
            raise AssertionError(name)
    possible = literal_worlds(4, ((0, 2), (1, 3)), ((0, 2), (0, 0)))
    if (1, 1, -1, -1) in possible:
        raise AssertionError("balanced evidence can be infeasible")

    families = observations = anchors = cells = exact = nonexact = 0
    for name, n, edges, bounds in held_families():
        families += 1
        for margins, worlds in literal_worlds(n, edges, bounds).items():
            observations += 1
            expected = literal_mask(worlds)
            mins = tuple(min(vs) for vs in zip(*worlds, strict=True))
            maxes = tuple(max(vs) for vs in zip(*worlds, strict=True))
            for anchor in worlds:
                anchors += 1
                cells += len(edges)
                exact += sum(expected)
                nonexact += len(edges) - sum(expected)
                literal = tuple((v < hi, lo < v) for v, lo, hi in zip(anchor, mins, maxes, strict=True))
                reached = residual_directions(edges, bounds, anchor)
                if reached != literal or tuple(not any(ds) for ds in reached) != expected:
                    raise AssertionError((name, margins, anchor, literal, reached))
    return families, observations, anchors, cells, exact, nonexact


if __name__ == "__main__":
    counts = check_oracles()
    print("Six directed controls and one infeasible-evidence control agree.")
    print("families, observations, anchors, cell comparisons, exact, nonexact")
    print(*counts)
