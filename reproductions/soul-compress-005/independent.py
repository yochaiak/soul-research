#!/usr/bin/env python3
"""Independently project Voltage, verify DFA4 requests and audit paired read costs."""

import argparse
import csv
from fractions import Fraction
import hashlib
import importlib.util
import io
from itertools import accumulate, islice
import json
from pathlib import Path
import platform
import re
import resource
import statistics
import struct
import subprocess
import sys
import tempfile
from time import perf_counter_ns
import zipfile

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "soul-compress-004"
SOURCE_DIGEST = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
VOLTAGE_DIGEST = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
WINDOWS = (*range(0, 4096, 64), 1023)
SIZE_BYTES = 4
MEMORY_CAP = 64 * 1024**2


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def frozen(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact freeze commit")
    path = "reproductions/soul-compress-005/PROTOCOL.md"
    scored = (HERE / "PROTOCOL.md").read_bytes()
    protocol = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=HERE)
    require(scored == protocol, "protocol does not match freeze")
    return hashlib.sha256(protocol).hexdigest()


def derive_voltage(source):
    with source.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == SOURCE_DIGEST, "source ZIP mismatch")
        stream.seek(0)
        with zipfile.ZipFile(stream) as container:
            with container.open("household_power_consumption.txt") as data:
                lines = csv.reader(io.TextIOWrapper(data, encoding="ascii", newline=""), delimiter=";")
                header = next(lines)
                require(header.count("Voltage") == 1, "Voltage column is absent or duplicated")
                column = header.index("Voltage")
                words = []
                for row in islice(lines, 4096):
                    spelling = row[column]
                    if spelling in {"", "?"}:
                        words.append(-(2**31))
                        continue
                    millivolts = Fraction(spelling) * 1000
                    require(millivolts.denominator == 1 and -(2**31) < millivolts < 2**31,
                            "Voltage word is outside the frozen integer domain")
                    words.append(millivolts.numerator)
    require(len(words) == 4096, "development prefix incomplete")
    raw = struct.pack("<4096i", *words)
    require(hashlib.sha256(raw).hexdigest() == VOLTAGE_DIGEST, "typed Voltage digest differs")
    return raw


def codec():
    spec = importlib.util.spec_from_file_location("dfa4_independent_parent", PREVIOUS / "verify.py")
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    return oracle


def measure_rss():
    unit = 1 if platform.system() == "Darwin" else 1024
    return unit * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                   + resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


def validate_retained(info, mode, frame_count):
    pointer_bytes = struct.calcsize("P")
    inline_size = (12 * pointer_bytes + SIZE_BYTES + pointer_bytes - 1) // pointer_bytes * pointer_bytes
    expected = {
        "inline": inline_size,
        "offset_capacity_bytes": (frame_count + 1) * pointer_bytes,
        "predecessor_capacity_bytes": frame_count * SIZE_BYTES,
        "crc_capacity_bytes": frame_count * SIZE_BYTES,
    }
    expected["semantic_entries_bytes"] = sum(value for key, value in expected.items() if key != "inline")
    if mode == "reread":
        expected = dict.fromkeys(expected, 0)
    for key, value in expected.items():
        require(info[key] == value, f"unexpected {mode} retained {key}")
    return sum(expected[key] for key in ("inline", "offset_capacity_bytes",
                                         "predecessor_capacity_bytes", "crc_capacity_bytes"))


def native(binary, mode, archive_path, trace_path, expected_output, records, frame_count):
    begin = perf_counter_ns()
    process = subprocess.run([binary, mode, archive_path, trace_path], check=True, capture_output=True,
                             timeout=30)
    detail = json.loads(trace_path.read_text())
    require(process.stdout == expected_output, f"{mode} entire chunk sequence differs")
    require(detail["mode"] == mode and detail["archive_bytes"] == archive_path.stat().st_size,
            "native mode or byte count differs")
    require(len(detail["requests"]) == len(records), "native request count differs")
    require(detail["setup_metadata_bytes"] == (records[0]["metadata_bytes"] if mode == "reuse" else 0),
            "native setup metadata count differs")
    setup = detail["setup_open_ns"] + detail["setup_directory_ns"]
    require(setup >= 0 and (mode != "reread" or detail["setup_directory_ns"] == 0),
            "native setup time scope differs")
    retained = validate_retained(detail["retained_bytes"], mode, frame_count)
    semantic_times = []
    for actual, expected in zip(detail["requests"], records, strict=True):
        for field in ("start", "rows", "decoded_rows", "payload_bytes"):
            require(actual[field] == expected[field], f"{mode} request {expected['start']} {field} differs")
        touched = actual["touched_frames"]
        expected_frames = expected["touched_frames"]
        require(touched == (expected_frames if isinstance(touched, list) else len(expected_frames)),
                "native touched frame selection differs")
        require(actual["metadata_bytes"] == (expected["metadata_bytes"] if mode == "reread" else 0),
                "native per-request metadata count differs")
        require(actual["restore_ns"] >= 0, "negative runtime")
        semantic_times.append(actual["restore_ns"])
    harness_ns = perf_counter_ns() - begin
    require(measure_rss() <= MEMORY_CAP and harness_ns <= 30_000_000_000,
            "verify run exceeded memory or time cap")
    return {
        "setup_open_ns": detail["setup_open_ns"],
        "setup_directory_ns": detail["setup_directory_ns"],
        "retained_bytes": retained,
        "request_times_ns": semantic_times,
        "including_setup_ns": list(accumulate(semantic_times, initial=setup))[1:],
        "harness_ns": harness_ns,
    }


