# SPDX-License-Identifier: AGPL-3.0-only
"""Exact independent checks of typed latent-demand policy and a monotone pruning gate."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
from math import prod


def from_counts(counts, group):
    return tuple(value + (index == group) for index, value in enumerate(counts))


def typed_policy(prior, probabilities, prices, rebuild, upkeep, prune):
    budget = rebuild - upkeep
    start = (0,) * len(prices)
    final = tuple(len(steps) for steps in prices)

    @lru_cache(maxsize=None)
    def survival(counts):
        return sum(weight * prod((1-probabilities[t][z])**n for t, n in enumerate(counts))
                   for z, weight in enumerate(prior))

    @lru_cache(maxsize=None)
    def search(counts):
        current = survival(counts)
        best = (Q(0), ())
        for t, fees in enumerate(prices):
            if counts[t] == len(fees):
                continue
            next_counts = from_counts(counts, t)
            gain = budget * (current-survival(next_counts)) - current * fees[counts[t]]
            if prune and gain <= 0:
                continue
            continuation, route = search(next_counts)
            best = max(best, (gain + continuation, (t,) + route))
        return best

    cold = rebuild * (1 - survival(final))
    gain, route = search(start)
    optimal = min(cold, upkeep, cold-gain)
    return optimal, gain, route, survival


def complete_individual(prior, probabilities, prices, rebuild, upkeep):
    tests = [(t, fee) for t, fees in enumerate(prices) for fee in fees]
    n = len(tests)
    outcomes = tuple(product((0, 1), repeat=n))
    law = []
    for bits in outcomes:
        mass = sum(q * prod(probabilities[t][z] if bit else 1-probabilities[t][z]
                            for (t, _), bit in zip(tests, bits)) for z, q in enumerate(prior))
        label = sum(bit << i for i, bit in enumerate(bits))
        law.append((label, mass))
    assert sum(weight for _, weight in law) == 1

    @lru_cache(maxsize=None)
    def survival(mask):
        return sum(weight for label, weight in law if not label & mask)

    no_return = law[0][1]

    @lru_cache(maxsize=None)
    def solve(mask):
        current = survival(mask)
        costs = [rebuild * (current-no_return), upkeep * current]
        for i, (_, charge) in enumerate(tests):
            bit = 1 << i
            if mask & bit:
                continue
            conditioned = mask | bit
            costs.append(charge*current + upkeep*(current-survival(conditioned)) + solve(conditioned))
        return min(costs)

    return solve(0)


def greedy_gain(prior, probabilities, prices, rebuild, upkeep, survival):
    counts = (0,) * len(prices)
    value = Q(0)
    route = []
    while True:
        s = survival(counts)
        candidates = []
        for t, steps in enumerate(prices):
            if counts[t] == len(steps):
                continue
            next_counts = from_counts(counts, t)
            positive_mass = s - survival(next_counts)
            if positive_mass:
                cost = steps[counts[t]] * s
                candidates.append((cost / positive_mass, t, next_counts, cost, positive_mass))
        if not candidates:
            break
        ratio, t, nxt, cost, positive = min(candidates)
        if ratio >= rebuild-upkeep:
            break
        counts = nxt
        value += (rebuild-upkeep)*positive - cost
        route.append(t)
    return value, tuple(route)


def positive_load_witness():
    prior = (Q(1, 2), Q(1, 2))
    probabilities = ((Q(1, 20), Q(9, 10)), (Q(1, 5), Q(4, 5)))
    prices = ((Q(1, 2), Q(3, 4), Q(1)),) * 2
    value, upkeep = 12, 7
    optimum, gain, route, survival = typed_policy(prior, probabilities, prices, value, upkeep, True)
    reference = complete_individual(prior, probabilities, prices, value, upkeep)
    greedy, greedy_order = greedy_gain(prior, probabilities, prices, value, upkeep, survival)
    assert optimum == reference == Q(860137, 125000)
    assert (gain, route) == (Q(497, 200), (1, 1, 1))
    assert (greedy, greedy_order) == (Q(4867, 2000), (1, 0, 1, 1))
    print(f'Typed example: optimal B→B→B, cost {optimum}, gain {gain}.')
    print(f'Greedy B→A→B→B gains {greedy}, spends {gain-greedy} more than the exact optimum.')
    print('Two types with 3 items each: at most 16 count states versus 64 individual subsets.')


def complementary_witness():
    prior = (Q(1, 2), Q(1, 2))
    rates = ((Q(4, 5), Q(1, 20)), (Q(1, 20), Q(4, 5)))
    fees = ((Q(9, 4),),) * 2
    m, h = 25, 20
    optimal, gain, route, survival = typed_policy(prior, rates, fees, m, h, False)
    assert complete_individual(prior, rates, fees, m, h) == optimal
    assert gain == Q(81, 160) and len(route) == 2
    assert (m-h)*(1-survival((1,0))) - fees[0][0] == -Q(1, 8)
    assert (m-h)*(1-survival((0,1))) - fees[1][0] == -Q(1, 8)
    assert m*(1-survival((1,1)))-h == Q(1, 4)
    assert typed_policy(prior, rates, fees, m, h, True)[0] > optimal
    print('Opposite loads: each first standalone net is -1/8; two tests net 81/160 versus blind 1/4.')


def verify_grid():
    checked = 0
    monotone = 0
    loads = ((Q(1, 8), Q(3, 4)), (Q(1, 4), Q(1, 2)), (Q(1, 2), Q(1, 4)))
    fees = ((Q(1, 4), Q(3, 4)), (Q(1, 2), Q(1)))
    for prior, rates, price, h in product(
        ((Q(1, 3), Q(2, 3)), (Q(1, 2), Q(1, 2))),
        tuple(product(loads, repeat=2)), tuple(product(fees, repeat=2)), (3, 5, 7)
    ):
        optimum, gain, _, _ = typed_policy(prior, rates, price, 8, h, False)
        assert complete_individual(prior, rates, price, 8, h) == optimum
        checked += 1
        if all(p[0] <= p[1] for p in rates):
            assert typed_policy(prior, rates, price, 8, h, True)[:2] == (optimum, gain)
            monotone += 1
    print(f'Exact independent individual-cost solver agrees across {checked} latent cases; pruning agrees in {monotone} aligned-load cases.')


if __name__ == '__main__':
    positive_load_witness()
    complementary_witness()
    verify_grid()
