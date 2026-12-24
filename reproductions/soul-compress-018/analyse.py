#!/usr/bin/env python3
"""Totals and per-file sizes of every variant.

    analyse.py TABLES.json DATA PAYLOADS SIZES.jsonl [--files] [--json OUT]

Every size is that of a complete archive. A table that the program refuses, or
a finder that offers nothing, counts with the best file made without rules.
Files without all the sizes that a comparison needs are left out of it and
counted as missing.
"""
import hashlib
import json
import statistics
import sys
from pathlib import Path

CODECS = ("cm", "xz", "zstd")
ARMS = ("engine", "simple", "ransac", "simple+ransac", "simple+engine", "all",
        "conventional", "engine-for-ransac", "everything")
# What the second set of finders saves beyond the first.
PAIRS = (
    ("simple", "simple+ransac"),
    ("simple", "simple+engine"),
    ("simple+ransac", "all"),
    ("conventional", "everything"),
    ("conventional", "engine-for-ransac"),
)


def digest(path, cache={}):
    key = str(path)
    if key not in cache:
        with open(path, "rb") as file:
            cache[key] = hashlib.file_digest(file, "sha256").hexdigest()
    return cache[key]


def load(tables, data, payloads, sizes):
    """[{id, cohort, bytes, record, codec: {variant: bytes}}]"""
    made = {}
    for row in map(json.loads, open(sizes)):
        made[row["sha256"], row["codec"]] = row
    files = []
    for table in tables:
        path = payloads / f"{table['id']}.json"
        if not path.exists():
            continue
        record = json.loads(path.read_text())
        shas = {"plain": digest(data / table["file"])}
        for variant, source in record.get("variants", {}).items():
            shas[variant] = digest(payloads / f"{table['id']}.{source}")
        entry = {**table, "record": record}
        for codec in CODECS:
            entry[codec] = {
                variant: made[sha, codec]["bytes"] for variant, sha in shas.items() if (sha, codec) in made
            }
        files.append(entry)
    return files


def without(sizes, record):
    """The better of the plain archive and the column layout without rules."""
    if "refused" in record:
        return sizes.get("plain")
    if "plain" not in sizes or "col-none" not in sizes:
        return None
    return min(sizes["plain"], sizes["col-none"])


def using(sizes, record, arm, layouts=("col", "row")):
    """The best archive when the rules of one finder may be used."""
    free = without(sizes, record)
    if free is None or "refused" in record or not record["arms"][arm]["rules"]:
        return free
    found = [sizes.get(f"{layout}-{arm}") for layout in layouts]
    return None if None in found else min(free, *found)


def rows_only(sizes, record, arm="everything"):
    """The smaller of the plain archive and the original order with rules."""
    if "refused" in record or not record["arms"][arm]["rules"]:
        return sizes.get("plain")
    if "plain" not in sizes or f"row-{arm}" not in sizes:
        return None
    return min(sizes["plain"], sizes[f"row-{arm}"])


def report(files, codec):
    rows = {}
    rows["plain"] = [f[codec].get("plain") for f in files]
    rows["columns, no rules"] = [
        f[codec].get("plain" if "refused" in f["record"] else "col-none") for f in files
    ]
    rows["better of both, no rules"] = [without(f[codec], f["record"]) for f in files]
    for arm in ARMS:
        rows[f"rules of {arm}"] = [using(f[codec], f["record"], arm) for f in files]
    rows["row order only"] = [rows_only(f[codec], f["record"]) for f in files]
    return rows


def main():
    tables = json.loads(Path(sys.argv[1]).read_text())
    files = load(tables, Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    result = {"tables": len(tables), "packed": len(files), "groups": {}}
    ruled = [f for f in files if f["record"].get("arms", {}).get("everything", {}).get("rules")]
    print(f"{len(files)} of {len(tables)} tables packed, {sum('refused' in f['record'] for f in files)} refused,"
          f" {len(ruled)} with a rule of any finder")
    for arm in ARMS:
        have = [f for f in files if f["record"].get("arms", {}).get(arm, {}).get("rules")]
        print(f"  {arm:14} rules in {len(have):3} files,"
              f" {sum(len(f['record']['arms'][arm]['rules']) for f in have):4} rules")
    groups = {"all tables": files, "tables with a rule": ruled}
    for cohort in sorted({f["cohort"] for f in files if isinstance(f.get("cohort"), str)}):
        groups[cohort] = [f for f in files if f["cohort"] == cohort]
    for codec in CODECS:
        for group, members in groups.items():
            rows = report(members, codec)
            whole = [i for i in range(len(members)) if all(row[i] is not None for row in rows.values())]
            if not whole:
                continue
            totals = {key: sum(row[i] for i in whole) for key, row in rows.items()}
            print(f"\n{codec}, {group}: {len(whole)} of {len(members)} files, "
                  f"{sum(members[i]['bytes'] for i in whole):,} original bytes")
            free = totals["better of both, no rules"]
            for key, value in totals.items():
                print(f"  {key:26} {value:12,} {100 * (value / totals['plain'] - 1):+7.2f}% of plain"
                      f" {100 * (value / free - 1):+7.2f}% of no rules {value - free:+12,}")
            for less, more in PAIRS:
                own = totals[f"rules of {less}"] - totals[f"rules of {more}"]
                print(f"  {less} -> {more}: {own:+,} bytes saved ({100 * own / free:.3f}% of no rules)")
            changes = [
                rows["rules of everything"][i] / rows["better of both, no rules"][i] - 1 for i in whole
            ]
            smaller = sum(change <= -0.01 for change in changes)
            print(f"  at least 1% smaller with rules: {smaller} of {len(whole)} files,"
                  f" median change {100 * statistics.median(changes):+.2f}%")
            result["groups"][f"{codec}, {group}"] = {
                "files": len(whole), "totals": totals, "one_percent_smaller": smaller,
                "median_change": statistics.median(changes),
            }
    if "--files" in sys.argv:
        print()
        rows = []
        for f in files:
            free, best = without(f["cm"], f["record"]), using(f["cm"], f["record"], "everything")
            if free and best:
                rows.append((best / free - 1, f, free, best))
        for gain, f, free, best in sorted(rows, key=lambda row: (row[0], row[1]["id"])):
            sizes, record = f["cm"], f["record"]
            arms = " ".join(f"{arm} {using(sizes, record, arm)}" for arm in ARMS)
            print(f"{f['id']:26} {100 * gain:+6.2f}% plain {sizes['plain']} no rules {free} {arms}"
                  f" | {f.get('title', '')[:60]}")
    if "--json" in sys.argv:
        result["files"] = [
            {"id": f["id"], "cohort": f.get("cohort"), "bytes": f["bytes"], **f["record"],
             "sizes": {codec: f[codec] for codec in CODECS}}
            for f in files
        ]
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
