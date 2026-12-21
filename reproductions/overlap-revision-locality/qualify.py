"""Grade local graph repair independently and measure its complete replay cost."""

import argparse
import json
from random import Random
from statistics import median
from time import perf_counter_ns

from batch import checked_residual, conventional_mask, fixed_mask
from flow import feasible_anchor, scalable_ledger
from oracle_panel import held_families, literal_margins, literal_mask, literal_worlds
from scoped import ScopedMask, UnrestrictedRepair, repair_receipt


def signed_change(previous, current):
    return {index: new - old for index, (old, new) in enumerate(zip(previous, current, strict=True))
            if new != old}


def exact_controls():
    states = cells = transitions = 0
    for _, size, edges, bounds in held_families():
        groups = literal_worlds(size, edges, bounds)
        samples = [(margins, values, literal_mask(worlds))
                   for margins, worlds in groups.items() for values in worlds]
        if not samples:
            continue
        source, initial, _ = samples[0]
        states_by_policy = [ScopedMask(0, edges, bounds, source, initial, proof=proof)
                            for proof in (None, 'first', 'reserve', 'churn')]
        for revision, (current, values, expected) in enumerate(samples, start=1):
            for held in states_by_policy:
                changes = ((i, *bounds[i], new) for i, (old, new) in enumerate(zip(held.anchor, values))
                           if old != new)
                held.advance(revision, changes, signed_change(held.margins, current))
                assert tuple(held.mask) == expected
                assert tuple(held.answer(revision, i) for i in range(len(edges))) == tuple(
                    value if known else None for value, known in zip(values, expected, strict=True))
            states += 1
            cells += len(edges)
            transitions += revision > 1

    # Closing a cross-component directed cycle can change formerly exact cells.
    edges = ((0, 2), (1, 3), (0, 3), (1, 2))
    bounds = ((0, 3), (0, 3), (0, 3), (0, 0))
    held = ScopedMask(0, edges, bounds, (1, 1, -1, -1), (1, 1, 0, 0))
    assert held.mask == [True] * 4
    switched, examined, _ = held.advance(1, ((3, 0, 3, 0),), {})
    assert switched == 1 and examined == 4 and held.mask == [False] * 4
    try:
        held.advance(2, ((0, 0, 3, 2),), {})
    except ValueError:
        assert held.revision == 1 and held.anchor == [1, 1, 0, 0]
    else:
        raise AssertionError("incomplete signed receipts accepted")

    # Find a direction outside the two certificates in a square. Removing
    # only that direction preserves its SCC everywhere; removing its last
    # direction changes weak bridges, and must defeat the old certificate.
    edges = ((0, 2), (1, 3), (0, 3), (1, 2))
    bounds = ((0, 2),) * 4
    anchor = (1,) * 4
    margins = (2, 2, -2, -2)
    for proof in ('first', 'reserve', 'churn'):
        held = ScopedMask(0, edges, bounds, margins, anchor, proof=proof)
        chosen = set.union(*held.trees.values())
        index, flip = divmod(min(set(range(8)) - chosen), 2)
        tail, head = edges[index]
        delta = 1 if flip == 0 else -1
        switched, examined, _ = held.advance(1, ((index, 0, 2, 1 + delta),), {tail: delta, head: -delta})
        assert switched == 1 and examined == 0 and not any(held.mask)
        fixed = held.anchor[index]
        switched, examined, _ = held.advance(2, ((index, fixed, fixed, fixed),), {})
        assert switched == 1 and examined == 4 and all(held.mask)
    return states, cells, transitions


