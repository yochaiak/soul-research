#!/usr/bin/env python3
"""Independently measure DFR8 retained directory work, bytes and exact direct seeks."""

import argparse
import hashlib
import importlib.util
import io
from itertools import accumulate
import json
from pathlib import Path
import platform
import re
import resource
import statistics
import struct
import subprocess
import sys
from typing import NamedTuple
import zlib


HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "soul-compress-008"
FRAME_SIZES = (64, 256)
REQUESTS = tuple(range(0, 4096, 64)) + (1023,)
CPYTHON = "3.11.13"
WORK_CAP_NS = 30 * 10**9
RSS_CAP = 64 * 1024**2
VARIANTS = ("expanded", "typed", "packed")
COUNTERS = ("offset_words", "length_words", "checkpoint_words", "prefix_gap_fields", "end_gap_fields",
            "restart_words", "restart_fields", "checksum_words", "payload_extent_fields")
READ_FIELDS = ("header_bytes", "index_bytes", "restart_bytes", "checksum_bytes", "payload_bytes")
STRIDE = 8


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C008 = load("compress009_previous_independent", PRIOR / "independent.py")
C007 = C008.C007
DFA = C008.DFA4
SOURCE = C008.SOURCE
ensure = C008.ensure
sha = C008.sha


def frozen(revision):
    ensure(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact frozen revision")
    for path in (HERE / "PROTOCOL.md", HERE / "independent.py", PRIOR / "independent.py",
                 PRIOR / "receipts" / "independent.json", HERE.parent / "soul-compress-007" / "independent.py",
                 HERE.parent / "soul-compress-005" / "independent.py"):
        relative = path.relative_to(HERE.parent.parent)
        source = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=HERE)
        ensure(source == path.read_bytes(), f"{relative} differs from frozen commit")
    code = load("compress009_primary", HERE / "run.py")
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    ensure(code.assert_frozen(revision) == digest, "primary protocol pin differs")
    return digest, code


class Position(NamedTuple):
    offset: int
    length: int
    predecessor: int
    checksum: int
    rows: int


def count(**values):
    return {**dict.fromkeys(COUNTERS, 0), **{key: int(quantity) for key, quantity in values.items()}}


def number_at(blob, index):
    return int.from_bytes(blob[4 * index:4 * (index + 1)], "little")


def packed_at(blob, index, prefix):
    if prefix == "offset":
        lowest = int.from_bytes(blob[1:3], "little")
        width = blob[3]
        header_bytes = 4
    else:
        lowest = int.from_bytes(blob[1:5], "little")
        width = blob[5]
        header_bytes = 6
    ordinal = index * width
    body_start = header_bytes + ordinal // 8
    body_end = header_bytes + (ordinal + width + 7) // 8
    field = int.from_bytes(blob[body_start:body_end], "little")
    return lowest + ((field >> (ordinal % 8)) & ((1 << width) - 1))


