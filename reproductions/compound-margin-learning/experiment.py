"""Held compositions and drift for reusable exact margin repairs."""

import argparse
from collections import defaultdict, deque
from dataclasses import dataclass
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from basis import EchelonRepairs, NormalizedMemo, PairRouteMemo, add_scaled, primitive_key


@dataclass(frozen=True)
class Stream:
    vertices: int
    edges: tuple
    bounds: tuple
    initial_margins: tuple
    events: tuple
    donor_count: int
    held_novel: int


class ForestBackedBasis(EchelonRepairs):
    """Keep the ordinary weighted route available when a composition is inapplicable."""

    def __init__(self, edges, forest):
        super().__init__(edges)
        self.forest = forest
        self.known_vertices = set()
        self.used_basis = False

    def observe(self, margins, repair):
        size = len(self.vectors)
        super().observe(margins, repair)
        if len(self.vectors) != size:
            self.known_vertices.update(self.vectors[-1][1])

    def plan(self, bounds, anchor, margins):
        self.used_basis = False
        if self.known_vertices.issuperset(margins):
            try:
                patch = super().plan(bounds, anchor, margins)
            except ValueError:
                pass
            else:
                self.used_basis = True
                return patch
        return self.forest.plan(bounds, anchor, margins)


class ForestBackedMemo:
    """Give a conventional adaptive memoizer the same weighted tree fallback."""

    def __init__(self, edges, forest):
        self.forest = forest
        self.memo = self.memo_type(edges)
        self.known_vertices = set()

    def observe(self, margins, repair):
        self.memo.observe(margins, repair)
        self.known_vertices.update(margins)

    def plan(self, bounds, anchor, margins):
        if self.known_vertices.issuperset(margins):
            try:
                return self.memo.plan(bounds, anchor, margins)
            except ValueError:
                pass
        return self.forest.plan(bounds, anchor, margins)


class ForestBackedNormalized(ForestBackedMemo):
    memo_type = NormalizedMemo


class ForestBackedPairs(ForestBackedMemo):
    memo_type = PairRouteMemo


FOREST_CACHES = (ForestBackedBasis, ForestBackedNormalized, ForestBackedPairs)


def source_margins(edges, patch):
    signed = defaultdict(int)
    for edge, value in patch.items():
        u, v = edges[edge]
        signed[u] += value
        signed[v] -= value
    return {vertex: amount for vertex, amount in signed.items() if amount}


def grid(width):
    edges = []
    for row in range(width):
        for col in range(width):
            here = row * width + col
            neighbors = []
            if row + 1 < width:
                neighbors.append(here + width)
            if col + 1 < width:
                neighbors.append(here + 1)
            for other in neighbors:
                edges.append((other, here) if (row + col) % 2 else (here, other))
    for edge_offset, row in enumerate(range(0, width, 2)):
        edges.append((row * width, width * width + edge_offset))
    return width * width + (width + 1) // 2, tuple(edges)


def target_route(adjacency, source, sink):
    queue = deque((source,))
    known = {source: None}
    while queue and sink not in known:
        here = queue.popleft()
        for end, edge, sign in adjacency[here]:
            if end not in known:
                known[end] = here, edge, sign
                queue.append(end)
    path = {}
    here = sink
    while here != source:
        here, edge, sign = known[here]
        path[edge] = sign
    return path


