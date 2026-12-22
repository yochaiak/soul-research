#!/usr/bin/env python3
"""Independently verify adaptive-width directory contents, work and exact seeks."""

import argparse
import importlib.util
import io
import json
from itertools import accumulate
from pathlib import Path
import platform
import re
import resource
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "soul-compress-009"
SIZE16 = 2**16
SIZE32 = 2**32
VARIANTS = ("typed", "packed", "adaptive")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C009 = load("compress010_previous_independent", PARENT / "independent.py")
C008 = C009.C008
C007 = C009.C007
SOURCE = C009.SOURCE
FRAME_SIZES = C009.FRAME_SIZES
COUNTERS = (*C009.COUNTERS, "selector_bytes_read", "restart_minimum_words")
sha = C009.sha
ensure = C009.ensure


def exact_commit(revision):
    ensure(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact preregistered commit")
    paths = (HERE / "PROTOCOL.md", HERE / "independent.py", PARENT / "independent.py", PARENT / "receipts" / "independent.json",
             PARENT.parent / "soul-compress-008" / "independent.py", PARENT.parent / "soul-compress-007" / "independent.py",
             PARENT.parent / "soul-compress-005" / "independent.py")
    for path in paths:
        relative = path.relative_to(HERE.parent.parent)
        snapshot = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=HERE)
        ensure(snapshot == path.read_bytes(), f"{relative} differs from the exact preregistration")
    primary = load("compress010_primary", HERE / "run.py")
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    ensure(primary.assert_frozen(revision) == digest, "primary signed freeze differs")
    return digest, primary


def put_words(values, width):
    return b"".join(value.to_bytes(width, "little") for value in values)


def word_at(data, index, width):
    start = index * width
    end = start + width
    ensure(0 <= start < end <= len(data), "adaptive typed payload array read outside retained extent")
    return int.from_bytes(data[start:end], "little")


class AdaptiveOracle:
    def __init__(self, parsed):
        layout = parsed.layout
        offsets = layout.frame_offsets[1:]
        restarts = layout.predecessors[1:]
        self.size = layout.frame_size
        self.samples = layout.samples
        self.original_crc = layout.archive_crc
        self.base = layout.payload_base
        self.frames = len(layout.frame_lengths)
        self.extent = sum(layout.frame_lengths)
        ensure(len(offsets) == len(restarts) == max(self.frames - 1, 0)
               and all(0 <= value < SIZE32 for value in (*offsets, *restarts)), "invalid unsigned adaptive directory words")
        self.offset_width = 0 if not offsets else (2 if max(offsets) < SIZE16 else 4)
        minimum = min(restarts, default=0)
        self.restart_width = 0 if not restarts else (2 if max(restarts) - minimum < SIZE16 else 4)
        self.minimum_restart = minimum if self.restart_width == 2 else None
        self.offsets = put_words(offsets, self.offset_width)
        self.restarts = put_words((value - (self.minimum_restart or 0) for value in restarts), self.restart_width)
        self.checksums = put_words(layout.frame_crcs, 4)
        self.selectors = bytes([self.offset_width, self.restart_width])
        if self.minimum_restart is not None:
            self.selectors += self.minimum_restart.to_bytes(4, "little")

    def fetch(self, frame):
        ensure(0 <= frame < self.frames, "frame index outside adaptive directory")
        first = frame == 0
        last = frame == self.frames - 1
        relative = 0 if first else word_at(self.offsets, frame - 1, self.offset_width)
        end = self.extent if last else word_at(self.offsets, frame, self.offset_width)
        prior = 0 if first else (self.minimum_restart or 0) + word_at(self.restarts, frame - 1, self.restart_width)
        ensure(0 <= prior < SIZE32 and 0 <= relative < end <= self.extent, "adaptive reconstruction wraps or exceeds extent")
        rows = min(self.size, self.samples - frame * self.size)
        values = C009.Position(relative, end - relative, prior, word_at(self.checksums, frame, 4), rows)
        work = C009.count(offset_words=int(not first) + int(not last), restart_words=not first,
                          checksum_words=1, payload_extent_fields=last)
        return values, {**work, "selector_bytes_read": int(not (first and last)) + int(not first),
                        "restart_minimum_words": int(not first and self.restart_width == 2)}

    def content(self):
        return {"fixed_metadata_bytes": 20, "offset_bytes": len(self.offsets), "length_bytes": 0,
                "restart_bytes": len(self.restarts), "checksum_bytes": len(self.checksums), "checkpoint_bytes": 0,
                "selector_bytes": 2, "restart_minimum_bytes": len(self.selectors) - 2}


