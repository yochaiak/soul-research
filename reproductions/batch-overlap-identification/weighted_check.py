"""Paired comparison of arbitrary and maximum-reserve interior trees."""

from collections import Counter
from random import Random
from statistics import median
from time import process_time_ns

from forest import InteriorForest
from forest_check import explicit_cases, held_revision_families, verify_plan
from weighted_forest import ReserveWeightedForest


def compare():
    cases = tuple(held_revision_families())
    implementations = (InteriorForest, ReserveWeightedForest)
    outcomes = {}
    for implementation in implementations:
        grade = []
        for edges, bounds, anchor, deltas in cases:
            planner = implementation(8, edges, bounds, anchor)
            for delta in deltas:
                try:
                    patch = planner.plan(bounds, anchor, delta)
                except ValueError:
                    grade.append(False)
                else:
                    verify_plan(8, edges, bounds, anchor, delta, patch)
                    grade.append(True)
        outcomes[implementation] = grade

    def measure(implementation):
        construct = propose = 0
        grade = []
        for edges, bounds, anchor, deltas in cases:
            start = process_time_ns()
            planner = implementation(8, edges, bounds, anchor)
            acquired = process_time_ns()
            for delta in deltas:
                try:
                    planner.plan(bounds, anchor, delta)
                except ValueError:
                    grade.append(False)
                else:
                    grade.append(True)
            ended = process_time_ns()
            construct += acquired - start
            propose += ended - acquired
        if grade != outcomes[implementation]:
            raise AssertionError("timed plan outcome changed")
        return construct, propose, construct + propose

    rng = Random(467)
    times = {implementation: [] for implementation in implementations}
    for _ in range(15):
        for implementation in rng.sample(implementations, len(implementations)):
            times[implementation].append(measure(implementation))

    print("arbitrary | weighted outcome tally", dict(Counter(zip(*outcomes.values()))))
    for implementation in implementations:
        construction, proposals, total = (median(series) / 1e6 for series in zip(*times[implementation]))
        print(implementation.__name__, "median CPU ms", f"construction={construction:.3f}",
              f"plans={proposals:.3f}", f"total={total:.3f}")


if __name__ == "__main__":
    explicit_cases()
    square = ((0, 2), (0, 3), (1, 2), (1, 3))
    bounds = ((0, 5),) * 4
    anchor = (4, 2, 2, 2)
    delta = {0: 1, 2: -1}
    weighted = ReserveWeightedForest(4, square, bounds, anchor)
    if verify_plan(4, square, bounds, anchor, delta, weighted.plan(bounds, anchor, delta)) != (4, 3, 3, 1):
        raise AssertionError("weighted forest missed the wider alternate path")
    compare()
