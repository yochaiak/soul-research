#!/usr/bin/env python3
"""Score a frozen set of tables once.

    run.py fetch SOURCES.json DATA            download the tables and compare digests
    run.py score SOURCES.json DATA OUT [N]    pack, check, archive, restore, add up

`score` runs N processes at a time (3). It refuses to start when a frozen file
or a table differs from its recorded digest, or when OUT exists. The programs
are expected at bin/tablepack and target-sc/release/soul-compress.
"""
import hashlib
import json
import platform
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROGRAMS = ("bin/tablepack", "target-sc/release/soul-compress")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fetch(tables, data):
    data.mkdir(parents=True, exist_ok=True)
    changed = 0
    for table in tables:
        path = data / table["file"]
        if not path.exists():
            request = urllib.request.Request(table["url"], headers={"User-Agent": "soul-research"})
            with urllib.request.urlopen(request, timeout=120) as reply:
                path.write_bytes(reply.read())
        if digest(path) != table["sha256"]:
            changed += 1
            print(table["id"], "is no longer the table that was scored")
    print(len(tables), "tables,", changed, "changed since")


def frozen():
    """Compare every file listed in protocol.sha256."""
    for line in (HERE / "protocol.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if digest(HERE / name) != expected:
            raise SystemExit(f"{name} differs from the frozen version")


def step(name, *command):
    start = time.monotonic()
    print("==", name, flush=True)
    subprocess.run([sys.executable, *map(str, command)], cwd=HERE, check=True)
    return round(time.monotonic() - start, 1)


def score(source, data, out, workers):
    frozen()
    tables = json.loads(source.read_text())
    for table in tables:
        if digest(data / table["file"]) != table["sha256"]:
            raise SystemExit(f"{table['id']} differs from {source.name}")
    out.mkdir(parents=True)
    pay, listing, sizes = out / "pay", out / "pay.list", out / "sizes.jsonl"
    seconds = {
        "pack": step("pack", "pack_all.py", source, data, pay, listing, workers),
        "check": step("check", "unpack.py", "--check", listing.with_suffix(".check"), workers),
        "archive": step("archive", "measure.py", listing, sizes, workers, "cm,xz,zstd", "restore"),
    }
    step("add up", "analyse.py", source, data, pay, sizes, "--files", "--json", out / "totals.json")
    receipt = {
        "protocol_sha256": digest(HERE / "protocol.sha256"),
        "sources_sha256": digest(source),
        "programs_sha256": {program: digest(HERE / program) for program in PROGRAMS},
        "processes": int(workers),
        "python": platform.python_version(),
        "machine": platform.platform(),
        "seconds": seconds,
    }
    (out / "run.json").write_text(json.dumps(receipt, indent=1) + "\n")


def main():
    action, source, data = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
    if action == "fetch":
        fetch(json.loads(source.read_text()), data)
    else:
        score(source, data, Path(sys.argv[4]).resolve(), sys.argv[5] if len(sys.argv) > 5 else "3")


if __name__ == "__main__":
    main()