def crossover(a, b):
    """Return first strictly favorable request and sustained strictly favorable suffix."""
    delta = [reread - reuse for reread, reuse in zip(a, b, strict=True)]
    first = next((i for i, change in enumerate(delta, 1) if change > 0), None)
    last_unfavorable = max((i for i, change in enumerate(delta, 1) if change <= 0), default=0)
    sustained = last_unfavorable + 1 if last_unfavorable < len(delta) else None
    return first, sustained, delta[-1]


def run_size(raw, size, prior, binary, scratch, oracle):
    archive = oracle.encode(raw, size)
    digest = hashlib.sha256(archive).hexdigest()
    require(prior["archive_sha256"] == digest and prior["archive_bytes"] == len(archive),
            "registered independent DFA4 archive differs")
    require(oracle.decode(archive) == raw, "independent full inverse differs")
    records, output = [], bytearray()
    for start in WINDOWS:
        chunk, trace = oracle.chunk(archive, start, 64)
        require(chunk == raw[start * SIZE_BYTES:(start + 64) * SIZE_BYTES], "independent slice differs")
        output.extend(chunk)
        records.append({
            "start": trace["request_start"],
            "rows": trace["request_rows"],
            "decoded_rows": trace["decoded_rows"],
            "payload_bytes": trace["payload_bytes_read"],
            "metadata_bytes": sum(trace[field] for field in ("header_bytes_read", "index_bytes_read",
                                                             "restart_bytes_read", "frame_crc_bytes_read")),
            "touched_frames": trace["frames_read"],
        })
    metadata = records[0]["metadata_bytes"]
    require(all(row["metadata_bytes"] == metadata for row in records), "inconsistent directory width")
    payload = sum(row["payload_bytes"] for row in records)
    require(len(records) == 65 and len(output) == 65 * 256, "frozen request workload differs")
    path = scratch / f"{size}.dfa4"
    path.write_bytes(archive)
    path.chmod(0o400)
    trace = scratch / "native.json"
    traces = []
    for run in range(6):
        order = ("reread", "reuse") if run % 2 == 0 else ("reuse", "reread")
        pair = {name: native(binary, name, path, trace, bytes(output), records, 4096 // size)
                for name in order}
        if run:
            first, sustained, difference = crossover(pair["reread"]["including_setup_ns"],
                                                     pair["reuse"]["including_setup_ns"])
            traces.append({**pair, "first_strict_crossover": first, "first_sustained_crossover": sustained,
                           "reread_minus_reuse_ns": difference})
    return {
        "archive_bytes": len(archive), "archive_sha256": digest,
        "output_sha256": hashlib.sha256(output).hexdigest(), "verified_requests_per_arm": len(records),
        "serialized_directory_bytes": metadata,
        "logical_payload_bytes_per_arm": payload,
        "decoded_rows_per_arm": sum(row["decoded_rows"] for row in records),
        "frame_reads_per_arm": sum(len(row["touched_frames"]) for row in records),
        "logical_read_bytes": {
            "reread": metadata * len(records) + payload, "reuse": metadata + payload,
            "reduction": metadata * (len(records) - 1),
        },
        "first_strict_read_break_even": 2,
        "expected_native_reuse_retained_bytes": traces[0]["reuse"]["retained_bytes"],
        "median_native_reread_minus_reuse_ns": statistics.median(p["reread_minus_reuse_ns"] for p in traces),
        "independent_pairs": traces,
        "independent_expected_requests": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    protocol = frozen(args.frozen_commit)
    raw = derive_voltage(args.source)
    known = json.loads((PREVIOUS / "receipts" / "independent.json").read_text())
    require(known["input_sha256"] == VOLTAGE_DIGEST, "parent fixture receipt differs")
    oracle = codec()
    binary = args.binary.resolve(strict=True)
    result, failures = {}, []
    with tempfile.TemporaryDirectory(prefix="compress005-independent-") as temp:
        for size in (64, 256):
            try:
                result[str(size)] = run_size(raw, size, known["sizes"][str(size)], binary, Path(temp), oracle)
            except (KeyError, OSError, ValueError, subprocess.SubprocessError) as error:
                failures.append({"frame_samples": size, "reason": str(error)})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps({
        "frozen_commit": args.frozen_commit, "protocol_sha256": protocol,
        "input_sha256": VOLTAGE_DIGEST, "source_zip_sha256": SOURCE_DIGEST,
        "scored_voltage_rows": 4096, "held_out_scored": False,
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "peak_combined_rss_bytes": measure_rss(), "warmup_pairs": 1, "measured_pairs_per_size": 5,
        "results": result, "failures": failures,
    }, indent=2) + "\n")
    print(f"{len(result)} independently scored sizes, {len(failures)} failures")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
