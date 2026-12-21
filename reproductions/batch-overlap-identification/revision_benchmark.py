"""Compare margin-only reuse and cached conventional repair on frozen ledgers."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from flow import feasible_anchor, scalable_ledger
from revision import RetainedMask


def freeze_trace(blocks, seed, revisions):
    """Generate signed notices and seal actual worlds before any method runs."""
    n, edges, bounds, margins, initial = scalable_ledger(blocks, seed)
    rng = Random(seed ^ 71791)
    actual = list(initial)
    current = list(margins)
    notices = []
    for revision in range(1, revisions + 1):
        changed = defaultdict(int)
        for _ in range(3 if revision % 5 == 0 else 1):
            edge = rng.randrange(len(edges))
            lo, hi = bounds[edge]
            value = actual[edge]
            delta = rng.choice((-1, 1))
            if not lo <= value + delta <= hi:
                delta = -delta
            if not lo <= value + delta <= hi:
                continue
            actual[edge] += delta
            tail, head = edges[edge]
            changed[tail] += delta
            changed[head] -= delta
        sparse = {vertex: delta for vertex, delta in changed.items() if delta}
        for vertex, delta in sparse.items():
            current[vertex] += delta
        targets = tuple(rng.sample(range(len(edges)), min(24, len(edges))))
        notices.append((sparse, tuple(current), targets, tuple(actual)))
    return n, edges, bounds, margins, notices


def run_method(problem, planner_types, grade=None):
    n, edges, bounds, first_margins, notices = problem

    def rebuild(number, margins):
        solved = feasible_anchor(n, edges, bounds, margins)
        state = RetainedMask(number, edges, bounds, margins, solved)
        planners = tuple(make(n, edges, bounds, solved) for make in planner_types)
        return state, planners

    state, planners = rebuild(0, first_margins)
    chosen = defaultdict(int)
    responses = []
    for revision, (delta, current_margins, targets, _) in enumerate(notices, start=1):
        for planner in planners:
            try:
                moves = planner.plan(state.bounds, state.anchor, delta)
            except ValueError:
                chosen['refused_' + type(planner).__name__] += 1
                continue
            if state.advance(revision, moves, delta):
                raise AssertionError('a strict repair changed the residual support')
            chosen[type(planner).__name__] += 1
            break
        else:
            state, planners = rebuild(revision, current_margins)
            chosen['rebuilt'] += 1
        responses.append(tuple(state.answer(revision, index) for index in targets))
        if grade is not None:
            grade(revision, state)
    return tuple(responses), dict(chosen)


def compare(problem, arms, repeats, seed):
    notices = problem[-1]
    fixed_sets = []

    def grade_cold(revision, state):
        fixed_sets.append(state.mask)
        grade(revision, state)

    def grade(revision, state):
        actual = notices[revision - 1][-1]
        if state.mask != fixed_sets[revision - 1] or any(
            known and state.anchor[index] != actual[index] for index, known in enumerate(state.mask)
        ):
            raise AssertionError(('revision classification', revision))

    expected, _ = run_method(problem, (), grade_cold)
    outcomes = {}
    for name, planners in arms.items():
        responses, counts = run_method(problem, planners, grade)
        if responses != expected:
            raise AssertionError(('revision answers', name))
        outcomes[name] = counts

    rng = Random(seed)
    orders = []
    observations = {name: [] for name in arms}
    for _ in range(repeats):
        order = list(arms)
        rng.shuffle(order)
        orders.append(order)
        for name in order:
            started = perf_counter_ns()
            responses, counts = run_method(problem, arms[name])
            elapsed = perf_counter_ns() - started
            if responses != expected or counts != outcomes[name]:
                raise AssertionError(('paired revision answers', name))
            observations[name].append(elapsed)
    return {
        'decisions_scored': sum(len(x) for x in expected), 'planning_outcomes': outcomes,
        'orders': orders, 'lifetime_ns': observations,
        'lifetime_median_ns': {name: median(values) for name, values in observations.items()},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle_dir', type=Path, nargs="?", default=Path(__file__).resolve().parent)
    parser.add_argument('--blocks', type=int, default=128)
    parser.add_argument('--revisions', type=int, default=45)
    parser.add_argument('--repeat', type=int, default=5)
    parser.add_argument('--seeds', type=int, nargs='+', default=(61001, 61021, 61031))
    args = parser.parse_args()
    if min(args.blocks, args.revisions, args.repeat) < 1:
        parser.error('positive blocks, revisions and repetitions required')
    sys.path.append(str(args.oracle_dir.resolve()))
    from forest import InteriorForest
    from warm_flow import WarmRepair
    from weighted_forest import ReserveWeightedForest

    arms = {'cold': (), 'forest': (InteriorForest,), 'weighted_forest': (ReserveWeightedForest,),
            'warm_flow': (WarmRepair,), 'forest_then_warm_flow': (InteriorForest, WarmRepair),
            'weighted_then_warm_flow': (ReserveWeightedForest, WarmRepair)}
    panels = []
    for seed in args.seeds:
        problem = freeze_trace(args.blocks, seed, args.revisions)
        panels.append({'seed': seed, **compare(problem, arms, args.repeat, seed)})
    print(json.dumps({'blocks': args.blocks, 'revisions': args.revisions, 'panels': panels}, indent=2))
