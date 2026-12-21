"""Measure observational transfer of exact shuffled affine receipt recipes."""

import argparse
import itertools
import json
import random
import statistics
import time
from collections import OrderedDict
from fractions import Fraction
from math import gcd

WIDTH = 6
BOUND = 5
PROBE_LIMIT = 12
WORDS = tuple(range(-BOUND, BOUND + 1))
REGIMES = ("composition", "familiar", "shift", "unrelated", "broken")


def dot(coefficients, values):
    return sum(a * b for a, b in zip(coefficients, values, strict=True))


def signature(coefficients):
    return tuple(sorted(coefficients))


def compositions(first, second):
    for operation in (-1, 1):
        view = second if operation == 1 else reversed(second)
        shape = signature(tuple(a + operation * b for a, b in zip(first, view, strict=True)))
        if any(shape) and all(-BOUND <= item <= BOUND for item in shape):
            yield shape


class Meter:
    def __init__(self):
        self.probe_rows = 0
        self.probe_rounds = 0
        self.verify_passes = 0
        self.verify_rows = 0
        self.orbit_tests = 0
        self.mitm_terms = 0
        self.fits = 0
        self.catalog_updates = 0

    def as_dict(self):
        return vars(self).copy()


class Snapshot:
    """Expose budgeted exact row observations and a current-scope verifier."""

    def __init__(self, observations, meter):
        self._observations = observations
        self._meter = meter
        self._known = []
        self._judged = {}

    def probes(self, count):
        if not 0 <= count <= PROBE_LIMIT:
            raise AssertionError("budget exceeded")
        unavailable = count - len(self._known)
        if unavailable > 0:
            self._meter.probe_rows += unavailable
            self._meter.probe_rounds += 1
            self._known.extend(self._observations[len(self._known):count])
        return self._known[:count]

    def verify(self, recipe):
        if recipe is None:
            return False
        if recipe not in self._judged:
            coefficients, offset = recipe
            self._meter.verify_passes += 1
            self._meter.verify_rows += len(self._observations)
            wrong = sum(dot(coefficients, row) + offset != outcome for row, outcome in self._observations)
            self._judged[recipe] = wrong == 0
        return self._judged[recipe]


def differences(probes):
    first, base = probes[0]
    return tuple(
        (tuple(a - b for a, b in zip(row, first, strict=True)), answer - base)
        for row, answer in probes[1:]
    )


def with_offset(coefficients, probes):
    row, answer = probes[0]
    return coefficients, answer - dot(coefficients, row)


def dense_fit(probes, meter):
    """Solve an ordinary exact affine system, declining rank deficiency."""
    meter.fits += 1
    matrix = [[*map(Fraction, row), Fraction(1), Fraction(y)] for row, y in probes]
    dimension = WIDTH + 1
    for pos in range(dimension):
        pivot = next((row for row in range(pos, len(matrix)) if matrix[row][pos]), None)
        if pivot is None:
            return None
        matrix[pos], matrix[pivot] = matrix[pivot], matrix[pos]
        row = matrix[pos]
        value = row[pos]
        for j in range(pos, dimension + 1):
            row[j] /= value
        for other_pos, other in enumerate(matrix):
            if other_pos != pos and other[pos]:
                scale = other[pos]
                for j in range(pos, dimension + 1):
                    other[j] -= scale * row[j]
    if any(any(row) for row in matrix[dimension:]):
        return None
    values = [row[-1] for row in matrix[:dimension]]
    if any(value.denominator != 1 for value in values):
        return None
    coefficients = tuple(int(value) for value in values[:-1])
    if any(abs(value) > BOUND for value in coefficients):
        return None
    return coefficients, int(values[-1])


