#!/usr/bin/env python3
"""Exact scheduling for closed, independent groups with an additive service bound."""

from collections import Counter
from itertools import permutations
from random import Random
from statistics import mean, median
from time import perf_counter_ns
import argparse
import json


def costs_by_subset(costs):
    sums = [0] * (1 << len(costs))
    for mask in range(1, len(sums)):
        bit = mask & -mask
        sums[mask] = sums[mask ^ bit] + costs[bit.bit_length() - 1]
    return sums


def solve(deadlines, upper, prediction, setup, capacity):
    """Minimize worker starts, then predicted total completion, under the envelope."""
    n = len(deadlines)
    if not (0 < n <= 8 and len(upper) == n == len(prediction) and capacity >= 1
            and setup >= 0 and min(upper) >= 0 and min(prediction) >= 0):
        raise ValueError('invalid closed group')
    worst_sum = costs_by_subset(upper)
    predicted_sum = costs_by_subset(prediction)
    full = len(worst_sum) - 1
    group_deadline = [max(deadlines)] * (full + 1)
    for group in range(1, full + 1):
        bit = group & -group
        group_deadline[group] = min(group_deadline[group ^ bit], deadlines[bit.bit_length() - 1])
    best = [None] * (full + 1)
    best[0] = (0, 0, 0)

    for done in range(full):
        if best[done] is None:
            continue
        starts, score, _ = best[done]
        ready = full ^ done
        for group in submasks(ready):
            width = group.bit_count()
            new_done = done | group
            new_starts = starts + 1
            if width > capacity or new_starts * setup + worst_sum[new_done] > group_deadline[group]:
                continue
            completion = new_starts * setup + predicted_sum[new_done]
            candidate = (new_starts, score + width * completion, group)
            if best[new_done] is None or candidate < best[new_done]:
                best[new_done] = candidate

    if best[full] is None:
        return None
    path = []
    done = full
    while done:
        _, _, group = best[done]
        path.append(tuple(i for i in range(n) if group & (1 << i)))
        done ^= group
    return tuple(reversed(path))


def solve_ordered(deadlines, upper, prediction, setup, capacity):
    """Conventional prefix optimization in earliest-deadline order."""
    order = sorted(range(len(deadlines)), key=lambda i: (deadlines[i], i))
    prediction_sum, upper_sum = [0], [0]
    for i in order:
        prediction_sum.append(prediction_sum[-1] + prediction[i])
        upper_sum.append(upper_sum[-1] + upper[i])
    best = [None] * (len(order) + 1)
    best[0] = (0, 0, 0)
    for start, i in enumerate(order):
        if best[start] is None:
            continue
        starts, total, _ = best[start]
        next_starts = starts + 1
        for stop in range(start + 1, min(len(order), start + capacity) + 1):
            if next_starts * setup + upper_sum[stop] > deadlines[i]:
                break
            completion = next_starts * setup + prediction_sum[stop]
            value = (next_starts, total + (stop - start) * completion, start)
            if best[stop] is None or value < best[stop]:
                best[stop] = value
    stop = len(order)
    if best[stop] is None:
        return None
    path = []
    while stop:
        start = best[stop][2]
        path.append(tuple(order[start:stop]))
        stop = start
    return tuple(reversed(path))


def submasks(mask):
    group = mask
    while group:
        yield group
        group = (group - 1) & mask


def evaluate(path, durations, setup, deadlines):
    if path is None:
        return None
    time = 0
    total = 0
    misses = 0
    for group in path:
        time += setup + sum(durations[i] for i in group)
        total += time * len(group)
        misses += sum(time > deadlines[i] for i in group)
    return len(path), total, misses


def brute(deadlines, upper, prediction, setup, capacity):
    """Independent oracle. Enumerate permutations and split them into groups."""
    n = len(deadlines)
    best = None
    for order in permutations(range(n)):
        for boundary in range(1 << (n - 1)):
            stops = [i + 1 for i in range(n - 1) if boundary & (1 << i)] + [n]
            path = tuple(order[a:b] for a, b in zip([0] + stops, stops))
            if max(map(len, path)) > capacity or evaluate(path, upper, setup, deadlines)[2]:
                continue
            value = evaluate(path, prediction, setup, deadlines)[:2]
            best = value if best is None else min(best, value)
    return best


