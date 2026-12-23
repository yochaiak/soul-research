#!/usr/bin/env python3
"""Freeze, reproduce and measure the two directory lifetimes from research #67."""

import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import platform
import re
import subprocess
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent
ANCESTOR = HERE.parent / "soul-compress-004"
SPEC = importlib.util.spec_from_file_location("compress005_inputs", ANCESTOR / "run.py")
PRIOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PRIOR)
MEASURE = PRIOR.measurement
FROZEN_PATHS = (
    "PROTOCOL.md", "protocol.sha256", "Cargo.toml", "Cargo.lock", "src", "run.py",
    "../soul-compress-004/src", "../soul-compress-004/run.py", "../soul-compress-004/verify.py",
    "../soul-compress-004/receipts/development-macos-arm64.json",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py",
    "../soul-compress-002/run.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/paid-residual/independent.py",
)
MODES = ("reread", "reuse")
METADATA = ("header_bytes", "index_bytes", "restart_bytes", "frame_crc_bytes")
REQUEST_ROWS = PRIOR.REQUEST_ROWS
REQUESTS = PRIOR.REQUESTS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_freeze(revision):
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "expected the full frozen commit SHA")
    current = subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN_PATHS], cwd=HERE)
    require(current.returncode == 0, "evaluator, pinned baseline or protocol differs from the frozen tree")
    manifest = (HERE / "protocol.sha256").read_text().split()
    digest = MEASURE.file_sha(HERE / "PROTOCOL.md")
    require(manifest == [digest, "PROTOCOL.md"], "protocol digest changed")
    return digest


def independently_expected(archive, raw):
    result = []
    for start in REQUESTS:
        restored, trace = PRIOR.verification.chunk(archive, start, REQUEST_ROWS)
        require(restored == raw[start * 4:(start + REQUEST_ROWS) * 4], "independent chunk differs from original")
        result.append({
            "start": start, "rows": REQUEST_ROWS, "touched_frames": trace["frames_read"],
            "decoded_rows": trace["decoded_rows"], "payload_bytes": trace["payload_bytes_read"],
            "output_sha256": MEASURE.sha(restored),
        })
    return result


def verify_trace(trace, mode, archive_len, metadata, output, expected):
    require(trace["mode"] == mode and trace["archive_bytes"] == archive_len, "native archive identity differs")
    require(len(trace["requests"]) == len(expected), "native request count differs")
    require(len(output) == len(expected) * REQUEST_ROWS * 4, "native chunk length differs")
    directory = sum(metadata.values())
    setup_reads = directory if mode == "reuse" else 0
    require(trace["setup_metadata_bytes"] == setup_reads, "setup directory read size differs")
    retained = trace["retained_bytes"]
    if mode == "reread":
        require(not any(retained.values()) and trace["setup_directory_ns"] == 0,
                "reread must retain no directory or mark setup parse time")
    else:
        require(retained["serialized_directory_bytes"] == directory and retained["inline"] > 0,
                "reuse retained directory differs")
    parts = ("inline", "offset_capacity_bytes", "predecessor_capacity_bytes", "crc_capacity_bytes")
    trace["retained_total_bytes"] = sum(retained[key] for key in parts)
    trace["setup_metadata_components"] = metadata if mode == "reuse" else dict.fromkeys(METADATA, 0)
    trace["request_metadata_components"] = metadata if mode == "reread" else dict.fromkeys(METADATA, 0)
    for index, (actual, wanted) in enumerate(zip(trace["requests"], expected, strict=True)):
        chunk = output[index * REQUEST_ROWS * 4:(index + 1) * REQUEST_ROWS * 4]
        actual["output_sha256"] = MEASURE.sha(chunk)
        require(all(actual[key] == value for key, value in wanted.items()),
                f"chunk output or trace differs at request {index + 1}")
        require(actual["metadata_bytes"] == (directory if mode == "reread" else 0),
                f"metadata read size differs at request {index + 1}")