class Oracle:
    def __init__(self, parsed, mode):
        layout = parsed.layout
        self.mode = mode
        self.size = layout.frame_size
        self.samples = layout.samples
        self.original_crc = layout.archive_crc
        self.base = layout.payload_base
        self.frames = len(layout.frame_lengths)
        self.extent = sum(layout.frame_lengths)
        if mode == "expanded":
            self.expanded_state = layout
        elif mode == "typed":
            self.offset_words = C008.word_bytes(layout.frame_offsets[1:])
            self.restart_words = C008.word_bytes(layout.predecessors[1:])
            self.crc_words = C008.word_bytes(layout.frame_crcs)
        elif mode == "packed":
            self.offset_wire = parsed.index_wire
            self.restart_wire = parsed.restart_wire
            self.crc_words = C008.word_bytes(layout.frame_crcs)
            ensure(not self.frames or self.frames == 1 or (self.offset_wire[0], self.restart_wire[0]) == (3, 0x10),
                   "packed variant must keep exact wire encodings from the archive")
            if self.frames > 1:
                deltas = (packed_at(self.offset_wire, i, "offset") for i in range(self.frames - 1))
                prefix = tuple(accumulate(deltas))
                ensure(prefix == layout.frame_offsets[1:], "independently selected packed offset fields differ")
                self.checkpoints = C008.word_bytes(prefix[i - 1] for i in range(STRIDE, self.frames, STRIDE))
            else:
                self.checkpoints = b""
        else:
            raise ValueError("unknown independent lookup variant")

    def fetch(self, frame):
        ensure(0 <= frame < self.frames, "frame index outside directory")
        first = frame == 0
        final = frame == self.frames - 1
        rows = min(self.size, self.samples - self.size * frame)
        if self.mode == "expanded":
            saved = self.expanded_state
            return Position(saved.frame_offsets[frame], saved.frame_lengths[frame], saved.predecessors[frame],
                            saved.frame_crcs[frame], rows), count(offset_words=1, length_words=1, restart_words=1, checksum_words=1)
        if self.mode == "typed":
            offset = 0 if first else number_at(self.offset_words, frame - 1)
            end = self.extent if final else number_at(self.offset_words, frame)
            restart = 0 if first else number_at(self.restart_words, frame - 1)
            charged = count(offset_words=int(not first) + int(not final), restart_words=not first,
                            checksum_words=1, payload_extent_fields=final)
        else:
            checkpoint, prefix_fields = divmod(frame, STRIDE)
            origin = number_at(self.checkpoints, checkpoint - 1) if checkpoint else 0
            offset = origin + sum(packed_at(self.offset_wire, gap, "offset") for gap in range(STRIDE * checkpoint, frame))
            end = self.extent if final else offset + packed_at(self.offset_wire, frame, "offset")
            restart = 0 if first else packed_at(self.restart_wire, frame - 1, "restart")
            charged = count(checkpoint_words=bool(checkpoint), prefix_gap_fields=prefix_fields, end_gap_fields=not final,
                            restart_fields=not first, checksum_words=1, payload_extent_fields=final)
        return Position(offset, end - offset, restart, number_at(self.crc_words, frame), rows), charged

    def semantic(self):
        return sum(self.content_bytes().values())

    def content_bytes(self):
        if self.mode == "expanded":
            return {"fixed_metadata_bytes": 16, "offset_bytes": 4 * self.frames, "length_bytes": 4 * self.frames,
                    "restart_bytes": 4 * self.frames, "checksum_bytes": 4 * self.frames, "checkpoint_bytes": 0}
        if self.mode == "typed":
            return {"fixed_metadata_bytes": 20, "offset_bytes": len(self.offset_words), "length_bytes": 0,
                    "restart_bytes": len(self.restart_words), "checksum_bytes": len(self.crc_words), "checkpoint_bytes": 0}
        return {"fixed_metadata_bytes": 20, "offset_bytes": len(self.offset_wire), "length_bytes": 0,
                "restart_bytes": len(self.restart_wire), "checksum_bytes": len(self.crc_words), "checkpoint_bytes": len(self.checkpoints)}


def restore_frame(reader, base, position):
    reader.seek(base + position.offset)
    payload = C008.exact(reader, position.length)
    residuals = DFA.ADAPTER._inflate(payload, position.rows * 4)
    total = position.predecessor
    words = []
    for value in C008.words(residuals):
        total = (total + value) % 2**32
        words.append(total)
    raw = C008.word_bytes(words)
    ensure(zlib.crc32(raw) == position.checksum, "restored chunk fails frame checksum")
    return raw


def add_counters(left, right):
    return {key: left[key] + right[key] for key in COUNTERS}


def whole(reader, oracle):
    starting_at = len(reader.read_log)
    complete = bytearray()
    totals = count()
    for frame in range(oracle.frames):
        geometry, paid = oracle.fetch(frame)
        ensure(int.from_bytes(complete[-4:], "little") == geometry.predecessor, "restart does not reproduce preceding frame")
        complete.extend(restore_frame(reader, oracle.base, geometry))
        totals = add_counters(totals, paid)
    ensure(zlib.crc32(complete) == oracle.original_crc, "full archive failed checksum")
    spans = reader.read_log[starting_at:]
    ensure(len(spans) == oracle.frames and sum(length for _, length in spans) == oracle.extent,
           "full restoration did not read each payload frame exactly once")
    return bytes(complete), totals


