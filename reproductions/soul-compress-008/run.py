#!/usr/bin/env python3
"""Measure paid restart-word descriptions on the frozen packed-index workload."""

import argparse
import importlib.util
import io
from itertools import pairwise
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
from time import perf_counter_ns

import restart

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent / "soul-compress-007"
REFERENCE = LEGACY / "receipts/development-macos-arm64.json"
CANDIDATE = b"DFR8"
CONTROL = "dfp7"
PYTHON = (3, 11, 13)
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "run.py", "test_run.py", "independent.py", "restart.py",
    "test_restart.py", "engine_probe/Cargo.toml", "engine_probe/Cargo.lock", "engine_probe/src/main.rs",
    "../soul-compress-006/engine_probe/src/main.rs",
    "../soul-compress-007/run.py", "../soul-compress-007/independent.py",
    "../soul-compress-007/receipts/development-macos-arm64.json",
    "../soul-compress-005/independent.py", "../soul-compress-004/run.py",
    "../soul-compress-004/verify.py", "../soul-compress-004/receipts/independent.json",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py",
    "../soul-compress-006/metadata.py", "../soul-compress-002/paid-residual/independent.py",
    "../soul-compress-002/paid-residual/experiment.py", "../soul-compress-002/run.py",
)

spec = importlib.util.spec_from_file_location("compress008_legacy", LEGACY / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

require = base.require
sha = base.sha
Reader = base.Reader
codec = base.codec


def assert_frozen(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "expected full frozen commit SHA")
    for path in FROZEN:
        relative = (HERE / path).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [digest, "PROTOCOL.md"], "freeze digest mismatch")
    return digest