def oracle_for(parsed, mode):
    return AdaptiveOracle(parsed) if mode == "adaptive" else C009.Oracle(parsed, mode)


def opened(data):
    return C008.PhysicalReads(io.BytesIO(data))


def expected_widths(oracle):
    offset = {0: "implicit", 2: "u16_absolute", 4: "u32_absolute"}[oracle.offset_width]
    restart = {0: "implicit", 2: "u16_centered", 4: "u32_absolute"}[oracle.restart_width]
    return {"offset": {"mode": offset, "width_bytes": oracle.offset_width,
                       "fallback_reason": "offset_exceeds_u16" if oracle.offset_width == 4 else None},
            "restart": {"mode": restart, "width_bytes": oracle.restart_width, "minimum": oracle.minimum_restart,
                        "fallback_reason": "restart_range_exceeds_u16" if oracle.restart_width == 4 else None}}


def object_graph(state):
    return C009.attributed_graph(state)


def state_fields(oracle, mode):
    fixed = (oracle.size, oracle.samples, oracle.original_crc, oracle.base, oracle.extent)
    if mode == "adaptive":
        return (*fixed, oracle.offsets, oracle.restarts, oracle.checksums, oracle.selectors)
    if mode == "typed":
        return (*fixed, oracle.offset_words, oracle.restart_words, oracle.crc_words)
    return (*fixed, oracle.offset_wire, oracle.restart_wire, oracle.crc_words, oracle.checkpoints)


def counter_names(mode):
    return COUNTERS if mode == "adaptive" else C009.COUNTERS


def all_geometry(observer, state, oracle, mode):
    ensure(tuple(state) == state_fields(oracle, mode), f"{mode} retains fields or bytes different from independent state")
    for i in range(oracle.frames):
        expected, visits = oracle.fetch(i)
        ensure(observer.frame(state, i) == expected[:4] and observer.lookup_work(state, i) == visits,
               f"{mode} frame {i} has wrong position, predecessor, CRC or claimed lookup work")
    graph, objects = object_graph(state)
    content = oracle.content() if mode == "adaptive" else oracle.content_bytes()
    result = {"semantic_bytes": sum(content.values()), "attributed_python_bytes": graph, "accounting": content}
    if mode == "adaptive":
        selection = expected_widths(oracle)
        ensure(observer.selection(state) == selection, "adaptive selection or fallback reason differs")
        result["selection"] = selection
    return result, objects


def parse_real_state(path, mode, primary, oracle):
    with path.open("rb", buffering=0) as handle:
        reader = primary.receiver.SetupReader(handle)
        retained, validated, built = primary.receiver.setup(reader, path.stat().st_size, mode)
    ensure(validated >= 0 and built >= 0, "negative validation or conversion time")
    return all_geometry(primary.directories, retained, oracle, mode)


def sum_fields(first, second):
    return {name: visits + second[name] for name, visits in first.items()}


def exact_request(reader, oracle, mode, start):
    output, access, ordinary = C009.request(reader, oracle, start, 64)
    charged = dict.fromkeys(counter_names(mode), 0)
    for frame in range(access["first_frame"], access["last_frame"] + 1):
        charged = sum_fields(charged, oracle.fetch(frame)[1])
    ensure({name: charged[name] for name in C009.COUNTERS} == ordinary, "independent work count diverges between walkers")
    return output, access, charged


