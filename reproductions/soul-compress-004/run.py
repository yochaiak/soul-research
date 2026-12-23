#!/usr/bin/env python3
"""Run the frozen DFA4 development-voltage frame-size and chunk-restore study."""

import argparse
import csv
import importlib.util
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from time import perf_counter_ns
import zipfile

HERE = Path(__file__).resolve().parent
FRAMING = HERE.parent / "soul-compress-003"


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Load the earlier bounded Voltage projection with its own verifier on the import path.
sys.path.insert(0, str(FRAMING))
development = load_module("compress003_development", FRAMING / "run.py")
sys.path.remove(str(FRAMING))
verification = load_module("compress004_verification", HERE / "verify.py")
measurement = development.measurement

SAMPLES = development.SAMPLES
FRAME_SIZES = (64, 256, 1024, 4096)
REQUEST_ROWS = 64
REQUESTS = (*range(0, SAMPLES, REQUEST_ROWS), 1023)
PROBES = {"aligned": 1024, "crossing": 1023}
FROZEN_PATHS = (
    "PROTOCOL.md", "protocol.sha256", "Cargo.toml", "Cargo.lock", "src", "run.py", "verify.py",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py",
    "../soul-compress-003/receipts/development-macos-arm64.json",
    "../soul-compress-002/run.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/paid-residual/independent.py",
)
FAILURES = (OSError, ValueError, ArithmeticError, KeyError, TypeError, TimeoutError,
            subprocess.SubprocessError)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def assert_frozen(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected the full protocol commit SHA")
    result = subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN_PATHS], cwd=HERE)
    require(result.returncode == 0, "codec, measurement or verification differs from the frozen commit")
    protocol = measurement.file_sha(HERE / "PROTOCOL.md")
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"],
            "protocol digest changed")
    return protocol


def timed_full(size, binary, raw):
    reference = None
    times = {key: [] for key in ("encode", "decode_and_check", "total")}
    memory = []
    for repetition in range(measurement.REPEATS + 1):
        start = perf_counter_ns()
        deadline = start + measurement.TIMEOUT_SECONDS * 10**9
        archive, encode_rss = measurement.limited_run([binary, "encode", str(size)], raw, deadline)
        encoded = perf_counter_ns()
        restored, decode_rss = measurement.limited_run([binary, "decode"], archive, deadline)
        require(restored == raw, "native full inverse differs from source")
        end = perf_counter_ns()
        require(end <= deadline, "full repetition exceeded 30 seconds")
        if reference is None:
            reference = archive
        require(archive == reference, "archive changed between repetitions")
        if repetition:
            times["encode"].append(encoded - start)
            times["decode_and_check"].append(end - encoded)
            times["total"].append(end - start)
            memory.append(max(encode_rss, decode_rss))
    return reference, {
        "warm_repetitions": measurement.REPEATS,
        "timings": {name: measurement.timing(values) for name, values in times.items()},
        "combined_peak_rss_bytes": max(memory),
    }


def check_accounting(size, audit):
    count = SAMPLES // size
    expected = {"frame_count": count, "header_bytes": 13, "index_bytes": 4 * (count - 1),
                "restart_bytes": 4 * (count - 1), "frame_crc_bytes": 4 * count}
    require(audit["exact"] and audit["samples"] == SAMPLES, "independent full archive check failed")
    require(all(audit[key] == value for key, value in expected.items()), "archive accounting differs")
    parts = ("header_bytes", "index_bytes", "restart_bytes", "frame_crc_bytes", "payload_bytes")
    require(sum(audit[key] for key in parts) == audit["archive_bytes"], "complete byte sum differs")


def expected_trace(size, start, audit):
    first = start // size
    last = (start + REQUEST_ROWS - 1) // size
    frames = list(range(first, last + 1))
    return {
        "frames_read": frames, "decoded_rows": len(frames) * size,
        "payload_bytes_read": sum(audit["frame_lengths"][index] for index in frames),
        "header_bytes_read": audit["header_bytes"], "index_bytes_read": audit["index_bytes"],
        "restart_bytes_read": audit["restart_bytes"], "frame_crc_bytes_read": audit["frame_crc_bytes"],
        "request_start": start, "request_rows": REQUEST_ROWS,
    }


def independent_chunk(size, start, archive, raw, audit):
    restored, trace = verification.chunk(archive, start, REQUEST_ROWS)
    require(restored == raw[start * 4:(start + REQUEST_ROWS) * 4], "independent chunk bytes differ")
    require(trace == expected_trace(size, start, audit), "independent frame/row accounting differs")
    return restored, trace


def native_chunk(binary, path, trace_path, start, restored, expected):
    begin = perf_counter_ns()
    deadline = begin + measurement.TIMEOUT_SECONDS * 10**9
    output, rss = measurement.limited_run(
        [binary, "chunk", path, str(start), str(REQUEST_ROWS), trace_path], b"", deadline,
    )
    trace = json.loads(trace_path.read_text())
    require(output == restored, "native chunk bytes differ from source")
    require(trace == expected, "native chunk read accounting differs from independent trace")
    elapsed = perf_counter_ns() - begin
    require(elapsed <= measurement.TIMEOUT_SECONDS * 10**9, "chunk repetition exceeded 30 seconds")
    return elapsed, rss, trace


