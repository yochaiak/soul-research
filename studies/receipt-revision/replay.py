"""Exact checks for transport decision certificates across authenticated edge additions."""

from fractions import Fraction as F
from itertools import product


MARGINAL = 2
FEE = 1
COMPONENT = (0, 0, 1, 1, 2, 2)
ROW_POTENTIAL = (5, 0, 5, 0, 5, 0)
COLUMN_POTENTIAL = (-3, 0, -3, 0, -3, 0)
AUDITED = {(0, 1), (2, 3), (4, 5)}
OLD = {
    (i, j): 0 if (i, j) in AUDITED else 2
    for i, j in product(range(6), repeat=2) if COMPONENT[i] == COMPONENT[j]
}
AB, BA, BC, CA = (0, 3), (3, 0), (2, 5), (5, 0)
ADDED = (AB, BA, BC, CA)


def reward(edge):
    row, column = edge
    if column % 2:
        return 0
    return 2 if not row % 2 else -3


def reduced_cost(edge, gauge=(0, 0, 0)):
    row, column = edge
    return (reward(edge) - ROW_POTENTIAL[row] - COLUMN_POTENTIAL[column]
            - gauge[COMPONENT[row]] + gauge[COMPONENT[column]])


def old_lower(gauge=(0, 0, 0)):
    row_term = sum(ROW_POTENTIAL[i] + gauge[COMPONENT[i]] for i in range(6))
    column_term = sum(COLUMN_POTENTIAL[j] - gauge[COMPONENT[j]] for j in range(6))
    return (MARGINAL * (row_term + column_term) - FEE
            + sum(min(0, reduced_cost(edge, gauge) * cap) for edge, cap in OLD.items()))


def expanded_table(pair, triangle):
    """Feasible witness using shared AB flow for both cycles."""
    return {
        (0, 0): 2 - pair - triangle, (0, 1): 0,
        (1, 0): 0, (1, 1): 2,
        (2, 2): 2 - triangle, (2, 3): 0,
        (3, 2): triangle, (3, 3): 2 - pair - triangle,
        (4, 4): 2, (4, 5): 0,
        (5, 4): 0, (5, 5): 2 - triangle,
        AB: pair + triangle, BA: pair, BC: triangle, CA: triangle,
    }


def validate(table):
    caps = {**OLD, **dict.fromkeys(ADDED, 2)}
    assert set(table) == set(caps)
    assert all(0 <= table[edge] <= cap for edge, cap in caps.items())
    assert all(sum(v for (i, _), v in table.items() if i == row) == MARGINAL for row in range(6))
    assert all(sum(v for (_, j), v in table.items() if j == col) == MARGINAL for col in range(6))


def payoff(table):
    return sum(reward(edge) * value for edge, value in table.items()) - FEE


def extrema(flow_budget, triangle_cap):
    triangle = min(2, triangle_cap, flow_budget / 3)
    pair = min(2 - triangle, (flow_budget - 3 * triangle) / 2)
    table = expanded_table(pair, triangle)
    validate(table)
    assert sum(table[e] for e in ADDED) <= flow_budget and table[CA] <= triangle_cap
    return payoff(table)


def feasible_integral_tables(scale):
    """Construct independently from row margins, column margins and cell caps."""
    caps = {**OLD, **dict.fromkeys(ADDED, 2)}
    rows = []
    for row in range(6):
        cells = [(edge, cap * scale) for edge, cap in caps.items() if edge[0] == row]
        rows.append([
            dict(zip((edge for edge, _ in cells), values))
            for values in product(*(range(cap + 1) for _, cap in cells))
            if sum(values) == 2 * scale
        ])
    for bundle in product(*rows):
        table = {edge: F(value, scale) for row in bundle for edge, value in row.items()}
        if all(sum(v for (_, j), v in table.items() if j == col) == 2 for col in range(6)):
            yield table


def feasible_vertices(budget, cap):
    """Intersections of constraint lines, independent of the selected witness."""
    lines = ((1, 0, 0), (0, 1, 0), (1, 1, 2), (2, 3, budget), (0, 1, cap))
    for index, (a, b, rhs) in enumerate(lines):
        for c, d, other in lines[index + 1:]:
            determinant = a * d - b * c
            if not determinant:
                continue
            pair = F(d * rhs - b * other, determinant)
            triangle = F(a * other - c * rhs, determinant)
            if min(pair, triangle) >= 0 and pair + triangle <= 2 and 2 * pair + 3 * triangle <= budget and triangle <= cap:
                yield pair, triangle


def main():
    old = expanded_table(0, 0)
    validate(old)
    assert old_lower() == payoff(old) == 11
    assert all(old[edge] == 0 for edge in ADDED)

    # Per-edge bounding spends five loss units per moved unit at the old gauge.
    # The two routes share AB. Balance reduces the weighted loss envelope.
    gauge = (0, F(5, 3), F(10, 3))
    assert old_lower(gauge) == 11
    assert tuple(reduced_cost(edge, gauge) for edge in ADDED) == (F(-10, 3), F(-5, 3), F(-10, 3), F(-10, 3))
    assert max(-reduced_cost(edge) for edge in ADDED) == 5
    assert max(-reduced_cost(edge, gauge) for edge in ADDED) == F(10, 3)

    replayed = list(feasible_integral_tables(2))
    witnesses = [expanded_table(F(pair, 2), F(triangle, 2))
                 for pair in range(5) for triangle in range(5 - pair)]
    ordered_edges = sorted(OLD.keys() | set(ADDED))

    def values(table):
        return tuple(table[edge] for edge in ordered_edges)

    assert len(replayed) == len(witnesses) == 15
    assert {values(table) for table in replayed} == {values(table) for table in witnesses}
    # Acyclic A→B→C additions cannot change any feasible table here.
    assert [table for table in replayed if not (table[BA] or table[CA])] == [old]

    comparisons = 0
    for budget, cap in product((F(i, 8) for i in range(49)), (F(j, 8) for j in range(17))):
        best = min(11 - 5 * pair - 10 * triangle
                   for pair, triangle in feasible_vertices(budget, cap))
        assert extrema(budget, cap) == best
        assert best >= 11 - F(10, 3) * budget
        if cap == 2:
            assert best == 11 - F(10, 3) * budget
        comparisons += 1

    assert extrema(F(3), F(2)) == 1
    assert extrema(F(33, 10), F(2)) == 0
    adverse = expanded_table(0, 2)
    validate(adverse)
    assert payoff(adverse) == -9 and all(adverse[cell] == old[cell] for cell in AUDITED)

    # A saturated adverse route can make the gauge envelope conservative.
    assert extrema(F(4), F(1, 2)) == -F(1, 4)
    assert 11 - F(10, 3) * 4 == -F(7, 3)
    assert extrema(F(15, 4), F(1, 2)) == F(3, 8)
    assert 11 - F(10, 3) * F(15, 4) == -F(3, 2)

    print("The old verified dual and its witness both attain 11.")
    print("15 independently enumerated tables confirm two interacting cycles and a harmless one-way edit.")
    print(f"{comparisons} exact cap/budget panels match independent vertex optima.")
    print("Sharp shared-flow loss per unit is 10/3; verified total flow below 33/10 preserves positive payoff.")
    print("At total flow 3, ordinary same-data proof repair certifies +1; unverified reuse can face -9.")
    print("With triangle cap 1/2 and total budget 4, exact bound -1/4 improves on safe envelope -7/3.")
    print("With the same triangle cap and total budget 15/4, a selective check certifies +3/8.")


if __name__ == '__main__':
    main()