def request(reader, oracle, start, rows):
    ensure(0 <= start < start + rows <= oracle.samples, "invalid chunk range")
    end = start + rows
    first = start // oracle.size
    last = (end - 1) // oracle.size
    observed_from = len(reader.read_log)
    output = bytearray()
    expected_reads = []
    totals = count()
    decoded = 0
    for frame in range(first, last + 1):
        geometry, charged = oracle.fetch(frame)
        source = restore_frame(reader, oracle.base, geometry)
        origin_word = frame * oracle.size
        output.extend(source[4 * max(0, start - origin_word):4 * (end - origin_word)])
        decoded += geometry.rows
        expected_reads.append((oracle.base + geometry.offset, geometry.length))
        totals = add_counters(totals, charged)
    spans = reader.read_log[observed_from:]
    ensure(spans == expected_reads, "requested payload read crossed into unrelated frame")
    return bytes(output), {"start": start, "rows": rows, "first_frame": first, "last_frame": last,
                           "decoded_rows": decoded, "sha256": sha(output), "payload_bytes": sum(b for _, b in spans),
                           "payload_spans": [list(span) for span in spans]}, totals


def attributed_graph(root):
    inspected = {}
    frontier = [root]
    while frontier:
        value = frontier.pop()
        if id(value) in inspected:
            continue
        ensure(isinstance(value, (tuple, int, bytes)), "unexpected retained object type or external state")
        inspected[id(value)] = sys.getsizeof(value)
        if isinstance(value, tuple):
            frontier.extend(value)
    return sum(inspected.values()), len(inspected)


def control_wire(raw, size):
    old = C007.encode_from_dfa4(DFA.encode(raw, size))
    decoded = C008.directory(C008.PhysicalReads(io.BytesIO(old)))
    return C008.variants_from(old, decoded)["global"]


def real_state(path, mode, primary, oracle):
    with path.open("rb", buffering=0) as fd:
        reader = primary.SetupReader(fd)
        state, validated, converted = primary.setup(reader, path.stat().st_size, mode)
    if mode == "expanded":
        expected = oracle.expanded_state
    else:
        fixed = (oracle.size, oracle.samples, oracle.original_crc, oracle.base, oracle.extent)
        if mode == "typed":
            expected = (*fixed, oracle.offset_words, oracle.restart_words, oracle.crc_words)
        else:
            expected = (*fixed, oracle.offset_wire, oracle.restart_wire, oracle.crc_words, oracle.checkpoints)
    ensure(tuple(state) == tuple(expected) and validated >= 0 and converted >= 0,
           "actual retained state contains different payload, fields or arrays")
    for frame in range(oracle.frames):
        accessed = primary.directories.frame(state, frame)
        charged = primary.directories.lookup_work(state, frame)
        geometry, fields = oracle.fetch(frame)
        ensure(tuple(accessed) == geometry[:4] and charged == fields,
               f"{mode} frame {frame} geometry or physical lookup work differs")
    memory, objects = attributed_graph(state)
    return memory, objects


def validate_bytes(observed, expected, label):
    ensure(all(observed[k] == n for k, n in expected.items()) and observed["total_bytes"] == sum(expected.values()),
           label + " byte count differs")


def packed_ledger(parsed):
    later = max(0, len(parsed.layout.frame_lengths) - 1)
    outcomes = {}
    for name, values, parameter_bytes in (("offset", parsed.index_wire, 2), ("restart", parsed.restart_wire, 4)):
        length = len(values)
        paid_header = parameter_bytes + 2 if later else 0
        width = values[parameter_bytes + 1] if later else 0
        body = length - paid_header
        padding = body * 8 - later * width
        ensure(length >= paid_header and body == (later * width + 7) // 8 and 0 <= padding < 8,
               "packed centered wire accounting differs")
        outcomes[name] = {"tag_bytes": int(bool(later)), "minimum_bytes": parameter_bytes if later else 0,
                          "width_bytes": int(bool(later)), "bits_per_word": width, "packed_bytes": body,
                          "padding_bits": padding}
    return outcomes


