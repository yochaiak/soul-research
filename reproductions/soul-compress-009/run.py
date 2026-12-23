#!/usr/bin/env python3
"""Measure three retained directory representations for a byte-identical DFR8 archive."""

import argparse
import importlib.util
from itertools import accumulate
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
from time import perf_counter_ns
import zlib

import directory as directories

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "soul-compress-008"
PUBLISHED = REFERENCE / "receipts/development-macos-arm64.json"
STRATEGIES = ("expanded", "packed", "typed")
PAIRS = {"packed_vs_expanded": ("expanded", "packed"), "typed_vs_expanded": ("expanded", "typed"),
         "packed_vs_typed": ("typed", "packed")}
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "run.py", "test_run.py", "independent.py", "directory.py", "test_directory.py",
    "../soul-compress-008/run.py", "../soul-compress-008/restart.py", "../soul-compress-008/independent.py",
    "../soul-compress-008/receipts/development-macos-arm64.json",
    "../soul-compress-007/run.py", "../soul-compress-007/independent.py",
    "../soul-compress-005/independent.py", "../soul-compress-004/run.py", "../soul-compress-004/verify.py",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py", "../soul-compress-006/metadata.py",
    "../soul-compress-002/paid-residual/independent.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/run.py",
)

spec = importlib.util.spec_from_file_location("compress009_dfr8", REFERENCE / "run.py")
prior = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(REFERENCE))
try:
    spec.loader.exec_module(prior)
finally:
    sys.path.remove(str(REFERENCE))

base = prior.base
codec = prior.codec
require = base.require
sha = base.sha


def assert_frozen(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "expected full frozen commit SHA")
    for path in FROZEN:
        relative = (HERE / path).resolve().relative_to(HERE.parent.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [digest, "PROTOCOL.md"], "freeze digest mismatch")
    return digest


class SetupReader(base.Reader):
    """Capture exact paid wire bytes during the shared validation pass."""

    def __init__(self, file):
        super().__init__(file)
        self.wire = {"index_bytes": [], "restart_bytes": [], "checksum_bytes": []}

    def take(self, size, section):
        data = super().take(size, section)
        if section == "header_bytes":
            require(data[:4] == prior.CANDIDATE, "expected a DFR8 archive")
        if self.wire is not None and section in self.wire and data:
            self.wire[section].append(data)
        return data


def setup(reader, extent, strategy):
    validation_at = perf_counter_ns()
    layout = prior.directory(reader, extent)
    validated_at = perf_counter_ns()
    offsets = b"".join(reader.wire["index_bytes"])
    restarts = b"".join(reader.wire["restart_bytes"])
    checksums = b"".join(reader.wire["checksum_bytes"])
    reader.wire = None
    retained = directories.build(strategy, layout, offsets, restarts, checksums)
    converted_at = perf_counter_ns()
    return retained, validated_at - validation_at, converted_at - validated_at


def global_archive(raw, size):
    original = base.repack(codec.encode(raw, size))
    prefix, tail, words = prior.prepare_archive(original)
    return prior.make_archive(prefix, tail, prior.restart.encode("global", words))


def restore_frame(reader, directory, index, parameters):
    offset, length, predecessor, checksum = parameters
    rows = min(directory.frame_size, directory.samples - index * directory.frame_size)
    reader.seek(directory.payload_base + offset)
    projected = codec.ADAPTER._inflate(reader.read(length), rows * 4)
    sums = accumulate(word for (word,) in codec.WORD.iter_unpack(projected))
    raw = b"".join(codec.WORD.pack((predecessor + total) & codec.MASK) for total in sums)
    require(zlib.crc32(raw) == checksum, "reconstructed frame CRC mismatch")
    return raw


