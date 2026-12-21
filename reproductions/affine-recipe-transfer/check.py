"""Replay exact outcomes and accounting separately from host wall samples."""

import json
from pathlib import Path
import random
import sqlite3

from affine_transfer import ARMS, Meter, dense_fit, freeze, integer_fit, make_snapshot, run


def check_integer_control():
    rng = random.Random(73301)
    for index in range(192):
        shape = [rng.randrange(-5, 6) for _ in range(6)]
        rows, _ = make_snapshot(rng, shape, 24, degenerate=index % 2 == 0, broken=index % 5 == 0)
        for size in (7, 9, 12, 24):
            assert integer_fit(rows[:size], Meter()) == dense_fit(rows[:size], Meter())


def sql_verification(rows, candidate):
    coefficients, offset = candidate
    with sqlite3.connect(":memory:") as conn:
        conn.execute("CREATE TABLE source (a INT,b INT,c INT,d INT,e INT,f INT,y INT)")
        conn.executemany("INSERT INTO source VALUES (?,?,?,?,?,?,?)", ((*values, y) for values, y in rows))
        invalid = conn.execute("SELECT COUNT(*) FROM source WHERE ?*a+?*b+?*c+?*d+?*e+?*f+? != y", (*coefficients, offset)).fetchone()[0]
    return invalid == 0


def check():
    baseline = json.loads(Path(__file__).with_name("paired-affine-transfer.json").read_text())
    check_integer_control()
    observed = 0
    for trace in baseline["traces"]:
        donors, held = freeze(trace["seed"], trace["regime"], trace["held"], trace["rows"])
        known = [("held", rows) for rows, _ in held]
        expected = [result for _, result in held]
        for mode in ARMS:
            solutions, cost = run(known, donors, mode)
            assert solutions == expected and cost == trace["costs"][mode], (trace["regime"], mode)
        # Check a compact separate SQL validation path. The deterministic
        # generator grades the complete outcome even where no law survives.
        for rows, result in held[:2]:
            if result is not None:
                assert sql_verification(rows, result)
            else:
                proposal = integer_fit(rows[:12], Meter())
                assert proposal is not None and not sql_verification(rows, proposal)
        observed += len(held)
    return observed


if __name__ == "__main__":
    print(f"Verified {check()} held outcomes for each of five comparators; integer and SQL controls passed.")