def checked_timings(repetitions):
    ensure(len(repetitions) == 5, "expected five measured repetitions")
    for trial in repetitions:
        keys = ("open_ns", "validation_ns", "build_ns", "setup_ns", "workload_ns", "harness_ns")
        ensure(all(trial[k] >= 0 for k in keys) and len(trial["request_ns"]) == 65
               and all(value >= 0 for value in trial["request_ns"]), "negative timing or wrong request count")
        ensure(trial["setup_ns"] == sum(trial[k] for k in keys[:3])
               and trial["workload_ns"] == trial["setup_ns"] + sum(trial["request_ns"])
               and trial["workload_ns"] <= trial["harness_ns"] <= WORK_CAP_NS, "timing stages do not add or exceed limits")
    return {f"median_{k}": int(statistics.median([trial[k] for trial in repetitions]))
            for k in ("open_ns", "validation_ns", "build_ns", "setup_ns", "workload_ns", "harness_ns")}


def validate_retained(reported, oracle, graph):
    ledger = oracle.content_bytes()
    ensure(reported["accounting"] == ledger and reported["semantic_bytes"] == oracle.semantic()
           and reported["attributed_python_bytes"] == graph,
           "retained content bytes or actual CPython graph attribution differs")
    return {"semantic_bytes": oracle.semantic(), "attributed_python_bytes": graph, "accounting": ledger}


def replay_arm(path, raw, mode, parsed, byte_ledger, arm, full, primary):
    oracle = Oracle(parsed, mode)
    graph, objects = real_state(path, mode, primary, oracle)
    retained = validate_retained(arm["retained"], oracle, graph)
    retained["unique_python_objects"] = objects
    metadata = {**byte_ledger, "payload_bytes": 0}
    validate_bytes(arm["setup_reads"], metadata, mode + " setup")
    maximum = count()
    totals = count()
    restored_hashes = hashlib.sha256()
    payload = rows = touched = 0
    with path.open("rb", buffering=0) as handle:
        reader = C008.PhysicalReads(handle)
        independently_read = C008.directory(reader)
        ensure(independently_read == parsed and sum(length for _, length in reader.read_log) == oracle.base,
               "validated setup did not read exactly one directory")
        for observed, start in zip(arm["requests"], REQUESTS, strict=True):
            restored, trace, charged = request(reader, oracle, start, 64)
            ensure(restored == raw[4 * start:4 * (start + 64)] and all(observed[k] == v for k, v in trace.items()),
                   f"{mode} request {start} diverges in exact source bytes or physical payload coordinates")
            ensure(observed["lookup"] == charged, f"{mode} request {start} lookup accounting differs")
            validate_bytes(observed, {**dict.fromkeys(metadata, 0), "payload_bytes": trace["payload_bytes"]}, mode + " request")
            restored_hashes.update(restored)
            payload += trace["payload_bytes"]
            rows += trace["decoded_rows"]
            touched += len(trace["payload_spans"])
            totals = add_counters(totals, charged)
            maximum = {name: max(maximum[name], charged[name]) for name in COUNTERS}
    validate_bytes(arm["totals"], {**metadata, "payload_bytes": payload}, mode + " complete logical reads")
    ensure(arm["totals"]["lookup"] == totals and arm["totals"]["decoded_rows"] == rows, "workload lookup or row totals differ")
    with path.open("rb", buffering=0) as handle:
        reader = C008.PhysicalReads(handle)
        decoded, whole_lookup = whole(reader, Oracle(C008.directory(reader), mode))
    ensure(decoded == raw and full["sha256"] == sha(decoded), "full independent and primary digest differ")
    validate_bytes(full, byte_ledger, mode + " whole restore")
    ensure(min(full[name] for name in ("validation_ns", "build_ns", "restore_ns")) >= 0
           and full["total_ns"] == sum(full[name] for name in ("validation_ns", "build_ns", "restore_ns")),
           "full restore timing stages do not add")
    full_max = {name: max(oracle.fetch(i)[1][name] for i in range(oracle.frames)) for name in COUNTERS}
    if mode == "packed":
        ensure(full_max["prefix_gap_fields"] <= 7 and full_max["end_gap_fields"] <= 1
               and full_max["restart_fields"] <= 1, "packed selected-frame bound exceeded")
    return {"retained": retained, "verified_chunk_count": len(REQUESTS), "request_output_sha256": restored_hashes.hexdigest(),
            "logical_read_bytes": sum(metadata.values()) + payload, "cold_directory_bytes": sum(metadata.values()),
            "payload_read_bytes": payload, "decoded_rows": rows, "touched_frames": touched, "workload_lookup": totals,
            "max_work_per_request": maximum, "max_work_per_frame": full_max, "full_lookup": whole_lookup,
            "full_restore_sha256": sha(decoded), **checked_timings(arm["measurements"])}


