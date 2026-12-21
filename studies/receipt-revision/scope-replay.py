"""Exact audit of a transport dual receipt after RHS and bound edits."""

from dataclasses import dataclass, replace
from fractions import Fraction as F
from itertools import product
from math import lcm


@dataclass(frozen=True)
class Table:
    rows: tuple
    columns: tuple
    caps: dict
    fee: F


def cost(edge):
    row, column = edge
    return (2 if row % 2 == 0 else -3) if column % 2 == 0 else 0


def reduced_cost(edge, p, q):
    i, j = edge
    return cost(edge) - p[i] - q[j]


def cell_bound(edge, limits, p, q):
    r = reduced_cost(edge, p, q)
    low, high = limits
    return max(r, 0) * low + min(r, 0) * high


def dot(left, right):
    return sum(x * y for x, y in zip(left, right))


def bound(table, p, q):
    return (dot(p, table.rows) + dot(q, table.columns) - table.fee
            + sum(cell_bound(edge, limits, p, q) for edge, limits in table.caps.items()))


def repair(previous, new, p, q):
    # Enumeration here identifies the difference for tests. The receipt replay
    # only needs authenticated changed entries and their completeness assurance.
    rows = {i: v - previous.rows[i] for i, v in enumerate(new.rows) if v != previous.rows[i]}
    columns = {j: v - previous.columns[j] for j, v in enumerate(new.columns) if v != previous.columns[j]}
    edits = [(edge, previous.caps.get(edge, (0, 0)), new.caps.get(edge, (0, 0)))
             for edge in previous.caps.keys() | new.caps.keys()
             if previous.caps.get(edge, (0, 0)) != new.caps.get(edge, (0, 0))]
    return (bound(previous, p, q)
            + sum(p[i] * step for i, step in rows.items())
            + sum(q[j] * step for j, step in columns.items())
            - (new.fee - previous.fee)
            + sum(cell_bound(edge, current, p, q) - cell_bound(edge, prior, p, q)
                  for edge, prior, current in edits))


def feasible_tables(table):
    """Enumerate scaled integral tables, independent of potentials and formulas."""
    if sum(table.rows) != sum(table.columns):
        return
    scale = lcm(*(F(t).denominator for t in (*table.rows, *table.columns,
                                           *(x for limits in table.caps.values() for x in limits))))
    target_cols = tuple(int(v * scale) for v in table.columns)

    def extend(row, pending_columns, so_far):
        if row == len(table.rows):
            if not any(pending_columns):
                yield {edge: F(v, scale) for edge, v in so_far.items()}
            return
        columns = tuple(j for (i, j) in table.caps if i == row)
        ranges = []
        for column in columns:
            lo, hi = table.caps[row, column]
            lo, hi = int(lo * scale), min(int(hi * scale), pending_columns[column])
            ranges.append(range(lo, hi + 1))
        for candidates in product(*ranges):
            if sum(candidates) != table.rows[row] * scale:
                continue
            pending = list(pending_columns)
            entries = dict(zip(((row, column) for column in columns), candidates))
            for (_, column), value in entries.items():
                pending[column] -= value
            yield from extend(row + 1, pending, so_far | entries)

    yield from extend(0, target_cols, {})


def exact_minimum(table):
    return min((sum(cost(edge) * x for edge, x in state.items()) - table.fee
                for state in feasible_tables(table)), default=None)


def cap_checks():
    p, q = (5, 0), (-3, 0)
    first = Table((2, 2), (2, 2), {(0, 0): (0, 2), (0, 1): (0, F(2, 5)),
                                  (1, 0): (0, 2), (1, 1): (0, 2)}, F(1))
    assert exact_minimum(first) == bound(first, p, q) == 1
    widened = replace(first, caps=first.caps | {(0, 1): (0, 1)})
    assert exact_minimum(widened) == repair(first, widened, p, q) == -2
    other_edge_tightened = replace(widened, caps=widened.caps | {(1, 0): (0, F(1, 4))})
    assert repair(first, other_edge_tightened, p, q) == -2
    assert exact_minimum(other_edge_tightened) == bound(other_edge_tightened, (0, 0), (2, 0)) == F(7, 4)

    infeasible = replace(first, columns=(1, 3), caps=first.caps | {(0, 1): (0, F(1, 4))})
    assert repair(first, infeasible, p, q) == F(19, 4)
    assert exact_minimum(infeasible) is None
    counts = dict(checked=0, feasible=0, tight=0)
    for row, column, upper, minimum, ctl_fee in product(
        (F(3, 2), F(2), F(5, 2)), (F(1), F(3, 2), F(2), F(5, 2), F(3)),
        (F(1, 4), F(1, 2), F(1), F(3, 2)), (0, F(1, 4), F(1, 2)), (F(0), F(1), F(2))
    ):
        changed = Table((row, 4 - row), (column, 4 - column),
                        first.caps | {(0, 1): (0, upper), (1, 0): (minimum, 2)}, ctl_fee)
        actual = exact_minimum(changed)
        fixed = repair(first, changed, p, q)
        assert fixed == bound(changed, p, q)
        counts['checked'] += 1
        if actual is not None:
            assert fixed <= actual
            counts['feasible'] += 1
            if fixed == actual:
                counts['tight'] += 1
    return counts


def margin_checks():
    old_edges = {(i, j): (0, 2) for i, j in product(range(4), repeat=2) if i // 2 == j // 2}
    old_edges.update({(0, 1): (0, 0), (2, 3): (0, 0)})
    original = Table((2,) * 4, (2,) * 4, old_edges, F(6))
    p, q = (5, 0, 5, 0), (-3, 0, -3, 0)
    shift_p, shift_q = (5, 0, 10, 5), (-3, 0, -8, -5)
    assert exact_minimum(original) == bound(original, p, q) == bound(original, shift_p, shift_q) == 2

    for index in range(9):
        moved = F(index, 4)
        modified = replace(original, columns=(2 - moved, 2, 2, 2 + moved),
                           caps=original.caps | {(0, 3): (0, 2)})
        tables = list(feasible_tables(modified))
        assert tables and all(table[0, 3] == moved for table in tables)
        optimum = exact_minimum(modified)
        correction = (bound(original, p, q) + 3 * moved - 5 * moved)
        assert optimum == correction == repair(original, modified, shift_p, shift_q) == 2 - 2 * moved
        # g_B=5 makes the new edge's reduced cost zero but changes the
        # margin contribution by g·d = -5 moved.
        assert reduced_cost((0, 3), shift_p, shift_q) == 0
        assert 2 + 3 * moved - 5 * moved == optimum
    assert (2 + 3 * moved, exact_minimum(modified)) == (8, -2)


if __name__ == '__main__':
    counts = cap_checks()
    margin_checks()
    print(f"{counts['checked']} exact revision panels matched full fixed-potential evaluation.")
    print(f"Of {counts['feasible']} feasible panels, {counts['tight']} fixed witnesses were tight; the rest remained safe.")
    print("Under the same support pattern, widening a cap changes the verified payoff from +1 to -2.")
    print("Tightening another edge gives exact +7/4 with ordinary updated potentials; the old witness stays at -2.")
    print("An infeasible RHS/cap combination still yields a vacuous +19/4 fixed bound.")
    print("Nine exact RHS revisions force one-way flow; ignoring component imbalance gives +8 instead of -2 at full change.")
