#!/usr/bin/env python3
"""Measure the frozen DF31 framing and predictor-reset ablation."""

import argparse
import csv
from decimal import Decimal
import hashlib
import importlib.util
import io
from itertools import islice
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
from time import perf_counter_ns
import zipfile

import verify

HERE = Path(__file__).resolve().parent
PAID = HERE.parent / "soul-compress-002" / "paid-residual"
spec = importlib.util.spec_from_file_location("paid_residual_measurement", PAID / "experiment.py")
measurement = importlib.util.module_from_spec(spec)
spec.loader.exec_module(measurement)

SAMPLES = 4096
MISSING = -(1 << 31)
SOURCE_SHA = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
INPUT_SHA = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
COSTS = ("archive_bytes", "frame_bytes", "length_bytes")
CONTRASTS = {
    "reset_with_whole_frame": (-1, 1, 0, 0),
    "reset_with_block_frames": (0, 0, -1, 1),
    "block_frames_with_carry": (-1, 0, 1, 0),
    "block_frames_with_resets": (0, -1, 0, 1),
    "interaction": (1, -1, -1, 1),
}
FROZEN_FILES = (
    "PROTOCOL.md", "protocol.sha256", "Cargo.toml", "Cargo.lock", "src", "run.py",
    "verify.py", "../soul-compress-002/run.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/paid-residual/independent.py",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def assert_frozen(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected the full protocol commit SHA")
    result = subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN_FILES], cwd=HERE)
    require(result.returncode == 0, "codec, measurement code or protocol differs from the frozen commit")
    protocol = measurement.file_sha(HERE / "PROTOCOL.md")
    expected = (HERE / "protocol.sha256").read_text().split()
    require(expected == [protocol, "PROTOCOL.md"], "protocol digest changed")
    return protocol


def millivolts(token):
    if token in ("", "?"):
        return MISSING
    value = Decimal(token)
    require(value.is_finite(), "non-finite voltage in development prefix")
    numerator, denominator = value.as_integer_ratio()
    scaled, remainder = divmod(numerator * 1000, denominator)
    require(remainder == 0 and MISSING < scaled < 1 << 31, "voltage is outside the typed domain")
    return scaled


def extract(source):
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(digest == SOURCE_SHA, "source ZIP digest differs from the frozen input")
        stream.seek(0)
        with zipfile.ZipFile(stream) as upstream:
            members = [m for m in upstream.infolist() if m.filename == "household_power_consumption.txt"]
            require(len(members) == 1, "source ZIP member missing or duplicated")
            with upstream.open(members[0]) as member:
                rows = csv.DictReader(io.TextIOWrapper(member, encoding="ascii", newline=""), delimiter=";")
                require((rows.fieldnames or []).count("Voltage") == 1, "voltage field missing or duplicated")
                voltage = [millivolts(row["Voltage"]) for row in islice(rows, SAMPLES)]
    require(len(voltage) == SAMPLES, "incomplete development prefix")
    raw = struct.pack(f"<{SAMPLES}i", *voltage)
    require(measurement.sha(raw) == INPUT_SHA, "typed development voltage digest differs")
    return raw, voltage.count(MISSING)


