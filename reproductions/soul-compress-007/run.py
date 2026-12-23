#!/usr/bin/env python3
"""Measure packed DFA4 directories under the registered repeated-chunk workload."""

import argparse
import hashlib
import importlib.util
import json
from itertools import pairwise
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import struct
import subprocess
import sys
from time import perf_counter_ns
import zlib

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
FRAME_SIZES = (64, 256)
REQUEST_ROWS = 64
REQUESTS = (*range(0, 4096, REQUEST_ROWS), 1023)
SECTIONS = ("header_bytes", "index_bytes", "restart_bytes", "checksum_bytes", "payload_bytes")
RAW = b"DFA4"
PACKED = b"DFP7"
ARMS = ("raw_reread", "raw_reuse", "packed_reread", "packed_reuse")
CAP_NS = 30 * 10**9
CAP_RSS = 64 * 1024**2
MAX_ARCHIVE = 32 * 1024
PRIOR = PARENT / "soul-compress-004"
PRIOR_RECEIPT = PRIOR / "receipts/independent.json"
PACK = PARENT / "soul-compress-006/metadata.py"
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "run.py", "test_run.py", "independent.py",
    "../soul-compress-004/run.py", "../soul-compress-004/verify.py",
    "../soul-compress-004/receipts/independent.json", "../soul-compress-003/run.py",
    "../soul-compress-003/verify.py", "../soul-compress-005/independent.py",
    "../soul-compress-006/metadata.py",
    "../soul-compress-002/paid-residual/independent.py",
    "../soul-compress-002/paid-residual/experiment.py", "../soul-compress-002/run.py",
)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prior = load("compress007_prior", PRIOR / "run.py")
codec = prior.verification
development = prior.development
packing = load("compress007_packing", PACK)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assert_frozen(revision):
    require(re.fullmatch("[a-f0-9]{40}", revision), "expected full frozen commit SHA")
    for path in FROZEN:
        relative = (HERE / path).resolve().relative_to(PARENT.parent)
        subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=HERE, check=True)
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [digest, "PROTOCOL.md"], "freeze digest mismatch")
    return digest


def zero_reads():
    return dict.fromkeys(SECTIONS, 0)


def reads_with_total(reads):
    return {**reads, "total_bytes": sum(reads.values())}


class Reader:
    def __init__(self, file):
        self.file = file
        self.reads = zero_reads()
        self.payload_spans = []

    def reset(self):
        self.reads = zero_reads()
        self.payload_spans = []

    def take(self, size, section):
        if not size:
            return b""
        data = self.file.read(size)
        self.reads[section] += len(data)
        require(len(data) == size, f"short {section} read")
        return data

    def seek(self, offset):
        self.file.seek(offset)

    def read(self, size):
        offset = self.file.tell()
        data = self.take(size, "payload_bytes")
        self.payload_spans.append([offset, len(data)])
        return data


def words(reader, count, section):
    return struct.unpack(f"<{count}I", reader.take(4 * count, section))