def replay(path, raw, parsed, mode, receipt, full, primary):
    oracle = oracle_for(parsed, mode)
    ledger = C008.breakdown(parsed)
    setup = {**ledger, "payload_bytes": 0}
    C009.validate_bytes(receipt["setup_reads"], setup, mode + " setup")
    memory, objects = parse_real_state(path, mode, primary, oracle)
    ensure(receipt["retained"] == memory, f"{mode} receipt object graph or content ledger differs")
    seen = dict.fromkeys(counter_names(mode), 0)
    maximum = dict.fromkeys(seen, 0)
    bytes_read = rows = frames = 0
    with path.open("rb", buffering=0) as stream:
        reader = C008.PhysicalReads(stream)
        checked = C008.directory(reader)
        ensure(checked == parsed and sum(length for _, length in reader.read_log) == parsed.layout.payload_base,
               "setup did not read exactly one validated directory")
        for row, start in zip(receipt["requests"], C009.REQUESTS, strict=True):
            output, trace, charged = exact_request(reader, oracle, mode, start)
            ensure(output == raw[4 * start:4 * (start + 64)] and all(row[key] == value for key, value in trace.items())
                   and row["lookup"] == charged, f"{mode} request {start} changed exact output, lookup or payload spans")
            C009.validate_bytes(row, {**dict.fromkeys(setup, 0), "payload_bytes": trace["payload_bytes"]}, mode + " request")
            frames += len(trace["payload_spans"])
            rows += trace["decoded_rows"]
            bytes_read += trace["payload_bytes"]
            seen = sum_fields(seen, charged)
            maximum = {name: max(maximum[name], charged[name]) for name in seen}
    C009.validate_bytes(receipt["totals"], {**setup, "payload_bytes": bytes_read}, mode + " totals")
    ensure(receipt["totals"]["lookup"] == seen and receipt["totals"]["decoded_rows"] == rows, "lookup or decode totals differ")
    with path.open("rb", buffering=0) as stream:
        reader = C008.PhysicalReads(stream)
        actual, _ = C009.whole(reader, oracle_for(C008.directory(reader), mode))
    C009.validate_bytes(full, ledger, mode + " full restore")
    split = [full[k] for k in ("validation_ns", "build_ns", "restore_ns")]
    ensure(actual == raw and full["sha256"] == sha(actual) and min(split) >= 0 and sum(split) == full["total_ns"],
           "whole restore or split timings differ")
    first_frame_lookup = [oracle.fetch(i)[1] for i in range(oracle.frames)]
    max_frame = {key: max(c[key] for c in first_frame_lookup) for key in seen}
    if mode == "adaptive":
        ensure(max_frame["offset_words"] <= 2 and max_frame["restart_words"] <= 1 and max_frame["selector_bytes_read"] <= 2
               and max_frame["restart_minimum_words"] <= 1 and max_frame["prefix_gap_fields"] == 0,
               "adaptive data-dependent or checkpoint walk discovered")
    else:
        ensure(max_frame["prefix_gap_fields"] <= 7 and max_frame["end_gap_fields"] <= 1,
               "baseline stride bound differs")
    observed = {"retained": {**memory, "unique_python_objects": objects}, "verified_request_count": len(C009.REQUESTS),
                "payload_read_bytes": bytes_read, "cold_directory_bytes": sum(setup.values()),
                "logical_bytes_with_setup": sum(setup.values()) + bytes_read, "decoded_rows": rows, "touched_frames": frames,
                "workload_lookup": seen, "max_lookup_per_request": maximum, "max_lookup_per_frame": max_frame,
                "full_restore_sha256": sha(actual), **C009.checked_timings(receipt["measurements"])}
    if mode == "adaptive":
        observed["fixed_width_loads"] = {
            "offset_u16_words": seen["offset_words"] if oracle.offset_width == 2 else 0,
            "offset_u32_words": seen["offset_words"] if oracle.offset_width == 4 else 0,
            "restart_u16_words": seen["restart_words"] if oracle.restart_width == 2 else 0,
            "restart_u32_words": seen["restart_words"] if oracle.restart_width == 4 else 0,
        }
    return observed