def compare_prefix(left, right):
    differences = tuple(a - b for a, b in zip(left, right, strict=True))
    first = next((i for i, amount in enumerate(differences, 1) if amount > 0), None)
    misses = [i for i, amount in enumerate(differences, 1) if amount <= 0]
    last = misses[-1] if misses else 0
    return {"first_strict": first, "strict_for_suffix": last + 1 if last < len(differences) else None,
            "left_minus_right": differences[-1]}


def audit_size(path, raw, size, known, measured, primary):
    content = path.read_bytes()
    reconstructed = control_wire(raw, size)
    ensure(content == reconstructed and sha(content) == known["archive_sha256"], "regenerated C008 global control differs")
    with path.open("rb", buffering=0) as file:
        reader = C008.PhysicalReads(file)
        parsed = C008.directory(reader)
    ensure(parsed.layout.frame_size == size and parsed.layout.samples == len(raw) // 4 and parsed.restart_mode == "global",
           "unexpected frame partition or restart encoding")
    sizes = C008.breakdown(parsed)
    validate_bytes(measured["archive"], sizes, "archive")
    paid_wire = packed_ledger(parsed)
    ensure(measured["archive"]["packed_component_accounting"] == paid_wire, "itemized packed wire metadata differs")
    ensure(measured["archive"]["archive_sha256"] == sha(content) and measured["archive"]["restored_sha256"] == sha(raw)
           and measured["archive"]["serialized_checkpoint_bytes"] == 0
           and tuple(measured["archive"]["frame_lengths"]) == parsed.layout.frame_lengths
           and measured["archive"]["encode_ns"] >= 0 and measured["archive"]["restored_ns"] >= 0,
           "archive digest, extent or construction measurements differ")
    ensure(set(measured["arms"]) == set(measured["full_restores"]) == set(VARIANTS), "expected rectangular arm coverage")
    arms = {mode: replay_arm(path, raw, mode, parsed, sizes, measured["arms"][mode], measured["full_restores"][mode], primary)
            for mode in VARIANTS}
    desired = {"packed_vs_expanded": ("expanded", "packed"), "typed_vs_expanded": ("expanded", "typed"),
               "packed_vs_typed": ("typed", "packed")}
    ensure(set(desired) == set(measured["timing_crossovers"]), "expected all three pairwise comparisons")
    logical = {}
    for contrast, (base, other) in desired.items():
        a, b = (measured["arms"][mode] for mode in (base, other))

        def work(reads):
            return tuple(accumulate([r["total_bytes"] for r in reads["requests"]], initial=reads["setup_reads"]["total_bytes"]))[1:]

        def time(trial):
            return tuple(accumulate(trial["request_ns"], initial=trial["setup_ns"]))[1:]

        recorded = measured["timing_crossovers"][contrast]
        ensure(recorded == [compare_prefix(time(l), time(r)) for l, r in zip(a["measurements"], b["measurements"], strict=True)],
               f"{contrast} paired timing crossovers differ")
        logical[contrast] = compare_prefix(work(a), work(b))
        ensure(logical[contrast] == {"first_strict": None, "strict_for_suffix": None, "left_minus_right": 0},
               f"{contrast} unexpectedly differs in physical logical reads")
        if "logical_crossovers" in measured:
            ensure(measured["logical_crossovers"][contrast] == logical[contrast], "receipt logical crossover differs")
    return {"archive_sha256": sha(content), "archive_bytes": len(content), "serialized_checkpoint_bytes": 0,
            "packed_wire": paid_wire, "arms": arms, "logical_crossovers": logical,
            "timing_crossovers_verified": len(desired)}


