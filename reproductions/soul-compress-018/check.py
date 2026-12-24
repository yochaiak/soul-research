#!/usr/bin/env python3
"""Recompute the totals of a run from its raw records, without analyse.py.

    check.py SOURCES.json OUT

Reads the sizes of the archives and the record of every table. Fails when a
table, an archive or a restoration is missing or when a total differs.
"""
import hashlib
import json
import sys
from pathlib import Path


def main():
    tables = json.loads(Path(sys.argv[1]).read_text())
    out = Path(sys.argv[2])
    archives = {}
    for line in (out / "sizes.jsonl").open():
        row = json.loads(line)
        assert row["restored"] is True, row["key"]
        archives[row["codec"], row["sha256"]] = row
    reported = json.loads((out / "totals.json").read_text())["groups"]
    used, compared = set(), 0
    for codec in ("cm", "xz", "zstd"):
        for cohort in sorted({table["cohort"] for table in tables}):
            sums, totals = {}, reported[f"{codec}, {cohort}"]["totals"]
            for table in (t for t in tables if t["cohort"] == cohort):
                record = json.loads((out / "pay" / f"{table['id']}.json").read_text())

                def size(sha):
                    used.add((codec, sha))
                    return archives[codec, sha]["bytes"]

                plain = size(table["sha256"])
                choice = {"plain": plain, "free": plain}
                if "refused" not in record:
                    sizes = {}
                    for variant, source in record["variants"].items():
                        if variant != "row-none":
                            payload = (out / "pay" / f"{table['id']}.{source}").read_bytes()
                            if source != "row-none":
                                sizes[variant] = size(hashlib.sha256(payload).hexdigest())
                    choice["free"] = min(plain, sizes["col-none"])
                    for arm, found in record["arms"].items():
                        choice[arm] = choice["free"]
                        if found["rules"]:
                            choice[arm] = min(choice["free"], sizes[f"col-{arm}"], sizes[f"row-{arm}"])
                for name in totals:
                    if name.startswith("rules of "):
                        choice.setdefault(name.removeprefix("rules of "), plain)
                for name, value in choice.items():
                    sums[name] = sums.get(name, 0) + value
            names = {"plain": "plain", "free": "better of both, no rules"}
            for name, value in sums.items():
                other = totals[names.get(name, f"rules of {name}")]
                assert value == other, (codec, cohort, name, value, other)
                compared += 1
    assert used == set(archives), "some archives were not used"
    print(compared, "totals agree;", len(archives), "archives restored and used")


if __name__ == "__main__":
    main()