def test_exact():
    rng = Random(81109)
    count = 160
    for _ in range(count):
        n = rng.randint(1, 5)
        upper = [rng.randint(1, 25) for _ in range(n)]
        prediction = [rng.randint(0, 30) for _ in range(n)]
        deadlines = [rng.randint(12, 115) for _ in range(n)]
        setup = rng.randint(0, 18)
        capacity = rng.randint(1, n)
        path = solve(deadlines, upper, prediction, setup, capacity)
        if path is not None:
            assert evaluate(path, upper, setup, deadlines)[2] == 0
            assert sorted(i for group in path for i in group) == list(range(n))
        score = evaluate(path, prediction, setup, deadlines)
        assert (score[:2] if score is not None else None) == brute(deadlines, upper, prediction, setup, capacity)

    upper, deadlines = [10, 5, 3, 15, 3], [59, 99, 71, 26, 71]
    exact = solve(deadlines, upper, upper, 8, 3)
    edd = solve_ordered(deadlines, upper, upper, 8, 3)
    assert len(exact) == brute(deadlines, upper, upper, 8, 3)[0] == 2
    assert len(edd) == 3
    assert solve([6], [3], [3], 4, 1) is None
    path = solve([7], [3], [3], 4, 1)
    assert evaluate(path, [4], 4, [7])[2] == 1
    uniform_count = 240
    for _ in range(uniform_count):
        n = rng.randint(1, 8)
        capacity = rng.randint(1, n)
        randomized_deadlines = [rng.randint(10, 180) for _ in range(n)]
        uniform_upper = [rng.randint(0, 25)] * n
        setup = rng.randint(0, 30)
        general = solve(randomized_deadlines, uniform_upper, uniform_upper, setup, capacity)
        ordered = solve_ordered(randomized_deadlines, uniform_upper, uniform_upper, setup, capacity)
        assert (general is None) == (ordered is None)
        if general is not None:
            assert len(general) == len(ordered)
            assert evaluate(ordered, uniform_upper, setup, randomized_deadlines)[2] == 0
    return {'exact_checks': count, 'uniform_envelope_checks': uniform_count,
            'deadline_counterexample': deadlines,
            'upper': upper, 'setup': 8, 'capacity': 3, 'exact': exact, 'contiguous': edd,
            'infeasible_fixture_refused': True, 'outside_envelope_miss': True}


