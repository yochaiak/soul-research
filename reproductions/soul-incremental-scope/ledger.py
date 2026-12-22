"""One SOUL scope-renewal path with exact SQLite transaction maintenance."""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

END = 512
POINT_LIMIT = 128
QUERY_LIMIT = 128
SEEDS = (82761918, 68371322, 82175041)
RAW_SQL = """CREATE TABLE raw(
  x INTEGER PRIMARY KEY CHECK(x BETWEEN 0 AND 512),
  y INTEGER NOT NULL CHECK(y BETWEEN -1152921504606846976 AND 1152921504606846976)
) STRICT"""
SHAPE_SQL = """CREATE TABLE shape(
  x INTEGER PRIMARY KEY CHECK(x BETWEEN 1 AND 511),
  d INTEGER NOT NULL CHECK(d != 0)
) STRICT"""
STATE_SQL = """CREATE TABLE scope(
  singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
  rows INTEGER NOT NULL CHECK(rows BETWEEN 0 AND 513),
  kinks INTEGER NOT NULL CHECK(kinks BETWEEN 0 AND 511)
) STRICT"""


def refresh_body(address):
    return f"""
        DELETE FROM shape WHERE x BETWEEN {address}-1 AND {address}+1;
        INSERT INTO shape(x, d)
        SELECT a.x, (b.y - a.y) + (c.y - a.y)
        FROM raw a JOIN raw b ON b.x=a.x-1 JOIN raw c ON c.x=a.x+1
        WHERE a.x BETWEEN {address}-1 AND {address}+1
        AND (b.y - a.y) != (a.y - c.y);
    """


TRIGGERS = {
    'raw_insert': f"""CREATE TRIGGER raw_insert AFTER INSERT ON raw BEGIN
      UPDATE scope SET rows=rows+1 WHERE singleton=1;
      {refresh_body('new.x')}
    END""",
    'raw_delete': f"""CREATE TRIGGER raw_delete AFTER DELETE ON raw BEGIN
      UPDATE scope SET rows=rows-1 WHERE singleton=1;
      {refresh_body('old.x')}
    END""",
    'raw_update': f"""CREATE TRIGGER raw_update AFTER UPDATE OF y ON raw BEGIN
      {refresh_body('new.x')}
    END""",
    'raw_coordinate': """CREATE TRIGGER raw_coordinate BEFORE UPDATE OF x ON raw BEGIN
      SELECT RAISE(ABORT, 'coordinate change needs delete and insert');
    END""",
    'shape_insert': """CREATE TRIGGER shape_insert AFTER INSERT ON shape BEGIN
      UPDATE scope SET kinks=kinks+1 WHERE singleton=1;
    END""",
    'shape_delete': """CREATE TRIGGER shape_delete AFTER DELETE ON shape BEGIN
      UPDATE scope SET kinks=kinks-1 WHERE singleton=1;
    END""",
}

SCHEMA_QUERY = (
    "SELECT type,name,tbl_name,sql FROM sqlite_schema "
    "WHERE name NOT LIKE 'sqlite_%' ORDER BY name"
)
PIN_QUERY = "SELECT rootpage FROM sqlite_schema WHERE type='table' AND name='raw'"
SHAPE_QUERY = 'SELECT x,d FROM shape ORDER BY x'
STATE_QUERY = 'SELECT rows,kinks FROM scope WHERE singleton=1'
UPSERT = (
    'INSERT INTO raw(x,y) VALUES (?,?) '
    'ON CONFLICT(x) DO UPDATE SET y=excluded.y'
)
DELETING = 'DELETE FROM raw WHERE x=?'
DDL_ACTIONS = {
    getattr(sqlite3, f'SQLITE_{action}')
    for action in (
        'ALTER_TABLE', 'ATTACH', 'DETACH', 'CREATE_INDEX', 'CREATE_TABLE',
        'CREATE_TEMP_INDEX', 'CREATE_TEMP_TABLE', 'CREATE_TEMP_TRIGGER',
        'CREATE_TEMP_VIEW', 'CREATE_TRIGGER', 'CREATE_VIEW', 'CREATE_VTABLE',
        'DROP_INDEX', 'DROP_TABLE', 'DROP_TEMP_INDEX', 'DROP_TEMP_TABLE',
        'DROP_TEMP_TRIGGER', 'DROP_TEMP_VIEW', 'DROP_TRIGGER', 'DROP_VIEW',
        'DROP_VTABLE', 'ANALYZE', 'REINDEX',
    )
}


