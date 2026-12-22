"""One query-driven, self-scoped SOUL law learner over a real SQLite WAL read."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
from math import ceil, log2
from pathlib import Path
import random
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns

END = 512
MAX_COUNT_CALLS = 96
MAX_POINT_CALLS = 156
WITNESS_BANK_SIZE = 4
SEEDS = (28714531, 96780176519, 83184621)
RANGE_SQL = """
SELECT count(*)
FROM sample AS a
JOIN sample AS b ON b.x = a.x - 1
JOIN sample AS c ON c.x = a.x + 1
WHERE a.x BETWEEN ? AND ?
AND a.y - b.y != c.y - a.y
"""
DENSITY_SQL = 'SELECT count(*), min(x), max(x) FROM sample'
SERIES_SCHEMA = (
    'CREATE TABLE sample(x INTEGER PRIMARY KEY, y INTEGER NOT NULL '
    'CHECK(y BETWEEN -1152921504606846976 AND 1152921504606846976)) STRICT'
)


class ResourceLimit(Exception):
    pass


@dataclass
class Ledger:
    density_queries: int = 0
    density_rows_represented: int = 0
    count_calls: int = 0
    curvature_centers_inspected: int = 0
    point_calls: int = 0
    authority_output_calls: int = 0
    exact_inferred_outputs: int = 0
    exact_authority_outputs: int = 0
    cached_scope_outputs: int = 0
    refusals: int = 0
    sqlite_vm_hundreds: int = 0


@dataclass
class Snapshot:
    # Each instance owns one pinned read-only transaction. No version comes
    # from the source, and no raw points or receipts enter the next instance.
    db: sqlite3.Connection
    ledger: Ledger = field(default_factory=Ledger)
    points: dict = field(default_factory=dict)

    def dense(self):
        self.ledger.density_queries += 1
        n, lo, hi = self.db.execute(DENSITY_SQL).fetchone()
        self.ledger.density_rows_represented += n
        return (n, lo, hi) == (END + 1, 0, END)

    def point(self, x):
        if x not in self.points:
            if self.ledger.point_calls >= MAX_POINT_CALLS:
                raise ResourceLimit
            self.ledger.point_calls += 1
            record = self.db.execute('SELECT y FROM sample WHERE x = ?', (x,)).fetchone()
            assert record is not None  # read transaction and density already checked
            self.points[x] = record[0]
        return self.points[x]

    def authority(self, x):
        self.ledger.authority_output_calls += 1
        record = self.db.execute('SELECT y FROM sample WHERE x = ?', (x,)).fetchone()
        if record is None:
            self.ledger.refusals += 1
            return None
        self.ledger.exact_authority_outputs += 1
        return record[0]

    def curvature(self, lo, hi):
        assert 1 <= lo <= hi < END
        if self.ledger.count_calls >= MAX_COUNT_CALLS:
            raise ResourceLimit
        self.ledger.count_calls += 1
        self.ledger.curvature_centers_inspected += hi - lo + 1
        return self.db.execute(RANGE_SQL, (lo, hi)).fetchone()[0]


@dataclass(frozen=True)
class Template:
    knots: tuple
    anchors: tuple

    def exact(self, x):
        if x == END:
            return self.anchors[-1]
        index = bisect_right(self.knots, x)
        borders = (0, *self.knots, END)
        a, b = borders[index : index + 2]
        ya, yb = self.anchors[index : index + 2]
        numerator = (yb - ya) * (x - a)
        q, remainder = divmod(numerator, b - a)
        assert remainder == 0
        return ya + q


@dataclass
class Soul:
    learned_positions: list = field(default_factory=list)

    def acquire(self, session):
        # The shape budget and scope come from the current raw data.
        total = session.curvature(1, END - 1)
        if total + 2 > MAX_POINT_CALLS:
            raise ResourceLimit

        planned_witnesses = dict.fromkeys(x for past in self.learned_positions for x in past)
        reused = []
        for x in planned_witnesses:
            if len(reused) == total:
                break
            a, b, c = (session.point(x + d) for d in (-1, 0, 1))
            if b - a != c - b:
                reused.append(x)
        reused.sort()
        unresolved = total - len(reused)
        active = [(1, END - 1, unresolved)]
        acquired = []
        while active:
            lo, hi, remaining = active.pop()
            if remaining == 0:
                continue
            a = bisect_left(reused, lo)
            b = bisect_right(reused, hi)
            if remaining == hi - lo + 1 - (b - a):
                acquired.extend(x for x in range(lo, hi + 1) if x not in reused[a:b])
                continue
            middle = (lo + hi) // 2
            known_left = bisect_right(reused, middle) - a
            left = session.curvature(lo, middle) - known_left
            assert 0 <= left <= remaining
            active.append((middle + 1, hi, remaining - left))
            active.append((lo, middle, left))
        knots = tuple(sorted((*reused, *acquired)))
        assert len(knots) == total and len(acquired) == unresolved
        assert session.ledger.count_calls <= 1 + unresolved * ceil(log2(END - 1))
        template = Template(knots, tuple(session.point(x) for x in (0, *knots, END)))
        return template, len(reused), unresolved

    def answer(self, session, queries, dense):
        if not dense:
            return tuple(session.authority(x) for x in queries), 'incomplete-domain', None, 0, 0
        try:
            live, reused, unresolved = self.acquire(session)
        except ResourceLimit:
            return tuple(session.authority(x) for x in queries), 'resource-limit', None, 0, 0

        answers = []
        for x in queries:
            if x in session.points:
                session.ledger.cached_scope_outputs += 1
                answers.append(session.points[x])
            else:
                answers.append(live.exact(x))
                session.ledger.exact_inferred_outputs += 1
        self.learned_positions = [live.knots, *(past for past in self.learned_positions if past != live.knots)]
        del self.learned_positions[WITNESS_BANK_SIZE:]
        return tuple(answers), 'certified', live, reused, unresolved


def law(rng, centers, changes, jitter=5):
    start_slope = rng.randrange(-5, 6)
    offset = rng.randrange(-90, 91)
    centers = tuple(x + rng.randrange(-jitter, jitter + 1) for x in centers)
    return {
        x: offset + start_slope * x + sum(value * max(0, x - center)
            for center, value in zip(centers, changes))
        for x in range(END + 1)
    }


def actual_knots(points):
    return tuple(x for x in range(1, END) if points[x - 1] + points[x + 1] != 2 * points[x])


def hidden_alias(points):
    occupied = (0, *actual_knots(points), END)
    lo, hi = largest = max(zip(occupied, occupied[1:]), key=lambda interval: interval[1] - interval[0])
    middle = (lo + hi) // 2
    assert lo + 9 < middle < hi - 9, largest
    modified = {x: y + 7 * max(0, 4 - abs(x - middle)) for x, y in points.items()}
    old_witnesses = (0, END, *(x + d for x in actual_knots(points) for d in (-1, 0, 1)))
    assert all(modified[x] == points[x] for x in old_witnesses)
    assert modified[middle] - points[middle] == 28
    return modified, middle


def workload(seed, blocks):
    rng = random.Random(seed)
    for _ in range(blocks):
        stable = law(rng, (123, 249, 384), (4, -7, 6))
        jump = law(rng, (76, 292, 444), (-5, 9, -3))
        alias, middle = hidden_alias(jump)
        shifted = law(rng, actual_knots(stable), (7, -4, 9), jitter=0)
        missing = dict(shifted)
        missing.pop(233)
        dense = {x: shifted[x] + (x & 1) for x in shifted}
        concurrent = law(rng, (96, 344, 462), (6, -2, 7))
        committed = law(rng, (79, 188, 431), (-5, 7, -4))
        straight = law(rng, (), ())
        for label, current, update, extra_probes in (
            ('ordinary-structure', stable, None, ()),
            ('shifted-breakpoints', jump, None, ()),
            ('hidden-extra-breakpoints', alias, None, (middle,)),
            ('returned-structure', shifted, None, ()),
            ('missing-sample', missing, None, (233,)),
            ('above-resource-budget', dense, None, ()),
            ('mid-read-commit', concurrent, committed, ()),
            ('next-read-after-commit', committed, None, ()),
            ('no-breakpoints', straight, None, ()),
        ):
            queries = (*rng.sample(range(END + 1), 72), *extra_probes)
            yield label, current, update, queries


def put(writer, points):
    with writer:
        writer.execute('DELETE FROM sample')
        writer.executemany('INSERT INTO sample VALUES (?, ?)', points.items())


def run(path, seed, blocks):
    writer = sqlite3.connect(path)
    assert writer.execute('PRAGMA journal_mode = WAL').fetchone()[0] == 'wal'
    writer.execute(SERIES_SCHEMA)
    reader = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    reader.execute('PRAGMA query_only = ON')
    learner = Soul()
    totals = defaultdict(Counter)
    counts = defaultdict(list)
    timings = []
    latest_pin = None
    prior_actual = None
    previous = None
    for label, current, update, queries in workload(seed, blocks):
        if label == 'next-read-after-commit':
            assert latest_pin is current
        else:
            put(writer, current)
        if prior_actual is not None:
            assert prior_actual != current

        def progress():
            scoped.ledger.sqlite_vm_hundreds += 1
            return 0

        scoped = Snapshot(reader)
        reader.set_progress_handler(progress, 100)
        before = tuple(learner.learned_positions)
        start = perf_counter_ns()
        reader.execute('BEGIN')
        try:
            dense = scoped.dense()
            if update is not None:
                put(writer, update)
            result, status, model, reused, unresolved = learner.answer(scoped, queries, dense)
        finally:
            reader.rollback()
            reader.set_progress_handler(None, 0)
        elapsed = perf_counter_ns() - start
        timings.append(elapsed)
        assert result == tuple(current.get(x) for x in queries)
        if update is not None:
            assert any(current[x] != update[x] for x in queries)
        latest_pin = update
        prior_actual = current
        if model is not None:
            assert model != previous
            assert model.knots == actual_knots(current)
            assert all(model.exact(x) == y for x, y in current.items())
        else:
            assert tuple(learner.learned_positions) == before
        if label == 'hidden-extra-breakpoints':
            assert previous is not None and model is not None
            assert len(model.knots) - len(previous.knots) == 3
            assert set(previous.knots).issubset(model.knots)
            assert unresolved <= 3 and reused >= len(previous.knots)
            assert any(model.exact(x) != previous.exact(x) for x in queries)
        if label == 'returned-structure':
            assert model is not None and reused == len(model.knots) and unresolved == 0
            assert scoped.ledger.count_calls == 1
        if label == 'no-breakpoints':
            assert model is not None and not model.knots and scoped.ledger.point_calls == 2
        if model is not None:
            previous = model

        info = totals[label]
        info.update(vars(scoped.ledger))
        info.update(
            requests=1, requested_values=len(queries), verified_exact_values=sum(y is not None for y in result),
            retained_current_breakpoints=reused, newly_located_breakpoints=unresolved,
            **{status: 1},
        )
        counts[label].append(
            [scoped.ledger.count_calls, scoped.ledger.curvature_centers_inspected,
             scoped.ledger.point_calls, unresolved, elapsed]
        )
    reader.close()
    writer.close()
    return {'seed': seed, 'totals': totals, 'per_request': counts, 'sequence_ns': sum(timings)}


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--blocks', type=int, default=16)
    parsed = args.parse_args()
    with TemporaryDirectory(dir=Path.cwd(), prefix='scratch-') as temporary:
        sequences = [run(Path(temporary) / f'{seed}.sqlite', seed, parsed.blocks) for seed in SEEDS]
    aggregate = defaultdict(Counter)
    for sequence in sequences:
        for label, rows in sequence['totals'].items():
            aggregate[label].update(rows)
    plan_db = sqlite3.connect(':memory:')
    plan_db.execute(SERIES_SCHEMA)
    plan = list(plan_db.execute('EXPLAIN QUERY PLAN ' + RANGE_SQL, (1, END - 1)))
    print(json.dumps({
        'scope_identity_or_epoch_provided': False,
        'authority_contract': 'one pinned SQLite read-only transaction and exact current series',
        'sqlite': sqlite3.sqlite_version,
        'curvature_query_plan': plan,
        'sequences': sequences,
        'aggregate': aggregate,
    }, indent=2))


if __name__ == '__main__':
    main()
