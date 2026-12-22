"""Standalone SOUL runs of certified witness reuse and law revision."""
import argparse
from bisect import bisect_left, insort
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import json
import random
from statistics import median
from time import perf_counter_ns

DOMAIN = 4096
BUDGET = 56
SHAPE_KINKS = 3
SEEDS = (178679642, 9186247987, 5468972443)


@dataclass(frozen=True)
class Law:
    slope: int
    offset: int
    bends: tuple
    extra: tuple = ()

    def observed(self, x):
        return self.offset + self.slope * x + sum(
            change * max(0, x - corner) for corner, change in (*self.bends, *self.extra)
        )


@dataclass(frozen=True)
class Epoch:
    kind: str
    law: Law
    promised_class: bool
    probes: tuple
    queries: tuple

    def observable(self, x):
        return self.kind != 'ambiguous' or x < 620 or x > 3490


@dataclass(frozen=True)
class Model:
    lines: tuple
    corners: tuple
    witness_positions: tuple

    def predicted(self, x):
        index = sum(x > cut for cut in self.corners)
        m, b = self.lines[index]
        return m * x + b


def through(left, right):
    x, y = left
    a, b = right
    if a <= x:
        return None
    slope, rem = divmod(b - y, a - x)
    return None if rem else (slope, y - slope * x)


def value(line, x):
    return line[0] * x + line[1]


def certificate(xs, known):
    """The same eleven-observation certificate for every internal arm."""
    if any(x not in known for x in xs):
        return None
    points = [(x, known[x]) for x in xs]
    pairs = (points[0:2], points[3:5], points[6:8], points[9:11])
    lines = tuple(through(*pair) for pair in pairs)
    if any(line is None for line in lines):
        return None
    corners = []
    for i in range(SHAPE_KINKS):
        lo, hi = pairs[i][1], pairs[i + 1][0]
        mid = points[2 + i * 3]
        if not lo[0] < mid[0] < hi[0] or (
            (mid[1] - lo[1]) * (hi[0] - lo[0]) == (hi[1] - lo[1]) * (mid[0] - lo[0])
        ):
            return None
        left, right = lines[i : i + 2]
        if left[0] == right[0]:
            return None
        cut = Fraction(right[1] - left[1], left[0] - right[0])
        if not lo[0] < cut < hi[0]:
            return None
        if value(left if mid[0] <= cut else right, mid[0]) != mid[1]:
            return None
        corners.append(cut)
    compiled = Model(lines, tuple(corners), xs)
    if any(compiled.predicted(x) != y for x, y in known.items()):
        return None
    return compiled


def discover(points, known):
    spans = []
    first = 0
    while first + 1 < len(points):
        line = through(points[first], points[first + 1])
        if line is None:
            first += 1
            continue
        last = first + 2
        while last < len(points) and points[last][1] == value(line, points[last][0]):
            last += 1
        if last - first >= 4:
            a, b, c = (points[i][0] for i in (first + 1, last - 2, last - 1))
            spans.append((a, b, c))
        first = last - 1
    if len(spans) != SHAPE_KINKS + 1:
        return None
    xs = tuple(x for region in spans[:-1] for x in region) + spans[-1][:2]
    return certificate(xs, known)


def law_stream(seed, rounds=18):
    rng = random.Random(seed)
    anchor = (940, 1950, 3100)
    shapes = ('related', 'related', 'changed', 'related', 'unrelated', 'ambiguous',
              'outside-cap', 'return')
    for i in range(rounds * len(shapes)):
        kind = shapes[i % len(shapes)]
        signs = (3, -5, 4)
        if kind == 'changed':
            centers = (575, 2460, 3510)
        elif kind in ('unrelated', 'ambiguous'):
            centers, signs = (1190, 2050, 2870), (-5, 8, -3)
        else:
            centers = anchor
        bends = tuple(
            (center + rng.randrange(-52, 53), change + rng.randrange(-1, 2))
            for center, change in zip(centers, signs)
        )
        extra = ((1436, 3), (1480, -6), (1524, 3)) if kind == 'outside-cap' else ()
        law = Law(rng.randrange(-3, 5), rng.randrange(-200, 201), bends, extra)
        probes = tuple(rng.sample(range(DOMAIN + 1), 176))
        queries = tuple(rng.choices(range(DOMAIN + 1), k=80))
        yield Epoch(kind, law, not extra, probes, queries)


def acquire(epoch, inherited):
    old = inherited.witness_positions if inherited else ()
    points, known = [], {}
    exact = None
    origin = 'underconstrained'
    carried = 0
    if epoch.promised_class:
        # The first phase tests coordinates learned in earlier epochs.
        # The remaining samples repeatedly target the largest remaining gap.
        old_places = [x for x in old if epoch.observable(x)]
        pool = sorted(x for x in epoch.probes if epoch.observable(x) and x not in old_places)
        while len(known) < BUDGET and (old_places or pool):
            if old_places:
                x = old_places.pop(0)
                carried += 1
            else:
                x = next_gap_probe(points, pool)
            y = epoch.law.observed(x)
            known[x] = y
            insort(points, (x, y))
            count = len(known)
            if count >= 11 and (count % 4 == 3 or count == BUDGET or not pool):
                if old:
                    exact = certificate(old, known)
                    if exact:
                        origin = 'revised-at-retained-witnesses'
                if exact is None:
                    exact = discover(points, known)
                    if exact:
                        origin = 'new-witnesses'
                if exact is not None:
                    break
    else:
        origin = 'scope-refusal'

    if exact is None:
        answers = tuple(epoch.law.observed(x) for x in epoch.queries)
    else:
        answers = tuple(exact.predicted(x) for x in epoch.queries)
    return exact, answers, len(known), carried, origin