def freeze_stream(width, seed, regime, held):
    """A separate producer emits only current signed deltas to every method."""
    rng = Random(seed)
    n, edges = grid(width)
    adjacency = [[] for _ in range(n)]
    for edge, (u, v) in enumerate(edges):
        adjacency[u].append((v, edge, 1))
        adjacency[v].append((u, edge, -1))
    actual = [rng.randrange(90, 110) for _ in edges]
    reserve = 17 if regime == 'pressure' else 72
    bounds = tuple((value - reserve, value + reserve) for value in actual)
    initial_map = source_margins(edges, dict(enumerate(actual)))
    initial = tuple(initial_map.get(v, 0) for v in range(n))
    margins = list(initial)

    # The stencil programs generate hidden changes exclusively inside the
    # producer. Every solver receives only their emitted margin deltas.
    placement = rng.sample(range(width * width), 72)

    def emit(positions):
        route = {}
        for source, sink in zip(positions[::2], positions[1::2], strict=True):
            add_scaled(route, target_route(adjacency, source, sink), 1)
        return route

    donors_a = [emit(placement[4 * index:4 * index + 4]) for index in range(9)]
    donors_b = [emit(placement[36 + 4 * index:40 + 4 * index]) for index in range(9)]
    events = []
    held_novel = 0
    trained_keys = set()
    for step in range(len(donors_a) + held):
        handoff = step - len(donors_a)
        if handoff < 0:
            use = (step, step + 1) if step + 1 < len(donors_a) else (step,)
            motif = donors_a
            signs = [1] * len(use)
        elif regime == 'unstructured':
            use, motif, signs = (0,), (emit(rng.sample(range(width * width), 4)),), (1,)
        else:
            motif = donors_b if regime == 'shift' and handoff >= held // 2 else donors_a
            use = rng.sample(range(len(motif)), 3 if handoff % 3 == 0 else 2)
            signs = [rng.choice((-2, -1, 1, 2)) for _ in use]
        change = {}
        for direction, index in zip(signs, use, strict=True):
            add_scaled(change, motif[index], direction)
        if any(not bounds[e][0] <= actual[e] + value <= bounds[e][1] for e, value in change.items()):
            change = {edge: -value for edge, value in change.items()}
        if any(not bounds[e][0] <= actual[e] + value <= bounds[e][1] for e, value in change.items()):
            raise ValueError('sealed fixture could not realize its proposed margin change')
        signed = source_margins(edges, change)
        if not signed:
            raise AssertionError('fixture emitted an uninformative zero change')
        for edge, value in change.items():
            actual[edge] += value
        for vertex, value in signed.items():
            margins[vertex] += value
        key, _ = primitive_key(signed)
        if handoff < 0:
            trained_keys.add(key)
        else:
            held_novel += key not in trained_keys
        witness_targets = tuple(range(len(edges) - 5, len(edges))) + tuple(rng.sample(range(len(edges) - 5), 15))
        events.append((signed, tuple(margins), tuple(actual), witness_targets))
    return Stream(n, edges, bounds, initial, tuple(events), len(donors_a), held_novel)