def authorizer(action, name, value, database, source):
    if action in DDL_ACTIONS:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA and (name.lower(), value) != ('data_version', None):
        return sqlite3.SQLITE_DENY
    if action in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE}:
        if database != 'main':
            return sqlite3.SQLITE_DENY
        if name == 'raw' and source is None:
            return sqlite3.SQLITE_OK
        if name == 'scope' and source in {'raw_insert', 'raw_update', 'raw_delete', 'shape_insert', 'shape_delete'}:
            return sqlite3.SQLITE_OK
        if name == 'shape' and source in {'raw_insert', 'raw_update', 'raw_delete'}:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def schema(connection):
    return tuple(connection.execute(SCHEMA_QUERY))


def bootstrap(connection):
    connection.execute(RAW_SQL)
    connection.execute(SHAPE_SQL)
    connection.execute(STATE_SQL)
    connection.execute('INSERT INTO scope VALUES(1,0,0)')
    for sql in TRIGGERS.values():
        connection.execute(sql)
    connection.commit()


def expected_schema():
    with sqlite3.connect(':memory:') as check:
        bootstrap(check)
        return schema(check)


def get_shape(raw):
    return [
        (x, raw[x - 1] + raw[x + 1] - 2 * raw[x])
        for x in range(1, END)
        if x - 1 in raw and x in raw and x + 1 in raw
        and raw[x - 1] + raw[x + 1] != 2 * raw[x]
    ]


@dataclass(frozen=True)
class Model:
    knots: tuple
    points: tuple

    def evaluate(self, x):
        if x == END:
            return self.points[-1]
        i = bisect_right(self.knots, x)
        left = self.knots[i - 1] if i else 0
        right = self.knots[i] if i < len(self.knots) else END
        y, nxt = self.points[i : i + 2]
        rise, rem = divmod((nxt - y) * (x - left), right - left)
        assert rem == 0
        return y + rise


