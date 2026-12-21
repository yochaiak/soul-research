"""Exact selective decision certificates on a bounded readiness table."""

from itertools import combinations, product
from fractions import Fraction
from functools import cache


DIRECT_COST = (5, 4, 3)
REFERENCE = (2, 2, 1)
FRESH_SCOPE = 3
REUSE_SCOPE = 1
REVALIDATE_CELL = 1


def certificate_problem(values, threshold, act):
    if act:
        return tuple(5 * mass for mass in values), threshold + 1
    return tuple(5 * (2 - mass) for mass in values), 10 * len(values) - threshold


def min_certificate(values, costs, threshold, act=True):
    """Select minimum-cost acquired evidence for the fixed decision."""
    improvements, required = certificate_problem(values, threshold, act)
    if required <= 0:
        return 0, ()
    states = {0: (0, ())}
    for index, (improvement, fee) in enumerate(zip(improvements, costs)):
        updated = states.copy()
        for gain, (spent, edges) in states.items():
            next_gain = min(required, gain + improvement)
            candidate = spent + fee, (*edges, index)
            if next_gain not in updated or candidate < updated[next_gain]:
                updated[next_gain] = candidate
        states = updated
    return states.get(required)


def full_subset_search(values, costs, threshold, act=True):
    choices = []
    for length in range(len(values) + 1):
        for edges in combinations(range(len(values)), length):
            measured = 5 * sum(values[i] for i in edges)
            bound = measured if act else measured + 10 * (len(values) - length)
            if (bound > threshold) == act:
                choices.append((sum(costs[i] for i in edges), edges))
    return min(choices, default=None)


def audit_in_order(values, order, threshold):
    """Query exact values and stop when every compatible table has the same decision."""
    audited = []
    known = 0
    for index in order:
        audited.append(index)
        known += 5 * values[index]
        upper = known + 10 * (len(values) - len(audited))
        if known > threshold or upper <= threshold:
            break
    return tuple(audited), (known - threshold, known + 10 * (len(values) - len(audited)) - threshold)


def conventional_optimum(costs, threshold, worst_case):
    """Optimal ordinary decision tree for iid uniform masses in {0, 1, 2}, or minimax."""
    @cache
    def solve(known):
        remaining = [i for i, value in enumerate(known) if value is None]
        lower = 5 * sum(value for value in known if value is not None)
        if lower > threshold or lower + 10 * len(remaining) <= threshold:
            return Fraction(0), None

        choices = []
        for index in remaining:
            future = tuple(
                solve((*known[:index], value, *known[index + 1:]))[0]
                for value in range(3)
            )
            estimate = max(future) if worst_case else sum(future) / 3
            choices.append((costs[index] + estimate, index))
        return min(choices)

    return solve((None,) * len(costs))


