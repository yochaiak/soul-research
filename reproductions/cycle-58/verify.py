#!/usr/bin/env python3
"""Generate independent literal receipts and check the pinned Rust release offline."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

ARCHIVE_SHA = "8d608ca8eb399b5f940d89b2ff4ee2135c270a8dbbe468419caf06f6d7f84813"
HERE = Path(__file__).resolve().parent
LIMIT = 1 << 127
PROGRAMS = {
    "reciprocal": [(0, 1, 1, 0), (0, 1, 1, 0)],
    "scale": [(2, 0, 0, 1), (1, 0, 0, 2)],
}


def checked(value):
    if value < -LIMIT or value >= LIMIT:
        raise OverflowError
    return value


def dot(a, n, b, d):
    return checked(checked(a * n) + checked(b * d))


def receipt(stages, n, d):
    tag = 0
    try:
        value = Fraction(n, d)
        for a, b, c, e in stages:
            n, d = checked(value.numerator), checked(value.denominator)
            top, bottom = dot(a, n, b, d), dot(c, n, e, d)
            if bottom == 0:
                tag = 1
                break
            value = Fraction(top, bottom)
        n, d = checked(value.numerator), checked(value.denominator)
    except OverflowError:
        tag = 2
    except ZeroDivisionError:
        tag = 3
    if tag:
        n = d = 0
    return bytes([tag]) + n.to_bytes(16, "little", signed=True) + d.to_bytes(16, "little", signed=True)


def make_receipts(workloads, destination):
    for line in workloads.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        name, program, count, first, step, denom, *change = line.split()
        count, first, step, denom = map(int, (count, first, step, denom))
        replacement = tuple(map(int, change[0].split(":"))) if change else None
        with (destination / name).open("wb") as stream:
            for index in range(count):
                if replacement and index == replacement[0]:
                    n, d = replacement[1:]
                else:
                    n, d = first + index * step, denom
                stream.write(receipt(PROGRAMS[program], n, d))


def run(archive, bench):
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != ARCHIVE_SHA:
        raise ValueError("source archive SHA-256 differs from the pinned Engine rc.2 release")

    with TemporaryDirectory(prefix="soul-cycle58-") as temporary:
        scratch = Path(temporary)
        with tarfile.open(archive, "r:gz") as bundle:
            bundle.extractall(path=scratch, filter="data")
        (scratch / "Cargo.toml").write_text(
            """[package]
name = "cycle58-replay"
version = "0.1.0"
edition = "2021"

[[bin]]
name = "cycle58-replay"
path = "replay.rs"

[dependencies]
soul-runtime = { path = "soul-engine/core" }

[profile.release]
lto = true
codegen-units = 1
panic = "abort"
""",
            encoding="utf-8",
        )
        shutil.copyfile(HERE / "replay.rs", scratch / "replay.rs")
        target = scratch / "target"
        subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=scratch, check=True)
        subprocess.run(
            ["cargo", "build", "--release", "--locked", "--offline", "--target-dir", str(target)],
            cwd=scratch, check=True,
        )
        binary = target / "release" / "cycle58-replay"
        workloads = HERE / "workloads.tsv"
        make_receipts(workloads, scratch)
        subprocess.run(
            [str(binary), str(workloads), str(scratch), *(["--bench"] if bench else [])],
            cwd=scratch, check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="official Engine rc.2 source tar.gz")
    parser.add_argument("--bench", action="store_true", help="run paired native timings")
    args = parser.parse_args()
    try:
        run(args.archive, args.bench)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as exc:
        print(f"Cycle 58 replay failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