def next_gap_probe(points, pool):
    edges = [0, *(p[0] for p in points), DOMAIN]
    widest = 0
    candidate = None
    for lo, hi in zip(edges, edges[1:]):
        if hi - lo <= widest:
            continue
        i = bisect_left(pool, (lo + hi) // 2)
        for j in (i, i - 1):
            if 0 <= j < len(pool) and lo <= pool[j] <= hi:
                candidate = j
                widest = hi - lo
                break
    assert candidate is not None
    return pool.pop(candidate)


def evaluate(environment):
    previous = None
    results = []
    for epoch in environment:
        start = perf_counter_ns()
        exact, answers, observed, carried, origin = acquire(epoch, previous)
        if exact is not None:
            previous = exact
        ns = perf_counter_ns() - start
        results.append((exact, answers, observed, carried, origin, ns))
    return results


def grade(environment, rows, totals):
    for epoch, (exact, answers, observed, carried, origin, ns) in zip(environment, rows):
        if exact is None:
            assert origin in ('scope-refusal', 'underconstrained')
        else:
            assert epoch.promised_class
            assert exact.corners == tuple(x for x, _ in epoch.law.bends)
            assert all(
                exact.predicted(x) == epoch.law.observed(x)
                for x in {0, DOMAIN, *(part[0] for part in epoch.law.bends), *epoch.queries}
            )
        assert all(y == epoch.law.observed(x) for x, y in zip(epoch.queries, answers))
        if epoch.kind == 'ambiguous':
            ambiguity(epoch)
        result = totals[epoch.kind]
        result['epochs'] += 1
        result['observations'] += observed
        result['observations_at_reused_locations'] += carried
        result['exact_outputs'] += len(answers)
        result['authority_outputs'] += len(answers) if exact is None else 0
        result['certified'] += int(exact is not None)
        result[origin] += 1


def ambiguity(epoch):
    """Construct a same-cap law identical on the entire authorized sample domain."""
    first, second, last = epoch.law.bends
    a, w = first
    b, v = second
    alternative = Law(epoch.law.slope, epoch.law.offset, ((a + v, w), (b - w, v), last))
    assert 620 < min(a, a + v) < max(b, b - w) < last[0] < 3490
    assert w * a + v * b == w * (a + v) + v * (b - w)
    assert all(alternative.observed(x) == epoch.law.observed(x)
               for x in range(DOMAIN + 1) if epoch.observable(x))
    assert alternative.observed(max(a, a + v)) != epoch.law.observed(max(a, a + v))


def aliases(seed):
    """The same witness values can conceal blind extra kinks."""
    epochs = list(law_stream(seed, 1))
    stable = epochs[0]
    proof, _, _, _, _ = acquire(stable, None)
    assert proof is not None
    unused = sorted({0, DOMAIN, *proof.witness_positions})
    lo, hi = next((a, b) for a, b in zip(unused, unused[1:]) if b - a >= 12)
    start = lo + 2
    middle = start + (hi - lo - 5) // 2
    end = 2 * middle - start
    hidden = Law(stable.law.slope, stable.law.offset, stable.law.bends,
                 ((start, 1), (middle, -2), (end, 1)))
    assert all(hidden.observed(x) == stable.law.observed(x) for x in proof.witness_positions)
    known = {x: hidden.observed(x) for x in proof.witness_positions}
    stale = certificate(proof.witness_positions, known)
    assert stale is not None and stale.predicted(middle) != hidden.observed(middle)
    return {'hiddenScopeBreachUndetectedAtTransferredWitnesses': len(known),
            'heldRefutationAbsoluteError': abs(stale.predicted(middle) - hidden.observed(middle))}


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--repeats', type=int, default=5)
    arg.add_argument('--rounds', type=int, default=14)
    args = arg.parse_args()
    totals = defaultdict(Counter)
    panels = []
    for seed in SEEDS:
        env = list(law_stream(seed, args.rounds))
        assert all(a.law != b.law for a, b in zip(env, env[1:]))
        rows = evaluate(env)
        grade(env, rows, totals)
        times = []
        for _ in range(args.repeats):
            times.append(sum(entry[-1] for entry in evaluate(env)))
        readiness = defaultdict(list)
        for epoch, (exact, _, observations, _, _, _) in zip(env, rows):
            if exact is not None:
                readiness[epoch.kind].append(observations)
        panels.append({'seed': seed, 'lifetime_ns': times,
                       'median_lifetime_ns': median(times),
                       'observations_to_readiness': dict(readiness),
                       'blind_scope_breach': aliases(seed)})
    print(json.dumps({
        'epoch_budget': BUDGET,
        'epoch_boundary_supplied': True,
        'piece_cap_contract_supplied': True,
        'totals': totals,
        'panels': panels,
    }, indent=2))


if __name__ == '__main__':
    main()
