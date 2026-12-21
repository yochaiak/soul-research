"""Reproduce closed SQLite revision receipts using only the Python standard library."""

from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory


POPULATION = 8192
DATASET = 'synthetic-ledger-v1'
CONTENTS = 'SELECT id, invoiced, paid FROM invoices ORDER BY id'
SUMMARIZE = '''
    SELECT COUNT(*), COALESCE(SUM(invoiced), 0), COALESCE(SUM(paid), 0),
           COALESCE(SUM(ABS(invoiced-paid)), 0)
    FROM invoices
'''
EVENTS = '''
    SELECT seq, id, old_invoice, old_paid, new_invoice, new_paid
    FROM changes WHERE seq > ? AND seq <= ? ORDER BY seq
'''
SQL_DELTA = '''
    WITH delta AS (
     SELECT COUNT(*), MIN(seq), MAX(seq),
           COALESCE(SUM((new_invoice IS NOT NULL)-(old_invoice IS NOT NULL)), 0),
           COALESCE(SUM(COALESCE(new_invoice,0)-COALESCE(old_invoice,0)), 0),
           COALESCE(SUM(COALESCE(new_paid,0)-COALESCE(old_paid,0)), 0),
           COALESCE(SUM(COALESCE(ABS(new_invoice-new_paid),0)
                      - COALESCE(ABS(old_invoice-old_paid),0)), 0),
           COUNT(DISTINCT id), COALESCE(SUM(id NOT IN ({keys})), 0)
     FROM changes WHERE seq > ? AND seq <= (SELECT end_seq FROM head)
    )
    SELECT head.source, head.revision, head.end_seq, delta.* FROM head CROSS JOIN delta
'''


class Rejected(Exception):
    pass


def open_readonly(path):
    connection = sqlite3.connect(f"{path.resolve(strict=True).as_uri()}?mode=ro", uri=True)
    connection.execute("PRAGMA query_only=ON")
    connection.execute("PRAGMA trusted_schema=OFF")
    return connection


def create_source(path):
    db = sqlite3.connect(path)
    db.execute('PRAGMA journal_mode=DELETE')
    db.executescript("""
        CREATE TABLE invoices(id INTEGER PRIMARY KEY, invoiced INTEGER NOT NULL, paid INTEGER NOT NULL) STRICT;
        CREATE TABLE changes(seq INTEGER PRIMARY KEY, id INTEGER NOT NULL,
            old_invoice INTEGER, old_paid INTEGER, new_invoice INTEGER, new_paid INTEGER) STRICT;
        CREATE TABLE head(source TEXT NOT NULL, revision INTEGER NOT NULL, end_seq INTEGER NOT NULL) STRICT;
    """)
    with db:
        db.executemany(
            'INSERT INTO invoices VALUES (?,?,?)',
            ((i, 9_007_199_254_741_013 if i == 1 else 8_000 + 7 * i, 8_200 + 5 * i)
             for i in range(1, POPULATION + 1))
        )
        db.execute('INSERT INTO head VALUES (?,0,0)', (DATASET,))
    db.executescript("""
        CREATE TRIGGER changed_insert AFTER INSERT ON invoices BEGIN
            INSERT INTO changes VALUES(NULL,NEW.id,NULL,NULL,NEW.invoiced,NEW.paid);
        END;
        CREATE TRIGGER changed_update AFTER UPDATE OF invoiced, paid ON invoices BEGIN
            INSERT INTO changes VALUES(NULL,NEW.id,OLD.invoiced,OLD.paid,NEW.invoiced,NEW.paid);
        END;
        CREATE TRIGGER changed_delete AFTER DELETE ON invoices BEGIN
            INSERT INTO changes VALUES(NULL,OLD.id,OLD.invoiced,OLD.paid,NULL,NULL);
        END;
        CREATE TRIGGER stable_id BEFORE UPDATE OF id ON invoices BEGIN
            SELECT RAISE(ABORT, 'writer must delete and insert on key change');
        END;
    """)
    return db


