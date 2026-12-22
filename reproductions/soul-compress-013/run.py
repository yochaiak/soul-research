#!/usr/bin/env python3
"""Run the registered synthetic COMPRESS-013 interaction study after its freeze."""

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
import learn
import wire

HERE = Path(__file__).resolve().parent
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "fixtures.py", "learn.py", "test_learn.py",
    "wire.py", "test_wire.py", "run.py", "independent.py",
    "../soul-compress-012/wire.py", "../soul-compress-012/independent.py",
    "../soul-compress-002/paid-residual/independent.py",
)
WALL_SECONDS = 30
MAX_RSS = 64 * 1024**2
ERRORS = (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, subprocess.SubprocessError)
CONTROLS = ("raw_literal", "raw_zstd", "lane_delta_zstd", "lane_raw_zstd", "fixed_split")
EXHAUSTIVE = (
    ("leaf_exhaustive", 0, True),
    ("flat_exhaustive", 1, True),
    ("exhaustive", 2, True),
    ("unshared_exhaustive", 2, False),
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def assert_frozen(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision),
            "expected exact full preregistration commit")
    for filename in FROZEN:
        path = (HERE / filename).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{path}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    checksum = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [checksum, "PROTOCOL.md"],
            "protocol digest differs")
    return checksum


def rss_bytes():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def graph_record(model):
    if model is None:
        return None
    return {"nodes": tuple(tuple(node) for node in model.nodes), "root_c": model.root_c, "root_d": model.root_d}


def encode_and_check(rows, mode, destination, prefix, model=None):
    started = perf_counter_ns()
    archive = wire.encode(rows, mode, prefix_count=prefix, model=model)
    encoded_at = perf_counter_ns()
    restored = wire.decode(archive)
    restored_at = perf_counter_ns()
    require(tuple(map(tuple, restored)) == rows, "exact synthetic interaction restore differs")
    with destination.open("xb") as output:
        output.write(archive)
    return {"complete_bytes": len(archive), "mode": mode, "accounting": wire.audit(archive),
            "archive_sha256": digest(archive), "restored_sha256": digest(fixtures.typed(restored)),
            "encode_ns": encoded_at - started, "decode_ns": restored_at - encoded_at,
            "model": graph_record(model)}


def record_ranking(ranking):
    order = {"c": [asdict(root) for root in ranking.c], "d": [asdict(root) for root in ranking.d]}
    ordered_bytes = json.dumps(order, sort_keys=True, separators=(",", ":")).encode("ascii")
    return {"method": ranking.method, "max_depth": ranking.max_depth, "share": ranking.share,
            "pair_evaluations": ranking.pair_evaluations, "candidate_roots": [len(ranking.c), len(ranking.d)],
            "ordered_scores_sha256": digest(ordered_bytes),
            "shortlist_c": order["c"][:64], "shortlist_d": order["d"][:64]}


def recorded_selection(selection, elapsed, ranking, budget, max_depth, share):
    return {"roots": [selection.c_root, selection.d_root], "training_bytes": selection.total_bytes,
            "training_model_bytes": selection.model_bytes, "training_frame_bytes": selection.residual_frame_bytes,
            "node_count": selection.node_count, "max_depth": max_depth, "share": share, "budget_per_target": budget,
            "ranking": None if ranking is None else ranking.method,
            "work": asdict(selection.work), "selection_ns": elapsed}


