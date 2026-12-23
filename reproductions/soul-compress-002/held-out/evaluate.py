#!/usr/bin/env python3
"""Evaluate only the fixed, independently reviewed temporal voltage panels."""

import argparse
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from custody import SOURCE_SHA256, verify_review

HERE = Path(__file__).resolve().parent
PAID = HERE.parent / "paid-residual"
PANELS = ("2009-01-15", "2009-04-15", "2009-07-15", "2009-10-15")
SHARED = ("literal", "delta", "delta2", "engine", "conventional")
BASELINES = ("raw", "zstd", "delta_zstd", "delta2_zstd", "sprintz_delta", "sprintz_xff")
RAW_BYTES = 4096 * 4


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(PAID))
trial = load_module("paid_residual_experiment", PAID / "experiment.py")
independent = load_module("independent_rpr1", PAID / "independent.py")
sprintz = load_module("native_sprintz", PAID / "sprintz" / "run.py")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def write(receipt, document):
    receipt.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def runner():
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "native Linux x86-64 receiver required")
    flags = next(
        line.split(":", 1)[1].split()
        for line in Path("/proc/cpuinfo").read_text().splitlines()
        if line.startswith("flags")
    )
    require({"avx2", "bmi2"} <= set(flags), "Sprintz needs AVX2 and BMI2")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    model = next(
        line.split(":", 1)[1].strip()
        for line in Path("/proc/cpuinfo").read_text().splitlines()
        if line.startswith("model name")
    )
    return {"platform": platform.platform(), "processor": model, "cpu_affinity": [cpu]}


def qualify(binary, upstream_scratch, receipt):
    document = {"receiver": runner(), "controls": {}, "failures": []}
    try:
        document["build"] = sprintz.build(binary, None, False, upstream_scratch)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        document["failures"].append({"stage": "Sprintz build", "reason": str(error)})
        write(receipt, document)
        return False
    for name, raw in sprintz.controls():
        controls = {}
        for arm in ("delta", "xff"):
            try:
                measured, _ = sprintz.benchmark(binary, arm, raw, timed=False)
                controls[arm] = measured
            except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                controls[arm] = {"exact": False, "reason": str(error)}
                document["failures"].append({"control": name, "arm": arm, "reason": str(error)})
        document["controls"][name] = controls
    document["qualified"] = not document["failures"]
    write(receipt, document)
    return document["qualified"]


def normalized_signature(trace):
    canonical = trial.stable_trace(trace)
    blocks = canonical["blocks"]
    canonical.pop("arm")
    packed = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    proposals = Counter(proposal["outcome"] for block in blocks for proposal in block["proposals"]
                        if proposal["mode"] > 2)
    return trial.sha(packed), dict(proposals)


def shared_method(arm, raw, binary, trace_path):
    def encode(data, deadline):
        archive, rss = trial.limited_run([binary, "encode", arm, trace_path], data, deadline)
        return archive, json.loads(trace_path.read_text()), rss

    def decode(archive, deadline):
        return trial.limited_run([binary, "decode"], archive, deadline)

    measurement, (archive, _), traces = trial.measure(raw, "rpr1", encode, decode)
    equivalent = independent.verify(archive, raw, arm, trace=traces[0])
    stable = trial.stable_trace(traces[0])
    require(all(trial.stable_trace(t) == stable for t in traces), "repeated proposal traces differ")
    accounting = trial.account(stable)
    counted = accounting["wire_bytes"]
    require(equivalent["accounting"] == {
        "framing_bytes": counted["header_bytes"], "model_bytes": counted["model_bytes"],
        "residual_frame_bytes": counted["residual_frame_bytes"], "literal_bytes": counted["literal_payload_bytes"],
    }, "independent byte accounting differs")
    digest, outcomes = normalized_signature(traces[0])
    measurement.update(accounting, independent_exact=True, proposal_sha256=digest,
                       acquired_proposal_outcomes=outcomes)
    for component in ("acquisition_ns", "selection_ns"):
        measurement[component.removesuffix("_ns")] = trial.timing(
            [sum(block[component] for block in trace["blocks"]) for trace in traces])
    return measurement