def edit(db, operations, commit=True):
    start = db.total_changes
    db.execute('BEGIN IMMEDIATE')
    for command, args in operations:
        db.execute(command, args)
    db.execute('UPDATE head SET revision=revision+1, end_seq=(SELECT MAX(seq) FROM changes)')
    # Each operation changes one business row and a trigger event. The watermark is a single update.
    writes = db.total_changes - start
    assert writes == 2 * len(operations) + 1
    if commit:
        db.commit()
    else:
        db.rollback()
    return writes


def stamp(path):
    meta = path.stat()
    return tuple(getattr(meta, name) for name in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


@dataclass(frozen=True)
class Head:
    source: str
    revision: int
    end_seq: int


@dataclass
class Work:
    calls: int = 0
    rows: int = 0
    json_bytes: int = 0
    vm_callbacks: int = 0

    def query(self, db, sql, values=()):
        def observe_step():
            self.vm_callbacks += 1

        db.set_progress_handler(observe_step, 1)
        try:
            rows = db.execute(sql, values).fetchall()
        finally:
            db.set_progress_handler(None, 0)
        self.calls += 1
        self.rows += len(rows)
        self.json_bytes += len(json.dumps(rows, separators=(',', ':')).encode('ascii'))
        return rows


class Snapshot:
    """Stable closed-file, read-only dialogue. The producer/grant boundary is external."""

    def __init__(self, opener, path):
        self.opener = opener
        self.path = path
        self.db = None
        self.work = Work()

    def __enter__(self):
        assert all(not p.exists() for p in (Path(str(self.path)+suffix) for suffix in ('-wal', '-journal')))
        self.version = stamp(self.path)
        self.db = self.opener(self.path)
        self.db.execute('BEGIN')
        return self

    def __exit__(self, *_):
        self.db.close()
        assert stamp(self.path) == self.version

    def query(self, sql, values=()):
        return self.work.query(self.db, sql, values)

    def head(self):
        source, revision, end = self.query('SELECT source, revision, end_seq FROM head')[0]
        return Head(source, revision, end)


def plus(left, right):
    return tuple(a + b for a, b in zip(left, right, strict=True))


def contribution(i, p):
    if i is None:
        assert p is None
        return 0, 0, 0, 0
    return 1, i, p, abs(i-p)


def difference(old_i, old_p, new_i, new_p):
    return tuple(n-o for n,o in zip(contribution(new_i, new_p), contribution(old_i, old_p), strict=True))


def replay(previous, head, rows, expected=None):
    if previous.source != head.source or previous.revision >= head.revision or head.end_seq < previous.end_seq:
        raise Rejected('wrong source or revision')
    first = previous.end_seq + 1
    if len(rows) != head.end_seq - previous.end_seq or any(row[0] != first+i for i,row in enumerate(rows)):
        raise Rejected('event gap')
    if expected is not None and {row[1] for row in rows} != expected:
        raise Rejected('changed keys outside the claimed revision')
    result = (0, 0, 0, 0)
    for row in rows:
        result = plus(result, difference(*row[2:]))
    return result


def receipt_path(opener, path, previous, totals, expected=None):
    with Snapshot(opener, path) as dialog:
        head = dialog.head()
        rows = dialog.query(EVENTS, (previous.end_seq, head.end_seq))
        delta = replay(previous, head, rows, expected=expected)
        return head, plus(totals, delta), rows, dialog.work


def conventional_sql(opener, path, previous, totals, expected):
    with Snapshot(opener, path) as dialog:
        assert expected
        keys = ','.join('?' for _ in expected)
        row = dialog.query(SQL_DELTA.format(keys=keys), (*sorted(expected), previous.end_seq))[0]
        head = Head(*row[:3])
        assert head.source == previous.source and head.revision > previous.revision
        count, low, high, n, invoice, paid, absolute, distinct, outside = row[3:]
        assert (count, low, high, distinct, outside) == (
            head.end_seq - previous.end_seq, previous.end_seq + 1, head.end_seq, len(expected), 0
        )
        return head, plus(totals, (n, invoice, paid, absolute)), dialog.work


def cold(opener, path):
    with Snapshot(opener, path) as dialog:
        row, = dialog.query(f'WITH fresh AS ({SUMMARIZE}) SELECT head.*, fresh.* FROM head CROSS JOIN fresh')
        return Head(*row[:3]), row[3:], dialog.work


def copy_closed(writer, path):
    with closing(sqlite3.connect(path)) as target:
        writer.backup(target)


def snapshot_diff(opener, old_path, new_path):
    """Fallback with snapshots but no trusted delta producer; exact full acquisition."""
    with Snapshot(opener, old_path) as old, Snapshot(opener, new_path) as new:
        before = dict((i, (a,b)) for i,a,b in old.query(CONTENTS))
        after = dict((i, (a,b)) for i,a,b in new.query(CONTENTS))
        exact = (0, 0, 0, 0)
        changed = set()
        for key in before.keys() | after.keys():
            left, right = before.get(key, (None, None)), after.get(key, (None, None))
            if left != right:
                changed.add(key)
                exact = plus(exact, difference(*left, *right))
        work = Work(*(getattr(old.work,k)+getattr(new.work,k) for k in vars(old.work)))
        return exact, changed, work


SQL_SNAPSHOT_DIFF = """
    WITH changed AS (
        SELECT before.invoiced AS old_invoice, before.paid AS old_paid,
               after.invoiced AS new_invoice, after.paid AS new_paid
        FROM prior.invoices AS before LEFT JOIN main.invoices AS after USING(id)
        WHERE after.id IS NULL OR before.invoiced != after.invoiced OR before.paid != after.paid
        UNION ALL
        SELECT NULL, NULL, after.invoiced, after.paid
        FROM main.invoices AS after
        WHERE NOT EXISTS (SELECT 1 FROM prior.invoices AS before WHERE before.id = after.id)
    )
    SELECT COALESCE(SUM((new_invoice IS NOT NULL) - (old_invoice IS NOT NULL)),0),
           COALESCE(SUM(COALESCE(new_invoice,0) - COALESCE(old_invoice,0)),0),
           COALESCE(SUM(COALESCE(new_paid,0) - COALESCE(old_paid,0)),0),
           COALESCE(SUM(COALESCE(ABS(new_invoice-new_paid),0)
                       - COALESCE(ABS(old_invoice-old_paid),0)),0)
    FROM changed
"""


def joined_snapshot_diff(opener, before, current):
    with Snapshot(opener, current) as dialog:
        assert all(not Path(str(before)+suffix).exists() for suffix in ('-wal', '-journal'))
        previous_version = stamp(before)
        dialog.db.execute('ATTACH DATABASE ? AS prior', (f"{before.resolve(strict=True).as_uri()}?mode=ro",))
        delta, = dialog.query(SQL_SNAPSHOT_DIFF)
        assert stamp(before) == previous_version
        return delta, dialog.work



def exact_amounts(totals):
    count, invoiced, paid, difference = totals
    return {'row_count': count, 'invoiced': str(invoiced), 'paid': str(paid),
            'absolute_difference': str(difference)}


def main():
    opener = open_readonly
    update_invoice = 'UPDATE invoices SET invoiced=invoiced+? WHERE id=?'
    update_paid = 'UPDATE invoices SET paid=paid+? WHERE id=?'
    with TemporaryDirectory(prefix='sqlite-revision-') as scratch:
        work = Path(scratch)
        path = work / 'producer.sqlite'
        first_snapshot = work / 'initial.sqlite'
        with closing(create_source(path)) as writer:
            copy_closed(writer, first_snapshot)
            original, baseline, acquisition = cold(opener, path)
            assert baseline[0] == POPULATION and baseline[1] > 2**53
            before = stamp(path)
            with closing(opener(path)) as reader:
                assert reader.execute('PRAGMA query_only').fetchone() == (1,)
                assert reader.execute('PRAGMA trusted_schema').fetchone() == (0,)
                try:
                    reader.execute('UPDATE invoices SET paid = paid + 1 WHERE id = 1')
                except sqlite3.OperationalError as exc:
                    assert exc.sqlite_errorcode & 255 == sqlite3.SQLITE_READONLY
                else:
                    raise AssertionError('fixture reader accepted a write')

            edit(writer, [(update_invoice, (37, 1))], commit=False)
            rolled, rolled_totals, _ = cold(opener, path)
            assert (rolled, rolled_totals) == (original, baseline)
            assert writer.execute('SELECT COUNT(*) FROM changes').fetchone() == (0,)
            edit(writer, [(update_invoice, (37, 1))])
            new_stamp = stamp(path) != before
            delta1, totals1, _, replay1 = receipt_path(opener, path, original, baseline, {1})
            sql1 = conventional_sql(opener, path, original, baseline, {1})
            fresh1 = cold(opener, path)
            assert (delta1, totals1) == sql1[:2] == fresh1[:2]

            edit(writer, [('DELETE FROM invoices WHERE id=?', (13,)),
                          ('INSERT INTO invoices VALUES (?,?,?)', (9000, 17000, 16950)),
                          (update_paid, (5, 14))])
            delta2, totals2, events2, replay2 = receipt_path(opener, path, delta1, totals1, {13, 14, 9000})
            sql2 = conventional_sql(opener, path, delta1, totals1, {13, 14, 9000})
            fresh2 = cold(opener, path)
            assert (delta2, totals2) == sql2[:2] == fresh2[:2]
            try:
                replay(delta1, delta2, events2[:-1])
            except Rejected as exc:
                assert str(exc) == 'event gap'
            else:
                raise AssertionError('incomplete observed interval was accepted')

            edit(writer, [(update_invoice, (8, 1)), (update_paid, (999, 8192))])
            try:
                receipt_path(opener, path, delta2, totals2, {1})
            except Rejected as exc:
                assert str(exc) == 'changed keys outside the claimed revision'
            else:
                raise AssertionError('operation outside the claimed key set was accepted')
            delta3, totals3, events3, replay3 = receipt_path(opener, path, delta2, totals2, {1,8192})
            fresh3 = cold(opener, path)
            assert (delta3, totals3) == fresh3[:2]
            naive_partial = plus(totals2, difference(*events3[0][2:]))
            assert naive_partial != totals3

            derivative, keys, fullwork = snapshot_diff(opener, first_snapshot, path)
            assert keys == {1, 13, 14, 8192, 9000}
            assert plus(baseline, derivative) == totals3
            joint, joint_work = joined_snapshot_diff(opener, first_snapshot, path)
            assert joint == derivative
            with Snapshot(opener, path) as dialog:
                plan = dialog.query('EXPLAIN QUERY PLAN ' + SUMMARIZE)
                assert any('SCAN invoices' in fragment[-1] for fragment in plan)

    print(json.dumps({
        'sqlite': sqlite3.sqlite_version,
        'reader': 'standalone Python sqlite3 mode=ro with query_only=ON and trusted_schema=OFF',
        'fixture_only': True,
        'source_rows_initial': POPULATION,
        'rolled_back_edits_leave_head_and_totals_unchanged': True,
        'first_real_commit_changes_closed_file_stamp': new_stamp,
        'requested_write_refused': True,
        'initial_cold_acquisition': vars(acquisition),
        'revision_1': {'trigger_rows_written': 1, 'watermark_rows_written': 1,
                       'receipt_replay': vars(replay1), 'ordinary_incremental': vars(sql1[2]),
                       'fresh': vars(fresh1[2]), 'exact_minor_unit_result': exact_amounts(totals1)},
        'revision_2': {'trigger_rows_written': 3, 'watermark_rows_written': 1,
                       'receipt_replay': vars(replay2), 'ordinary_incremental': vars(sql2[2]),
                       'fresh': vars(fresh2[2]), 'exact_minor_unit_result': exact_amounts(totals2)},
        'revision_3': {'manifest_rejects_unclaimed_edit': True, 'partial_repair_incorrect': True,
                       'unclaimed_key': 8192, 'repaired_complete_interval': vars(replay3),
                       'fresh': vars(fresh3[2]), 'exact_minor_unit_result': exact_amounts(totals3)},
        'two_snapshot_manifest_acquisition': vars(fullwork),
        'ordinary_sql_two_snapshot_delta': vars(joint_work),
        'scratch_removed': not work.exists()
    }, indent=2))


if __name__ == '__main__':
    main()