def integer_fit(probes, meter):
    """A low-overhead conventional all-integer elimination control."""
    meter.fits += 1
    matrix = [[*row, 1, answer] for row, answer in probes]
    dimension = WIDTH + 1
    for pos in range(dimension):
        pivot = next((row for row in range(pos, len(matrix)) if matrix[row][pos]), None)
        if pivot is None:
            return None
        matrix[pos], matrix[pivot] = matrix[pivot], matrix[pos]
        row = matrix[pos]
        for other in matrix[pos + 1:]:
            if other[pos]:
                common = gcd(row[pos], other[pos])
                left, right = row[pos] // common, other[pos] // common
                for column in range(pos, dimension + 1):
                    other[column] = left * other[column] - right * row[column]
    if any(any(row) for row in matrix[dimension:]):
        return None
    solved = [0] * dimension
    for pos in range(dimension - 1, -1, -1):
        row = matrix[pos]
        remainder = row[-1] - sum(row[index] * solved[index] for index in range(pos + 1, dimension))
        solved[pos], remainder = divmod(remainder, row[pos])
        if remainder or (pos < WIDTH and abs(solved[pos]) > BOUND):
            return None
    return tuple(solved[:-1]), solved[-1]


HALF_WORDS = tuple(itertools.product(WORDS, repeat=WIDTH // 2))


def bounded_exact(probes, meter):
    """Exact meet-in-the-middle control, refusing multiple observed matches."""
    mid = WIDTH // 2
    delta = differences(probes)
    left_inputs = [row[:mid] for row, _ in delta]
    right_inputs = [row[mid:] for row, _ in delta]
    desired = tuple(value for _, value in delta)
    left = {}
    for vector in HALF_WORDS:
        meter.mitm_terms += 1
        values = tuple(dot(vector, row) for row in left_inputs)
        left[values] = None if values in left else vector
    chosen = None
    for vector in HALF_WORDS:
        meter.mitm_terms += 1
        values = tuple(answer - dot(vector, row) for answer, row in zip(desired, right_inputs, strict=True))
        if values in left:
            if left[values] is None or chosen is not None:
                return None
            chosen = left[values] + vector
    return with_offset(chosen, probes) if chosen is not None else None


class SignatureMemory:
    """Keep abstract signatures, without row values or physical field labels."""

    def __init__(self, compose):
        self._compose = compose
        self._signatures = OrderedDict()
        self._all = ()

    def learn(self, recipe, meter):
        if recipe is None:
            return
        shape = signature(recipe[0])
        if shape in self._signatures:
            self._signatures.move_to_end(shape)
            return
        self._signatures[shape] = None
        if len(self._signatures) > 6:
            self._signatures.popitem(last=False)
        shapes = set(self._signatures)
        if self._compose:
            for first, second in itertools.product(self._signatures, repeat=2):
                shapes.update(compositions(first, second))
        vectors = set()
        for item in shapes:
            vectors.update(itertools.permutations(item))
        self._all = tuple(sorted(vectors))
        meter.catalog_updates += 1

    def propose(self, probes, meter):
        delta = differences(probes)
        winner = None
        for coefficients in self._all:
            meter.orbit_tests += 1
            if all(dot(coefficients, row) == target for row, target in delta):
                if winner is not None:
                    return None
                winner = coefficients
        return with_offset(winner, probes) if winner is not None else None


ARMS = ("dense", "integer_dense", "bounded", "history", "composed")


def run(cases, teaching, method):
    meter = Meter()
    memory = SignatureMemory(method == "composed")
    proof_hits = 0
    compositions_used = 0
    answers = []
    memory_size = 0
    for kind, observations in [*teaching, *cases]:
        snap = Snapshot(observations, meter)
        recipe = None
        if kind == "held" and method in ("history", "composed"):
            for count in (3, 4):
                guess = memory.propose(snap.probes(count), meter)
                if snap.verify(guess):
                    recipe = guess
                    proof_hits += 1
                    compositions_used += signature(recipe[0]) not in memory._signatures
                    break
                if guess is not None:
                    break
        # The transfer arms use the same best exact bounded fallback as the
        # conventional bounded arm. Donor acquisition is identical.
        if recipe is None and method not in ("dense", "integer_dense"):
            for count in (3, 4):
                guess = bounded_exact(snap.probes(count), meter)
                if snap.verify(guess):
                    recipe = guess
                    break
                if guess is not None:
                    break
        if recipe is None:
            for count in (7, 9, 12):
                if method == "dense":
                    guess = dense_fit(snap.probes(count), meter)
                else:
                    guess = integer_fit(snap.probes(count), meter)
                if snap.verify(guess):
                    recipe = guess
                    break
                if guess is not None:
                    break
        if method in ("history", "composed"):
            memory.learn(recipe, meter)
            memory_size = max(memory_size, len(memory._all))
        if kind == "held":
            answers.append(recipe)
    return answers, dict(meter.as_dict(), hits=proof_hits, composed_hits=compositions_used,
                         peak_candidates=memory_size)


def make_snapshot(rng, shape, rows, *, degenerate=False, broken=False):
    order = list(shape)
    rng.shuffle(order)
    offset = rng.randrange(-150, 151)
    phase = [rng.randrange(-20, 21) for _ in range(WIDTH)]
    table = []
    for index in range(rows):
        low = degenerate and index < 5
        values = tuple(v + (0 if low and which % 2 else rng.randint(-70, 70)) for which, v in enumerate(phase))
        table.append((values, dot(order, values) + offset + (7 if broken and index == rows - 1 else 0)))
    return tuple(table), (tuple(order), offset) if not broken else None


def freeze(seed, regime, count, rows):
    rng = random.Random(seed)
    shapes = set()
    while len(shapes) < 4:
        candidate = signature(tuple(rng.randrange(-2, 3) for _ in range(WIDTH)))
        if min(candidate) < 0 < max(candidate) and 3 <= sum(v != 0 for v in candidate) <= 5:
            shapes.add(candidate)
    donors = sorted(shapes)
    new = sorted({z for a, b in itertools.product(donors, repeat=2) for z in compositions(a, b)} - shapes)
    teaching = [("donor", make_snapshot(rng, shape, rows)[0]) for shape in donors]
    targets = []
    for index in range(count):
        if regime in ("composition", "broken") or regime == "shift" and index < count // 2:
            shape = new[index % len(new)]
        elif regime == "familiar":
            shape = donors[index % len(donors)]
        else:
            while True:
                shape = signature(tuple(rng.randrange(-BOUND, BOUND + 1) for _ in range(WIDTH)))
                if shape not in shapes and shape not in new and min(shape) < 0 < max(shape):
                    break
        data, expected = make_snapshot(rng, shape, rows, degenerate=index % 7 == 2, broken=regime == "broken" and index % 3 != 0)
        targets.append((data, expected))
    return teaching, targets


def measure(seeds, held_count, rows, repeats):
    report = []
    for regime in REGIMES:
        for seed in seeds:
            teaching, targets = freeze(seed, regime, held_count, rows)
            cases = [("held", data) for data, _ in targets]
            expected = [truth for _, truth in targets]
            times = {mode: [] for mode in ARMS}
            stats = {}
            rng = random.Random(seed + 8)
            orders = []
            for _ in range(repeats):
                order = list(ARMS)
                rng.shuffle(order)
                orders.append(order)
                for mode in order:
                    start = time.perf_counter_ns()
                    actual, costs = run(cases, teaching, mode)
                    times[mode].append(time.perf_counter_ns() - start)
                    if actual != expected:
                        mismatch = next(index for index, (a, b) in enumerate(zip(actual, expected, strict=True)) if a != b)
                        raise AssertionError((mode, regime, seed, mismatch, actual[mismatch], expected[mismatch]))
                    if mode in stats and stats[mode] != costs:
                        raise AssertionError("logical accounting changed")
                    stats[mode] = costs
            report.append(dict(
                regime=regime, seed=seed, held=held_count, rows=rows,
                answers=sum(v is not None for v in expected),
                costs=stats, orders=orders, medians_ns={mode: statistics.median(value)
                                                     for mode, value in times.items()}, raw=times,
            ))
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed-base", type=int, default=29)
    cli.add_argument("--seeds", type=int, default=4)
    cli.add_argument("--held", type=int, default=18)
    cli.add_argument("--rows", type=int, default=192)
    cli.add_argument("--repeat", type=int, default=3)
    args = cli.parse_args()
    if min(args.seeds, args.held, args.repeat) < 1 or args.rows <= PROBE_LIMIT:
        cli.error("positive counts and rows beyond the probe budget are required")
    traces = measure(range(args.seed_base, args.seed_base + args.seeds), args.held, args.rows, args.repeat)
    print(json.dumps({"width": WIDTH, "bound": BOUND, "probe_limit": PROBE_LIMIT, "traces": traces}, indent=2))


if __name__ == "__main__":
    main()
