# SPDX-License-Identifier: AGPL-3.0-only
"""Exact finite policy checks for inspection before subtotal upkeep."""
from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product


@dataclass(frozen=True)
class Commit:
    upkeep: int
    inspection: int | None
    # Joint probabilities for the report label and the next observed state.
    edges: tuple


def by_report(edges):
    return {
        report: tuple((weight, child) for label, weight, child in edges if label == report)
        for report in sorted({label for label, weight, _ in edges if weight})
    }


def positive(value):
    return max(Q(0), value)


def observed_children(weighted):
    weights = {}
    for weight, child in weighted:
        weights[child] = weights.get(child, Q(0)) + weight
    return tuple((weight, child) for child, weight in weights.items() if weight)


@lru_cache(maxsize=None)
def cold_cost(node):
    if not isinstance(node, Commit):
        return Q(node)
    return sum(weight * cold_cost(child) for _, weight, child in node.edges)


@lru_cache(maxsize=None)
def option(node, budget):
    if not isinstance(node, Commit):
        return Q(node)
    h = node.upkeep
    c = node.inspection
    actions = [Q(0)]
    if budget >= h:
        forecast = sum(weight * option(child, budget - h) for _, weight, child in node.edges if weight)
        actions.append(forecast - h)
    if c is not None and budget >= c + h:
        branches = by_report(node.edges).values()
        inspected = sum(
            positive(sum(weight * (option(child, budget - c - h) - h) for weight, child in branch))
            for branch in branches
        )
        actions.append(inspected - c)
    return max(actions)


@lru_cache(maxsize=None)
def enumerate_costs(node, budget):
    """Enumerate actual costs without solving for incremental option value."""
    if not isinstance(node, Commit):
        return frozenset((Q(0),))
    h = node.upkeep
    choices = {cold_cost(node)}
    edges = observed_children((weight, child) for _, weight, child in node.edges)
    if budget >= h:
        for outcomes in product(*(enumerate_costs(child, budget - h) for _, child in edges)):
            choices.add(h + sum(w * o for (w, _), o in zip(edges, outcomes)))

    c = node.inspection
    if c is not None and budget >= c:
        report_branches = []
        for report_edges in by_report(node.edges).values():
            edges = observed_children(report_edges)
            by_action = {sum(weight * cold_cost(child) for weight, child in edges)}
            if budget >= c + h:
                for continuation in product(*(enumerate_costs(child, budget - c - h) for _, child in edges)):
                    by_action.add(sum(w * (h + cost) for (w, _), cost in zip(edges, continuation)))
            report_branches.append(by_action)
        choices.update(c + sum(outcomes) for outcomes in product(*report_branches))
    return frozenset(choices)


@lru_cache(maxsize=None)
def one_commit(upkeep, query_cost):
    return Commit(upkeep, None, (('none', Q(1), query_cost),))


def example(first, second, rebuild, probability, report_if_return, report_if_absent, fee):
    warm_next = one_commit(second, rebuild)
    edges = (
        ('pending', probability * report_if_return, warm_next),
        ('missing', probability * (1 - report_if_return), warm_next),
        ('closed', (1 - probability) * report_if_absent, 0),
        ('missing', (1 - probability) * (1 - report_if_absent), 0),
    )
    assert sum(weight for _, weight, _ in edges) == 1
    return Commit(first, fee, edges)


def results():
    budget = 100
    ordinary = example(4, 4, 15, Q(1, 3), Q(3, 4), Q(3, 4), 1)
    censored = example(4, 4, 15, Q(1, 3), Q(1, 4), Q(3, 4), 1)
    expensive_next = example(2, 11, 10, Q(1), Q(0), Q(0), None)
    assert cold_cost(ordinary) == 5
    assert option(ordinary, budget) == Q(3, 4)
    assert min(enumerate_costs(ordinary, budget)) == Q(17, 4)
    assert option(ordinary, 8) == 0
    assert option(ordinary, 9) == Q(3, 4)
    assert option(censored, budget) == Q(2, 3)
    assert min(enumerate_costs(censored, budget)) == Q(13, 3)
    assert option(expensive_next, budget) == 0
    returning_probability = Q(1, 3)
    fixed_costs = [returning_probability * 15, 4 + returning_probability * 15,
                   4 + returning_probability * 4]
    assert fixed_costs == [Q(5), Q(9), Q(16, 3)]
    costly_inspection = example(4, 4, 15, returning_probability, Q(3, 4), Q(3, 4), 2)
    assert cold_cost(costly_inspection) - option(costly_inspection, budget) == 5
    compulsory = 2 + Q(3, 4) * returning_probability * 8 + Q(1, 4) * returning_probability * 15
    assert compulsory == Q(21, 4)
    print('Independent delivery: cold 5, inspect-and-condition 17/4, gross information value 7/4.')
    print('Fixed cutoffs 0, 1 and 2+: costs 5, 9 and 16/3. Inspection at fee 2: optional 5, compulsory 21/4.')
    print('Budgeted example: optional-work cap 8 yields 5, cap 9 yields 17/4.')
    print('Informative silence: posterior 3/5 given missing, optimum cost 13/3, maintain on missing.')
    print('Guaranteed return with an intervening update priced 11 and rebuild 10: abandon before paying the first 2.')

    cases = 0
    rates = (Q(0), Q(1, 4), Q(3, 4), Q(1))
    for h, k, b, p, ping, clear, fee, reserve in product(
        (1, 4, 8), (2, 4, 11), (6, 15), (Q(0), Q(1, 3), Q(2, 3), Q(1)),
        rates, rates, (0, 1, 2), (0, 4, 8, 9, 20)
    ):
        root = example(h, k, b, p, ping, clear, fee)
        result = cold_cost(root) - option(root, reserve)
        assert result == min(enumerate_costs(root, reserve))
        if reserve >= h + k + fee:
            inspect_free = example(h, k, b, p, ping, clear, 0)
            blind = example(h, k, b, p, ping, clear, None)
            gain = option(inspect_free, reserve) - option(blind, reserve)
            maximum = max(0, b - k)
            bound = h * (1 - Q(h, maximum)) if h < maximum else Q(0)
            assert 0 <= gain <= bound
        cases += 1
    sharp = example(4, 4, 15, Q(4, 11), Q(1), Q(1), 0)
    assert option(sharp, budget) == Q(28, 11)
    print(f'Independent complete policy enumeration and information bound matched across {cases} cases.')
    print('Sharp gross inspection bound with maximum next value 11 and upkeep 4: 28/11.')


if __name__ == '__main__':
    results()