def score_member(rows, directory, *, prefix_count=fixtures.PREFIX):
    began = perf_counter_ns()
    directory.mkdir(mode=0o700)
    prefix = rows[:prefix_count]
    receipt = {"rows": len(rows), "prefix_rows": len(prefix), "source_sha256": digest(fixtures.typed(rows)),
               "prefix_sha256": digest(fixtures.typed(prefix)), "rankings": {}, "arms": {}, "failures": []}

    def record(name, action):
        try:
            receipt["arms"][name] = action()
        except TimeoutError:
            raise
        except ERRORS as exc:
            receipt["failures"].append({"arm": name, "type": type(exc).__name__, "reason": str(exc)})

    def control(name):
        prefix_size = prefix_count if name == "fixed_split" else 0
        return encode_and_check(rows, name, directory / f"{name}.pir1", prefix_size)

    for name in CONTROLS:
        record(name, lambda name=name: control(name))

    started = perf_counter_ns()
    prepared = learn.prepare(prefix)
    receipt["preparation_ns"] = perf_counter_ns() - started
    receipt["preparation_work"] = asdict(prepared.work)

    def selected(name, *, rank=None, cap=None, max_depth=2, share=True):
        selected_at = perf_counter_ns()
        selection = learn.select(prepared, ranking=rank, budget=cap, max_depth=max_depth, share=share)
        selection_time = perf_counter_ns() - selected_at
        mode = "model_split" if share else "unshared_split"
        encoded = encode_and_check(rows, mode, directory / f"{name}.pir1", prefix_count, selection.model)
        require(wire.model_cost(selection.model, shared=share) == selection.model_bytes,
                "archive graph and paid training description differ")
        encoded["selection"] = recorded_selection(selection, selection_time, rank, cap, max_depth, share)
        return encoded

    for method in ("order0", "joint"):
        started = perf_counter_ns()
        ranking = learn.rank(prepared, method=method)
        elapsed = perf_counter_ns() - started
        receipt["rankings"][method] = {**record_ranking(ranking), "ranking_ns": elapsed}
        for cap in (16, 64):
            name = f"{method}_{cap}"
            record(name, lambda name=name, ranking=ranking, cap=cap: selected(name, rank=ranking, cap=cap))
    for name, max_depth, share in EXHAUSTIVE:
        record(name, lambda name=name, max_depth=max_depth, share=share:
               selected(name, max_depth=max_depth, share=share))

    def same_roots():
        winner = receipt["arms"]["exhaustive"]["selection"]
        c_root, d_root = winner["roots"]
        model = learn.compile_pair(c_root, d_root, share=False)
        result = encode_and_check(rows, "unshared_split", directory / "unshared_same_roots.pir1", prefix_count, model)
        result["shared_selection_source"] = "exhaustive"
        result["roots"] = [c_root, d_root]
        return result

    if "exhaustive" in receipt["arms"]:
        record("unshared_same_roots", same_roots)
    receipt["member_elapsed_ns"] = perf_counter_ns() - began
    receipt["peak_rss_bytes"] = rss_bytes()
    if receipt["member_elapsed_ns"] > WALL_SECONDS * 10**9 or receipt["peak_rss_bytes"] > MAX_RSS:
        receipt["failures"].append({"reason": "registered member resource cap exceeded"})
    return receipt


def stop_timeout(_signum, _frame):
    raise TimeoutError("30-second registered synthetic member cap exceeded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "synthetic_only": True, "engine_execution": False,
              "python": platform.python_version(), "receiver": platform.platform(), "zstandard": "1.5.7",
              "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "expected CPython 3.11.13")
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(args.scratch.iterdir()), "expected an empty private scratch directory")
        signal.signal(signal.SIGALRM, stop_timeout)
        for name, rows in fixtures.members():
            signal.alarm(WALL_SECONDS)
            try:
                member = score_member(rows, args.scratch / name)
                result["members"][name] = member
                result["failures"].extend({"member": name, **failure} for failure in member["failures"])
            except ERRORS as exc:
                result["failures"].append({"member": name, "type": type(exc).__name__, "reason": str(exc)})
            finally:
                signal.alarm(0)
        require(len(result["members"]) == 12, "incomplete registered synthetic cohort")
    except ERRORS as exc:
        result["failures"].append({"type": type(exc).__name__, "reason": str(exc)})
    result["peak_rss_bytes"] = rss_bytes()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
