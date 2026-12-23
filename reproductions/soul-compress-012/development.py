#!/usr/bin/env python3
"""Run the separately frozen COMPRESS-012 Voltage development comparison."""

import argparse
from decimal import Decimal
from hashlib import file_digest
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
from time import perf_counter_ns
import zipfile

import development_baselines
import run

HERE = Path(__file__).resolve().parent
SYNTHETIC_REVISION = "affa498fc6c891b94ec20e00d23d765c3f36a4ad"
SOURCE_SHA256 = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
VOLTAGE_SHA256 = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
SPRINTZ_BINARY_SHA256 = "c17d1695b3b544660518b3162b53e1b6a47c606b7191a0a4f77ee033f2875e81"
SOURCE_MEMBER = "household_power_consumption.txt"
COUNT = 4096
MAX_LINE_BYTES = 4096
MISSING = -(1 << 31)
I32_MAX = (1 << 31) - 1
VOLTAGE_TOKEN = re.compile(rb"[+-]?[0-9]+(?:\.[0-9]+)?")
PROTOCOL = "DEVELOPMENT-PROTOCOL.md"
PROTOCOL_DIGEST = "development-protocol.sha256"
BASELINE_FILES = {
    "mod32_delta_zstd": "baseline-mod32_delta_zstd.bin",
    "sprintz_delta": "baseline-sprintz_delta.bin",
}
FROZEN = (
    PROTOCOL, PROTOCOL_DIGEST, "development.py", "test_development.py", "independent_development.py",
    "development_baselines.py", "test_development_baselines.py",
    "../soul-compress-002/paid-residual/sprintz/run.py",
    "../soul-compress-002/paid-residual/sprintz/bridge.cpp",
    "../soul-compress-002/paid-residual/receipts/sprintz-rosetta-functional.json",
    *run.FROZEN,
)
ERRORS = (*run.ERRORS, zipfile.BadZipFile, KeyError)
require = run.require


def assert_frozen(revision):
    require(len(revision) == 40 and all(ch in "0123456789abcdef" for ch in revision),
            "expected exact full development freeze commit")
    for name in FROZEN:
        path = (HERE / name).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{path}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", SYNTHETIC_REVISION, "--", *run.FROZEN], cwd=HERE, check=True)
    digest = run.sha((HERE / PROTOCOL).read_bytes())
    require((HERE / PROTOCOL_DIGEST).read_text().split() == [digest, PROTOCOL], "development protocol digest mismatch")
    return digest


def millivolts(token):
    if token in (b"", b"?"):
        return MISSING
    require(VOLTAGE_TOKEN.fullmatch(token) is not None, "malformed Voltage decimal")
    voltage = Decimal(token.decode("ascii"))
    sign, digits, exponent = voltage.as_tuple()
    if not any(digits):
        return 0
    shift = exponent + 3
    if shift < 0:
        places = -shift
        require(places < len(digits) and not any(digits[-places:]), "fractional millivolt Voltage")
        digits = digits[:-places]
        shift = 0
    require(len(digits) + shift <= 10, "Voltage outside signed i32 millivolts")
    magnitude = 0
    for digit in digits:
        magnitude = 10 * magnitude + digit
    magnitude *= 10 ** shift
    result = -magnitude if sign else magnitude
    require(MISSING < result <= I32_MAX, "Voltage outside signed i32 millivolts")
    return result


def _line(stream, description):
    line = stream.readline(MAX_LINE_BYTES + 1)
    require(0 < len(line) <= MAX_LINE_BYTES, f"missing or oversized {description}")
    return line.rstrip(b"\r\n")


def _selected_field(row, index):
    start = 0
    for _ in range(index):
        start = row.index(b";", start) + 1
    end = row.find(b";", start)
    return row[start:] if end < 0 else row[start:end]


def read_voltage_prefix(stream, count=COUNT):
    """Interpret one field of exactly the requested first data rows."""
    require(type(count) is int and 0 < count <= COUNT, "invalid Voltage projection row count")
    header = _line(stream, "Voltage header").split(b";")
    require(header.count(b"Voltage") == 1, "missing or duplicate Voltage header")
    selected = header.index(b"Voltage")
    values = []
    for row_number in range(1, count + 1):
        row = _line(stream, f"source row {row_number}")
        require(row.count(b";") == len(header) - 1, f"unexpected field count at source row {row_number}")
        try:
            values.append(millivolts(_selected_field(row, selected)))
        except ValueError as exc:
            raise ValueError(f"invalid Voltage at source row {row_number}: {exc}") from None
    return tuple(values)