def whole_method(arm, raw):
    def encode(data, deadline):
        archive, rss = trial.baseline_encode(arm, data, deadline)
        return archive, None, rss

    def decode(data, deadline):
        return trial.baseline_decode(arm, data, deadline)

    measured, _, _ = trial.measure(raw, arm, encode, decode)
    return measured


def sprintz_method(arm, raw, binary):
    measured, _ = sprintz.benchmark(binary, arm.removeprefix("sprintz_"), raw, timed=True)
    return {**measured, "status": "verified", "codec_frame_bytes": measured["native_bytes"],
            "native_bytes": measured["wire_bytes"], "normalized_sha256": measured["archive_sha256"]}


def evaluate_panel(raw, binary, sprintz_binary, trace_path, qualified):
    methods = {}
    failures = []
    for arm in SHARED + BASELINES:
        try:
            if arm in SHARED:
                measured = shared_method(arm, raw, binary, trace_path)
            elif arm.startswith("sprintz_"):
                require(qualified, "Sprintz native qualification failed")
                measured = sprintz_method(arm, raw, sprintz_binary)
            else:
                measured = whole_method(arm, raw)
            methods[arm] = measured
        except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
            reason = str(error)
            methods[arm] = {"status": "failed", "reason": reason}
            failures.append({"arm": arm, "reason": reason})
    engine, conventional = methods["engine"], methods["conventional"]
    parity = (engine["status"] == conventional["status"] == "verified"
              and engine["normalized_sha256"] == conventional["normalized_sha256"]
              and engine["proposal_sha256"] == conventional["proposal_sha256"])
    if not parity:
        failures.append({"arm": "attribution", "reason": "matched archives or proposal decisions differ or unavailable"})
    return methods, failures, parity


def aggregate(panels):
    source_bytes = RAW_BYTES * len(PANELS)
    cohort = {"required_typed_source_bytes": source_bytes, "one_percent_limit_bytes": source_bytes * 99 // 100,
              "totals": {}, "complete_evaluation": False}
    for arm in SHARED + BASELINES:
        rows = [panels[name].get("methods", {}).get(arm, {}) for name in PANELS]
        if all(row.get("status") == "verified" for row in rows):
            cohort["totals"][arm] = {key: sum(row[key] for row in rows)
                                     for key in ("native_bytes", "normalized_bytes")}
    parity = all(panels[name].get("attribution_parity", False) for name in PANELS)
    cohort["complete_evaluation"] = parity and len(cohort["totals"]) == len(SHARED + BASELINES)
    if not cohort["complete_evaluation"]:
        return cohort
    totals = {key: row["normalized_bytes"] for key, row in cohort["totals"].items()}
    best = min(BASELINES, key=lambda name: totals[name])
    selected = sum(panels[name]["methods"]["engine"]["selected_modes"].get(mode, 0)
                   for name in PANELS for mode in ("3", "4"))
    engine = totals["engine"]
    cohort.update({
        "engine_bytes": engine, "strongest_established_arm": best,
        "strongest_established_bytes": totals[best], "acquired_blocks_selected": selected,
        "engine_storage_savings": 1 - engine / source_bytes,
        "one_percent_storage_threshold_met": engine <= cohort["one_percent_limit_bytes"],
        "engine_competitive_advantage": 1 - engine / totals[best],
        "engine_advantage_by_established_arm": {arm: 1 - engine / totals[arm] for arm in BASELINES},
        "paid_acquisition_improves_fixed_ablation": selected > 0 and engine < totals["delta2"],
        "engine_bytes_vs_fixed_delta": engine - totals["delta"],
        "engine_bytes_vs_fixed_delta2": engine - totals["delta2"],
        "engine_beats_whole_stream_delta_zstd": engine < totals["delta_zstd"],
        "engine_beats_strongest_established": engine < totals[best],
        "engine_specific_advantage": 1 - engine / totals["conventional"],
    })
    return cohort