def verify_pairs(scored):
    pairings = {"packed_vs_typed": ("typed", "packed"), "adaptive_vs_typed": ("typed", "adaptive"),
                "adaptive_vs_packed": ("packed", "adaptive")}
    ensure(set(scored["logical_crossovers"]) == set(scored["timing_crossovers"]) == set(pairings), "missing registered contrasts")
    for contrast, (previous, current) in pairings.items():
        left, right = (scored["arms"][name] for name in (previous, current))

        def logical(arm):
            return tuple(accumulate((r["total_bytes"] for r in arm["requests"]), initial=arm["setup_reads"]["total_bytes"]))[1:]

        def measured(trial):
            return tuple(accumulate(trial["request_ns"], initial=trial["setup_ns"]))[1:]

        reads = C009.compare_prefix(logical(left), logical(right))
        expected = {"first_strict": None, "strict_for_suffix": None, "left_minus_right": 0}
        ensure(reads == expected == scored["logical_crossovers"][contrast], "same wire/requests produce unequal logical work")
        pair_times = [C009.compare_prefix(measured(a), measured(b)) for a, b in zip(
            left["measurements"], right["measurements"], strict=True)]
        ensure(pair_times == scored["timing_crossovers"][contrast], f"{contrast} paired crossover differs")
    return len(pairings)


def audit_size(path, raw, size, baseline, scored, primary):
    blob = path.read_bytes()
    ensure(blob == C009.control_wire(raw, size) and sha(blob) == baseline["archive_sha256"], "pinned C009 DFR8 archive differs")
    with path.open("rb", buffering=0) as fd:
        parsed = C008.directory(C008.PhysicalReads(fd))
    ensure(parsed.restart_mode == "global" and parsed.layout.frame_size == size and parsed.layout.samples == len(raw) // 4,
           "unexpected archive restart mode, frame size or samples")
    paid = C008.breakdown(parsed)
    C009.validate_bytes(scored["archive"], paid, "complete archive")
    packed_components = C009.packed_ledger(parsed)
    recorded = scored["archive"]
    ensure(recorded["archive_sha256"] == sha(blob) and recorded["restored_sha256"] == sha(raw)
           and recorded["serialized_checkpoint_bytes"] == 0 and recorded["packed_component_accounting"] == packed_components
           and tuple(recorded["frame_lengths"]) == parsed.layout.frame_lengths
           and min(recorded[k] for k in ("restored_ns", "encode_ns")) >= 0, "archive ledger, digest or timing differs")
    ensure(set(scored["arms"]) == set(scored["full_restores"]) == set(VARIANTS), "missing one of the three exact comparison arms")
    arms = {mode: replay(path, raw, parsed, mode, scored["arms"][mode], scored["full_restores"][mode], primary) for mode in VARIANTS}
    for mode in ("typed", "packed"):
        if "arms" not in baseline:
            break
        previous = baseline["arms"][mode]
        now = arms[mode]
        prior_account = {key: previous["retained"][key] for key in ("semantic_bytes", "attributed_python_bytes", "accounting")}
        ensure({key: now["retained"][key] for key in prior_account} == prior_account
               and now["logical_bytes_with_setup"] == previous["logical_read_bytes"]
               and now["workload_lookup"] == previous["workload_lookup"], f"{mode} baseline retained or lookup results differ from C009")
    return {"archive_sha256": sha(blob), "archive_bytes": len(blob), "serialized_checkpoint_bytes": 0,
            "serialized_selector_bytes_added": 0, "wire_cost": packed_components, "arms": arms,
            "pairwise_timing_and_logical_crossovers_verified": verify_pairs(scored)}


