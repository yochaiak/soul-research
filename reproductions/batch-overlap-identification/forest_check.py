"""Independent margin and residual-pattern checks for forest witness transfers."""

from random import Random

from forest import InteriorForest
from oracle_panel import literal_margins, residual_directions


def verify_plan(vertex_count, edges, bounds, anchor, margin_changes, patch):
    result = list(anchor)
    for edge, lo, hi, value in patch:
        if (lo, hi) != bounds[edge] or not lo < value < hi:
            raise AssertionError("plan changed an original bound or touched its endpoint")
        result[edge] = value
    before = literal_margins(vertex_count, edges, anchor)
    after = tuple(value + margin_changes.get(v, 0) for v, value in enumerate(before))
    if literal_margins(vertex_count, edges, result) != after:
        raise AssertionError("plan changed incorrect signed margins")
    if residual_directions(edges, bounds, anchor) != residual_directions(edges, bounds, result):
        raise AssertionError("plan changed exact directions")
    return tuple(result)


def refuse(forest, bounds, anchor, changes, reason):
    try:
        forest.plan(bounds, anchor, changes)
    except ValueError as error:
        if str(error) != reason:
            raise
    else:
        raise AssertionError("forest accepted an invalid transfer")


def explicit_cases():
    # The two conceptual transfers cancel along the intermediate edge.
    edges = ((0, 5), (2, 4), (2, 5))
    bounds = ((0, 7),) * len(edges)
    anchor = (3, 3, 3)
    forest = InteriorForest(6, edges, bounds, anchor)
    delta = {0: 1, 2: 1, 4: -1, 5: -1}
    result = verify_plan(6, edges, bounds, anchor, delta, forest.plan(bounds, anchor, delta))
    if result != (4, 4, 3) or forest.plan(bounds, anchor, ((0, 2), (0, -2))):
        raise AssertionError("paired or explicit cancellation changed a common stem")

    disjoint = ((0, 2), (1, 3))
    bounds = ((0, 7), (0, 7))
    anchor = (0, 3)
    forest = InteriorForest(5, disjoint, bounds, anchor)
    blocked = "signed margin change escapes its interior component"
    refuse(forest, bounds, anchor, {0: 1, 2: -1}, blocked)
    refuse(forest, bounds, anchor, {1: 1, 4: -1}, blocked)

    # The retained shortest tree edge lacks slack, but an alternate cycle shares
    # the same exact residual pattern and attains the requested new margins.
    square = ((0, 2), (0, 3), (1, 2), (1, 3))
    bounds = ((0, 5),) * len(square)
    anchor = (4, 2, 2, 2)
    forest = InteriorForest(4, square, bounds, anchor)
    delta = {0: 1, 2: -1}
    refuse(forest, bounds, anchor, delta, "interior route touches a cell limit")
    alternate = ((1, 0, 5, 3), (2, 0, 5, 3), (3, 0, 5, 1))
    verify_plan(4, square, bounds, anchor, delta, alternate)


def held_revision_families():
    rng = Random(14577491)
    for _ in range(256):
        edges = [(r, c) for r in range(4) for c in range(4, 8) if rng.random() < 0.75]
        bounds = tuple((0, rng.randrange(3, 8)) for _ in edges)
        anchor = tuple(rng.randrange(hi + 1) for _, hi in bounds)
        old_margins = literal_margins(8, edges, anchor)
        deltas = []
        for _ in range(4):
            held = [x + rng.choice((-1, 0, 1)) if 1 < x < hi - 1 else x
                    for x, (_, hi) in zip(anchor, bounds)]
            new_margins = literal_margins(8, edges, held)
            delta = {v: new - old for v, (old, new) in enumerate(zip(old_margins, new_margins))
                     if old != new}
            deltas.append(delta)
        yield edges, bounds, anchor, tuple(deltas)


def seeded_cases():
    accepted = refused = 0
    for edges, bounds, anchor, deltas in held_revision_families():
        forest = InteriorForest(8, edges, bounds, anchor)
        for delta in deltas:
            try:
                plan = forest.plan(bounds, anchor, delta)
            except ValueError:
                refused += 1
                continue
            accepted += 1
            verify_plan(8, edges, bounds, anchor, delta, plan)
    return accepted, refused


if __name__ == "__main__":
    explicit_cases()
    accepted, refused = seeded_cases()
    print("four cancellation/one-way/component/alternative-cycle controls pass")
    print(f"seeded feasible sign-preserving revisions: {accepted} accepted, {refused} conservative fallbacks")