def _source_identity(file):
    info = os.fstat(file.fileno())
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def extract_voltage(source, *, source_sha256=SOURCE_SHA256, voltage_sha256=VOLTAGE_SHA256, count=COUNT):
    """Verify the whole compressed source identity, then read only its Voltage prefix."""
    with source.open("rb") as compressed:
        identity = _source_identity(compressed)
        require(file_digest(compressed, "sha256").hexdigest() == source_sha256, "source ZIP SHA-256 differs")
        compressed.seek(0)
        with zipfile.ZipFile(compressed) as dataset:
            members = [member for member in dataset.infolist() if member.filename == SOURCE_MEMBER]
            require(len(members) == 1 and not members[0].is_dir(), "expected exactly one household power data member")
            with dataset.open(members[0], "r") as stream:
                samples = read_voltage_prefix(stream, count)
        require(_source_identity(compressed) == identity, "source ZIP identity changed during projection")
    require(run.sha(run.fixtures.typed(samples)) == voltage_sha256, "typed Voltage SHA-256 differs")
    return samples


def preflight_sprintz(binary):
    try:
        require(binary is not None, "the frozen Sprintz binary is required before development source access")
        with binary.open("rb") as executable:
            require(file_digest(executable, "sha256").hexdigest() == SPRINTZ_BINARY_SHA256,
                    "Sprintz binary differs from the frozen SHA-256")
        outcome = development_baselines.qualify_sprintz(binary)
        require(outcome["status"] == "qualified", outcome.get("failure", "Sprintz qualification failed"))
        return outcome
    except TimeoutError:
        raise
    except ERRORS as exc:
        return {"status": "failed", "type": type(exc).__name__, "failure": str(exc)}


def run_voltage(args, result):
    args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not any(args.scratch.iterdir()), "expected an empty private scratch directory")
    binary = args.sprintz_binary.resolve() if args.sprintz_binary is not None else None
    preflight = preflight_sprintz(binary)
    result["sprintz_preflight"] = preflight
    require(preflight["status"] == "qualified", preflight.get("failure", "Sprintz qualification failed"))
    started_projection = perf_counter_ns()
    samples = extract_voltage(args.source)
    raw = run.fixtures.typed(samples)
    result.update({
        "source_zip_sha256": SOURCE_SHA256,
        "source_member": SOURCE_MEMBER,
        "input_sha256": run.sha(raw),
        "input_bytes": len(raw),
        "source_rows": len(samples),
        "missing_voltage": samples.count(MISSING),
        "projection_ns": perf_counter_ns() - started_projection,
    })
    grammar_started = perf_counter_ns()
    require(len(run.predictive.partitions()) == 152, "registered structural grammar differs")
    result["grammar_prepare_ns"] = perf_counter_ns() - grammar_started
    directory = args.scratch / "voltage"
    member = run.score_member(samples, directory)
    result["members"]["voltage"] = member
    result["failures"].extend({"member": "voltage", **failure} for failure in member["failures"])
    receipts, archives = development_baselines.measure(raw, directory, binary)
    result["extra_baselines"] = receipts
    require(set(receipts) == set(BASELINE_FILES), "missing or unexpected extra baseline receipt")
    require(set(archives) == {name for name, receipt in receipts.items() if receipt["status"] == "qualified"},
            "extra baseline artifacts disagree with qualified methods")
    for name, blob in archives.items():
        require(receipts[name]["exact"] and len(blob) <= run.wire.MAX_ARCHIVE_BYTES
                and receipts[name]["archive_sha256"] == run.sha(blob) and receipts[name]["normalized_bytes"] == len(blob),
                f"extra baseline {name} receipt disagrees with constructed archive")
        with (directory / BASELINE_FILES[name]).open("xb") as output:
            output.write(blob)
    for name, verified in receipts.items():
        if verified["status"] == "failed":
            result["failures"].append({"arm": name, "reason": verified["failure"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--sprintz-binary", type=Path)
    args = parser.parse_args()
    result = {
        "frozen_commit": args.frozen_commit, "synthetic_freeze_commit": SYNTHETIC_REVISION,
        "held_out_scored": False, "development_scope": "first-4096-voltage-rows",
        "engine_execution": False, "synthetic_only": False, "receiver": platform.platform(),
        "python": platform.python_version(), "zstandard": "1.5.7",
        "members": {}, "extra_baselines": {}, "failures": [],
    }
    started = None
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "expected the registered CPython 3.11.13 receiver")
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        started = perf_counter_ns()
        signal.signal(signal.SIGALRM, run.exhausted)
        signal.alarm(run.MAX_SECONDS)
        run_voltage(args, result)
    except ERRORS as exc:
        result["failures"].append({"type": type(exc).__name__, "reason": str(exc)})
    finally:
        if started is not None:
            signal.alarm(0)
            result["elapsed_ns"] = perf_counter_ns() - started
            if result["elapsed_ns"] > run.MAX_SECONDS * 10**9:
                result["failures"].append({"reason": "development receiver exceeds 30 seconds"})
    result["peak_rss_bytes"] = run.rss_bytes()
    if result["peak_rss_bytes"] > run.MAX_RSS:
        result["failures"].append({"reason": "development receiver RSS exceeds 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("w") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