class Mean:
    def __init__(self):
        self.locations = {}

    def predict(self, key, fallback):
        if key not in self.locations:
            return fallback
        total, count = self.locations[key]
        return (total + count // 2) // count

    def update(self, key, cost):
        total, count = self.locations.get(key, (0, 0))
        self.locations[key] = (total + cost, count + 1)


class RecentMean:
    """Conventional exponentially weighted estimate per feature bucket."""

    def __init__(self):
        self.locations = {}

    def predict(self, key, fallback):
        value = self.locations.get(key)
        return fallback if value is None else (value + 32) // 64

    def update(self, key, value):
        prior = self.locations.get(key, value * 64)
        self.locations[key] = (3 * prior + 64 * value + 2) // 4


POLICIES = ('global', 'size', 'tag', 'interaction', 'selected')


class Catalog:
    """Choose among supplied feature projections from pre-update prediction errors."""

    def __init__(self):
        self.models = [Mean() for _ in POLICIES[:-1]]
        self.error = [0] * len(self.models)
        self.selected = Counter()

    def predict(self, features):
        size, tag = features
        keys = (0, size, tag, features)
        neutral = self.models[0].predict(0, 33)
        return [model.predict(key, neutral) for model, key in zip(self.models, keys)]

    def choose(self):
        return min(range(len(self.error)), key=self.error.__getitem__)

    def update(self, features, observed):
        size, tag = features
        keys = (0, size, tag, features)
        for i, (model, key, estimate) in enumerate(zip(self.models, keys, self.predict(features))):
            self.error[i] = self.error[i] * 31 // 32 + abs(observed - estimate)
            model.update(key, observed)


def sample(rng, regime, test):
    size = rng.randrange(4)
    tag = rng.randrange(4)
    tag_name = tag + 100 if test and regime == 'recoded' else tag
    if regime == 'tagged':
        value = 12 + 11 * tag + 2 * size
    elif regime == 'drift' and test:
        value = 47 - 11 * size + 2 * tag
    else:
        value = 10 + 12 * size + 2 * tag
    return (size, tag_name), value + rng.randint(-3, 3)


def panel(regime, seed, count):
    rng = Random(seed)
    history = [sample(rng, regime, False) for _ in range(160)]
    workloads = []
    setup, cap = 44, 3
    for _ in range(count):
        n = rng.randint(4, 8)
        items = [sample(rng, regime, True) for _ in range(n)]
        upper = [60] * n  # Known fixture envelope, independent of the sampled duration.
        deadlines = [rng.randint(130, (setup + 60) * n + 20) for _ in items]
        workloads.append((items, deadlines, upper))

    result = {}
    recent_methods = ('recent_size', 'recent_interaction')
    for policy in POLICIES + recent_methods + ('envelope', 'edd_contiguous', 'oracle'):
        methods = {'global': 0, 'size': 1, 'tag': 2, 'interaction': 3,
                   'recent_size': 1, 'recent_interaction': 3}
        idx = methods.get(policy)
        catalog = Catalog() if policy == 'selected' else None
        estimator = RecentMean if policy in recent_methods else Mean
        model = estimator() if idx is not None else None
        fallback = estimator() if idx not in (None, 0) else None

        def key(features):
            return (0, *features, features)[idx]

        def learn(items):
            if catalog is not None:
                for features, elapsed in items:
                    catalog.update(features, elapsed)
            if model is not None:
                for features, elapsed in items:
                    model.update(key(features), elapsed)
                    if fallback is not None:
                        fallback.update(0, elapsed)

        t = perf_counter_ns()
        learn(history)
        fit_ns = perf_counter_ns() - t
        work_ns = []
        model_ns = []
        verify_ns = []
        starts = []
        completion = []
        optimized_completion = []
        misses = 0
        deferred = 0
        for items, deadlines, upper in workloads:
            actual = [observed for _, observed in items]
            assert all(0 <= a <= b for a, b in zip(actual, upper))
            t = perf_counter_ns()
            if catalog is not None:
                arm = catalog.choose()
                catalog.selected[POLICIES[arm]] += 1
                prediction = [catalog.predict(features)[arm] for features, _ in items]
            elif model is not None:
                neutral = fallback.predict(0, 33) if fallback is not None else 33
                prediction = [model.predict(key(features), neutral) for features, _ in items]
            else:
                prediction = actual if policy == 'oracle' else upper
            plan_started = perf_counter_ns()
            schedule = solve_ordered if policy == 'edd_contiguous' else solve
            path = schedule(deadlines, upper, prediction, setup, cap)
            plan_ended = perf_counter_ns()
            work_ns.append(plan_ended - plan_started)
            certified = path is not None
            if not certified:
                deferred += 1
                # No closed group was certified. The independent requests run sequentially.
                path = tuple((i,) for i in sorted(range(len(items)), key=lambda i: (deadlines[i], i)))
            else:
                assert evaluate(path, upper, setup, deadlines)[2] == 0
            decided = perf_counter_ns()
            grouped, scored, late = evaluate(path, actual, setup, deadlines)
            if certified:
                assert late == 0
                optimized_completion.append(scored)
            starts.append(grouped)
            completion.append(scored)
            misses += late
            feedback = perf_counter_ns()
            learn(items)  # All completed observations arrive only after dispatch and scoring.
            model_ns.append((plan_started - t) + (perf_counter_ns() - feedback))
            verify_ns.append(decided - plan_ended)
        result[policy] = {'total_starts': sum(starts), 'total_completion_ticks': sum(completion),
                          'deferred_workloads': deferred, 'late_jobs_including_fallback': misses,
                          'certified_completion_ticks': sum(optimized_completion),
                          'initial_fit_us': round(fit_ns / 1000, 1),
                          'median_policy_us': round(median(model_ns) / 1000, 1),
                          'mean_policy_us': round(mean(model_ns) / 1000, 1),
                          'mean_verify_or_fallback_us': round(mean(verify_ns) / 1000, 1),
                          'median_solve_us': round(median(work_ns) / 1000, 1),
                          'mean_solve_us': round(mean(work_ns) / 1000, 1),
                          'first_32_completion_ticks': sum(completion[:32])}
        if catalog is not None:
            result[policy]['selected_per_turn'] = dict(catalog.selected)
            result[policy]['retained_buckets'] = sum(len(m.locations) for m in catalog.models)
        elif model is not None:
            result[policy]['retained_buckets'] = len(model.locations) + (len(fallback.locations) if fallback is not None else 0)
    exact = [result[policy] for policy in POLICIES + recent_methods + ('envelope', 'oracle')]
    assert len({(r['total_starts'], r['deferred_workloads']) for r in exact}) == 1
    assert result['oracle']['total_completion_ticks'] <= min(r['total_completion_ticks'] for r in exact)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=400)
    args = parser.parse_args()
    assert args.count > 0
    report = {'adjudication': test_exact(), 'workloads_per_regime': args.count}
    report['regimes'] = {regime: panel(regime, seed, args.count)
                         for seed, regime in enumerate(('stable', 'tagged', 'recoded', 'drift'), start=24901)}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
