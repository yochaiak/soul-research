#!/usr/bin/env python3
"""Materialize the frozen development prefix and run the native DFR8 benchmark."""

import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import perf_counter
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "soul-compress-010"
BASELINES = (PREVIOUS, HERE.parent / "soul-compress-009", HERE.parent / "soul-compress-008")
FRAME_SIZES = (64, 256)
SOURCE_SHA = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
INPUT_SHA = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
MAX_SECONDS = 30
MAX_RSS = 64 * 1024**2
MAX_ARCHIVE = 32 * 1024
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "Cargo.toml", "Cargo.lock", "src/main.rs", "src/directory.rs",
    "run.py", "independent.py",
    "../soul-compress-010/run.py", "../soul-compress-010/directory.py", "../soul-compress-010/independent.py",
    "../soul-compress-009/run.py", "../soul-compress-009/directory.py", "../soul-compress-009/independent.py",
    "../soul-compress-008/run.py", "../soul-compress-008/restart.py", "../soul-compress-008/independent.py",
    "../soul-compress-007/run.py", "../soul-compress-007/independent.py",
    "../soul-compress-006/metadata.py", "../soul-compress-005/independent.py",
    "../soul-compress-004/run.py", "../soul-compress-004/verify.py",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py",
    "../soul-compress-002/paid-residual/independent.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/run.py",
    *(f"../{path.name}/receipts/{receipt}.json" for path in BASELINES
      for receipt in ("development-macos-arm64", "independent")),
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def assert_frozen(revision):
    require(len(revision) == 40 and all(ch in "0123456789abcdef" for ch in revision),
            "expected exact protocol commit")
    for filename in FROZEN:
        path = (HERE / filename).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{path}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    checksum = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [checksum, "PROTOCOL.md"],
            "protocol digest differs from freeze")
    return checksum


def prior_encoder():
    spec = importlib.util.spec_from_file_location("compress011_encoder", PREVIOUS / "run.py")
    module = importlib.util.module_from_spec(spec)
    # COMPRESS-010 imports a sibling named directory. Keep that import local to
    # this isolated load, even when the independent evaluator has other modules.
    saved = sys.modules.pop("directory", None)
    sys.path.insert(0, str(PREVIOUS))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(PREVIOUS))
        sys.modules.pop("directory", None)
        if saved is not None:
            sys.modules["directory"] = saved
    return module


def baseline_pins():
    primary_bytes = [(folder / "receipts/development-macos-arm64.json").read_bytes()
                     for folder in BASELINES]
    receipts = list(map(json.loads, primary_bytes))
    audits = [json.loads((folder / "receipts/independent.json").read_bytes()) for folder in BASELINES]
    for data, receipt, audit in zip(primary_bytes, receipts, audits, strict=True):
        require(not receipt["held_out_scored"] and not audit["held_out_scored"]
                and not receipt["failures"] and not audit["failures"]
                and digest(data) == audit["primary_receipt_sha256"]
                and receipt["input_sha256"] == INPUT_SHA,
                "prior archive lacks development qualification")
    pins = {}
    for size in FRAME_SIZES:
        stages = [receipt["sizes"][str(size)] for receipt in receipts]
        archives = [stages[0]["archive"], stages[1]["archive"], stages[2]["archives"]["global"]]
        same = {(value["archive_sha256"], value["total_bytes"]) for value in archives}
        require(len(same) == 1, "prior DFR8 archive pins differ")
        pins[size] = next(iter(same))
    return pins


def write_private(path, contents):
    with path.open("xb") as out:
        out.write(contents)


def native_trial(binary, archive, expected, size, deadline):
    remaining = deadline - perf_counter()
    require(remaining > 0, "development receiver time budget expired")
    proc = subprocess.run([str(binary), str(archive), str(expected), str(size)], capture_output=True,
                          timeout=remaining, check=False)
    try:
        result = json.loads(proc.stdout)
    except (ValueError, UnicodeDecodeError) as exc:
        message = proc.stderr[:400].decode(errors="replace").strip()
        raise ValueError(f"native receiver exit {proc.returncode} without a JSON receipt: {message}") from exc
    require(isinstance(result, dict), "native receiver emitted a non-object receipt")
    return result, proc.returncode


def rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else 1024 * value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "sizes": {}, "failures": [],
              "wrapper_platform": platform.platform(), "wrapper_python": platform.python_version()}
    errors = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError, subprocess.SubprocessError)
    started = None
    try:
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        binary = args.binary.resolve(strict=True)
        result["binary_sha256"] = digest(binary.read_bytes())
        result["rustc"] = subprocess.check_output(["rustc", "--version"], text=True).strip()
        require(result["rustc"].split()[:2] == ["rustc", "1.97.1"], "registered native toolchain differs")
        started = perf_counter_ns()
        deadline = perf_counter() + MAX_SECONDS
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(args.scratch.iterdir()), "expected an empty scratch directory")
        encoder = prior_encoder()
        pins = baseline_pins()
        require(encoder.base.development.SOURCE_SHA == SOURCE_SHA, "extractor source pin differs")
        raw, missing = encoder.base.development.extract(args.source)
        require(len(raw) == 16384 and digest(raw) == INPUT_SHA, "typed development prefix differs")
        result.update(input_sha256=INPUT_SHA, input_bytes=len(raw), source_rows=len(raw) // 4,
                      source_zip_sha256=SOURCE_SHA, missing_voltage=missing)
        expected = args.scratch / "voltage.i32le"
        write_private(expected, raw)
        for size in FRAME_SIZES:
            try:
                archive = encoder.receiver.global_archive(raw, size)
                require(0 < len(archive) <= MAX_ARCHIVE and (digest(archive), len(archive)) == pins[size],
                        "regenerated archive differs from frozen DFR8 pin")
                path = args.scratch / f"{size}-global.dfr8"
                write_private(path, archive)
                native, exit_code = native_trial(binary, path, expected, size, deadline)
                result["sizes"][str(size)] = native
                require(exit_code == 0 and not native["failures"], f"native benchmark failed with exit {exit_code}")
                require((native["archive"]["archive_sha256"], native["archive"]["total_bytes"]) == pins[size],
                        "native archive accounting differs from frozen DFR8 pin")
                require(0 < native["peak_rss_bytes"] <= MAX_RSS, "native peak RSS outside bound")
            except errors as exc:
                result["failures"].append({"size": size, "reason": str(exc), "type": type(exc).__name__})
        result["maximum_receiver_rss_bytes"] = max(
            (report.get("peak_rss_bytes", 0) for report in result["sizes"].values()), default=0)
        require(digest(binary.read_bytes()) == result["binary_sha256"], "native binary changed during scoring")
        require(perf_counter() <= deadline, "development evaluation exceeded time budget")
    except errors as exc:
        result["failures"].append({"reason": str(exc), "type": type(exc).__name__})
    if started is not None:
        result["wrapper_elapsed_ns"] = perf_counter_ns() - started
    result["wrapper_peak_rss_bytes"] = rss()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