def trial(binary, mode, archive_path, trace_path, archive_len, metadata, expected):
    start = perf_counter_ns()
    deadline = start + MEASURE.TIMEOUT_SECONDS * 10**9
    output, rss = MEASURE.limited_run([binary, mode, archive_path, trace_path], b"", deadline)
    trace = json.loads(trace_path.read_text())
    verify_trace(trace, mode, archive_len, metadata, output, expected)
    end = perf_counter_ns()
    require(end <= deadline, "full harness repetition exceeded 30 seconds")
    trace["harness_ns"] = end - start
    trace["combined_peak_rss_bytes"] = rss
    trace["output_sha256"] = MEASURE.sha(output)
    return trace


def first_crossover(deltas):
    return next((i for i, count in enumerate(deltas, 1) if count < 0), None)


def stable_crossover(deltas):
    if deltas[-1] >= 0:
        return None
    return 1 + max((i for i, value in enumerate(deltas, 1) if value >= 0), default=0)


def compare(a, b):
    def prefix(row, metric):
        setup = (row["setup_open_ns"] + row["setup_directory_ns"] if metric == "time"
                 else row["setup_metadata_bytes"])
        costs = (request["restore_ns"] if metric == "time"
                 else request["payload_bytes"] + request["metadata_bytes"] for request in row["requests"])
        return list(itertools.accumulate(costs, initial=setup))[1:]

    def difference(metric):
        return [reuse - reread for reread, reuse in zip(prefix(a, metric), prefix(b, metric), strict=True)]

    require(a["output_sha256"] == b["output_sha256"], "paired output digest differs")
    logical = difference("bytes")
    native = difference("time")
    require(all(x["payload_bytes"] == y["payload_bytes"] and x["decoded_rows"] == y["decoded_rows"]
                for x, y in zip(a["requests"], b["requests"], strict=True)),
            "directory treatment changed payload reads or decoded work")
    return {
        "logical_bytes_saved": -logical[-1], "logical_break_even_request": first_crossover(logical),
        "native_reuse_minus_reread_ns": native[-1],
        "native_prefix_reuse_minus_reread_ns": native,
        "native_first_strict_crossover_request": first_crossover(native),
        "native_stable_strict_crossover_request": stable_crossover(native),
        "harness_reuse_minus_reread_ns": b["harness_ns"] - a["harness_ns"],
    }


def summarize(traces):
    return {
        "setup_open": MEASURE.timing([r["setup_open_ns"] for r in traces]),
        "setup_directory": MEASURE.timing([r["setup_directory_ns"] for r in traces]),
        "first_restore": MEASURE.timing([r["requests"][0]["restore_ns"] for r in traces]),
        "restore_workload": MEASURE.timing([sum(q["restore_ns"] for q in r["requests"]) for r in traces]),
        "native_with_setup": MEASURE.timing([
            r["setup_open_ns"] + r["setup_directory_ns"] + sum(q["restore_ns"] for q in r["requests"])
            for r in traces
        ]),
        "harness": MEASURE.timing([r["harness_ns"] for r in traces]),
        "max_combined_peak_rss_bytes": max(r["combined_peak_rss_bytes"] for r in traces),
        "retained_total_bytes": traces[0]["retained_total_bytes"],
        "setup_metadata_bytes": traces[0]["setup_metadata_bytes"],
        "request_metadata_bytes": sum(q["metadata_bytes"] for q in traces[0]["requests"]),
        "payload_bytes": sum(q["payload_bytes"] for q in traces[0]["requests"]),
        "decoded_rows": sum(q["decoded_rows"] for q in traces[0]["requests"]),
    }