def directory(reader, extent):
    reader.seek(0)
    magic, exponent, samples, checksum = codec.HEADER.unpack(reader.take(codec.HEADER.size, "header_bytes"))
    require(magic in (base.PACKED, CANDIDATE) and exponent in (6, 8) and samples <= 4096, "invalid archive header")
    size = 1 << exponent
    frames = (samples + size - 1) // size
    later = max(frames - 1, 0)
    offsets = ()
    if later:
        prefix = reader.take(4, "index_bytes")
        require(prefix[0] == 3 and prefix[3] <= 16, "invalid packed index mode or width")
        encoded = prefix + reader.take((later * prefix[3] + 7) // 8, "index_bytes")
        offsets = tuple(base.packing.restore_offsets(encoded, later, "packed"))
    if magic == CANDIDATE and later:
        restarts = restart.decode(lambda n: reader.take(n, "restart_bytes"), later)
    else:
        restarts = base.words(reader, later, "restart_bytes")
    crcs = base.words(reader, frames, "checksum_bytes")
    payload_base = reader.file.tell()
    if not frames:
        require(extent == payload_base, "unexpected empty-archive payload")
        return codec.Layout(size, samples, checksum, payload_base, (), (), (), ())
    offsets = (0, *offsets)
    lengths = tuple(right - left for left, right in pairwise((*offsets, extent - payload_base)))
    bound = codec.ADAPTER.BACKEND._zstd().ZSTD_compressBound
    for index, length in enumerate(lengths):
        rows = min(size, samples - size * index)
        require(0 < length <= bound(4 * rows), "invalid frame span")
    return codec.Layout(size, samples, checksum, payload_base, lengths, offsets, (0, *restarts), crcs)


def prepare_archive(control):
    stream = Reader(io.BytesIO(control))
    layout = directory(stream, len(control))
    start = codec.HEADER.size + stream.reads["index_bytes"]
    after = start + stream.reads["restart_bytes"]
    return control[4:start], control[after:], layout.predecessors[1:]


def make_archive(prefix, tail, section):
    _, exponent, samples, _ = codec.HEADER.unpack(CANDIDATE + prefix[:codec.HEADER.size - 4])
    return CANDIDATE + prefix + (section if samples > 1 << exponent else b"") + tail


def trial(path, raw, reuse):
    began = perf_counter_ns()
    info = base.identity(path.stat())
    with path.open("rb", buffering=0) as file:
        require(base.identity(os.fstat(file.fileno())) == info, "scratch descriptor identity differs")
        reader = Reader(file)
        open_ns = perf_counter_ns() - began
        t = perf_counter_ns()
        retained = directory(reader, info[2]) if reuse else None
        validation_ns = perf_counter_ns() - t if reuse else 0
        setup_reads = base.reads_with_total(reader.reads)
        retained_state = base.memory(retained)
        requests, timings = [], []
        for start in base.REQUESTS:
            reader.reset()
            t = perf_counter_ns()
            layout = retained if reuse else directory(reader, info[2])
            output, first, last, rows = base.chunk(reader, layout, start, base.REQUEST_ROWS)
            timings.append(perf_counter_ns() - t)
            del layout
            require(output == raw[4 * start:4 * (start + base.REQUEST_ROWS)], f"restored bytes at row {start} differ")
            requests.append({"start": start, "rows": base.REQUEST_ROWS, "first_frame": first, "last_frame": last,
                             "decoded_rows": rows, "sha256": sha(output), "payload_spans": reader.payload_spans,
                             **base.reads_with_total(reader.reads)})
        require(base.identity(os.fstat(file.fileno())) == info, "immutable scratch descriptor identity changed")
    require(base.identity(path.stat()) == info, "immutable scratch archive identity changed")
    totals = {key: setup_reads[key] + sum(r[key] for r in requests) for key in base.SECTIONS}
    return {
        "setup_reads": setup_reads, "retained": retained_state, "requests": requests,
        "totals": {**base.reads_with_total(totals), "decoded_rows": sum(r["decoded_rows"] for r in requests)},
        "open_ns": open_ns, "validation_ns": validation_ns, "request_ns": timings,
        "setup_ns": open_ns + validation_ns, "workload_ns": open_ns + validation_ns + sum(timings),
        "harness_ns": perf_counter_ns() - began,
    }


def verify_archive(path, raw):
    info = base.identity(path.stat())
    with path.open("rb", buffering=0) as file:
        require(base.identity(os.fstat(file.fileno())) == info, "scratch descriptor identity differs")
        reader = Reader(file)
        start = perf_counter_ns()
        layout = directory(reader, info[2])
        output = base.full(reader, layout)
        restored_ns = perf_counter_ns() - start
        require(output == raw, "full archive bytes differ from source")
        require(sum(reader.reads.values()) == info[2], "full archive accounting differs")
        require(base.identity(os.fstat(file.fileno())) == info, "immutable scratch descriptor identity changed")
    archive_digest = sha(path.read_bytes())
    require(base.identity(path.stat()) == info, "immutable scratch archive identity changed")
    return {**base.reads_with_total(reader.reads), "archive_sha256": archive_digest,
            "restored_sha256": sha(output), "restored_ns": restored_ns,
            "frame_lengths": list(layout.frame_lengths)}


def paired_bench(paths, raw):
    arms = {f"{name}_{mode}": (path, mode == "reuse") for name, path in paths.items()
            for mode in ("reread", "reuse")}
    order = tuple(arms)
    timing_keys = ("open_ns", "validation_ns", "setup_ns", "request_ns", "workload_ns", "harness_ns")
    stable = {}
    measurements = {arm: [] for arm in order}
    contrasts = {f"reuse_{name}": (f"{name}_reread", f"{name}_reuse") for name in paths}
    contrasts.update({f"{name}_{arm}_vs_dfp7": (f"{CONTROL}_{arm}", f"{name}_{arm}") for name in paths
                      if name != CONTROL for arm in ("reread", "reuse")})
    for candidate, reference in (("law", "global"), ("law", "block"), ("engine", "law")):
        if candidate in paths:
            contrasts.update({f"{candidate}_{arm}_vs_{reference}": (f"{reference}_{arm}", f"{candidate}_{arm}")
                              for arm in ("reread", "reuse")})
    timing = {name: [] for name in contrasts}
    for repeat in range(6):
        current = {}
        for arm in order if repeat % 2 == 0 else reversed(order):
            path, reuse = arms[arm]
            result = trial(path, raw, reuse)
            detail = {k: v for k, v in result.items() if k not in timing_keys}
            require(stable.setdefault(arm, detail) == detail, "receiver trace changed between repetitions")
            current[arm] = result
            if repeat:
                measurements[arm].append({k: result[k] for k in timing_keys})
        if repeat:
            for name, (left, right) in contrasts.items():
                timing[name].append(base.prefix_crossing(current[left], current[right], "request_ns", "setup_ns"))
    logical = {name: base.prefix_crossing(stable[left], stable[right], "total_bytes", "setup_ns")
               for name, (left, right) in contrasts.items()}
    fields = ("start", "rows", "first_frame", "last_frame", "decoded_rows", "sha256", "payload_bytes")
    reference = [[r[k] for k in fields] for r in stable[f"{CONTROL}_reread"]["requests"]]
    for arm, result in stable.items():
        require([[r[k] for k in fields] for r in result["requests"]] == reference,
                f"{arm} payload and chunk output differ from DFP7")
        result["measurements"] = measurements[arm]
    return stable, logical, timing


def write_archive(root, name, suffix, contents):
    require(len(contents) <= base.MAX_ARCHIVE, "encoded scratch archive exceeds cap")
    path = root / f"{name}.{suffix}"
    with path.open("xb") as file:
        file.write(contents)
    return path


def benchmark(frame_size, raw, root, published, engine_probe=None):
    initial = perf_counter_ns()
    control_encoded_at = perf_counter_ns()
    original = codec.encode(raw, frame_size)
    repack_at = perf_counter_ns()
    control = base.repack(original)
    completed_at = perf_counter_ns()
    control_encode_ns = completed_at - control_encoded_at
    require(sha(control) == published["archive_sha256"], "DFP7 hash differs from registered COMPRESS-007 archive")
    prefix, tail, words = prepare_archive(control)
    measured_probe = None
    if engine_probe is not None:
        probe_at = perf_counter_ns()
        measured_probe = restart.probe(engine_probe, words)
        measured_probe["elapsed_ns"] = perf_counter_ns() - probe_at
    _, raw_details = restart.encode_details("raw", words)
    models = {CONTROL: raw_details}
    paths = {CONTROL: write_archive(root, f"{frame_size}-{CONTROL}", "dfp7", control)}
    encode_times = {CONTROL: control_encode_ns}
    wire_ids = {CONTROL: None}
    modes = {"global": 0x10, "block": 0x11, "law": 0x12, "engine": 0x12}
    for name, tag in modes.items():
        if name == "engine" and measured_probe is None:
            continue
        encoded_at = perf_counter_ns()
        if name == "engine":
            section, details = restart.encode_details("law", words, measured_probe["engine"]["proposals"])
        else:
            section, details = restart.encode_details(name, words)
        contents = make_archive(prefix, tail, section)
        encode_times[name] = perf_counter_ns() - encoded_at
        require(section and section[0] == tag, f"{name} generated unexpected restart mode")
        models[name] = details
        wire_ids[name] = tag
        paths[name] = write_archive(root, f"{frame_size}-{name}", "dfr8", contents)
    if measured_probe is not None:
        matched, _ = restart.encode_details("law", words, measured_probe["conventional"]["proposals"])
        direct, _ = restart.encode_details("law", words)
        require(matched == direct, "matched bounded conventional solver differs from direct proof")
    archives = {}
    for name, path in paths.items():
        verified = verify_archive(path, raw)
        require(verified["restart_bytes"] == models[name]["bytes"], f"{name} restart ledger differs from reads")
        archives[name] = {**verified, "encode_ns": encode_times[name], "wire_id": wire_ids[name]}
    require(all(detail["frame_lengths"] == archives[CONTROL]["frame_lengths"] for detail in archives.values()),
            "payload frame extents diverged")
    require(all(detail["payload_bytes"] == archives[CONTROL]["payload_bytes"] for detail in archives.values()),
            "payload byte counts diverged")
    arms, logical, timing = paired_bench(paths, raw)
    conventional = (CONTROL, "global", "block")
    laws = tuple(name for name in ("law", "engine") if name in paths)
    rank = tuple(paths)

    def select(names):
        return min(names, key=lambda name: (archives[name]["total_bytes"], rank.index(name)))

    return {"archives": archives, "arms": arms, "restart_models": models, "engine_probe": measured_probe,
            "best_conventional": select(conventional), "best_law_enabled": select((*conventional, *laws)),
            "best_law_slot": select(laws),
            "engine_wire_matches_direct_law": ("engine" in archives and
                                                archives["engine"]["archive_sha256"] == archives["law"]["archive_sha256"]),
            "logical_crossovers": logical, "timing_crossovers": timing,
            "control_dfa4_encode_ns": repack_at - control_encoded_at, "control_repack_ns": completed_at - repack_at,
            "harness_ns": perf_counter_ns() - initial}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--engine-probe", required=True, type=Path)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "sizes": {}, "failures": [],
              "receiver": platform.platform(), "python": platform.python_version(), "zstandard_version": "1.5.7"}
    errors = (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError)
    try:
        require(sys.version_info[:3] == PYTHON and platform.python_implementation() == "CPython",
                "primary scored receiver requires CPython 3.11.13")
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        started = perf_counter_ns()
        signal.signal(signal.SIGALRM, base.time_cap)
        signal.alarm(base.CAP_NS // 10**9)
        require(args.engine_probe.is_file(), "missing frozen Engine probe executable")
        engine_probe = args.engine_probe.resolve()
        result["engine_probe_binary_sha256"] = sha(engine_probe.read_bytes())
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not list(args.scratch.iterdir()), "expected an empty private scratch directory")
        raw, missing = base.development.extract(args.source)
        result.update({"input_bytes": len(raw), "input_sha256": sha(raw), "missing_voltage": missing,
                       "source_zip_sha256": base.development.SOURCE_SHA, "source_rows": len(raw) // 4})
        previous = json.loads(REFERENCE.read_text())
        require(not previous["failures"] and not previous["held_out_scored"], "unqualified DFP7 control receipt")
        for size in base.FRAME_SIZES:
            try:
                published = previous["sizes"][str(size)]["archives"]["packed"]
                measured = benchmark(size, raw, args.scratch, published, engine_probe)
                result["sizes"][str(size)] = measured
                if not measured["engine_probe"]["matched"]:
                    result["failures"].append({"size": size, "type": "MatchedAttribution",
                                               "error": "Engine and direct proposals disagree"})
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
    child_rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    result["reaped_children_peak_rss_bytes"] = child_rss if sys.platform == "darwin" else child_rss * 1024
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