def pin_unpin_control():
    width = 16
    size = 2 * width
    edges = tuple((row, width + (row + col) % width) for row in range(width) for col in (0, 1))
    bounds = ((0, 2),) * len(edges)
    margins = (2,) * width + (-2,) * width
    initial = feasible_anchor(size, edges, bounds, margins)
    assert initial[0] != 1, 'the sender fixture must exercise a clipped witness and a residual correction'
    planner = UnrestrictedRepair(size, edges)
    for proof in (None, 'first', 'reserve', 'churn'):
        state = ScopedMask(0, edges, bounds, margins, initial, proof=proof)
        for revision in range(1, 13):
            pinned = revision % 2 == 1
            target = 2 * ((revision - 1) // 2)
            lo, hi = (1, 1) if pinned else (0, 2)
            patch = repair_receipt(planner, state, {}, ((target, lo, hi),))
            _, examined, _ = state.advance(revision, patch, {})
            assert examined == size and state.mask == [pinned] * len(edges)
            assert state.proof_hits == 0 and len(state.groups) == 1
            assert tuple(state.margins) == margins
    return size, len(edges), 12


def panel(islands, blocks, seed, revisions, *, bridge=False):
    """Seal independent ledger values before any batch method runs."""
    random = Random(seed)
    edges, bounds, values, margins = [], [], [], []
    for island in range(islands):
        _, support, local_bounds, local_margins, actual = scalable_ledger(blocks, seed + 751 * island)
        offset = len(margins)
        edges.extend((tail + offset, head + offset) for tail, head in support)
        bounds.extend(local_bounds)
        values.extend(actual)
        margins.extend(local_margins)

    # Both endpoint roles are known from the permitted support. Pinned
    # inter-island cells can become variably eligible only in the merge control.
    link = None
    if bridge:
        if islands < 2:
            raise ValueError("merge control needs two islands")
        offset = len(margins) // islands
        tail_one, head_one = edges[0]
        tail_two, head_two = next(edge for edge in edges if edge[0] >= offset)
        link = len(edges)
        edges.extend(((tail_one, head_two), (tail_two, head_one)))
        bounds.extend(((0, 0), (0, 0)))
        values.extend((0, 0))

    original = (len(margins), tuple(edges), tuple(bounds), tuple(margins))
    snapshots = []
    for revision in range(1, revisions + 1):
        before = margins.copy()
        bound_patch = ()
        if link is not None and revision == revisions // 2:
            bound_patch = ((link, 0, 1), (link + 1, 0, 1))
            for edge, lo, hi in bound_patch:
                bounds[edge] = lo, hi
            # With valid receipt updates, the whole-cross-change branch must
            # verify the new component graph before issuing any learned result.
        else:
            for _ in range(3 if revision % 11 == 0 else 1):
                index = random.randrange(len(edges))
                lo, hi = bounds[index]
                value = values[index]
                change = random.choice((-1, 1))
                if not lo <= value + change <= hi:
                    change = -change
                if not lo <= value + change <= hi:
                    continue
                tail, head = edges[index]
                values[index] += change
                margins[tail] += change
                margins[head] -= change
        targets = tuple(random.sample(range(len(edges)), min(16, len(edges))))
        snapshots.append((signed_change(before, margins), tuple(values), targets, bound_patch))
    return original, snapshots


def run(problem, notices, policy, grade=None):
    size, edges, bounds, margins = problem
    planner = UnrestrictedRepair(size, edges)
    proof = policy if policy in ('first', 'reserve', 'churn') else None
    learner = ScopedMask(0, edges, bounds, margins, feasible_anchor(size, edges, bounds, margins),
                         locality=policy != 'full', proof=proof)
    activity_changes = vertices = cells = 0
    results = []
    for revision, (delta, _, targets, bound_patch) in enumerate(notices, start=1):
        if bound_patch:
            # The optional held control only widens intervals. Existing valid
            # witnesses remain feasible before any further margin delta.
            assert not delta
            patch = tuple((index, lo, hi, learner.anchor[index]) for index, lo, hi in bound_patch)
        else:
            patch = planner.plan(learner.bounds, learner.anchor, delta)
        switches, visited, inspected = learner.advance(revision, patch, delta)
        activity_changes += bool(switches)
        vertices += visited
        cells += inspected
        results.append(tuple(learner.answer(revision, index) for index in targets))
        if grade is not None:
            grade(revision, learner)
    return tuple(results), (activity_changes, vertices, cells, learner.proof_hits)


def measure(islands, blocks, seed, revisions, iterations, *, bridge=False):
    problem, notices = panel(islands, blocks, seed, revisions, bridge=bridge)

    def grade(revision, state):
        size, edges, _, _ = problem
        cold_anchor = feasible_anchor(size, edges, state.bounds, state.margins)
        graph = checked_residual(size, edges, state.bounds, state.margins, cold_anchor)
        expected = fixed_mask(graph)
        if size < 150:
            assert conventional_mask(graph) == expected
        assert tuple(state.mask) == expected
        actual = notices[revision - 1][1]
        assert all(not known or value == actual[index]
                   for index, (value, known) in enumerate(zip(state.anchor, state.mask, strict=True)))

    controls = ('full', 'scoped', 'first', 'reserve', 'churn')
    reference, full_work = run(problem, notices, 'full', grade)
    cost = {'full': full_work}
    for method in controls[1:]:
        candidate, cost[method] = run(problem, notices, method, grade)
        assert candidate == reference
    if bridge:
        assert all(r[1] >= problem[0] for r in cost.values())
    random = Random(seed)
    result = {'islands': islands, 'blocks': blocks, 'seed': seed, 'revisions': revisions,
              'bridge': bridge, 'answers': sum(map(len, reference)),
              'revision_work': cost, 'time_ns': {method: [] for method in controls}}
    for _ in range(iterations):
        methods = list(controls)
        random.shuffle(methods)
        for method in methods:
            started = perf_counter_ns()
            values, _ = run(problem, notices, method)
            result['time_ns'][method].append(perf_counter_ns() - started)
            assert values == reference
    result['median_ns'] = {key: median(times) for key, times in result['time_ns'].items()}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--small', action='store_true')
    parser.add_argument('--verify', action='store_true', help='run exact controls without timing')
    args = parser.parse_args()
    result = {'independent_literal': exact_controls(), 'pin_unpin_control': pin_unpin_control(), 'cases': []}
    shapes = [] if args.verify else [(12, 8, False), (48, 8, False), (1, 96, False), (12, 8, True)]
    if args.small:
        shapes = [(3, 4, False), (2, 3, True)]
    for islands, blocks, bridge in shapes:
        for seed in (41759, 71087) if not args.small else (41759,):
            result['cases'].append(measure(islands, blocks, seed,
                                           60 if not args.small else 12,
                                           5 if not args.small else 1, bridge=bridge))
    print(json.dumps(result, indent=2))