def experiment(binary, archive_path, trace_path, archive, raw, audit):
    metadata = {name: audit[name] for name in METADATA}
    expected = independently_expected(archive, raw)
    tables = []
    fails = []
    for pair in range(MEASURE.REPEATS + 1):
        order = MODES if pair % 2 == 0 else MODES[::-1]
        arms = {}
        for mode in order:
            try:
                arms[mode] = trial(binary, mode, archive_path, trace_path, len(archive), metadata, expected)
            except (OSError, ValueError, TimeoutError, KeyError, subprocess.SubprocessError) as error:
                fails.append({"pair": pair, "mode": mode, "reason": str(error)})
        comparisons = None
        if len(arms) == 2:
            try:
                comparisons = compare(*(arms[mode] for mode in MODES))
            except ValueError as error:
                fails.append({"pair": pair, "stage": "paired audit", "reason": str(error)})
        tables.append({"pair": pair, "warmup": pair == 0, "order": order, "arms": arms, "comparison": comparisons})
    result = {"archive": audit, "failure_rows": fails, "pairs": tables}
    if not fails:
        measured = tables[1:]
        pairs = [table["comparison"] for table in measured]
        require(len({(p["logical_break_even_request"], p["logical_bytes_saved"]) for p in pairs}) == 1,
                "paired logical accounting changed across repetitions")
        result["summary"] = {
            **{mode: summarize([p["arms"][mode] for p in measured]) for mode in MODES},
            "logical_break_even_request": pairs[0]["logical_break_even_request"],
            "logical_bytes_saved": pairs[0]["logical_bytes_saved"],
            "native_paired_reuse_minus_reread": MEASURE.timing([p["native_reuse_minus_reread_ns"] for p in pairs]),
            "harness_paired_reuse_minus_reread": MEASURE.timing([p["harness_reuse_minus_reread_ns"] for p in pairs]),
            "native_first_strict_crossover_requests": [p["native_first_strict_crossover_request"] for p in pairs],
            "native_stable_strict_crossover_requests": [p["native_stable_strict_crossover_request"] for p in pairs],
        }
    return result


def score(args):
    import tempfile

    digest = check_freeze(args.frozen_commit)
    raw, missing = PRIOR.development.extract(args.source)
    reference = json.loads((ANCESTOR / "receipts/development-macos-arm64.json").read_text())
    require(reference["input_sha256"] == MEASURE.sha(raw), "DFA4 receipt uses a different voltage projection")
    sizes = {}
    failures = []
    with tempfile.TemporaryDirectory(prefix="compress005-") as tmp:
        scratch = Path(tmp)
        for size in (64, 256):
            try:
                archive = PRIOR.verification.encode(raw, size)
                audit = PRIOR.verification.audit(archive, raw, size)
                pinned = reference["sizes"][str(size)]
                for key in ("archive_sha256", "archive_bytes", "frame_sha256"):
                    require(audit[key] == pinned[key], f"{size}: {key} differs from registered DFA4 bytes")
                archive_path = scratch / f"{size}.dfa4"
                archive_path.write_bytes(archive)
                archive_path.chmod(0o400)
                result = experiment(args.binary.resolve(), archive_path, scratch / "trace.json", archive, raw, audit)
                sizes[str(size)] = result
                failures.extend({"size": size, **f} for f in result["failure_rows"])
            except (OSError, ValueError, TimeoutError, KeyError, subprocess.SubprocessError) as error:
                failures.append({"size": size, "stage": "archive or workload", "reason": str(error)})
    return {
        "frozen_commit": args.frozen_commit, "protocol_sha256": digest,
        "source_zip_sha256": PRIOR.development.SOURCE_SHA, "input_bytes": len(raw),
        "input_sha256": MEASURE.sha(raw), "missing_voltage": missing,
        "held_out_scored": False, "receiver": platform.platform(),
        "binary_sha256": MEASURE.file_sha(args.binary), "zstd_version": "1.5.7",
        "sizes": sizes, "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="pinned upstream UCI ZIP")
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--binary", type=Path, default=HERE / "target/release/dfa4-directory-bench")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = score(args)
    except (OSError, ValueError, TimeoutError, KeyError, subprocess.SubprocessError) as error:
        result = {"frozen_commit": args.frozen_commit, "failures": [{"stage": "preflight", "reason": str(error)}]}
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(f"COMPRESS-005 recorded {len(result.get('sizes', {}))} frame sizes and {len(result['failures'])} failures")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
