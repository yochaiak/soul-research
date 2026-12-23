#!/usr/bin/env python3
"""Score the registered synthetic COMPRESS-012 cohort after a signed freeze."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
from time import perf_counter_ns

import fixtures
import predictive
import wire

HERE = Path(__file__).resolve().parent
MAX_SECONDS = 30
MAX_RSS = 64 * 1024**2
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "fixtures.py", "predictive.py", "test_predictive.py",
    "wire.py", "test_wire.py", "run.py", "independent.py",
    "../soul-compress-002/paid-residual/independent.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/run.py",
)
SEARCH_ARMS = (
    ("conditional16", "conditional", 16),
    ("order0_16", "order0", 16),
    ("conditional64", "conditional", 64),
    ("order0_64", "order0", 64),
    ("exhaustive", None, 152),
)
WIRE_CONTROLS = ("fixed_split", "delta_zstd", "raw_zstd", "raw_literal")
ERRORS = (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, subprocess.SubprocessError)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return sha256(data).hexdigest()


def assert_frozen(revision):
    require(len(revision) == 40 and all(ch in "0123456789abcdef" for ch in revision),
            "expected exact full preregistration commit")
    for filename in FROZEN:
        path = (HERE / filename).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{path}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    checksum = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [checksum, "PROTOCOL.md"],
            "protocol digest differs from committed pin")
    return checksum


def model_summary(model):
    return None if model is None else asdict(model)


def encode_and_check(samples, mode, archive_path, model=None):
    prefix_count = fixtures.PREFIX if mode in ("model_split", "fixed_split") else 0
    began = perf_counter_ns()
    archive = wire.encode(samples, mode, prefix_count=prefix_count, model=model)
    encoded = perf_counter_ns()
    decoded = wire.decode(archive)
    restored = perf_counter_ns()
    require(tuple(decoded) == samples, "exact synthetic archive restore differs")
    with archive_path.open("xb") as output:
        output.write(archive)
    return {
        "status": "exact",
        "mode": mode,
        "complete_bytes": len(archive),
        "accounting": wire.audit(archive),
        "archive_sha256": sha(archive),
        "restored_sha256": sha(fixtures.typed(decoded)),
        "encode_ns": encoded - began,
        "decode_ns": restored - encoded,
        "model": model_summary(model),
    }


def training_cost(prefix, model):
    cost = wire.training_cost(prefix, model)
    require(type(cost) is int and cost >= wire.model_cost(model), "invalid complete prefix selection cost")
    return cost


def search_prefix(prefix, method, budget):
    began = perf_counter_ns()
    batch = predictive.fit_candidates(prefix)
    fitted = perf_counter_ns()
    require(batch.candidate_count == 152 and len(batch.models) + len(batch.refusals) == 152,
            "registered candidate ledger differs")
    rank_work = None
    ranked_entries = None
    if method is None:
        ordered = batch.models
    else:
        ranked_entries, work = predictive.rank(prefix, batch.models, method=method, model_cost=wire.model_cost)
        ordered = tuple(entry.model for entry in ranked_entries)
        rank_work = asdict(work)
    ranked = perf_counter_ns()
    trials = [(training_cost(prefix, model), model) for model in ordered[:budget]]
    selected = perf_counter_ns()
    require(len(trials) == min(budget, len(batch.models)) and trials, "registered exact trial budget differs")
    complete, winner = min(trials, key=lambda pair: (pair[0], len(pair[1].increments), pair[1].partition))
    record = {
        "ordering": method or "canonical_exhaustive",
        "budget": budget,
        "grammatical_candidates": batch.candidate_count,
        "prefix_samples": batch.prefix_samples,
        "pooled_observations": batch.pooled_observations,
        "eligible": len(batch.models),
        "support_refusals": [asdict(refusal) for refusal in batch.refusals],
        "rank_work": rank_work,
        "ordered_partitions_sha256": sha(bytes(label for model in ordered for label in model.partition)),
        "trials": [
            {"partition": model.partition, "training_bytes": cost}
            for cost, model in trials
        ],
        "training_bytes": complete,
        "fit_ns": fitted - began,
        "rank_ns": ranked - fitted,
        "selection_ns": selected - ranked,
    }
    if ranked_entries is not None:
        record["proxy_trials"] = [
            {"partition": entry.model.partition, "score_units": entry.score_units,
             "residual_units": entry.residual_units, "metadata_bytes": entry.metadata_bytes,
             "residual_byte_count": entry.residual_byte_count}
            for entry in ranked_entries[:budget]
        ]
    return winner, record


def fixed_prefix(prefix, partition):
    began = perf_counter_ns()
    outcome = predictive.fit_candidate(prefix, partition)
    elapsed = perf_counter_ns() - began
    if isinstance(outcome, predictive.FitRefusal):
        return None, {"status": "refused", "reason": "minimum-prefix-support",
                      "candidate": asdict(outcome), "fit_ns": elapsed}
    return outcome, {"training_bytes": training_cost(prefix, outcome), "fit_ns": elapsed}


def rss_bytes():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def score_member(samples, directory):
    started = perf_counter_ns()
    directory.mkdir(mode=0o700)
    prefix = samples[:fixtures.PREFIX]
    result = {"source_sha256": sha(fixtures.typed(samples)), "prefix_sha256": sha(fixtures.typed(prefix)),
              "samples": len(samples), "prefix_samples": len(prefix), "arms": {}, "failures": []}

    def record(name, action):
        try:
            result["arms"][name] = action()
        except TimeoutError:
            raise
        except ERRORS as exc:
            result["failures"].append({"arm": name, "type": type(exc).__name__, "reason": str(exc)})

    def learned(method, budget, path):
        model, search = search_prefix(prefix, method, budget)
        return {**encode_and_check(samples, "model_split", path, model=model), "search": search}

    def fixed(partition, path):
        model, details = fixed_prefix(prefix, partition)
        if model is None:
            return details
        return {**encode_and_check(samples, "model_split", path, model=model), "search": details}

    for control in WIRE_CONTROLS:
        record(control, lambda control=control: encode_and_check(samples, control, directory / f"{control}.psd1"))
    for name, partition in (("single_state", predictive.SINGLE), ("last_sign", predictive.LAST_SIGN),
                            ("full_history", predictive.FULL_HISTORY)):
        record(name, lambda partition=partition, name=name: fixed(partition, directory / f"{name}.psd1"))
    for name, method, budget in SEARCH_ARMS:
        record(name, lambda name=name, method=method, budget=budget:
               learned(method, budget, directory / f"{name}.psd1"))

    result["elapsed_ns"] = perf_counter_ns() - started
    result["peak_rss_bytes"] = rss_bytes()
    if result["peak_rss_bytes"] > MAX_RSS:
        result["failures"].append({"reason": "receiver RSS exceeds 64 MiB"})
    if result["elapsed_ns"] > MAX_SECONDS * 10**9:
        result["failures"].append({"reason": "member exceeds 30 seconds"})
    return result


def exhausted(_signum, _frame):
    raise TimeoutError("registered member time budget exhausted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    result = {
        "frozen_commit": args.frozen_commit, "synthetic_only": True, "engine_execution": False,
        "receiver": platform.platform(), "python": platform.python_version(), "zstandard": "1.5.7",
        "members": {}, "failures": [],
    }
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "expected the registered CPython 3.11.13 receiver")
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(args.scratch.iterdir()), "expected an empty private scratch directory")
        grammar_started = perf_counter_ns()
        require(len(predictive.partitions()) == 152, "registered structural grammar differs")
        result["grammar_prepare_ns"] = perf_counter_ns() - grammar_started
        signal.signal(signal.SIGALRM, exhausted)
        for name, samples in fixtures.members():
            signal.alarm(MAX_SECONDS)
            try:
                outcome = score_member(samples, args.scratch / name)
                result["members"][name] = outcome
                result["failures"].extend({"member": name, **failure} for failure in outcome["failures"])
            except ERRORS as exc:
                result["failures"].append({"member": name, "type": type(exc).__name__, "reason": str(exc)})
            finally:
                signal.alarm(0)
        require(len(result["members"]) == 16, "incomplete registered cohort")
    except ERRORS as exc:
        result["failures"].append({"type": type(exc).__name__, "reason": str(exc)})
    result["peak_rss_bytes"] = rss_bytes()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("w") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
