#!/usr/bin/env python3
"""Run the frozen real-source COMPRESS-013 evaluation."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import signal
import subprocess
import sys
from time import perf_counter_ns
from zipfile import BadZipFile

import external_codecs as codecs
import external_engine as engine
import external_sources as sources
import external_wire as archive
import learn
import run as replay
import wire


HERE = Path(__file__).resolve().parent
FROZEN = ("EXTERNAL-PROTOCOL.md", "external-protocol.sha256", "external-sources.json", "external_sources.py",
          "external_codecs.py", "external_engine.py", "external_wire.py", "external_run.py", "external_independent.py",
          "external-engine/Cargo.toml", "external-engine/Cargo.lock", "external-engine/src/main.rs",
          "learn.py", "wire.py", "run.py", "fixtures.py", "independent.py",
          "../soul-compress-012/wire.py", "../soul-compress-012/independent.py",
          "../soul-compress-002/paid-residual/independent.py")
ENGINE_SHA = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
MAX_RSS = 128 * 1024**2
MAX_CHILD_RSS = 1024**3
ERRORS = (OSError, EOFError, ValueError, ArithmeticError, RuntimeError, TypeError,
          subprocess.SubprocessError, BadZipFile)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def assert_frozen(commit):
    wire.require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "require full frozen revision")
    for file in FROZEN:
        path = (HERE / file).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{commit}:{path}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", commit, "--", *FROZEN], check=True, cwd=HERE)
    expected = digest((HERE / "EXTERNAL-PROTOCOL.md").read_bytes())
    wire.require((HERE / "external-protocol.sha256").read_text().split() == [expected, "EXTERNAL-PROTOCOL.md"],
                 "external protocol digest differs")
    return expected


def require_receiver(engine_bin):
    wire.require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                 "expected CPython 3.11.13")
    versions = codecs.check_versions()
    binary = engine_bin.read_bytes()
    wire.require(digest(binary) == ENGINE_SHA, "incorrect released Engine bridge executable")
    return versions, {"revision": engine.ENGINE_REVISION, "sha256": ENGINE_SHA, "encoder_binary_bytes": len(binary)}


def timed_archive(source, rows, view, mode, model, destination):
    start = perf_counter_ns()
    data, encoder = archive.encode(source, rows, view, mode, model)
    encoded_at = perf_counter_ns()
    restored, ledger, decoder = archive.decode(data)
    decoded_at = perf_counter_ns()
    wire.require(restored == source, "external byte-for-byte restore differs")
    with destination.open("xb") as output:
        output.write(data)
    metrics = {"encode_ns": encoded_at - start, "decode_ns": decoded_at - encoded_at,
               "encode_child_rss_bytes": None if encoder is None else encoder.peak_rss_bytes,
               "decode_child_rss_bytes": None if decoder is None else decoder.peak_rss_bytes}
    return {"complete_bytes": len(data), "archive_sha256": digest(data), "restored_sha256": digest(restored),
            "ledger": ledger, **metrics}


def score_member(source, view, folder, engine_bin):
    begin = perf_counter_ns()
    rows = archive.rows_from(source, view)
    prefix = rows[:sources.PREFIX]
    receipt = {"prefix_sha256": digest(archive.rows_to(prefix, view)), "arms": {}, "rankings": {}, "failures": []}

    def measure(name, mode, model=None, **trial):
        result = timed_archive(source, rows, view, mode, model, folder / f"{name}.exr1")
        return {**result, **trial}

    def record(name, fn):
        try:
            receipt["arms"][name] = fn()
        except TimeoutError:
            raise
        except ERRORS as error:
            receipt["failures"].append({"arm": name, "type": type(error).__name__, "reason": str(error)})

    for name, mode in (*archive.VENDOR_IDS.items(), ("lane_delta_zstd", 9), ("fixed_split", 10), ("fixed_zero", 11)):
        if mode != 15 or view == 1:
            record(name, lambda name=name, mode=mode: measure(name, mode))

    started = perf_counter_ns()
    prepared = learn.prepare(prefix)
    receipt["preparation_ns"] = perf_counter_ns() - started
    receipt["preparation_work"] = asdict(prepared.work)

    def selected(name, *, depth=2, ranking=None, budget=None):
        started = perf_counter_ns()
        choice = learn.select(prepared, ranking=ranking, budget=budget, max_depth=depth)
        trial = replay.recorded_selection(choice, perf_counter_ns() - started, ranking, budget, depth, True)
        return measure(name, 12, choice.model, selection=trial)

    for rank in ("order0", "joint"):
        started = perf_counter_ns()
        ranking = learn.rank(prepared, method=rank)
        receipt["rankings"][rank] = {**replay.record_ranking(ranking), "ranking_ns": perf_counter_ns() - started}
        for budget in (16, 64):
            name = f"{rank}_{budget}"
            record(name, lambda name=name, budget=budget: selected(name, ranking=ranking, budget=budget))
    record("flat_exhaustive", lambda: selected("flat_exhaustive", depth=1))
    record("exhaustive", lambda: selected("exhaustive"))
    if "exhaustive" in receipt["arms"]:
        roots = receipt["arms"]["exhaustive"]["selection"]["roots"]
        model = learn.compile_pair(*roots, share=False)
        record("unshared_same_roots", lambda: measure("unshared_same_roots", 13, model, roots=roots))

    def scalar(name, backend, depth):
        began_fit = perf_counter_ns()
        choice = engine.prepare(prefix, backend, compress_frame=wire.compress_frame, engine_bin=engine_bin, max_depth=depth)
        fit_ns = perf_counter_ns() - began_fit
        wire.require((choice.trace.get("engine_child_peak_rss_bytes") or 0) <= MAX_CHILD_RSS,
                     "released Engine child RSS exceeded 1 GiB")
        return measure(name, 14, choice.model, engine_selection=choice.trace, engine_selection_ns=fit_ns)

    record("scalar_off", lambda: scalar("scalar_off", "off", 2))
    for depth in (1, 2):
        for name, backend in ((f"engine_depth{depth}", "engine"), (f"direct_depth{depth}", "conventional")):
            record(name, lambda name=name, backend=backend: scalar(name, backend, depth))
    receipt["elapsed_ns"] = perf_counter_ns() - begin
    receipt["peak_rss_bytes"] = replay.rss_bytes()
    wire.require(receipt["peak_rss_bytes"] <= MAX_RSS, "external Python receiver RSS exceeds 128 MiB")
    return receipt


def time_limit(_signal, _frame):
    raise TimeoutError("registered real-source member scoring exceeded 45 seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--engine-bin", type=Path, default=engine.ENGINE_BINARY)
    parser.add_argument("--member", choices=("beijing-air",), help="repeat only the amended physical projection")
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "synthetic_only": False, "engine_execution": True,
              "receiver": platform.platform(), "python": platform.python_version(), "member_scope": args.member,
              "members": {}, "failures": []}
    try:
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        result["codecs"], result["engine"] = require_receiver(args.engine_bin)
        args.scratch.mkdir(mode=0o700, exist_ok=True, parents=True)
        wire.require(not any(args.scratch.iterdir()), "expected empty private scratch area")
        for folder in ("sources", "archives"):
            (args.scratch / folder).mkdir(mode=0o700)
        signal.signal(signal.SIGALRM, time_limit)
        for name, spec in sources.source_plan().items():
            if args.member is not None and name != args.member:
                continue
            try:
                data, input_record = sources.acquire(spec, args.scratch / "sources" / f"{name}.source")
                folder = args.scratch / "archives" / name
                folder.mkdir(mode=0o700)
                signal.alarm(45)
                member = score_member(data, spec["view"], folder, args.engine_bin)
                result["members"][name] = {"input": input_record, **member}
                result["failures"].extend({"member": name, **failure} for failure in member["failures"])
            except ERRORS as error:
                result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
            finally:
                signal.alarm(0)
    except ERRORS as error:
        result["failures"].append({"stage": "preflight", "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = replay.rss_bytes()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(f"{len(result['members'])} real-source members, {len(result['failures'])} execution failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