def build_fake(size, ultimate_offset, restart_gap):
    offsets = (0, 32767, ultimate_offset)
    gaps = (offsets[1], offsets[2] - offsets[1])
    minimum = min(gaps)
    width = (max(gaps) - minimum).bit_length()
    packed_integer = sum((value - minimum) << (slot * width) for slot, value in enumerate(gaps))
    table = struct.pack("<BHB", 3, minimum, width) + packed_integer.to_bytes((len(gaps) * width + 7) // 8, "little")
    restarts = (0, SIZE32 - 1 - restart_gap, SIZE32 - 1)
    layout = C009.DFA.Layout(size, size * 3, 4294967295, 50, (*gaps, 31), offsets, restarts, (0, 123, 4294967295))
    return C008.Directory(layout, table, C008.encode_restart("global", restarts[1:]), "global")


def exact_controls(primary):
    outcomes = {}
    for offset in (SIZE16 - 1, SIZE16):
        for restart_gap in (SIZE16 - 1, SIZE16):
            fake = build_fake(64, offset, restart_gap)
            observer = primary.directories
            actual = observer.build("adaptive", fake.layout, fake.index_wire, fake.restart_wire, put_words(fake.layout.frame_crcs, 4))
            oracle = AdaptiveOracle(fake)
            geom, _ = oracle.fetch(2)
            ensure(geom.offset == offset and geom.predecessor == SIZE32 - 1 and geom.length == 31,
                   "accessor overflow control changed u32 extrema, final position or extent")
            ensure(oracle.offset_width == (2 if offset < SIZE16 else 4)
                   and oracle.restart_width == (2 if restart_gap < SIZE16 else 4), "independent width boundary selected wrong storage")
            metrics, _ = all_geometry(observer, actual, oracle, "adaptive")
            ensure(observer.memory(actual) == metrics, "boundary selector accounting differs")
            outcomes[f"offset_{offset}_restart_range_{restart_gap}"] = metrics["selection"]
    payload_controls = {}
    for size in FRAME_SIZES:
        control_words = [(i * 99991 + (i % 23) ** 2) % SIZE32 for i in range(2 * size + 11)]
        control_words[size - 1] = 0
        control_words[2 * size - 1] = SIZE32 - 1
        raw = put_words(control_words, 4)
        wire = C009.control_wire(raw, size)
        parsed = C008.directory(opened(wire))
        oracle = AdaptiveOracle(parsed)
        ensure(oracle.offset_width == 2 and oracle.restart_width == 4 and oracle.minimum_restart is None
               and parsed.layout.predecessors == (0, 0, SIZE32 - 1), "valid actual DFR8 fails u32 restart fallback control")
        valid = {}
        for mode in VARIANTS:
            layout = oracle_for(parsed, mode)
            independent_full, _ = C009.whole(opened(wire), layout)
            actual_reader = primary.receiver.SetupReader(io.BytesIO(wire))
            state, _, _ = primary.receiver.setup(actual_reader, len(wire), mode)
            metrics, _ = all_geometry(primary.directories, state, layout, mode)
            ensure(primary.directories.memory(state) == metrics and independent_full == raw
                   and primary.receiver.restore_full(actual_reader, state) == raw, "synthetic fallback full restore differs")
            check, _, _ = C009.request(opened(wire), layout, size - 1, 2)
            ensure(check == raw[4 * (size - 1):4 * (size + 1)]
                   and primary.receiver.restore_chunk(actual_reader, state, size - 1, 2)[0] == check,
                   "crossing into a fallback-restored frame diverges")
            damaged_at = layout.base + layout.fetch(1)[0].offset
            damaged = C007.changed(wire, damaged_at, 1)
            safe, _, _ = C009.request(opened(damaged), layout, 0, size)
            ensure(safe == raw[:4 * size], "selected chunk was affected by unrelated payload corruption")
            C009.rejects(lambda: C009.request(opened(damaged), layout, size, 1), "regular Zstandard")
            C009.rejects(lambda: C009.whole(opened(damaged), layout), "regular Zstandard")
            valid[mode] = "full, cross-frame, skipped corruption, touched corruption rejected"
        for count in (0, 1, size):
            small = C009.control_wire(bytes(count * 4), size)
            retained = AdaptiveOracle(C008.directory(opened(small)))
            ensure(retained.selectors == bytes(2) and not retained.offsets and not retained.restarts,
                   "empty or one-frame adaptive tables should be implied")
            reader = primary.receiver.SetupReader(io.BytesIO(small))
            state, _, _ = primary.receiver.setup(reader, len(small), "adaptive")
            all_geometry(primary.directories, state, retained, "adaptive")
            ensure(primary.receiver.restore_full(reader, state) == bytes(count * 4), "implicit-slot full restore differs")
        payload_controls[str(size)] = {"actual_wire_sha256": sha(wire), "fallback": expected_widths(oracle), "checks": valid}
    return {"accessor_width_boundaries": outcomes, "actual_archive_restart_fallback": payload_controls,
            "prior_shared_wire_and_corruption": C009.synthetic()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--source", type=Path)
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--frozen-commit")
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    if args.self_test:
        print(json.dumps(exact_controls(load("compress010_synthetic_primary", HERE / "run.py")), indent=2))
        return
    if not all((args.source, args.scratch, args.primary, args.frozen_commit, args.receipt)):
        cli.error("scoring requires source, scratch archives, primary receipt, exact freeze and independent output receipt")
    result = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "python": platform.python_version(),
              "sizes": {}, "failures": []}
    try:
        ensure(platform.python_implementation() == "CPython" and platform.python_version() == C009.CPYTHON,
               "independent retained memory measurement requires CPython 3.11.13")
        result["protocol_sha256"], primary = exact_commit(args.frozen_commit)
        result["synthetic_controls"] = exact_controls(primary)
        primary_bytes = args.primary.read_bytes()
        measured = json.loads(primary_bytes)
        result["primary_receipt_sha256"] = sha(primary_bytes)
        result["primary_failures"] = measured["failures"]
        ensure(measured["frozen_commit"] == args.frozen_commit and measured["protocol_sha256"] == result["protocol_sha256"]
               and not measured["held_out_scored"] and measured["python"] == C009.CPYTHON and measured["zstandard_version"] == "1.5.7"
               and measured["input_sha256"] == SOURCE.VOLTAGE_DIGEST and measured["source_zip_sha256"] == SOURCE.SOURCE_DIGEST
               and measured["source_rows"] == 4096 and 0 < measured["peak_rss_bytes"] <= C009.RSS_CAP
               and 0 < measured["receiver_elapsed_ns"] <= C009.WORK_CAP_NS, "primary freeze, runtime, input or resources differ")
        older_bytes = (PARENT / "receipts" / "independent.json").read_bytes()
        old = json.loads(older_bytes)
        result["control_independent_receipt_sha256"] = sha(older_bytes)
        ensure(not old["held_out_scored"] and not old["failures"] and old["input_sha256"] == SOURCE.VOLTAGE_DIGEST,
               "earlier independent archive identity is unqualified")
        raw = SOURCE.derive_voltage(args.source)
        ensure(sha(raw) == measured["input_sha256"] and len(raw) == measured["input_bytes"], "projection from source digest differs")
        result["input_sha256"] = sha(raw)
        for size in FRAME_SIZES:
            try:
                name = str(size)
                path = args.scratch / f"{size}-global.dfr8"
                result["sizes"][name] = audit_size(path, raw, size, old["sizes"][name], measured["sizes"][name], primary)
            except (KeyError, OSError, TypeError, ValueError, struct.error) as failure:
                result["failures"].append({"frame_samples": size, "error": str(failure)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as failure:
        result["failures"].append({"phase": "preflight", "error": str(failure)})
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if result["peak_rss_bytes"] > C009.RSS_CAP:
        result["failures"].append({"phase": "resources", "error": "independent RSS exceeded 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{len(result['sizes'])} independently verified frame-size rows, {len(result['failures'])} failures")
    if result["failures"] or result.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