class Store:
    def __init__(self, path, create=False):
        started = perf_counter_ns()
        self.path = path
        uri = path.resolve().as_uri() + ('?mode=rwc' if create else '?mode=rw')
        self.owner = sqlite3.connect(uri, uri=True, cached_statements=0)
        assert self.owner.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
        self.owner.execute('PRAGMA synchronous=FULL')
        self.owner.execute('PRAGMA recursive_triggers=ON')
        if create:
            bootstrap(self.owner)
        self.inode = self.path_identity()
        self.expected = expected_schema()
        self.exact_raw = next(row for row in self.expected if row[1] == 'raw')
        self.owner.set_authorizer(authorizer)
        self.ledger = Counter()
        self.qualified_version = None
        self.last_geometry = ()
        self.ledger['open_and_schema_setup_ns'] = perf_counter_ns() - started
        self.owner.set_progress_handler(self.vm_progress, 100)
        self.audit()

    def vm_progress(self):
        self.ledger['sqlite_vm_hundred_callbacks'] += 1
        return 0

    def path_identity(self):
        stat = self.path.stat()
        return stat.st_dev, stat.st_ino

    def pin(self):
        self.owner.execute(PIN_QUERY).fetchone()
        self.ledger['pins'] += 1

    def data_version(self):
        self.ledger['same_handle_version_reads'] += 1
        return self.owner.execute('PRAGMA data_version').fetchone()[0]

    def audit(self):
        start = perf_counter_ns()
        self.qualified_version = None
        self.owner.execute('BEGIN')
        try:
            self.pin()
            qualification = self.data_version()
            if self.path_identity() != self.inode or schema(self.owner) != self.expected:
                self.ledger['rejected_audits'] += 1
                return False
            raw = dict(self.owner.execute('SELECT x,y FROM raw ORDER BY x'))
            recorded = list(self.owner.execute(SHAPE_QUERY))
            row_state = self.owner.execute(STATE_QUERY).fetchone()
            self.ledger['audit_raw_rows'] += len(raw)
            self.ledger['audit_shape_rows'] += len(recorded)
            if row_state is None or row_state != (len(raw), len(recorded)) or recorded != get_shape(raw):
                self.ledger['rejected_audits'] += 1
                return False
            self.qualified_version = qualification
            self.ledger['accepted_audits'] += 1
            return True
        finally:
            self.owner.rollback()
            self.ledger['audit_ns'] += perf_counter_ns() - start

    def write(self, changes, *, stress_multi=False):
        start = perf_counter_ns()
        self.owner.execute('BEGIN IMMEDIATE')
        try:
            self.pin()
            if self.data_version() != self.qualified_version or self.path_identity() != self.inode:
                raise RuntimeError('Current writer handle needs a successful exact audit')
            if stress_multi:
                xs = sorted(changes)
                assert all(changes[x] is not None for x in xs)
                cases = ' '.join('WHEN ? THEN ?' for _ in xs)
                marks = ','.join('?' for _ in xs)
                arguments = [value for x in xs for value in (x, changes[x])] + xs
                wrote = self.owner.execute(
                    f'UPDATE raw SET y=CASE x {cases} END WHERE x IN ({marks})', arguments,
                ).rowcount
                assert wrote == len(xs)
                self.ledger['sql_multi_updates'] += 1
                self.ledger['raw_writes'] += wrote
                self.ledger['write_center_candidates'] += sum(candidate_centers(x) for x in xs)
            else:
                for x, y in changes.items():
                    count = self.owner.execute(DELETING, (x,)).rowcount if y is None else (
                        self.owner.execute(UPSERT, (x, y)).rowcount
                    )
                    self.ledger['raw_writes'] += count
                    self.ledger['write_center_candidates'] += count * candidate_centers(x)
            self.owner.commit()
            self.ledger['trusted_write_transactions'] += 1
        except Exception:
            self.owner.rollback()
            raise
        finally:
            self.ledger['write_ns'] += perf_counter_ns() - start

    def authorities(self, qs):
        # This check is only on a fallback path. It validates the independent
        # raw table's type and bounds, even if metadata is missing or damaged.
        if self.path_identity() != self.inode or self.exact_raw not in schema(self.owner):
            self.ledger['unavailable_answers'] += len(qs)
            return (None,) * len(qs)
        outputs = []
        for x in qs:
            self.ledger['authority_point_reads'] += 1
            row = self.owner.execute('SELECT y FROM raw WHERE x=?', (x,)).fetchone()
            if row is None:
                self.ledger['unavailable_answers'] += 1
            outputs.append(None if row is None else row[0])
        return tuple(outputs)

    def read(self, qs, concurrent=None):
        qs = tuple(qs)
        if not 0 < len(qs) <= QUERY_LIMIT or any(type(x) is not int or not 0 <= x <= END for x in qs):
            raise ValueError('invalid exact scope')
        start = perf_counter_ns()
        self.owner.execute('BEGIN')
        try:
            self.pin()
            if concurrent is not None:
                concurrent()
            version = self.data_version()
            if self.qualified_version != version or self.path_identity() != self.inode:
                self.qualified_version = None
                return self.authorities(qs), 'unqualified', None
            profile = self.owner.execute(STATE_QUERY).fetchone()
            self.ledger['profile_rows_read'] += 1
            if profile is None or profile[0] != END + 1 or profile[1] + 2 > POINT_LIMIT:
                return self.authorities(qs), 'unavailable-shape', None
            current = list(self.owner.execute(SHAPE_QUERY))
            self.ledger['kink_catalog_rows_read'] += len(current)
            if len(current) != profile[1] or any(d == 0 for _, d in current):
                self.qualified_version = None
                return self.authorities(qs), 'unqualified', None
            knots = tuple(x for x, _ in current)
            anchors = []
            for x in (0, *knots, END):
                self.ledger['acquisition_point_reads'] += 1
                anchor = self.owner.execute('SELECT y FROM raw WHERE x=?', (x,)).fetchone()
                if anchor is None:
                    self.qualified_version = None
                    return self.authorities(qs), 'unqualified', None
                anchors.append(anchor[0])
            model = Model(knots, tuple(anchors))
            self.ledger['current_acquired_knots'] += len(knots)
            self.ledger['recurring_knots'] += len(set(knots).intersection(self.last_geometry))
            self.last_geometry = knots
            self.ledger['certified_outputs'] += len(qs)
            return tuple(model.evaluate(x) for x in qs), 'certified', model
        finally:
            self.owner.rollback()
            self.ledger['read_ns'] += perf_counter_ns() - start

    def close(self):
        self.owner.close()


