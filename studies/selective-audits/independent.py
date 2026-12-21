"""Independent finite policy and readiness-table checks for Cycle 83."""

from collections import Counter
from fractions import Fraction as Q
from itertools import combinations, product


COSTS = (5, 4, 3)
FRESH = 3
REFERENCE = (2, 2, 1)
PANELS = tuple(product(range(3), repeat=3))


def completed(audited):
    observed = sum(audited)
    return observed >= 4 or observed + 2 * (3 - len(audited)) <= 3


def oracle_cost(panel, mandatory=None):
    admissible = (
        FRESH + sum(COSTS[index] for index in subset)
        for size in range(4)
        for subset in combinations(range(3), size)
        if (mandatory is None or mandatory in subset)
        and completed(tuple(panel[index] for index in subset))
    )
    return min(admissible)


def online_cost(panel, first, next_after):
    second = next_after[panel[first]]
    observed = panel[first], panel[second]
    first_two = FRESH + COSTS[first] + COSTS[second]
    if completed(observed):
        return first_two
    return first_two + COSTS[3 - first - second]


def check_online_comparison():
    assert not any(completed((value,)) for value in range(3))
    assert sum(not completed(pair) for pair in product(range(3), repeat=2)) == 5

    histogram = Counter(oracle_cost(panel) for panel in PANELS)
    assert histogram == {10: 12, 11: 6, 12: 5, 15: 4}
    oracle_mean = Q(sum(cost * count for cost, count in histogram.items()), len(PANELS))
    assert oracle_mean == Q(34, 3)
    forced_witnesses = ((0, 0, 0), (0, 1, 1), (0, 0, 2))
    for forced, witness in enumerate(forced_witnesses):
        assert oracle_cost(witness, forced) > oracle_cost(witness)

    scores = {}
    for first in range(3):
        remaining = tuple(index for index in range(3) if index != first)
        for next_after in product(remaining, repeat=3):
            uniform_costs = [online_cost(panel, first, next_after) for panel in PANELS]
            scores[first, next_after] = (
                Q(sum(uniform_costs), len(PANELS)),
                online_cost(REFERENCE, first, next_after),
                max(uniform_costs),
            )
    assert len(scores) == 24
    assert min(v[0] for v in scores.values()) == Q(115, 9)
    assert min(v[2] for v in scores.values()) == 15
    assert Q(115, 9) - oracle_mean == Q(13, 9)

    pairs = {(average, focal) for average, focal, _ in scores.values()}
    efficient = {
        (average, focal) for average, focal in pairs
        if not any(
            other_average <= average and other_focal <= focal
            for other_average, other_focal in pairs - {(average, focal)}
        )
    }
    assert efficient == {(Q(115, 9), 15), (Q(13), 12)}
    assert scores[1, (2, 2, 0)] == (Q(13), 12, 15)
    switch = (Q(13) - Q(115, 9)) / ((15 - Q(115, 9)) - (12 - Q(13)))
    assert switch == Q(2, 29)
    for mix in (Q(0), switch / 2, switch, switch * 2, Q(1)):
        early = (1 - mix) * Q(115, 9) + mix * 15
        informed = (1 - mix) * 13 + mix * 12
        assert (early <= informed) == (mix <= switch)


def readiness_table(left_audit, right_audit, new_flow, last_coordinate):
    a, b, t, z = left_audit, right_audit, new_flow, last_coordinate
    table = (
        (2 - a - t, a, 0, t, 0, 0),
        (a, 2 - a, 0, 0, 0, 0),
        (0, 0, 2 - b, b, 0, 0),
        (t, 0, b, 2 - b - t, 0, 0),
        (0, 0, 0, 0, z, 2 - z),
        (0, 0, 0, 0, 2 - z, z),
    )
    assert all(sum(row) == 2 for row in table)
    assert all(sum(column) == 2 for column in zip(*table))
    assert all(0 <= cell <= 2 for row in table for cell in row)
    return table


def exact_payoff(table, fee=1):
    return sum(
        (2 if row % 2 == 0 else -3) * table[row][column]
        for row in range(6)
        for column in (0, 2, 4)
    ) - fee


def expanded_lower(a_cap, b_cap, flow_cap):
    flow = min(flow_cap, 2 - max(a_cap, b_cap))
    witness = readiness_table(a_cap, b_cap, flow, 0)
    return exact_payoff(witness)


def check_support_and_scope():
    assert exact_payoff(readiness_table(0, 0, 0, 1)) == 6
    assert exact_payoff(readiness_table(0, 0, 2, 1)) == -4
    assert exact_payoff(readiness_table(0, 0, 0, 0)) == 1
    assert exact_payoff(readiness_table(0, 0, 2, 0)) == -9
    assert exact_payoff(readiness_table(0, 0, 0, 0), fee=4) == -2

    grid = tuple(Q(i, 2) for i in range(5))
    reachable = {}
    for a, b, t, z in product(grid, repeat=4):
        if t + max(a, b) <= 2:
            value = exact_payoff(readiness_table(a, b, t, z))
            assert value == 1 + 5 * (z - a - b - t)
            reachable[a, b, t, z] = value
    comparisons = 0
    for a_cap, b_cap, flow_cap in product(grid, repeat=3):
        values = [
            value for (a, b, t, _), value in reachable.items()
            if a <= a_cap and b <= b_cap and t <= flow_cap
        ]
        assert expanded_lower(a_cap, b_cap, flow_cap) == min(values)
        comparisons += 1
    assert expanded_lower(0, 0, Q(19, 100)) == Q(1, 20)
    assert expanded_lower(0, 0, Q(1, 5)) == 0
    assert expanded_lower(Q(1, 20), Q(1, 10), Q(1, 20)) == 0
    return comparisons


def check_retention():
    reference = readiness_table(0, 0, 0, 1)
    assert exact_payoff(reference, fee=4) == 3
    assert FRESH + sum(COSTS) == 15
    assert 1 + 2 + COSTS[2] == 6
    for survival, storage_each in product((Q(0), Q(1, 10), Q(1, 2), Q(1)), (0, 2, Q(9, 2), 5)):
        difference = survival * (15 - 6) - (1 - survival) - 2 * storage_each
        assert (difference > 0) == (survival > (1 + 2 * storage_each) / 10)


if __name__ == '__main__':
    check_online_comparison()
    support_comparisons = check_support_and_scope()
    check_retention()
    print('Oracle all-in cost 34/3; best online 115/9; gap 13/9; minimax 15.')
    print('24 causal policies give an exact prior-mix switch at 2/29 without changing admissibility.')
    print(f'{support_comparisons} expanded-support bounds matched feasible tables.')
    print('Sharp break-even bound with exact audits: total new-edge mass 2/5.')
    print('With failed scope lookup charged 1, reuse pays iff survival > (1 + 2*storage)/10.')