def workload_maxima(requests):
    if not requests or any(request["status"] != "verified" for request in requests):
        return None
    count_fields = ("header_bytes_read", "index_bytes_read", "restart_bytes_read", "frame_crc_bytes_read")
    return {
        "frames_read": max(len(r["frames_read"]) for r in requests),
        "decoded_rows": max(r["decoded_rows"] for r in requests),
        "payload_bytes_read": max(r["payload_bytes_read"] for r in requests),
        "metadata_bytes_read": max(sum(r[field] for field in count_fields) for r in requests),
        "logical_bytes_read": max(r["payload_bytes_read"] + sum(r[field] for field in count_fields)
                                  for r in requests),
    }


def verify_workload(size, binary, archive, raw, audit, scratch):
    path = scratch / "scored.dfa4"
    trace_path = scratch / "chunk-trace.json"
    path.write_bytes(archive)
    requests = []
    failures = []
    for start in REQUESTS:
        try:
            restored, expected = independent_chunk(size, start, archive, raw, audit)
            _, rss, trace = native_chunk(binary, path, trace_path, start, restored, expected)
            requests.append({**trace, "status": "verified", "output_sha256": measurement.sha(restored),
                             "combined_peak_rss_bytes": rss})
        except FAILURES as error:
            failure = {"stage": "chunk verification", "request_start": start, "reason": str(error)}
            failures.append(failure)
            requests.append({"request_start": start, "request_rows": REQUEST_ROWS, "status": "failed",
                             "reason": str(error)})

    probes = {}
    for name, start in PROBES.items():
        try:
            restored, expected = independent_chunk(size, start, archive, raw, audit)
            native_chunk(binary, path, trace_path, start, restored, expected)
            times, memory = [], []
            for _ in range(measurement.REPEATS):
                elapsed, rss, trace = native_chunk(binary, path, trace_path, start, restored, expected)
                times.append(elapsed)
                memory.append(rss)
            probes[name] = {**trace, "status": "verified", "timing": measurement.timing(times),
                            "combined_peak_rss_bytes": max(memory)}
        except FAILURES as error:
            failures.append({"stage": "timed chunk probe", "request_start": start, "reason": str(error)})
            probes[name] = {"status": "failed", "request_start": start, "reason": str(error)}

    aligned = [request for request in requests if request["request_start"] % REQUEST_ROWS == 0]
    completed = sum(request["status"] == "verified" for request in requests)
    return {
        "requests": requests, "timed_probes": probes, "verified_requests": completed,
        "aligned_maxima": workload_maxima(aligned),
        "crossing": workload_maxima([requests[-1]]),
        "all_request_maxima": workload_maxima(requests),
    }, failures


def evaluate(args):
    protocol = assert_frozen(args.frozen_commit)
    raw, missing = development.extract(args.source)
    binary = args.binary.resolve(strict=True)
    baseline = json.loads((FRAMING / "receipts" / "development-macos-arm64.json").read_text())
    require(baseline["input_sha256"] == measurement.sha(raw), "COMPRESS-003 receipt has a different voltage stream")
    sizes = {}
    failures = []
    with tempfile.TemporaryDirectory(prefix="compress004-index-") as directory:
        scratch = Path(directory)
        for size in FRAME_SIZES:
            size_key = str(size)
            try:
                archive, full = timed_full(size, binary, raw)
                audit = verification.audit(archive, raw, size)
                check_accounting(size, audit)
                endpoint = {64: "2", 4096: "0"}.get(size)
                context = {}
                if endpoint is not None:
                    prior = baseline["modes"][endpoint]
                    require(prior["frame_sha256"] == audit["frame_sha256"],
                            "endpoint payload frames differ from COMPRESS-003")
                    context = {
                        "compress003_endpoint_bytes": prior["archive_bytes"],
                        "complete_indexed_minus_endpoint_bytes": audit["archive_bytes"] - prior["archive_bytes"],
                        "compress003_frame_payload_match": True,
                    }
                workload, issues = verify_workload(size, binary, archive, raw, audit, scratch)
                sizes[size_key] = {**audit, **context, "full_restore": full, **workload,
                                   "status": "failed" if issues else "verified"}
                failures.extend({"frame_size": size, **issue} for issue in issues)
            except FAILURES as error:
                failures.append({"frame_size": size, "stage": "full archive or endpoint", "reason": str(error)})
                sizes[size_key] = {"status": "failed", "reason": str(error)}
    return {
        "protocol_sha256": protocol, "frozen_commit": args.frozen_commit,
        "source_zip_sha256": development.SOURCE_SHA, "input_sha256": measurement.sha(raw),
        "source_rows": SAMPLES, "input_bytes": len(raw), "missing_voltage": missing,
        "held_out_scored": False, "binary_sha256": measurement.file_sha(binary),
        "receiver": platform.platform(), "python": platform.python_version(),
        "rustc": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "zstandard_version": "1.5.7", "aligned_request_rows": REQUEST_ROWS,
        "timing_scope": "Five measured warm repetitions after one warm-up. Includes process startup, temporary-file transport and native byte comparison; chunk timing also includes loading the trace. Independent verification is untimed.",
        "memory_scope": "Maximum per invocation of child peak RSS plus harness peak RSS in bytes.",
        "read_scope": "Exact logical bytes read by the native decoder, excluding OS read-ahead.",
        "sizes": sizes, "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="pinned upstream UCI ZIP")
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--binary", type=Path, default=HERE / "target/release/indexed-delta-framing")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = evaluate(args)
    except (*FAILURES, csv.Error, zipfile.BadZipFile) as error:
        result = {"frozen_commit": args.frozen_commit, "sizes": {},
                  "failures": [{"stage": "preflight or source", "reason": str(error)}]}
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    verified = sum(row.get("verified_requests", 0) for row in result["sizes"].values())
    print(f"{len(result['sizes'])} frame sizes, {verified} exact chunk checks, {len(result['failures'])} failures")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
