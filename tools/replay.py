#!/usr/bin/env python3
"""Recreate the Cycle 7 study in isolation and compare with the frozen evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ARCHIVE = Path(__file__).resolve().parents[1] / "research" / "cycle7_emergence"
SEED = "90559fb45ba5a6f3b86722ed43d09b30"
INPUTS = ("law.py", "oracle.py", "study.py", "protocol.md", "freeze.json",
          "audit.py", "account.py")
OUTPUTS = ("results.jsonl", "seed.json", "summary.json", "audit.json", "account.json")
# Original LF-delimited files from c387d534f4f0a83b62f300e61a58a102a7e85a09.
SHA256 = {
    "account.json": "6a3fc8e1c38c293c5ff87d0a348d78f845a0d879c16b79b3b6ad3672e366b045",
    "account.py": "883cecf5f70a99725673dfe4ae788375bf26e900066807ec8166e0b6efdd5b3f",
    "audit.json": "ac5a280243f6c92774732c927f143f748fe9ae968270bedef2ac9fc769a67a8f",
    "audit.py": "7783b65aac5aae69f6663c1224cf9cfebef36e5da9c9fd276f4134d72d8711dc",
    "freeze.json": "1cdf3c61428153ed3a5b83c7024deb0a7daeb46ac023c5c79a9e324054bbea57",
    "law.py": "b7602b54cf2f0c9d4b1485873b3eb24817897eb94c76c43680ca8326833d7a9c",
    "oracle.py": "4795ac2d958c558fb42dc333faa5eaa0d010b1d8ff49e55400cec5d32a9745a7",
    "protocol.md": "918c77ef0ef6ba89b15507ea02de7ace85ab495fc7532ccbbb514155fa5ae19c",
    "report.md": "fe4547b4b50b7aeff0da8490bfb7af54cab6ea41a320fa8510cf169865ab59b1",
    "results.jsonl": "94174b8c9862a146a31084184338c3350b0a03a9887d9a4074a97f2e90fe3bf9",
    "seed.json": "3104a648cc95e9653f3034a580a35158a9e5caf9a5e704f3d5a48d14c70dde96",
    "study.py": "09bb6236315f74983876239589962f6ebbfef3c543d2ce12a461d99a939d7db0",
    "summary.json": "197f0409b997fde96cf369bca324d7c87d82d51b3a80ebc8985d2aa8182bbcd8",
}


class Mismatch(ValueError):
    """Evidence differs from the completed study."""


def read_pinned(directory, names):
    if directory.is_symlink() or {f.name for f in directory.iterdir()} != set(names):
        raise Mismatch("Unexpected file inventory in " + str(directory))
    files = {}
    for name in names:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise Mismatch("Expected a regular file for " + name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != SHA256[name]:
            raise Mismatch("SHA-256 mismatch in " + name)
        files[name] = data
    return files


def verify(original, generated):
    # Exact records include ordering, controls, all inputs, every field and its type.
    before = original["results.jsonl"].splitlines(keepends=True)
    after = generated["results.jsonl"].splitlines(keepends=True)
    if len(before) != 1552 or len(after) != len(before):
        raise Mismatch("Expected 1,552 complete worlds in both archives")
    for number, (a, b) in enumerate(zip(before, after), 1):
        if a != b or set(json.loads(b)["trials"]) != {"S3", "C6"}:
            raise Mismatch(f"Trial disagreement on line {number}")
    for name in OUTPUTS:
        if original[name] != generated[name]:
            raise Mismatch("Output disagreement in " + name)
    if json.loads(generated["audit.json"])["law_worlds"] != 3104:
        raise Mismatch("Incomplete independent audit")


def run(archive=ARCHIVE, keep_in=None):
    if not __debug__ or sys.flags.optimize:
        raise Mismatch("Python assertions must be enabled")
    original = read_pinned(archive, SHA256)
    if keep_in and archive.resolve() in (keep_in.resolve(), *keep_in.resolve().parents):
        raise Mismatch("Choose an output parent outside the archive")
    with tempfile.TemporaryDirectory(prefix="soul-order-") as temporary:
        work = Path(temporary)
        if keep_in:
            work = Path(tempfile.mkdtemp(prefix="soul-order-", dir=keep_in.resolve()))
            print("Working directory", work, flush=True)
        for name in INPUTS:
            (work / name).write_bytes(original[name])
        read_pinned(work, INPUTS)
        for args in (("study.py", SEED), ("audit.py",), ("account.py",)):
            # Ignore environment, user and site packages. Keep local imports.
            subprocess.run([sys.executable, "-E", "-s", "-S", "-B", *args],
                           cwd=work, check=True)
        generated = read_pinned(work, INPUTS + OUTPUTS)
        verify(original, generated)
        read_pinned(archive, SHA256)
        print("Verified 3,104 law/world trials in 1,552 worlds. "
              "All five outputs match the archive byte for byte.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=("cycle7-emergence",))
    parser.add_argument("--keep-in", type=Path, metavar="DIRECTORY",
                        help="retain files in a fresh child of an existing directory")
    args = parser.parse_args()
    try:
        run(keep_in=args.keep_in)
    except (OSError, Mismatch, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Replay failed. {exc}\n")


if __name__ == "__main__":
    main()