def score(args):
    receiver = runner()
    cwd = Path(os.environ["RUNNER_TEMP"]).resolve()
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REPOSITORY") == "yochaiak/soul-compress"
            and os.environ.get("GITHUB_REF") == "refs/heads/codex/research-58-held-receiver",
            "score is restricted to the named reviewed receiver")
    for path in (args.scratch, args.custody, args.receipt, args.qualification):
        require(path.resolve().is_relative_to(cwd), "inputs and receipts must remain in receiver scratch")
    approval = verify_review(os.environ.get("REVIEWED_COMMIT", ""))
    custody = json.loads(args.custody.read_text())
    qualification = json.loads(args.qualification.read_text())
    role = os.environ.get("HELD_RECEIVER_ROLE")
    require(role in {"primary", "replay"} and custody["receiver"]["role"] == role,
            "evaluation and custody receiver roles disagree")
    receiver["role"] = role
    require(all(custody.get(key) == value for key, value in approval.items()),
            "score and custody approval identities disagree")
    require(custody["pinned_source_zip_sha256"] == SOURCE_SHA256, "custody source pin differs")
    require(set(custody["panels"]) == set(PANELS), "custody receipt does not name the frozen cohort")
    version = subprocess.check_output(["zstd", "--version"], text=True).strip()
    require("v1.5.7" in version, "whole-stream baselines require Zstandard 1.5.7")
    panels = {}
    failures = []
    for name in PANELS:
        row = custody["panels"][name]
        if row["status"] != "ready":
            panels[name] = {"status": "custody_failure", "custody": row}
            failures.append({"panel": name, "stage": "custody", "reason": row.get("reason", "invalid window")})
            continue
        try:
            raw = (args.scratch / (name + ".bin")).read_bytes()
        except OSError:
            raw = None
        if raw is None or len(raw) != RAW_BYTES or row["input_bytes"] != RAW_BYTES or trial.sha(raw) != row["input_sha256"]:
            panels[name] = {"status": "fixture_mismatch", "custody": row}
            failures.append({"panel": name, "stage": "custody", "reason": "fixture bytes differ from custody receipt"})
            continue
        methods, issues, parity = evaluate_panel(
            raw, args.binary.resolve(), args.sprintz_binary.resolve(), args.scratch / "private-trace.json",
            qualification.get("qualified", False))
        failures.extend({"panel": name, **issue} for issue in issues)
        panels[name] = {"status": "verified" if not issues else "evaluation_failure",
                        "source_bytes": len(raw), "source_sha256": row["input_sha256"],
                        "attribution_parity": parity, "methods": methods}
    rust = subprocess.check_output(["rustc", "-vV"], text=True).strip()
    return {**approval, "custody_receipt_sha256": trial.file_sha(args.custody), "receiver": receiver,
            "rust_binary_sha256": trial.file_sha(args.binary), "rustc": rust, "zstd": version,
            "qualification": qualification, "panels": panels, "cohort": aggregate(panels), "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    enrollment = sub.add_parser("qualify")
    enrollment.add_argument("--binary", type=Path, required=True)
    enrollment.add_argument("--upstream-scratch", type=Path, required=True)
    enrollment.add_argument("--receipt", type=Path, required=True)
    evaluation = sub.add_parser("score")
    for arg in ("scratch", "custody", "qualification", "binary", "sprintz-binary", "receipt"):
        evaluation.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    if args.command == "qualify":
        if not qualify(args.binary, args.upstream_scratch, args.receipt):
            sys.exit(1)
        return
    try:
        result = score(args)
    except (KeyError, OSError, ValueError, subprocess.SubprocessError) as error:
        write(args.receipt, {"cohort": {"complete_evaluation": False},
                             "failures": [{"stage": "scoring preflight", "reason": str(error)}]})
        raise
    write(args.receipt, result)
    if result["failures"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