def feasible_tables(add_support, observations):
    observed = {(0, 1): 0, (2, 3): 0} if observations else {}
    support = [
        sorted({2 * (row // 2), 2 * (row // 2) + 1} |
               ({3} if add_support and row == 0 else set()) |
               ({0} if add_support and row == 3 else set()))
        for row in range(6)
    ]

    def complete(row, columns_left, rows):
        if row == 6:
            assert sum(columns_left) == 0
            yield tuple(rows)
            return
        allowed = support[row]
        for cells in product(range(3), repeat=len(allowed)):
            if sum(cells) != 2:
                continue
            values = dict(zip(allowed, cells))
            if any(value > columns_left[column] for column, value in values.items()):
                continue
            if any(values.get(column, 0) != fixed for (r, column), fixed in observed.items()
                   if r == row):
                continue
            new_columns_left = tuple(
                left - values.get(column, 0) for column, left in enumerate(columns_left)
            )
            row_values = tuple(values.get(column, 0) for column in range(6))
            yield from complete(row + 1, new_columns_left, (*rows, row_values))

    yield from complete(0, (2,) * 6, ())


def payoff(table, fee=1):
    """Act on any timely selected raw column. Even rows have negative latest sign."""
    return sum(
        (2 if row % 2 == 0 else -3) * table[row][column]
        for row in range(6)
        for column in (0, 2, 4)
    ) - fee


def original_table(values):
    return tuple(
        tuple(
            (values[row // 2] if row % 2 == column % 2 else 2 - values[row // 2])
            if row // 2 == column // 2 else 0
            for column in range(6)
        )
        for row in range(6)
    )


def changed_table(before):
    after = [list(row) for row in before]
    for row, column, move in ((0, 0, -2), (0, 3, 2), (3, 0, 2), (3, 3, -2)):
        after[row][column] += move
    return tuple(map(tuple, after))


def run():
    threshold = 19   # +2/-3 rewards on six timely target units, and an attempt charge of 1.
    values_grid = tuple(product(range(3), repeat=3))
    comparisons = 0
    for values in values_grid:
        for costs in product(range(2, 6), repeat=3):
            for cutoff in range(30):
                for act in (False, True):
                    assert min_certificate(values, costs, cutoff, act) == full_subset_search(
                        values, costs, cutoff, act
                    )
                    comparisons += 1

    assert min_certificate(REFERENCE, DIRECT_COST, threshold) == (9, (0, 1))
    assert full_subset_search(REFERENCE, DIRECT_COST, threshold + 3) == (12, (0, 1, 2))
    fresh_selection, interval = audit_in_order(REFERENCE, (1, 0, 2), threshold)
    assert fresh_selection == (1, 0) and interval == (1, 11)
    assert audit_in_order(REFERENCE, (2, 1, 0), threshold) == ((2, 1, 0), (6, 6))
    assert audit_in_order((1, 1, 2), (1, 0, 2), threshold) == ((1, 0, 2), (1, 1))
    assert min_certificate((0, 0, 0), DIRECT_COST, threshold, act=False) == (7, (1, 2))
    assert audit_in_order((0, 0, 0), (2, 1, 0), threshold) == ((2, 1), (-19, -9))
    assert min_certificate(REFERENCE, (REVALIDATE_CELL, REVALIDATE_CELL, DIRECT_COST[2]),
                           threshold + 3) == (5, (0, 1, 2))
    assert FRESH_SCOPE + sum(DIRECT_COST[i] for i in fresh_selection) == 12
    assert FRESH_SCOPE + sum(DIRECT_COST) == 15
    assert REUSE_SCOPE + 2 * REVALIDATE_CELL + DIRECT_COST[2] == 6

    before = original_table(REFERENCE)
    after = changed_table(before)
    original = tuple(feasible_tables(False, True))
    expanded = tuple(feasible_tables(True, True))
    assert before in original and after in expanded
    assert len(tuple(feasible_tables(False, False))) == 27
    assert min(map(payoff, original)) == 1
    assert min(payoff(table, fee=4) for table in original) == -2
    assert min(map(payoff, expanded)) == -9
    assert payoff(before) == 6 and payoff(after) == -4
    assert all(sum(row) == 2 for row in before + after)
    assert all(sum(column) == 2 for table in (before, after) for column in zip(*table))
    assert before[0][1] == after[0][1] == before[2][3] == after[2][3] == 0
    optimal_expected, _ = conventional_optimum(DIRECT_COST, threshold, worst_case=False)
    optimal_worst, _ = conventional_optimum(DIRECT_COST, threshold, worst_case=True)
    priority_expected = Fraction(sum(
        sum(DIRECT_COST[i] for i in audit_in_order(values, (1, 0, 2), threshold)[0])
        for values in values_grid
    ), len(values_grid))
    assert optimal_expected < priority_expected and optimal_worst == sum(DIRECT_COST)

    print(f"{comparisons:,} exact cover calculations matched exhaustive audited subsets.")
    print("Auditing A and B certifies payoff at least +1 while C remains unknown.")
    print("All-in stated costs: 12 for the selective run; 15 to identify all three components.")
    print("With the same scope and two verified records, the next decision costs 6 instead of 15 from scratch.")
    print(f"Uniform-panel expected all-in costs: conventional optimum {optimal_expected + FRESH_SCOPE}; "
          f"fixed B-A-C priority {priority_expected + FRESH_SCOPE}. Minimax cost is {optimal_worst + FRESH_SCOPE}.")
    print("A support expansion preserves the measured cells and every margin but changes payoff from +6 to -4.")


if __name__ == "__main__":
    run()
