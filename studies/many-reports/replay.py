# SPDX-License-Identifier: AGPL-3.0-only
"""Verify independent optional ordering, dependent search, and three-way bounds."""
from fractions import Fraction as Q
from itertools import combinations, permutations, product
from math import prod


def optional_savings(order, rates, fees, benefit):
    """Gain relative to cold, dropping the proof after an empty/all-negative path."""
    value = Q(0)
    survival = Q(1)
    for item in order:
        value += survival * (rates[item] * benefit - fees[item])
        survival *= 1 - rates[item]
    return value


def conventional_independent(rates, fees, value, upkeep):
    benefit = value - upkeep
    ordered = tuple(sorted(
        (i for i in range(len(rates)) if fees[i] < benefit * rates[i]),
        key=lambda i: fees[i] / rates[i],
    ))
    blind = value * (1 - prod(1-rate for rate in rates)) - upkeep
    return ordered, max(Q(0), blind, optional_savings(ordered, rates, fees, benefit))


def all_ordered_subsets(size):
    return tuple(order for length in range(size+1) for order in permutations(range(size), length))


def exhaustive(rates, fees, value, upkeep):
    """Enumerate unconditional actual costs, including stop-and-hold policies."""
    outcomes = tuple(product((0, 1), repeat=len(rates)))
    masses = {
        outcome: prod(rate if bit else 1-rate for bit, rate in zip(outcome, rates))
        for outcome in outcomes
    }
    minimum_for_order = []
    for order in all_ordered_subsets(len(rates)):
        paid = Q(0)
        unresolved_warm_mass = Q(0)
        for outcome, mass in masses.items():
            work = 0
            found = False
            for i in order:
                work += fees[i]
                if outcome[i]:
                    found = True
                    break
            if found:
                work += upkeep
            elif any(outcome):
                unresolved_warm_mass += mass
            paid += mass * work
        negative_mass = sum(mass for outcome, mass in masses.items() if not any(outcome[i] for i in order))
        minimum_for_order.append(paid + min(upkeep * negative_mass, value * unresolved_warm_mass))
    return sum(mass * value for outcome, mass in masses.items() if any(outcome)) - min(minimum_for_order)


def example_independent():
    rates, fees = (Q(1, 4), Q(1, 3), Q(1, 5), Q(1, 10)), (Q(1, 2), Q(3, 2), Q(1, 4), Q(1, 2))
    order, saving = conventional_independent(rates, fees, 10, 6)
    assert order == (2, 0) and saving == exhaustive(rates, fees, 10, 6) == Q(19, 20)
    assert 10 * (1-prod(1-p for p in rates)) - saving == Q(109, 20)
    print('Independent optional example: order 3 then 1, cold 32/5, blind hold 6, optimal adaptive 109/20.')


def check_independent():
    cases = 0
    for rates, fees, upkeep in product(
        product((Q(1, 4), Q(3, 4)), repeat=4),
        product((Q(1, 2), Q(3, 2)), repeat=4),
        (2, 4, 6)
    ):
        _, predicted = conventional_independent(rates, fees, 8, upkeep)
        assert predicted == exhaustive(rates, fees, 8, upkeep)
        cases += 1
    print(f'Enumerated actual costs of all optional plans in {cases} independent cost/rate cases.')


def projection(law, indices):
    return {
        observed: sum(mass for bits, mass in law.items() if tuple(bits[k] for k in indices) == observed)
        for observed in product((0, 1), repeat=len(indices))
    }


def parity_witness():
    for size in range(3, 9):
        worlds = tuple(product((0, 1), repeat=size))
        even = {bits: Q((sum(bits) % 2) == 0, 2**(size-1)) for bits in worlds}
        odd = {bits: Q((sum(bits) % 2) == 1, 2**(size-1)) for bits in worlds}
        for visible in combinations(range(size), size-1):
            assert projection(even, visible) == projection(odd, visible)
        assert even[(0,)*size] == Q(1, 2**(size-1)) and not odd[(0,)*size]
    print('Parity worlds with 3..8 tasks match every proper marginal. For 3 tasks their union rates are 3/4 and 1.')


def triple_interval(count, single, pair):
    p1, p2, p3 = single
    p12, p13, p23 = pair
    return (
        max(0, p12+p13-p1, p12+p23-p2, p13+p23-p3),
        min(p12, p13, p23, count-sum(single)+sum(pair)),
    )


def compositions(total, length):
    if length == 1:
        yield (total,)
    else:
        for first in range(total+1):
            for rest in compositions(total-first, length-1):
                yield (first,) + rest


def check_pair_marginals():
    states = tuple(product((0, 1), repeat=3))
    profiles = 0
    for count in range(1, 7):
        possible = {}
        for counts in compositions(count, len(states)):
            single = tuple(sum(n*bits[i] for bits, n in zip(states, counts)) for i in range(3))
            pair = tuple(sum(n*bits[i]*bits[j] for bits, n in zip(states, counts))
                         for i, j in combinations(range(3), 2))
            possible.setdefault((single, pair), set()).add(counts[-1])
        for (single, pair), actual in possible.items():
            lower, upper = triple_interval(count, single, pair)
            assert actual == set(range(lower, upper+1))
            profiles += 1
    print(f'Sharp three-way intersection bounds equal all feasible completions in {profiles} count profiles.')


def check_dependent_order():
    law = dict(zip(product((0, 1), repeat=3), (Q(x, 32) for x in (1, 6, 7, 1, 1, 8, 7, 1))))
    assert sum(law.values()) == 1 and min(law.values()) > 0
    remaining = set(range(3))
    candidates = dict(law)
    greedy_order = []
    while remaining:
        best = max(sorted(remaining), key=lambda i: sum(mass*bits[i] for bits, mass in candidates.items()))
        greedy_order.append(best)
        remaining.remove(best)
        candidates = {bits: mass for bits, mass in candidates.items() if not bits[best]}

    def cost(order):
        work = Q(0)
        for state, mass in law.items():
            paid = 0
            for i in order:
                paid += 1
                if state[i]:
                    break
            work += paid * mass
        return work

    greedy = cost(greedy_order)
    best = min((cost(order), order) for order in permutations(range(3)))
    assert greedy_order == [0, 1, 2] and greedy == Q(27, 16)
    assert best == (Q(25, 16), (1, 2, 0))
    print('All-positive-support dependent example: greedy 1→2→3 costs 27/16; optimum 2→3→1 costs 25/16.')


if __name__ == '__main__':
    example_independent()
    check_independent()
    parity_witness()
    check_pair_marginals()
    check_dependent_order()