def candidate_centers(x):
    return max(0, min(END - 1, x + 1) - max(1, x - 1) + 1)


def verify(store, current, queries, expected_mode, totals, label, concurrent=None):
    before = store.ledger.copy()
    ys, mode, model = store.read(queries, concurrent)
    assert mode == expected_mode
    assert ys == tuple(current.get(x) for x in queries)
    if model is not None:
        assert model.knots == tuple(x for x, _ in get_shape(current))
        assert all(model.evaluate(x) == y for x, y in current.items())
    tally = totals[label]
    tally.update(store.ledger - before)
    tally.update(requests=1, exact_values=sum(y is not None for y in ys), **{mode: 1})


def mutate(store, raw, changes, *, multi=False):
    store.write(changes, stress_multi=multi)
    for x, y in changes.items():
        if y is None:
            raw.pop(x, None)
        else:
            raw[x] = y


def external(path, edits):
    peer = sqlite3.connect(path)
    with peer:
        peer.execute('PRAGMA recursive_triggers=ON')
        for statement, args in edits:
            peer.execute(statement, args)
    peer.close()


def exercise(path, seed, rounds):
    rng = random.Random(seed)
    raw = {}
    store = Store(path, create=True)
    totals = defaultdict(Counter)
    slope, base, sites = 4, 127, (112, 241, 403)
    mutate(store, raw, {
        x: base + slope*x + 5*max(0,x-sites[0]) - 9*max(0,x-sites[1]) + 2*max(0,x-sites[2])
        for x in range(END + 1)
    })
    for _ in range(rounds):
        apex = rng.choice(tuple(x for x in range(25,480) if all(abs(x-site)>12 for site in sites)))
        queries = (*rng.sample(range(END + 1), 66), apex, 233, 0, END)
        verify(store, raw, queries, 'certified', totals, 'current')
        old = {x: raw[x] for x in range(apex-5, apex+6)}
        y = {x: old[x] + 3*(6 - abs(x-apex)) for x in old}
        mutate(store, raw, y, multi=True)
        assert len(get_shape(raw)) == 6
        verify(store, raw, queries, 'certified', totals, 'interior-hidden-update')
        mutate(store, raw, old, multi=True)
        verify(store, raw, queries, 'certified', totals, 'returned')
        hidden = raw[233]
        mutate(store, raw, {233: None})
        verify(store, raw, queries, 'unavailable-shape', totals, 'deletion')
        mutate(store, raw, {233: hidden})
        verify(store, raw, queries, 'certified', totals, 'reinsertion')
        mutated = raw[0]+7
        verify(store, raw, queries, 'certified', totals, 'pinned-concurrent-write',
               lambda: external(path, ((UPSERT, (0, mutated)),)))
        raw[0] = mutated
        verify(store, raw, queries, 'unqualified', totals, 'foreign-commit')
        assert store.audit()
        verify(store, raw, queries, 'certified', totals, 'requalified')
        mutate(store, raw, {0: base})
    queries = tuple(rng.sample(range(END+1), 66))
    mutate(store, raw, {x: raw[x] + (x & 1) for x in raw})
    verify(store, raw, queries, 'unavailable-shape', totals, 'curvature-budget')
    mutate(store, raw, {x: raw[x] - (x & 1) for x in raw})
    verify(store, raw, queries, 'certified', totals, 'recovered-budget')
    normal = dict(store.ledger)
    store.close()
    return {'seed': seed, 'ledger': normal, 'cases': totals}


def crash_child(path, commit, x, y):
    db = sqlite3.connect(path)
    db.execute('PRAGMA synchronous=FULL')
    db.execute('PRAGMA recursive_triggers=ON')
    db.execute('BEGIN IMMEDIATE')
    db.execute(UPSERT, (x, y))
    if commit:
        db.commit()
    os._exit(77)