def directory(reader, extent):
    reader.seek(0)
    magic, exponent, samples, checksum = codec.HEADER.unpack(reader.take(codec.HEADER.size, "header_bytes"))
    require(magic in (RAW, PACKED) and exponent in (6, 8) and samples <= 4096,
            "invalid archive header")
    size = 1 << exponent
    frames = (samples + size - 1) // size
    later = max(frames - 1, 0)
    if magic == PACKED and later:
        prefix = reader.take(4, "index_bytes")
        require(prefix[0] == 3 and prefix[3] <= 16, "invalid packed index mode or width")
        encoded = prefix + reader.take((later * prefix[3] + 7) // 8, "index_bytes")
        offsets = tuple(packing.restore_offsets(encoded, later, "packed"))
    else:
        offsets = words(reader, later, "index_bytes")
    restarts = words(reader, later, "restart_bytes")
    crcs = words(reader, frames, "checksum_bytes")
    base = reader.file.tell()
    if not frames:
        require(extent == base, "unexpected empty-archive payload")
        return codec.Layout(size, samples, checksum, base, (), (), (), ())
    offsets = (0, *offsets)
    lengths = tuple(right - left for left, right in pairwise((*offsets, extent - base)))
    zstd = codec.ADAPTER.BACKEND._zstd()
    for index, length in enumerate(lengths):
        rows = min(size, samples - size * index)
        require(0 < length <= zstd.ZSTD_compressBound(4 * rows), "invalid frame span")
    return codec.Layout(size, samples, checksum, base, lengths, offsets, (0, *restarts), crcs)


def repack(archive):
    magic, exponent, samples, _ = codec.HEADER.unpack_from(archive)
    require(magic == RAW and exponent in (6, 8) and samples <= 4096, "invalid input archive")
    size = 1 << exponent
    later = max((samples + size - 1) // size - 1, 0)
    after = codec.HEADER.size + later * 4
    offsets = struct.unpack_from(f"<{later}I", archive, codec.HEADER.size)
    packed = packing.offset_bytes(offsets, "packed")
    return PACKED + archive[4:codec.HEADER.size] + packed + archive[after:]


def chunk(reader, layout, start, rows):
    require(type(start) is int and type(rows) is int and 0 <= start < start + rows <= layout.samples,
            "invalid chunk range")
    end = start + rows
    first = start // layout.frame_size
    last = (end - 1) // layout.frame_size
    result = bytearray()
    decoded_rows = 0
    for index in range(first, last + 1):
        _, _, raw = codec._restore_frame(reader, layout, index)
        base = index * layout.frame_size
        result.extend(raw[4 * max(start - base, 0):4 * min(end - base, len(raw) // 4)])
        decoded_rows += len(raw) // 4
    return bytes(result), first, last, decoded_rows


def full(reader, layout):
    result = bytearray()
    for index in range(len(layout.frame_lengths)):
        previous = codec.WORD.unpack_from(result, len(result) - 4)[0] if result else 0
        require(previous == layout.predecessors[index], "full restoration restart mismatch")
        _, _, raw = codec._restore_frame(reader, layout, index)
        result.extend(raw)
    require(zlib.crc32(result) == layout.archive_crc, "full restoration CRC mismatch")
    return bytes(result)


def memory(layout):
    if layout is None:
        return {"semantic_bytes": 0, "attributed_python_bytes": 0}
    distinct = set()

    def attributed(value):
        if id(value) in distinct:
            return 0
        distinct.add(id(value))
        return sys.getsizeof(value) + (sum(map(attributed, value)) if isinstance(value, tuple) else 0)

    frames = len(layout.frame_lengths)
    encoded_entries = 2 * max(frames - 1, 0) + frames
    return {"semantic_bytes": 13 + 4 * encoded_entries + 8,
            "attributed_python_bytes": attributed(layout)}


def identity(info):
    require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_ARCHIVE, "invalid scratch regular archive")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def trial(path, expected, reuse):
    trial_start = perf_counter_ns()
    before = identity(path.stat())
    with path.open("rb", buffering=0) as file:
        require(identity(os.fstat(file.fileno())) == before, "scratch descriptor identity differs")
        reader = Reader(file)
        open_ns = perf_counter_ns() - trial_start
        start_ns = perf_counter_ns()
        retained = directory(reader, before[2]) if reuse else None
        validation_ns = perf_counter_ns() - start_ns if reuse else 0
        setup_reads = reads_with_total(reader.reads)
        retained_state = memory(retained)
        requests, timings = [], []
        for start in REQUESTS:
            reader.reset()
            timestamp = perf_counter_ns()
            layout = retained if reuse else directory(reader, before[2])
            output, first, last, rows = chunk(reader, layout, start, REQUEST_ROWS)
            timings.append(perf_counter_ns() - timestamp)
            del layout
            require(output == expected[start * 4:(start + REQUEST_ROWS) * 4], f"restored bytes differ at row {start}")
            requests.append({"start": start, "rows": REQUEST_ROWS, "first_frame": first, "last_frame": last,
                             "decoded_rows": rows, "sha256": sha(output), "payload_spans": reader.payload_spans,
                             **reads_with_total(reader.reads)})
        require(identity(os.fstat(file.fileno())) == before, "immutable scratch descriptor identity changed")
    require(identity(path.stat()) == before, "immutable scratch archive identity changed")
    totals = {key: setup_reads[key] + sum(r[key] for r in requests) for key in SECTIONS}
    return {
        "setup_reads": setup_reads, "retained": retained_state, "requests": requests,
        "totals": {**reads_with_total(totals), "decoded_rows": sum(r["decoded_rows"] for r in requests)},
        "open_ns": open_ns, "validation_ns": validation_ns, "request_ns": timings,
        "setup_ns": open_ns + validation_ns, "workload_ns": open_ns + validation_ns + sum(timings),
        "harness_ns": perf_counter_ns() - trial_start,
    }


def prefix_crossing(left, right, key, setup):
    if key == "total_bytes":
        a = left["setup_reads"]["total_bytes"]
        b = right["setup_reads"]["total_bytes"]
        increments = zip((r[key] for r in left["requests"]), (r[key] for r in right["requests"]))
    else:
        a, b = left[setup], right[setup]
        increments = zip(left[key], right[key])
    differences = []
    for value_a, value_b in increments:
        a += value_a
        b += value_b
        differences.append(a - b)
    first = next((i for i, v in enumerate(differences, 1) if v > 0), None)
    stable = next((i for i, _ in enumerate(differences, 1) if min(differences[i - 1:]) > 0), None)
    return {"first_strict": first, "strict_for_suffix": stable, "left_minus_right": differences[-1]}


def verify_archive(path, raw):
    file_identity = identity(path.stat())
    with path.open("rb", buffering=0) as file:
        require(identity(os.fstat(file.fileno())) == file_identity, "scratch descriptor identity differs")
        reader = Reader(file)
        start = perf_counter_ns()
        layout = directory(reader, file_identity[2])
        output = full(reader, layout)
        restored_ns = perf_counter_ns() - start
        require(output == raw, "full archive bytes differ from original")
        require(sum(reader.reads.values()) == file_identity[2], "full archive accounting differs")
        return {**reads_with_total(reader.reads), "archive_sha256": sha(path.read_bytes()),
                "restored_sha256": sha(output), "restored_ns": restored_ns,
                "frame_lengths": list(layout.frame_lengths)}


def benchmark(frame_size, raw, root, published):
    initial = perf_counter_ns()
    source_archive = codec.encode(raw, frame_size)
    require(sha(source_archive) == published["archive_sha256"], "DFA4 hash differs from COMPRESS-004")
    converted_at = perf_counter_ns()
    packed_archive = repack(source_archive)
    repack_ns = perf_counter_ns() - converted_at
    stem = str(frame_size)
    raw_path = root / f"{stem}.dfa4"
    packed_path = root / f"{stem}.dfp7"
    for path, archive in ((raw_path, source_archive), (packed_path, packed_archive)):
        with path.open("xb") as file:
            file.write(archive)
    full_raw = verify_archive(raw_path, raw)
    full_packed = verify_archive(packed_path, raw)
    require(full_raw["frame_lengths"] == full_packed["frame_lengths"], "payload frame extents differ")
    stable = {}
    measurements = {arm: [] for arm in ARMS}
    comparisons = {name: [] for name in ("reuse_raw", "reuse_packed", "pack_reread", "pack_reuse")}
    pairs = ((0, 1), (2, 3), (0, 2), (1, 3))
    timing_keys = ("open_ns", "validation_ns", "setup_ns", "request_ns", "workload_ns", "harness_ns")
    for repeat in range(6):
        current = {}
        for arm in ARMS if repeat % 2 == 0 else reversed(ARMS):
            path = packed_path if arm.startswith("packed") else raw_path
            result = trial(path, raw, arm.endswith("reuse"))
            detail = {k: v for k, v in result.items() if k not in timing_keys}
            require(stable.setdefault(arm, detail) == detail, "chunk results or read trace changed")
            current[arm] = result
            if repeat:
                measurements[arm].append({k: result[k] for k in timing_keys})
        if repeat:
            for name, (left, right) in zip(comparisons, pairs):
                a, b = current[ARMS[left]], current[ARMS[right]]
                comparisons[name].append(prefix_crossing(a, b, "request_ns", "setup_ns"))
    payload_and_exactness = ("start", "rows", "first_frame", "last_frame", "decoded_rows", "sha256", "payload_bytes")
    for arm, detail in stable.items():
        comparable = [{k: r[k] for k in payload_and_exactness} for r in detail["requests"]]
        require(comparable == [{k: r[k] for k in payload_and_exactness} for r in stable[ARMS[0]]["requests"]],
                f"{arm} touched frames or exactness diverged")
        detail["measurements"] = measurements[arm]
    logical = {name: prefix_crossing(stable[ARMS[a]], stable[ARMS[b]], "total_bytes", "setup_ns")
               for name, (a, b) in zip(comparisons, pairs)}
    return {"archives": {"raw": full_raw, "packed": full_packed}, "arms": stable,
            "logical_crossovers": logical, "timing_crossovers": comparisons, "repack_ns": repack_ns,
            "harness_ns": perf_counter_ns() - initial}


def rss():
    result = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return result if sys.platform == "darwin" else result * 1024


def time_cap(_signal, _frame):
    raise TimeoutError("30-second scored receiver cap exceeded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "sizes": {}, "failures": [],
              "receiver": platform.platform(), "python": platform.python_version(), "zstandard_version": "1.5.7"}
    try:
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        started = perf_counter_ns()
        signal.signal(signal.SIGALRM, time_cap)
        signal.alarm(CAP_NS // 10**9)
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not list(args.scratch.iterdir()), "expected an empty private scratch directory")
        raw, missing = development.extract(args.source)
        result.update({"input_bytes": len(raw), "input_sha256": sha(raw), "missing_voltage": missing})
        published = json.loads(PRIOR_RECEIPT.read_text())["sizes"]
        for size in FRAME_SIZES:
            try:
                result["sizes"][str(size)] = benchmark(size, raw, args.scratch, published[str(size)])
            except (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, KeyError) as exc:
                result["failures"].append({"size": size, "error": str(exc), "type": type(exc).__name__})
        result["receiver_elapsed_ns"] = perf_counter_ns() - started
        require(result["receiver_elapsed_ns"] <= CAP_NS, "scored receiver elapsed cap exceeded")
        require(rss() <= CAP_RSS, "scored receiver peak RSS cap exceeded")
    except (OSError, ValueError, ArithmeticError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        result["failures"].append({"error": str(exc), "type": type(exc).__name__})
    finally:
        signal.alarm(0)
    result["peak_rss_bytes"] = rss()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
