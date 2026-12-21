# SPDX-License-Identifier: AGPL-3.0-only
"""Finite independent checks for exact subtotal upkeep."""
from fractions import Fraction
import sqlite3


def cutoff_cost(upkeep, rebuild, cutoff, commits):
    paid = upkeep * min(cutoff, commits)
    return paid + (rebuild if commits > cutoff else 0)


def check_horizons():
    cases = 0
    for upkeep in range(1, 11):
        for rebuild in range(1, 41):
            candidates = range(42)
            horizons = range(1, 44)
            actual = [
                max(
                    Fraction(cutoff_cost(upkeep, rebuild, cutoff, commits),
                             min(upkeep * commits, rebuild))
                    for commits in horizons
                )
                for cutoff in candidates
            ]
            formula = [
                Fraction(upkeep * cutoff + rebuild, min(upkeep * (cutoff + 1), rebuild))
                for cutoff in candidates
            ]
            assert actual == formula
            quotient, remainder = divmod(rebuild, upkeep)
            neighbors = {max(0, quotient - 1), max(0, quotient + bool(remainder) - 1)}
            assert min(actual) == min(actual[cutoff] for cutoff in neighbors)
            cases += len(candidates) * len(horizons)
    assert cutoff_cost(3, 15, 4, 5) == 27
    print(f'Exact cutoff comparisons: {cases} returning schedules')
    print('Example with a return: cutoff 4, cost 27, advance-knowledge cost 15, ratio 9/5')
    print('Same prefix without a return: cutoff cost 12, advance-knowledge cost 0')


def check_checkpoints():
    with sqlite3.connect(':memory:') as connection:
        connection.create_function(
            'decimal_delta', 3, lambda total, added, removed: str(int(total) + int(added) - int(removed))
        )
        connection.executescript("""
            CREATE TABLE ledger (id INTEGER PRIMARY KEY, invoice TEXT NOT NULL, paid TEXT);
            CREATE TABLE subtotal (
                scope INTEGER PRIMARY KEY, revision INTEGER NOT NULL, n INTEGER NOT NULL,
                n_paid INTEGER NOT NULL, invoice TEXT NOT NULL, paid TEXT NOT NULL
            );
            INSERT INTO subtotal VALUES (1, 0, 0, 0, '0', '0');
            CREATE TRIGGER insert_row AFTER INSERT ON ledger
            BEGIN
                UPDATE subtotal SET n = n + 1, n_paid = n_paid + (NEW.paid IS NOT NULL),
                    invoice = decimal_delta(invoice, NEW.invoice, '0'),
                    paid = decimal_delta(paid, coalesce(NEW.paid, '0'), '0')
                WHERE scope = 1;
            END;
            CREATE TRIGGER update_row AFTER UPDATE ON ledger
            BEGIN
                UPDATE subtotal SET n_paid = n_paid + (NEW.paid IS NOT NULL) - (OLD.paid IS NOT NULL),
                    invoice = decimal_delta(invoice, NEW.invoice, OLD.invoice),
                    paid = decimal_delta(paid, coalesce(NEW.paid, '0'), coalesce(OLD.paid, '0'))
                WHERE scope = 1;
            END;
            CREATE TRIGGER delete_row AFTER DELETE ON ledger
            BEGIN
                UPDATE subtotal SET n = n - 1, n_paid = n_paid - (OLD.paid IS NOT NULL),
                    invoice = decimal_delta(invoice, '0', OLD.invoice),
                    paid = decimal_delta(paid, '0', coalesce(OLD.paid, '0'))
                WHERE scope = 1;
            END;
        """)

        def check(revision):
            rows = connection.execute('SELECT invoice, paid FROM ledger').fetchall()
            expected = (
                revision, len(rows), sum(paid is not None for _, paid in rows),
                sum(int(invoice) for invoice, _ in rows), sum(int(paid or 0) for _, paid in rows)
            )
            record = connection.execute(
                'SELECT revision, n, n_paid, invoice, paid FROM subtotal WHERE scope = 1'
            ).fetchone()
            assert tuple(map(int, record)) == expected
            return expected

        with connection:
            connection.executemany('INSERT INTO ledger VALUES (?, ?, ?)', [
                (1, '90071992547409931', '30'), (2, '11', None)
            ])
            connection.execute('UPDATE subtotal SET revision = revision + 1 WHERE scope = 1')
        previous = check(1)

        connection.execute('UPDATE ledger SET paid = ? WHERE id = 2', ('19',))
        connection.execute('DELETE FROM ledger WHERE id = 1')
        connection.execute('UPDATE subtotal SET revision = revision + 1 WHERE scope = 1')
        connection.rollback()
        assert check(1) == previous

        with connection:
            connection.execute('DELETE FROM ledger WHERE id = 2')
            connection.execute('INSERT INTO ledger VALUES (3, ?, ?)', ('28', '19'))
            connection.execute('UPDATE subtotal SET revision = revision + 1 WHERE scope = 1')
        current = check(2)
        delta = tuple(new - old for new, old in zip(current[1:], previous[1:]))
        assert delta == (0, 1, 17, 19)
        print(f'Indexed checkpoint and fresh scan agree at revision {current[0]}')
        print(f'Exact change in count, paid count, invoice and payment: {delta}')


def check_joint_scope_rank():
    edges = [(i, j) for i in range(3) for j in range(3, 6)]
    checked = 0
    for mask in range(1, 1 << len(edges)):
        active = [edge for i, edge in enumerate(edges) if mask & (1 << i)]
        vertices = set().union(*active)
        pending = vertices.copy()
        components = 0
        while pending:
            component = {min(pending)}
            while True:
                connected = component | set().union(*(edge for edge in active if component.intersection(edge)))
                if connected == component:
                    break
                component = connected
            pending -= component
            components += 1
        matrix = [
            [Fraction((vertex == left) - (vertex == right)) for left, right in active]
            for vertex in sorted(vertices)
        ]
        rank = 0
        for column in range(len(active)):
            candidate = next((i for i in range(rank, len(matrix)) if matrix[i][column]), None)
            if candidate is None:
                continue
            matrix[rank], matrix[candidate] = matrix[candidate], matrix[rank]
            pivot = matrix[rank]
            for row in range(rank + 1, len(matrix)):
                factor = matrix[row][column] / pivot[column]
                matrix[row] = [left - factor * right for left, right in zip(matrix[row], pivot)]
            rank += 1
        assert rank == len(vertices) - components
        checked += 1
    print(f'Joint scope rank confirmed for {checked} nonempty 3-by-3 support graphs')


if __name__ == '__main__':
    check_horizons()
    check_checkpoints()
    check_joint_scope_rank()
