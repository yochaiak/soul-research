"""SQLite work comparison for exact certificates on bounded ledger counts."""

import argparse
import json
import sqlite3
from statistics import median
from time import perf_counter_ns


TARGET = "SELECT count(*) FROM ledger INDEXED BY by_row WHERE r='A' AND c='X'"
HEADER = "SELECT revision, target_allowed, evidence_allowed FROM current WHERE id=1"
EVIDENCE = "FROM receipt WHERE revision=? AND support_verified=1"
BOUND_FIELDS = "row_a, column_x, ay_lower, bx_upper"
SUPPORT = "SELECT 1 FROM ledger WHERE r NOT IN ('A','B') OR c NOT IN ('X','Y')"
ACQUIRE = f"""
INSERT OR REPLACE INTO receipt
SELECT revision, NOT EXISTS ({SUPPORT}),
       (SELECT count(*) FROM ledger INDEXED BY by_row WHERE r='A'),
       (SELECT count(*) FROM ledger INDEXED BY by_column WHERE c='X'),
       ?1, ?2
FROM current
WHERE (SELECT count(*) FROM ledger INDEXED BY by_row WHERE r='A' AND c='Y') >= ?1
  AND (SELECT count(*) FROM ledger INDEXED BY by_row WHERE r='B' AND c='X') <= ?2
"""
ACQUIRE_COUNTER = f"INSERT OR REPLACE INTO counter SELECT revision, ({TARGET}) FROM current"
CUT_SQL = f"""
SELECT CASE WHEN row_a - ay_lower = column_x - bx_upper THEN row_a - ay_lower END
{EVIDENCE}
"""


def fixture(size, ay, bx):
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.executescript("""
    CREATE TABLE ledger (r TEXT NOT NULL, c TEXT NOT NULL);
    CREATE TABLE current (
        id INTEGER PRIMARY KEY CHECK (id=1), revision INTEGER NOT NULL,
        target_allowed INTEGER NOT NULL, evidence_allowed INTEGER NOT NULL
    );
    CREATE TABLE receipt (
        revision INTEGER PRIMARY KEY, support_verified INTEGER NOT NULL,
        row_a INTEGER NOT NULL, column_x INTEGER NOT NULL,
        ay_lower INTEGER NOT NULL, bx_upper INTEGER NOT NULL
    );
    CREATE TABLE counter (revision INTEGER PRIMARY KEY, value INTEGER NOT NULL);
    INSERT INTO current VALUES (1, 0, 1, 1);
    BEGIN;
    """)
    db.executemany("INSERT INTO ledger VALUES (?, ?)",
                   ((r, c) for r, c, n in (("A", "X", size), ("A", "Y", ay),
                                            ("B", "X", bx), ("B", "Y", 7))
                    for _ in range(n)))
    db.execute("CREATE INDEX by_row ON ledger(r, c)")
    db.execute("CREATE INDEX by_column ON ledger(c, r)")
    db.execute("COMMIT")
    return db


def request(db, mode):
    db.execute("BEGIN")
    try:
        revision, target_allowed, evidence_allowed = db.execute(HEADER).fetchone()
        if not target_allowed:
            return "denied", None
        if mode == "counter":
            row = db.execute("SELECT value FROM counter WHERE revision=?", (revision,)).fetchone()
            if row:
                return "counter", row[0]
        if evidence_allowed and mode == "certificate":
            row = db.execute(f"SELECT {BOUND_FIELDS} {EVIDENCE}", (revision,)).fetchone()
            if row:
                row_a, column_x, ay_lower, bx_upper = row
                lower, upper = column_x - bx_upper, row_a - ay_lower
                if lower == upper and lower >= 0:
                    return "cut", lower
        if evidence_allowed and mode == "conventional_cut":
            row = db.execute(CUT_SQL, (revision,)).fetchone()
            if row and row[0] is not None and row[0] >= 0:
                return "cut", row[0]
        return "index", db.execute(TARGET).fetchone()[0]
    finally:
        db.execute("ROLLBACK")


def vm_work(db, operation):
    steps = 0

    def step():
        nonlocal steps
        steps += 1

    db.set_progress_handler(step, 1)
    try:
        result = operation()
    finally:
        db.set_progress_handler(None, 0)
    return result, steps


def sample(db, modes):
    times = {mode: [] for mode in modes}
    for repeat in range(9):
        offset = repeat % len(modes)
        order = modes[offset:] + modes[:offset]
        if repeat % 2:
            order = order[::-1]
        for mode in order:
            start = perf_counter_ns()
            for _ in range(128):
                request(db, mode)
            times[mode].append((perf_counter_ns() - start) / 128)
    return {mode: round(median(timings) / 1000, 3) for mode, timings in times.items()}