def acquire(proof, stream, margins):
    # Choose an interior feasible starting witness when possible, equally
    # available to every arm. Charge both attempts if it needs a fallback.
    reserve = min((hi - lo) // 4 for lo, hi in stream.bounds)
    tightened = tuple((lo + reserve, hi - reserve) for lo, hi in stream.bounds)
    try:
        return proof.feasible_anchor(stream.vertices, stream.edges, tightened, margins)
    except ValueError:
        return proof.feasible_anchor(stream.vertices, stream.edges, stream.bounds, margins)


def execute(proof, stream, operator, grade=None):
    def planner(state):
        if operator is proof.ReserveWeightedForest or operator in FOREST_CACHES:
            forest = proof.ReserveWeightedForest(stream.vertices, stream.edges, state.bounds, state.anchor)
            return operator(stream.edges, forest) if operator in FOREST_CACHES else forest
        return operator(stream.edges) if operator else None

    def initialize(revision, margins):
        anchor = acquire(proof, stream, margins)
        state = proof.RetainedMask(revision, stream.edges, stream.bounds, margins, anchor)
        warm = proof.WarmRepair(stream.vertices, stream.edges, stream.bounds, anchor)
        return state, warm

    state, warm = initialize(0, stream.initial_margins)
    cache = planner(state)
    answer = []
    counts = dict(hits=0, misses=0, rebuilds=0, warm_observations=0)
    for revision, (margins, current, _, targets) in enumerate(stream.events, start=1):
        held = revision > stream.donor_count
        patch = None
        if cache is not None and held:
            try:
                patch = cache.plan(state.bounds, state.anchor, margins)
                counts['hits'] += 1
                if isinstance(cache, ForestBackedBasis) and cache.used_basis:
                    counts['basis_hits'] = counts.get('basis_hits', 0) + 1
            except ValueError:
                counts['misses'] += 1
        if patch is None:
            try:
                patch = warm.plan(state.bounds, state.anchor, margins)
            except ValueError:
                state, warm = initialize(revision, current)
                if operator is proof.ReserveWeightedForest:
                    cache = planner(state)
                elif isinstance(cache, FOREST_CACHES):
                    cache.forest = proof.ReserveWeightedForest(
                        stream.vertices, stream.edges, state.bounds, state.anchor,
                    )
                if held:
                    counts['rebuilds'] += 1
            else:
                learn = getattr(cache, 'observe', None)
                if learn is not None:
                    observed = {edge: value - state.anchor[edge] for edge, _, _, value in patch}
                if state.advance(revision, patch, margins):
                    raise AssertionError('conventional interior repair changed residual activity')
                if learn is not None:
                    learn(margins, observed)
                if held:
                    counts['warm_observations'] += 1
        elif state.advance(revision, patch, margins):
            raise AssertionError('acquired operator changed residual activity')
        answer.append(tuple(state.answer(revision, index) for index in targets))
        if grade:
            grade(revision, state)
    return tuple(answer), counts


def compare(proof, stream, repeats, seed, hybrid, stronger_controls):
    methods = {'warm_flow': None, 'normalized_memo': NormalizedMemo,
               'pair_route_memo': PairRouteMemo, 'weighted_forest': proof.ReserveWeightedForest,
               'integer_basis': EchelonRepairs}
    if hybrid:
        methods['forest_backed_basis'] = ForestBackedBasis
    if stronger_controls:
        methods['forest_backed_normalized'] = ForestBackedNormalized
        methods['forest_backed_pairs'] = ForestBackedPairs
    expected = []
    for _, margins, actual, _ in stream.events:
        anchor = proof.feasible_anchor(stream.vertices, stream.edges, stream.bounds, margins)
        graph = proof.checked_residual(stream.vertices, stream.edges, stream.bounds, margins, anchor)
        mask = proof.fixed_mask(graph)
        direct = proof.strong_bridge_mask(stream.vertices, stream.edges, stream.bounds, anchor)
        if direct != mask or any(fixed and x != y for fixed, x, y in zip(mask, anchor, actual, strict=True)):
            raise AssertionError('independent grade disagrees before policy execution')
        expected.append(mask)

    def grade(index, state):
        _, _, actual, _ = stream.events[index - 1]
        if state.mask != expected[index - 1] or any(
            fixed and actual[edge] != state.anchor[edge] for edge, fixed in enumerate(state.mask)
        ):
            raise AssertionError(('incorrect update output', index))

    outcomes = {name: execute(proof, stream, method, grade) for name, method in methods.items()}
    rng = Random(seed)
    observations = {name: [] for name in methods}
    for _ in range(repeats):
        order = list(methods)
        rng.shuffle(order)
        for name in order:
            start = perf_counter_ns()
            result = execute(proof, stream, methods[name])
            elapsed = perf_counter_ns() - start
            if result != outcomes[name] or result[0] != outcomes['warm_flow'][0]:
                raise AssertionError(('changed exact output during timed replay', name))
            observations[name].append(elapsed)
    return {'all_in_ns': observations,
            'all_in_median_ns': {name: median(values) for name, values in observations.items()},
            'outcomes': {name: counts for name, (_, counts) in outcomes.items()},
            'novel_held': stream.held_novel, 'graded_held_cells': len(stream.edges) * (len(stream.events) - stream.donor_count)}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('proof_dir', type=Path)
    cli.add_argument('--width', type=int, default=24)
    cli.add_argument('--held', type=int, default=55)
    cli.add_argument('--repeats', type=int, default=5)
    cli.add_argument('--seeds', type=int, nargs='+', default=(82101, 83003, 89167))
    cli.add_argument('--regimes', nargs='+', default=('compositions', 'shift', 'unstructured', 'pressure'))
    cli.add_argument('--hybrid', action='store_true')
    cli.add_argument('--stronger-controls', action='store_true')
    options = cli.parse_args()
    if options.width < 9 or options.held < 1 or options.repeats < 1:
        cli.error('width must be at least nine, with positive request and repeat counts')
    if not set(options.regimes) <= {'compositions', 'shift', 'unstructured', 'pressure'}:
        cli.error('unknown workload regime')
    sys.path.append(str(options.proof_dir.resolve()))
    from batch import checked_residual, fixed_mask
    from dominator_baseline import strong_bridge_mask
    from flow import feasible_anchor
    from revision import RetainedMask
    from types import SimpleNamespace
    from warm_flow import WarmRepair
    from weighted_forest import ReserveWeightedForest

    proof = SimpleNamespace(**{name: globals()[name] for name in (
        'checked_residual', 'fixed_mask', 'strong_bridge_mask', 'feasible_anchor', 'RetainedMask', 'WarmRepair',
        'ReserveWeightedForest',
    )})
    rows = []
    for regime in options.regimes:
        for seed in options.seeds:
            stream = freeze_stream(options.width, seed, regime, options.held)
            rows.append({'regime': regime, 'seed': seed, **compare(
                proof, stream, options.repeats, seed, options.hybrid, options.stronger_controls,
            )})
    print(json.dumps({'width': options.width, 'held': options.held, 'results': rows}, indent=2))