def qualify_failures(directory):
    p = directory / 'faults.sqlite'
    store = Store(p, create=True)
    raw = {x: 3*x + max(0,x-222) for x in range(END + 1)}
    store.write(raw)
    queries = (0, 21, 222, 223, END)
    totals = defaultdict(Counter)
    caught = []
    lifecycle = []
    process_exit = []
    for sql in ("DELETE FROM shape", "UPDATE scope SET kinks=0", "DROP TRIGGER raw_update"):
        try:
            store.owner.execute(sql)
        except sqlite3.DatabaseError:
            caught.append(sql)
    assert len(caught) == 3

    for commit in (False, True):
        starting = perf_counter_ns()
        child = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), '--crash-child', str(p),
             str(int(commit)), '223', '156'], check=False,
        )
        assert child.returncode == 77
        wal_bytes = Path(str(p) + '-wal').stat().st_size
        assert wal_bytes > 0
        process_exit.append({'committed': commit, 'wal_bytes_ready': wal_bytes,
                             'child_lifetime_ns': perf_counter_ns() - starting})
        lifecycle.append(dict(store.ledger))
        store.close()
        if commit:
            raw[223] = 156
        store = Store(p)
        assert store.qualified_version is not None
        verify(store, raw, queries, 'certified', totals, f'crash-reopen-commit-{commit}')

    external(p, (('UPDATE shape SET d=2 WHERE x=222', ()),))
    verify(store, raw, queries, 'unqualified', totals, 'externally-altered-shape-value')
    assert not store.audit()
    lifecycle.append(dict(store.ledger))
    store.close()
    store = Store(p)
    assert store.qualified_version is None
    verify(store, raw, queries, 'unqualified', totals, 'reopen-altered-metadata')
    try:
        store.write({0: 900})
    except RuntimeError:
        pass
    else:
        raise AssertionError('unaudited initialized write must be refused')
    lifecycle.append(dict(store.ledger))
    store.close()

    q = directory / 'triggers.sqlite'
    store = Store(q, create=True)
    state = {x: x * 2 for x in range(END + 1)}
    store.write(state)
    external(q, (('DROP TRIGGER raw_update', ()), (UPSERT, (221, 982))))
    state[221] = 982
    verify(store, state, (220,221,222), 'unqualified', totals, 'externally-altered-trigger')
    assert not store.audit()
    lifecycle.append(dict(store.ledger))
    store.close()
    store = Store(q)
    assert store.qualified_version is None
    verify(store, state, (220,221,222), 'unqualified', totals, 'reopen-altered-trigger')
    lifecycle.append(dict(store.ledger))
    store.close()

    q = directory / 'missing.sqlite'
    store = Store(q, create=True)
    store.write(state)
    external(q, (('DROP TABLE scope', ()),))
    verify(store, state, (220,221,222), 'unqualified', totals, 'missing-metadata')
    assert not store.audit()
    lifecycle.append(dict(store.ledger))
    store.close()
    return {'owned_handle_denied_mutations': len(caught), 'denied_unqualified_write': True,
            'crash_processes': process_exit, 'connection_lifecycle': lifecycle, 'cases': totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, default=12)
    parsed = parser.parse_args()
    with TemporaryDirectory(dir=Path.cwd(), prefix='scratch-') as temporary:
        directory = Path(temporary)
        sequences = [exercise(directory / f'{seed}.sqlite', seed, parsed.rounds) for seed in SEEDS]
        faults = qualify_failures(directory)
    with sqlite3.connect(':memory:') as plan_db:
        bootstrap(plan_db)
        refresh_plan = list(plan_db.execute(
            'EXPLAIN QUERY PLAN SELECT a.x FROM raw a '
            'JOIN raw b ON b.x=a.x-1 JOIN raw c ON c.x=a.x+1 '
            'WHERE a.x BETWEEN ? AND ? AND (b.y-a.y)!=(a.y-c.y)', (221,223),
        ))
    print(json.dumps({'sqlite': sqlite3.sqlite_version, 'sequences': sequences, 'faults': faults,
                      'refresh_plan': refresh_plan}, indent=2))


if __name__ == '__main__':
    if len(sys.argv) == 6 and sys.argv[1] == '--crash-child':
        _, _, file, should_commit, x, y = sys.argv
        crash_child(file, bool(int(should_commit)), int(x), int(y))
    else:
        main()