def benchmark(size, ay, bx, wall):
    db = fixture(size, ay, bx)
    modes = ("index", "certificate", "conventional_cut", "counter")
    plan = db.execute("EXPLAIN QUERY PLAN " + TARGET).fetchone()[3]
    if "COVERING INDEX by_row" not in plan:
        raise ValueError(plan)
    _, acquisition = vm_work(db, lambda: db.execute(ACQUIRE, (ay, bx)))
    _, counter_acquisition = vm_work(db, lambda: db.execute(ACQUIRE_COUNTER))
    reads = {mode: vm_work(db, lambda: request(db, mode)) for mode in modes}
    expected = {"index": "index", "certificate": "cut", "conventional_cut": "cut", "counter": "counter"}
    if any(reads[mode][0] != (expected[mode], size) for mode in modes):
        raise ValueError((size, reads))
    warm = {mode: reads[mode][1] for mode in modes}
    acquisition_visits = (2 * size + 2 * (ay + bx)) + size + ay + bx + 7
    out = {
        "target_rows": size,
        "target_plan": plan,
        "vm_acquisition": {"cut_receipt": acquisition, "counter": counter_acquisition},
        "acquisition_source_row_visits": {"cut_receipt": acquisition_visits, "counter": size},
        "vm_warm": warm,
        "warm_source_rows": {mode: size if mode == "index" else 0 for mode in modes},
        "warm_records": {"index": 1, "certificate": 2, "conventional_cut": 2, "counter": 2},
        "first_query_count_strictly_below_index_in_vm_work": {
            mode: cost // (warm["index"] - warm[mode]) + 1
            if warm["index"] > warm[mode] else None
            for mode, cost in (("certificate", acquisition), ("conventional_cut", acquisition),
                               ("counter", counter_acquisition))
        },
    }
    if wall:
        out["warm_median_us_paired_9x128"] = sample(db, modes)

    # These receipts can be maintained across this one observed insert because
    # the writer knows its scoped cell and publishes the revision atomically.
    _, begin_steps = vm_work(db, lambda: db.execute("BEGIN"))
    _, insert_steps = vm_work(db, lambda: db.execute("INSERT INTO ledger VALUES ('A','X')"))
    _, revision_steps = vm_work(db, lambda: db.execute("UPDATE current SET revision=1"))
    _, receipt_steps = vm_work(db, lambda: db.execute("""
        UPDATE receipt SET revision=1, row_a=row_a+1, column_x=column_x+1 WHERE revision=0
        """))
    _, counter_steps = vm_work(db, lambda: db.execute("UPDATE counter SET revision=1, value=value+1 WHERE revision=0"))
    _, commit_steps = vm_work(db, lambda: db.execute("COMMIT"))
    for mode in modes:
        outcome = request(db, mode)
        if outcome != (expected[mode], size + 1):
            raise ValueError(("current exact delta", mode, outcome))
    out["vm_exact_ax_insert"] = {
        "shared_begin_source_revision_commit": begin_steps + insert_steps + revision_steps + commit_steps,
        "incremental_cut_receipt": receipt_steps,
        "incremental_counter": counter_steps,
    }

    controls = []

    def check_control(label, expected_result, target):
        decisions = {mode: vm_work(db, lambda: request(db, mode))
                     for mode in ("index", "certificate", "conventional_cut")}
        if any(outcome != (expected_result, target) for outcome, _ in decisions.values()):
            raise ValueError((label, decisions))
        controls.append({"case": label, "result": [expected_result, target],
                         "vm_work": {mode: steps for mode, (_, steps) in decisions.items()}})

    db.execute(ACQUIRE, (ay - 1, bx + 1))
    check_control("loosened_bounds", "index", size + 1)
    db.execute(ACQUIRE, (ay, bx))
    db.execute("UPDATE current SET evidence_allowed=0")
    check_control("evidence_permission_revoked", "index", size + 1)
    db.execute("UPDATE current SET evidence_allowed=1, revision=2")
    check_control("stale_revision", "index", size + 1)
    db.executescript("""
    BEGIN;
    UPDATE current SET revision=3;
    INSERT INTO ledger VALUES ('A', 'Z'), ('C', 'X');
    COMMIT;
    """)
    db.execute(ACQUIRE, (ay, bx))
    raw = db.execute("""
        SELECT row_a-ay_lower, column_x-bx_upper, support_verified FROM receipt WHERE revision=3
        """).fetchone()
    if raw != (size + 2, size + 2, 0):
        raise ValueError(("support control must produce a wrong apparent singleton", raw))
    check_control("changed_support", "index", size + 1)
    db.execute("UPDATE current SET target_allowed=0")
    check_control("target_permission_revoked", "denied", None)
    out["controls"] = controls
    db.close()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wall", action="store_true", help="also measure warm wall-clock medians")
    args = parser.parse_args()
    result = {"sqlite": sqlite3.sqlite_version,
              "cases": [benchmark(*case, args.wall) for case in ((64, 7, 12), (4096, 50, 60), (16384, 51, 43))]}
    print(json.dumps(result, indent=2))
