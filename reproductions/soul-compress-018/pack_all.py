#!/usr/bin/env python3
"""Write every variant of every table and list the payloads for measuring.

    pack_all.py TABLES.json DATA PAYLOADS LIST [workers]

A table on which the program fails or needs more than 30 minutes counts as
refused, with the reason.
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    tables = json.loads(Path(sys.argv[1]).read_text())
    data, out, listing = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    out.mkdir(parents=True, exist_ok=True)

    def run(table):
        start = time.monotonic()
        record = out / f"{table['id']}.json"
        if not record.exists():
            command = [HERE / "bin/tablepack", data / table["file"], table["id"], out]
            try:
                done = subprocess.run(command, stderr=subprocess.PIPE, text=True, timeout=1800)
                failed = done.returncode and (done.stderr.strip() or f"exit {done.returncode}")
            except subprocess.TimeoutExpired:
                failed = "more than 30 minutes"
            if failed:
                record.write_text(json.dumps({"refused": f"failed: {failed}"}) + "\n")
        return table["id"], time.monotonic() - start

    with ThreadPoolExecutor(workers) as pool:
        for name, seconds in pool.map(run, sorted(tables, key=lambda t: t["bytes"])):
            if seconds > 20:
                print(name, round(seconds, 1), "s", flush=True)
    lines, checks, refused = [], [], []
    for table in tables:
        lines.append(f"{table['id']}/plain\t{os.path.realpath(data / table['file'])}\n")
    for table in tables:
        record = json.loads((out / f"{table['id']}.json").read_text())
        original = os.path.realpath(data / table["file"])
        if "refused" in record:
            refused.append((table["id"], record["refused"]))
            continue
        for variant in sorted(set(record["variants"].values())):
            path = out / f"{table['id']}.{variant}"
            checks.append(f"{path}\t{original}\n")
            if variant != "row-none":  # The original text again, behind a small header.
                lines.append(f"{table['id']}/{variant}\t{path}\n")
    listing.write_text("".join(lines))
    listing.with_suffix(".check").write_text("".join(checks))
    print(len(tables), "tables", len(lines), "payloads, refused", refused)


if __name__ == "__main__":
    main()