def trial(mode, binary, raw):
    encode_times, decode_times, total_times, memory = [], [], [], []
    expected = None
    for repetition in range(measurement.REPEATS + 1):
        start = perf_counter_ns()
        deadline = start + measurement.TIMEOUT_SECONDS * 10**9
        archive, encode_rss = measurement.limited_run([binary, "encode", str(mode)], raw, deadline)
        encoded = perf_counter_ns()
        restored, decode_rss = measurement.limited_run([binary, "decode"], archive, deadline)
        require(restored == raw, "native inverse differs from source")
        end = perf_counter_ns()
        require(end <= deadline, "full repetition exceeded the 30-second limit")
        if expected is None:
            expected = archive
        require(archive == expected, "archive changed between repetitions")
        if repetition:
            encode_times.append(encoded - start)
            decode_times.append(end - encoded)
            total_times.append(end - start)
            memory.append(max(encode_rss, decode_rss))

    audited = verify.audit(expected, raw, mode)
    deadline = perf_counter_ns() + measurement.TIMEOUT_SECONDS * 10**9
    produced_residual, _ = measurement.limited_run([binary, "residual", str(mode)], raw, deadline)
    require(produced_residual == verify.residuals(raw, mode), "native and independent residuals disagree")
    require(measurement.sha(produced_residual) == audited["residual_sha256"],
            "frame payload residuals differ from the native residual stream")
    expected_frames = (SAMPLES // 64) if mode & 2 else 1
    require(audited["frame_count"] == expected_frames and audited["header_bytes"] == 13,
            "unexpected frame partition or header bytes")
    require(audited["length_bytes"] == expected_frames * 2
            and audited["archive_bytes"] == 13 + expected_frames * 2 + audited["frame_bytes"],
            "independent byte accounting failed")
    return {
        **audited, "status": "verified", "combined_peak_rss_bytes": max(memory),
        "warm_repetitions": measurement.REPEATS,
        "timings": {
            "encode": measurement.timing(encode_times),
            "decode_and_check": measurement.timing(decode_times),
            "total": measurement.timing(total_times),
        },
    }, produced_residual


def check_isolation(streams):
    failures = []
    for a, b in ((0, 2), (1, 3)):
        if a in streams and b in streams and streams[a] != streams[b]:
            failures.append({"modes": [a, b], "reason": "framing changed the residual stream"})
    changes = None
    if 0 in streams and 1 in streams:
        changed = [
            index for index, (a, b) in enumerate(zip(
                struct.iter_unpack("<I", streams[0]), struct.iter_unpack("<I", streams[1]), strict=True
            )) if a != b
        ]
        if any(index == 0 or index % 64 != 0 for index in changed):
            failures.append({"modes": [0, 1], "reason": "reset affected a non-boundary residual"})
        changes = len(changed)
    return failures, changes


def contrasts(results):
    output = {}
    for name, coefficients in CONTRASTS.items():
        used = [(index, coefficient) for index, coefficient in enumerate(coefficients) if coefficient]
        if any(results.get(str(index), {}).get("status") != "verified" for index, _ in used):
            output[name] = None
        else:
            output[name] = {
                field: sum(results[str(index)][field] * coefficient for index, coefficient in used)
                for field in COSTS
            }
    return output


def score(args):
    protocol = assert_frozen(args.frozen_commit)
    raw, missing = extract(args.source)
    binary = args.binary.resolve(strict=True)
    modes = {}
    streams = {}
    failures = []
    for mode in range(4):
        try:
            result, residual = trial(mode, binary, raw)
            modes[str(mode)], streams[mode] = result, residual
        except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
            modes[str(mode)] = {"status": "failed", "reason": str(error)}
            failures.append({"modes": [mode], "reason": str(error)})
    isolation_failures, changes = check_isolation(streams)
    for failure in isolation_failures:
        for mode in failure["modes"]:
            modes[str(mode)].update(status="failed", reason=failure["reason"])
    failures.extend(isolation_failures)
    return {
        "protocol_sha256": protocol, "frozen_commit": args.frozen_commit,
        "source_zip_sha256": SOURCE_SHA, "raw_bytes": len(raw), "raw_crc_normalized_bytes": len(raw) + 4,
        "input_sha256": INPUT_SHA, "missing_voltage": missing, "source_rows": SAMPLES,
        "held_out_scored": False, "binary_sha256": measurement.file_sha(binary),
        "python": platform.python_version(), "receiver": platform.platform(),
        "rustc": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "zstandard_version": "1.5.7",
        "timing_scope": "One unscored warm-up then five repetitions including codec process startup, temporary-file transport, original-byte equality check, and monotonic wall time.",
        "memory_scope": "Maximum per invocation of child peak RSS plus the Python harness peak RSS. RSS is in bytes.",
        "changed_reset_boundary_words": changes, "modes": modes, "contrasts": contrasts(modes),
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="pinned upstream UCI ZIP")
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--binary", type=Path, default=HERE / "target/release/delta-framing")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = score(args)
    except (OSError, ValueError, ArithmeticError, KeyError, TypeError, csv.Error, zipfile.BadZipFile,
            subprocess.SubprocessError) as error:
        result = {"frozen_commit": args.frozen_commit, "modes": {},
                  "failures": [{"stage": "preflight or source", "reason": str(error)}]}
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{len(result['modes'])} cells, {len(result['failures'])} failures")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