def rejects(action, expected):
    try:
        action()
    except ValueError as failure:
        ensure(expected in str(failure), f"unexpected control error: {failure}")
    else:
        raise ValueError("known invalid synthetic archive or range passed")


def in_memory(blob):
    return C008.PhysicalReads(io.BytesIO(blob))


def synthetic():
    checks = {}
    for size in FRAME_SIZES:
        for rows in (0, 1, size, size + 1, 9 * size + 3):
            raw = C008.word_bytes((i * i * 11 + i % 19 * 277) % 2**32 for i in range(rows))
            wire = control_wire(raw, size)
            parsed = C008.directory(in_memory(wire))
            expanded = Oracle(parsed, "expanded")
            for mode in VARIANTS:
                directory = Oracle(parsed, mode)
                reader = in_memory(wire)
                ensure(whole(reader, directory)[0] == raw, "synthetic exact full restore differs")
                for i in range(directory.frames):
                    ensure(directory.fetch(i)[0] == expanded.fetch(i)[0], "synthetic frame geometry differs")
                if rows > size:
                    reader = in_memory(wire)
                    output, measured, charged = request(reader, directory, size - 1, 2)
                    ensure(output == raw[4 * (size - 1):4 * (size + 1)] and measured["last_frame"] == 1,
                           "cross-frame exact synthetic slice differs")
                    if mode == "packed":
                        ensure(charged["prefix_gap_fields"] == 1 and charged["restart_fields"] == 1,
                               "two-frame synthetic crossing work differs")
                    rejects(lambda: request(in_memory(wire), directory, -1, 1), "invalid chunk range")
                if directory.frames >= 10 and mode == "packed":
                    a, b, c = [directory.fetch(i)[1] for i in (7, 8, 9)]
                    ensure([counter["prefix_gap_fields"] for counter in (a, b, c)] == [7, 0, 1]
                           and [counter["checkpoint_words"] for counter in (a,b,c)] == [0,1,1]
                           and [counter["end_gap_fields"] for counter in (a,b,c)] == [1,1,0],
                           "checkpoint boundary or terminal bounds differ")
            if rows <= size:
                continue
            checkpoint = parsed.layout.payload_base + parsed.layout.frame_offsets[1]
            damaged = C007.changed(wire, checkpoint, 1)
            for mode in VARIANTS:
                directory = Oracle(C008.directory(in_memory(damaged)), mode)
                untouched, _, _ = request(in_memory(damaged), directory, 0, size)
                ensure(untouched == raw[:4 * size], "unrelated truncated frame altered initial chunk")
                rejects(lambda: request(in_memory(damaged), directory, size, 1), "regular Zstandard")
                rejects(lambda: whole(in_memory(damaged), directory), "regular Zstandard")
            bad_crc = C007.changed(wire, 9, 1)
            directory = Oracle(C008.directory(in_memory(bad_crc)), "packed")
            untouched, _, _ = request(in_memory(bad_crc), directory, 0, size)
            ensure(untouched == raw[:4 * size], "archive checksum affected otherwise valid chunk")
            rejects(lambda: whole(in_memory(bad_crc), directory), "full archive failed checksum")
            rejects(lambda: C008.directory(in_memory(C007.changed(wire, 13, 1))), "invalid offset mode")
            restart_start = 13 + len(parsed.index_wire)
            rejects(lambda: C008.directory(in_memory(C007.changed(wire, restart_start, 128))), "unknown restart table mode")
            rejects(lambda: C008.directory(in_memory(wire[:parsed.layout.payload_base])), "invalid frame extent")
        checks[str(size)] = ["empty, singleton and partial final exact", "eight-frame checkpoint relative lookup",
                             "malformed offset and restart modes, missing payload and invalid ranges rejected",
                             "unrelated payload damage skipped, touched damage and full archive corruption rejected"]
        constant = control_wire(bytes(10 * size * 4), size)
        parsed = C008.directory(in_memory(constant))
        packed = Oracle(parsed, "packed")
        ensure(packed.offset_wire[3] == packed.restart_wire[5] == 0
               and packed.fetch(7)[1]["prefix_gap_fields"] == 7
               and packed.fetch(7)[0] == Oracle(parsed, "expanded").fetch(7)[0],
               "zero-width fields must count as visits and restore their minimums")
        checks[str(size)].append("zero-width logical packed fields and correct implicit minimums")
    return checks


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--source", type=Path)
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--frozen-commit")
    cli.add_argument("--receipt", type=Path)
    opts = cli.parse_args()
    if opts.self_test:
        print(json.dumps(synthetic(), indent=2))
        return
    if not all((opts.source, opts.scratch, opts.primary, opts.frozen_commit, opts.receipt)):
        cli.error("scoring requires source, scratch archives, primary receipt, exact frozen revision and output receipt")
    output = {"frozen_commit": opts.frozen_commit, "held_out_scored": False, "python": platform.python_version(),
              "sizes": {}, "failures": []}
    try:
        ensure(platform.python_implementation() == "CPython" and platform.python_version() == CPYTHON,
               "scoring requires exact CPython 3.11.13 for attributed memory")
        output["protocol_sha256"], producer = frozen(opts.frozen_commit)
        output["synthetic_checks"] = synthetic()
        evidence = opts.primary.read_bytes()
        measured = json.loads(evidence)
        output["primary_receipt_sha256"] = sha(evidence)
        output["primary_failures"] = measured["failures"]
        ensure(measured["frozen_commit"] == opts.frozen_commit and measured["protocol_sha256"] == output["protocol_sha256"]
               and not measured["held_out_scored"] and measured["python"] == CPYTHON and measured["zstandard_version"] == "1.5.7"
               and measured["input_sha256"] == SOURCE.VOLTAGE_DIGEST and measured["source_zip_sha256"] == SOURCE.SOURCE_DIGEST
               and measured["source_rows"] == 4096 and 0 < measured["peak_rss_bytes"] <= RSS_CAP
               and 0 < measured["receiver_elapsed_ns"] <= WORK_CAP_NS, "primary freeze, scope, pinned receiver or resource cap differs")
        prior_bytes = (PRIOR / "receipts" / "independent.json").read_bytes()
        prior = json.loads(prior_bytes)
        output["prior_independent_receipt_sha256"] = sha(prior_bytes)
        ensure(not prior["held_out_scored"] and not prior["failures"], "COMPRESS-008 predecessor receipt was unqualified")
        raw = SOURCE.derive_voltage(opts.source)
        ensure(len(raw) == measured["input_bytes"] and sha(raw) == measured["input_sha256"], "typed source differs from primary")
        output["input_sha256"] = sha(raw)
        for size in FRAME_SIZES:
            try:
                path = opts.scratch / f"{size}-global.dfr8"
                name = str(size)
                output["sizes"][name] = audit_size(path, raw, size, prior["sizes"][name]["archives"]["global"],
                                                   measured["sizes"][name], producer)
            except (KeyError, OSError, TypeError, ValueError, struct.error) as failure:
                output["failures"].append({"frame_samples": size, "reason": str(failure)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as failure:
        output["failures"].append({"stage": "preflight", "reason": str(failure)})
    output["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["peak_rss_bytes"] > RSS_CAP:
        output["failures"].append({"stage": "resources", "reason": "independent process exceeded 64 MiB"})
    opts.receipt.parent.mkdir(parents=True, exist_ok=True)
    opts.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(output['sizes'])} independently verified DFR8 sizes, {len(output['failures'])} failures")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
