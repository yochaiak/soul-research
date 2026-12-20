"""Replay the frozen study with operation counters; never creates new worlds."""
import json
from pathlib import Path

import law
import oracle
import study

counts = dict(table_generations=0, table_entries=0, forward_contacts=0, inverse_contacts=0,
              scalar_product_calls=0, inverse_table_lookup_candidates=0)
old_product = oracle.product
old_table = law.table
old_pass = law.pass_path
old_undo = law.undo_path


def counted_product(a, b, nonabelian):
    counts["scalar_product_calls"] += 1
    return old_product(a, b, nonabelian)


def counted_table(nonabelian):
    counts["table_generations"] += 1
    counts["table_entries"] += 36
    return old_table(nonabelian)


def counted_pass(field, path, cargo, mul):
    counts["forward_contacts"] += len(path)
    return old_pass(field, path, cargo, mul)


def counted_undo(field, path, outlet, mul):
    counts["inverse_contacts"] += len(path)
    counts["inverse_table_lookup_candidates"] += sum(mul[field[index]].index(0)+1 for index in path)
    return old_undo(field, path, outlet, mul)


oracle.product = counted_product
study.product = counted_product
study.table = counted_table
study.pass_path = counted_pass
study.undo_path = counted_undo
for line in Path("results.jsonl").read_text().splitlines():
    record = json.loads(line)
    for group, nonabelian in (("S3", True), ("C6", False)):
        replay = study.run_trial(record["world"], nonabelian)
        assert replay == record["trials"][group]
with Path("account.json").open("x") as f:
    json.dump(counts, f, indent=2)
    f.write("\n")
print(json.dumps(counts))