def restore_chunk(reader, directory, start, rows):
    require(type(start) is int and type(rows) is int and 0 <= start < start + rows <= directory.samples,
            "invalid chunk range")
    end = start + rows
    first = start // directory.frame_size
    last = (end - 1) // directory.frame_size
    output = bytearray()
    decoded_rows = 0
    for index in range(first, last + 1):
        parameters = directories.frame(directory, index)
        frame = restore_frame(reader, directory, index, parameters)
        frame_start = index * directory.frame_size
        output.extend(frame[4 * max(start - frame_start, 0):4 * min(end - frame_start, len(frame) // 4)])
        decoded_rows += len(frame) // 4
    return bytes(output), first, last, decoded_rows


def restore_full(reader, directory):
    output = bytearray()
    for index in range(directories.frame_count(directory)):
        parameters = directories.frame(directory, index)
        previous = codec.WORD.unpack_from(output, len(output) - 4)[0] if output else 0
        require(previous == parameters[2], "full restoration restart mismatch")
        output.extend(restore_frame(reader, directory, index, parameters))
    require(zlib.crc32(output) == directory.archive_crc, "full restoration CRC mismatch")
    return bytes(output)


def workload(file, info, strategy, raw, started):
    require(base.identity(os.fstat(file.fileno())) == info, "scratch descriptor identity differs")
    reader = SetupReader(file)
    open_ns = perf_counter_ns() - started
    directory, validation_ns, build_ns = setup(reader, info[2], strategy)
    setup_reads = base.reads_with_total(reader.reads)
    retained = directories.memory(directory)
    reader = base.Reader(file)
    requests, timings = [], []
    for start in base.REQUESTS:
        reader.reset()
        request_at = perf_counter_ns()
        output, first, last, rows = restore_chunk(reader, directory, start, base.REQUEST_ROWS)
        timings.append(perf_counter_ns() - request_at)
        lookups = {}
        for index in range(first, last + 1):
            for key, value in directories.lookup_work(directory, index).items():
                lookups[key] = lookups.get(key, 0) + value
        require(output == raw[start * 4:(start + base.REQUEST_ROWS) * 4], f"restored bytes at row {start} differ")
        requests.append({"start": start, "rows": base.REQUEST_ROWS, "first_frame": first, "last_frame": last,
                         "decoded_rows": rows, "sha256": sha(output), "payload_spans": reader.payload_spans,
                         "lookup": lookups, **base.reads_with_total(reader.reads)})
    totals = {key: setup_reads[key] + sum(r[key] for r in requests) for key in base.SECTIONS}
    lookup_totals = {key: sum(r["lookup"][key] for r in requests) for key in requests[0]["lookup"]}
    setup_ns = open_ns + validation_ns + build_ns
    return {
        "setup_reads": setup_reads, "retained": retained, "requests": requests,
        "totals": {**base.reads_with_total(totals), "decoded_rows": sum(r["decoded_rows"] for r in requests),
                   "lookup": lookup_totals},
        "open_ns": open_ns, "validation_ns": validation_ns, "build_ns": build_ns, "setup_ns": setup_ns,
        "request_ns": timings, "workload_ns": setup_ns + sum(timings),
    }


def trial(path, raw, strategy):
    began = perf_counter_ns()
    info = base.identity(path.stat())
    with path.open("rb", buffering=0) as file:
        result = workload(file, info, strategy, raw, began)
        require(base.identity(os.fstat(file.fileno())) == info, "immutable scratch descriptor identity changed")
    require(base.identity(path.stat()) == info, "immutable scratch archive identity changed")
    return {**result, "harness_ns": perf_counter_ns() - began}


def full_trial(path, raw, strategy):
    info = base.identity(path.stat())
    with path.open("rb", buffering=0) as file:
        require(base.identity(os.fstat(file.fileno())) == info, "scratch descriptor identity differs")
        setup_reader = SetupReader(file)
        directory, validation_ns, build_ns = setup(setup_reader, info[2], strategy)
        reader = base.Reader(file)
        began = perf_counter_ns()
        output = restore_full(reader, directory)
        restore_ns = perf_counter_ns() - began
        combined = {key: setup_reader.reads[key] + reader.reads[key] for key in base.SECTIONS}
        require(output == raw, "full archive bytes differ from source")
        require(sum(combined.values()) == info[2], "full archive accounting differs")
        require(base.identity(os.fstat(file.fileno())) == info, "immutable scratch descriptor identity changed")
    require(base.identity(path.stat()) == info, "immutable scratch archive identity changed")
    return {**base.reads_with_total(combined), "sha256": sha(output), "validation_ns": validation_ns,
            "build_ns": build_ns, "restore_ns": restore_ns, "total_ns": validation_ns + build_ns + restore_ns}


def packed_component(total, count, width, minimum_bytes):
    if not total:
        return {"tag_bytes": 0, "minimum_bytes": 0, "width_bytes": 0, "packed_bytes": 0,
                "bits_per_word": 0, "padding_bits": 0}
    paid_fields = total - minimum_bytes - 2
    require(paid_fields == (count * width + 7) // 8, "packed section extent differs from width")
    return {"tag_bytes": 1, "minimum_bytes": minimum_bytes, "width_bytes": 1, "packed_bytes": paid_fields,
            "bits_per_word": width, "padding_bits": paid_fields * 8 - count * width}


def archive_accounting(contents, archive):
    count = max(len(archive["frame_lengths"]) - 1, 0)
    offset_total = archive["index_bytes"]
    offset_start = codec.HEADER.size
    offset_width = contents[offset_start + 3] if offset_total else 0
    restart_total = archive["restart_bytes"]
    restart_start = offset_start + offset_total
    restart_width = contents[restart_start + 5] if restart_total else 0
    return {"offset": packed_component(offset_total, count, offset_width, 2),
            "restart": packed_component(restart_total, count, restart_width, 4)}


def benchmark(frame_size, raw, scratch, published):
    began = perf_counter_ns()
    contents = global_archive(raw, frame_size)
    archive_encode_ns = perf_counter_ns() - began
    require(sha(contents) == published["archive_sha256"], "global DFR8 differs from registered COMPRESS-008 SHA")
    path = prior.write_archive(scratch, f"{frame_size}-global", "dfr8", contents)
    archive = prior.verify_archive(path, raw)
    full_restores = {strategy: full_trial(path, raw, strategy) for strategy in STRATEGIES}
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
            result = trial(path, raw, strategy)
            detail = {k: v for k, v in result.items() if k not in timing_keys}
            require(stable.setdefault(strategy, detail) == detail, "receiver trace changed between repetitions")
            current[strategy] = result
            if repeat:
                measurements[strategy].append({k: result[k] for k in timing_keys})
        if repeat:
            for name, (left, right) in PAIRS.items():
                paired[name].append(base.prefix_crossing(current[left], current[right], "request_ns", "setup_ns"))
    common_totals = {key: value for key, value in stable["expanded"]["totals"].items() if key != "lookup"}
    common_requests = [{key: value for key, value in request.items() if key != "lookup"}
                       for request in stable["expanded"]["requests"]]
    for strategy, result in stable.items():
        require({key: value for key, value in result["totals"].items() if key != "lookup"} == common_totals,
                f"{strategy} total logical reads or work differ")
        require([{key: value for key, value in request.items() if key != "lookup"}
                 for request in result["requests"]] == common_requests,
                f"{strategy} exact source output, touched byte spans or decode work differ")
        result["measurements"] = measurements[strategy]
    return {"archive": {**archive, "encode_ns": archive_encode_ns, "serialized_checkpoint_bytes": 0,
                        "packed_component_accounting": archive_accounting(contents, archive)},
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
        require(not previous["failures"] and not previous["held_out_scored"], "unqualified DFR8 control receipt")
        for size in base.FRAME_SIZES:
            try:
                published = previous["sizes"][str(size)]["archives"]["global"]
                result["sizes"][str(size)] = benchmark(size, raw, args.scratch, published)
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
