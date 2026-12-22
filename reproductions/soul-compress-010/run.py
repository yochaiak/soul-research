#!/usr/bin/env python3
"""Compare adaptive narrow, wide typed and packed DFR8 directory state."""

import argparse
import importlib.util
import json
from pathlib import Path
import platform
import signal
import subprocess
import sys
from time import perf_counter_ns

import directory as directories

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "soul-compress-009"
PUBLISHED = REFERENCE / "receipts/development-macos-arm64.json"
STRATEGIES = ("typed", "packed", "adaptive")
PAIRS = {"packed_vs_typed": ("typed", "packed"), "adaptive_vs_typed": ("typed", "adaptive"),
         "adaptive_vs_packed": ("packed", "adaptive")}
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "run.py", "test_run.py", "independent.py", "directory.py", "test_directory.py",
    "../soul-compress-009/run.py", "../soul-compress-009/directory.py", "../soul-compress-009/independent.py",
    "../soul-compress-009/receipts/development-macos-arm64.json",
    "../soul-compress-009/receipts/independent.json",
    "../soul-compress-008/run.py", "../soul-compress-008/restart.py", "../soul-compress-008/independent.py",
    "../soul-compress-008/receipts/development-macos-arm64.json",
    "../soul-compress-007/run.py", "../soul-compress-007/independent.py",
    "../soul-compress-005/independent.py", "../soul-compress-004/run.py", "../soul-compress-004/verify.py",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py", "../soul-compress-006/metadata.py",
    "../soul-compress-002/paid-residual/independent.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/run.py",
)

# Load a private instance of the predecessor receiver. Its directory import is
# the C010 module above, which delegates existing typed and packed operations.
spec = importlib.util.spec_from_file_location("compress010_receiver", REFERENCE / "run.py")
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)
if receiver.directories is not directories:
    raise RuntimeError("receiver did not load the registered COMPRESS-010 directory module")

base = receiver.base
prior = receiver.prior
require = receiver.require
sha = receiver.sha


def assert_frozen(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "expected full frozen commit SHA")
    for path in FROZEN:
        relative = (HERE / path).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [digest, "PROTOCOL.md"], "freeze digest mismatch")
    return digest


def benchmark(frame_size, raw, scratch, published, old_arms=None):
    began = perf_counter_ns()
    contents = receiver.global_archive(raw, frame_size)
    archive_encode_ns = perf_counter_ns() - began
    require(sha(contents) == published["archive_sha256"], "global DFR8 differs from registered archive SHA")
    path = prior.write_archive(scratch, f"{frame_size}-global", "dfr8", contents)
    archive = prior.verify_archive(path, raw)
    full_restores = {strategy: receiver.full_trial(path, raw, strategy) for strategy in STRATEGIES}
    for item in full_restores.values():
        require(all(item[key] == archive[key] for key in (*base.SECTIONS, "total_bytes")),
                "full strategy archive reads or accounting differ")
    stable = {}
    measurements = {strategy: [] for strategy in STRATEGIES}
    paired = {name: [] for name in PAIRS}
    timing_keys = ("open_ns", "validation_ns", "build_ns", "setup_ns", "request_ns", "workload_ns", "harness_ns")
    for repeat in range(6):
        current = {}
        for strategy in STRATEGIES if repeat % 2 == 0 else reversed(STRATEGIES):
            result = receiver.trial(path, raw, strategy)
            detail = {k: v for k, v in result.items() if k not in timing_keys}
            require(stable.setdefault(strategy, detail) == detail, "receiver trace changed between repetitions")
            current[strategy] = result
            if repeat:
                measurements[strategy].append({k: result[k] for k in timing_keys})
        if repeat:
            for name, (left, right) in PAIRS.items():
                paired[name].append(base.prefix_crossing(current[left], current[right], "request_ns", "setup_ns"))
    if old_arms is not None:
        for strategy in ("typed", "packed"):
            require(all(old_arms[strategy][key] == stable[strategy][key]
                        for key in ("setup_reads", "retained", "requests", "totals")),
                    f"{strategy} trace differs from registered COMPRESS-009 control")

    def without_lookup(record):
        return {key: value for key, value in record.items() if key != "lookup"}

    common_totals = without_lookup(stable["typed"]["totals"])
    common_requests = list(map(without_lookup, stable["typed"]["requests"]))
    for strategy, result in stable.items():
        require(without_lookup(result["totals"]) == common_totals, f"{strategy} total logical reads or work differ")
        require(list(map(without_lookup, result["requests"])) == common_requests,
                f"{strategy} exact source output, touched byte spans or decode work differ")
        result["measurements"] = measurements[strategy]
    return {"archive": {**archive, "encode_ns": archive_encode_ns, "serialized_checkpoint_bytes": 0,
                        "packed_component_accounting": receiver.archive_accounting(contents, archive)},
            "full_restores": full_restores, "arms": stable, "timing_crossovers": paired,
            "logical_crossovers": {name: base.prefix_crossing(stable[left], stable[right], "total_bytes", "setup_ns")
                                   for name, (left, right) in PAIRS.items()},
            "harness_ns": perf_counter_ns() - began}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "sizes": {}, "failures": [],
              "receiver": platform.platform(), "python": platform.python_version(), "zstandard_version": "1.5.7"}
    errors = (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError)
    try:
        require(sys.version_info[:3] == prior.PYTHON and platform.python_implementation() == "CPython",
                "primary scored receiver requires CPython 3.11.13")
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        started = perf_counter_ns()
        signal.signal(signal.SIGALRM, base.time_cap)
        signal.alarm(base.CAP_NS // 10**9)
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not list(args.scratch.iterdir()), "expected an empty private scratch directory")
        raw, missing = base.development.extract(args.source)
        result.update({"input_bytes": len(raw), "input_sha256": sha(raw), "missing_voltage": missing,
                       "source_zip_sha256": base.development.SOURCE_SHA, "source_rows": len(raw) // 4})
        previous = json.loads(PUBLISHED.read_text())
        original = json.loads(receiver.PUBLISHED.read_text())
        for registered in (previous, original):
            require(not registered["failures"] and not registered["held_out_scored"]
                    and registered["input_sha256"] == result["input_sha256"], "unqualified DFR8 control receipt")
        for size in base.FRAME_SIZES:
            try:
                context = previous["sizes"][str(size)]
                published = context["archive"]
                require(published["archive_sha256"] == original["sizes"][str(size)]["archives"]["global"]["archive_sha256"],
                        "COMPRESS-009 and COMPRESS-008 archive pins differ")
                result["sizes"][str(size)] = benchmark(size, raw, args.scratch, published, context["arms"])
            except errors as exc:
                result["failures"].append({"size": size, "error": str(exc), "type": type(exc).__name__})
        result["receiver_elapsed_ns"] = perf_counter_ns() - started
        require(result["receiver_elapsed_ns"] <= base.CAP_NS, "scored receiver elapsed cap exceeded")
        require(base.rss() <= base.CAP_RSS, "scored receiver peak RSS cap exceeded")
    except errors as exc:
        result["failures"].append({"error": str(exc), "type": type(exc).__name__})
    finally:
        signal.alarm(0)
    result["peak_rss_bytes"] = base.rss()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
