#!/usr/bin/env python3
"""Independent source, seek, work and native retained-directory receipt audit."""

import argparse
import hashlib
import importlib.util
import io
from itertools import accumulate
import json
from pathlib import Path
import re
import resource
import statistics
import struct
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "soul-compress-010"
VARIANTS = ("typed", "packed", "adaptive")
FRAME_SIZES = (64, 256)
REQUESTS = tuple(range(0, 4096, 64)) + (1023,)
RSS_LIMIT = 64 * 1024**2
WALL_LIMIT_NS = 30 * 10**9


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C010 = load("compress011_previous_independent", PARENT / "independent.py")
C009 = C010.C009
C008 = C010.C008
C007 = C010.C007
SOURCE = C010.SOURCE
ensure = C010.ensure
sha = C010.sha


def frozen(revision):
    ensure(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact frozen revision")
    paths = (HERE / "PROTOCOL.md", HERE / "independent.py", PARENT / "independent.py", PARENT / "receipts" / "independent.json",
             HERE.parent / "soul-compress-009" / "independent.py", HERE.parent / "soul-compress-008" / "independent.py",
             HERE.parent / "soul-compress-007" / "independent.py", HERE.parent / "soul-compress-005" / "independent.py")
    for path in paths:
        relative = path.relative_to(HERE.parent.parent)
        expected = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=HERE)
        ensure(expected == path.read_bytes(), f"{relative} differs from the exact preregistration")
    primary = load("compress011_primary", HERE / "run.py")
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    ensure(primary.assert_frozen(revision) == digest, "primary commit or protocol pin differs")
    return digest


def reader_for(raw):
    return C008.PhysicalReads(io.BytesIO(raw))


def check_bytes(receipt, expected, cell):
    ensure(receipt["total_bytes"] == sum(expected.values()) and all(receipt[key] == count for key, count in expected.items()),
           f"{cell} complete byte ledger differs")


def synthetic_arithmetic():
    cases = {}
    for edge in (65535, 65536):
        for span in (65535, 65536):
            parsed = C010.build_fake(64, edge, span)
            states = {mode: C010.oracle_for(parsed, mode) for mode in VARIANTS}
            chosen = states["adaptive"]
            ensure(chosen.offset_width == (2 if edge == 65535 else 4) and chosen.restart_width == (2 if span == 65535 else 4),
                   "independent mixed threshold selection differs")
            work = []
            for frame in range(chosen.frames):
                values, visited = chosen.fetch(frame)
                ensure(all(layout.fetch(frame)[0] == values for layout in states.values()), "threshold restore or fallback wraps")
                work.append(visited)
            ensure(chosen.fetch(2)[0].offset == edge and chosen.fetch(2)[0].predecessor == 2**32 - 1,
                   "threshold test lost exact offset or u32 endpoint")
            cases[f"offset_{edge}_restart_span_{span}"] = {"selection": C010.expected_widths(chosen), "lookup": work}
    return {"accessor_thresholds": cases, "archive_bounds_and_corruption": C009.synthetic()}


def forced_restart_source(size):
    words = [(i * 912931 + (i % 17) ** 2) % 2**32 for i in range(4096)]
    words[size - 1] = 0
    words[2 * size - 1] = 2**32 - 1
    return C008.word_bytes(words)


def verify_setup_timing(timing):
    first = [timing[name] for name in ("open_ns", "validation_ns", "build_ns")]
    ensure(all(value >= 0 for value in first) and sum(first) == timing["setup_ns"], "native setup timing stages do not add")


def verify_timings(cells):
    ensure(len(cells) == 5, "expected exactly five measured native repetitions")
    for timing in cells:
        verify_setup_timing(timing)
        values = timing["request_ns"]
        ensure(len(values) == 65 and all(value >= 0 for value in values), "request measurement count or lower bound differs")
        ensure(timing["setup_ns"] + sum(values) == timing["workload_ns"]
               and timing["workload_ns"] <= timing["harness_ns"] <= WALL_LIMIT_NS, "native workload timing stages do not add or exceed cap")
    return {f"median_{key}": statistics.median([timing[key] for timing in cells])
            for key in ("open_ns", "validation_ns", "build_ns", "setup_ns", "workload_ns", "harness_ns")}


def crossovers(size_receipt):
    expected = {"packed_vs_typed": ("typed", "packed"), "adaptive_vs_typed": ("typed", "adaptive"),
                "adaptive_vs_packed": ("packed", "adaptive")}
    ensure(set(size_receipt["logical_crossovers"]) == set(size_receipt["timing_crossovers"]) == set(expected),
           "native crossover contrasts do not match preregistration")

    def for_reads(arm):
        return tuple(accumulate((r["total_bytes"] for r in arm["requests"]), initial=arm["setup_reads"]["total_bytes"]))[1:]

    def for_time(timing):
        return tuple(accumulate(timing["request_ns"], initial=timing["setup_ns"]))[1:]

    for name, (old, new) in expected.items():
        left, right = (size_receipt["arms"][arm] for arm in (old, new))
        pure_reads = C009.compare_prefix(for_reads(left), for_reads(right))
        ensure(pure_reads == size_receipt["logical_crossovers"][name]
               == {"first_strict": None, "strict_for_suffix": None, "left_minus_right": 0}, "native strict logical crossover differs")
        reported = size_receipt["timing_crossovers"][name]
        measured = [C009.compare_prefix(for_time(l), for_time(r)) for l, r
                    in zip(left["measurements"], right["measurements"], strict=True)]
        ensure(reported == measured, f"native paired timing crossover differs for {name}")
    return len(expected)


def native_counts(received, mode):
    expected = {key: received[key] for key in C009.COUNTERS}
    expected["selector_fields"] = received["selector_bytes_read"] if mode == "adaptive" else 0
    expected["restart_minimum_words"] = received["restart_minimum_words"] if mode == "adaptive" else 0
    return expected


def memory_expectations(oracle, mode):
    starts = max(oracle.frames - 1, 0)
    if mode == "packed":
        offsets = (len(oracle.offset_wire), 1)
        restarts = (len(oracle.restart_wire), 1)
        checkpoints = (len(oracle.checkpoints) // 4, 4)
    elif mode == "adaptive":
        offsets = (starts, oracle.offset_width or 2)
        restarts = (starts, oracle.restart_width or 2)
        checkpoints = (0, 4)
    else:
        offsets = (starts, 4)
        restarts = (starts, 4)
        checkpoints = (0, 4)
    return {"offsets": offsets, "restarts": restarts, "checksums": (oracle.frames, 4), "checkpoints": checkpoints}


def retained_bytes(receipt, oracle, mode):
    expected = memory_expectations(oracle, mode)
    allocations = receipt["slabs"]
    ensure(set(allocations) == set(expected), f"{mode} missing or extra native owned slabs")
    heap = 0
    content = 0
    for key, (length, stride) in expected.items():
        current = allocations[key]
        ensure(current["len"] == length and current["element_bytes"] == stride and current["capacity"] >= length,
               f"{mode} {key} native capacity or element-width reporting differs")
        charged = current["capacity"] * stride
        ensure(current["allocated_bytes"] == charged, "native vector capacity is not completely charged")
        heap += charged
        content += length * stride
    inline = receipt["inline_bytes"]
    align = receipt["inline_align"]
    ledger = receipt["inline_accounting"]
    pointer = struct.calcsize("P")
    ensure(align == pointer and inline % align == 0 and ledger["metadata_bytes"] == 5 * 4
           and ledger["checksum_vec_header_bytes"] == pointer * 3
           and ledger["table_enum_bytes"] >= pointer * 9 and ledger["table_enum_bytes"] % align == 0
           and 0 <= ledger["padding_bytes"] < align and sum(ledger.values()) == inline,
           f"{mode} native inline alignment, type partition or enum charge differs")
    ensure(receipt["allocated_bytes"] == heap and receipt["retained_bytes"] == inline + heap,
           f"{mode} heap capacity or complete native attributed bytes differ")
    return {"inline_bytes": inline, "inline_align": align, "allocated_capacity_bytes": heap,
            "logical_slab_bytes": content, "full_native_retained_bytes": inline + heap,
            "slabs": allocations, "inline_accounting": ledger}


def same_width_selection(arm, oracle, mode):
    wanted = C010.expected_widths(oracle) if mode == "adaptive" else None
    ensure(arm["selection"] == wanted, "native adaptive choice, fallback reason or retained minimum differs")
    return wanted


def verified_arm(path, raw, parsed, mode, arm, full):
    oracle = C010.oracle_for(parsed, mode)
    costs = C008.breakdown(parsed)
    cold = {**costs, "payload_bytes": 0}
    check_bytes(arm["setup_reads"], cold, mode + " setup")
    memory = retained_bytes(arm["retained"], oracle, mode)
    selection = same_width_selection(arm, oracle, mode)
    logical = payload = rows = seen_frames = 0
    verified_rows = hashlib.sha256()
    accumulated = None
    maximum = None
    with path.open("rb", buffering=0) as handle:
        independent = C008.PhysicalReads(handle)
        checked = C008.directory(independent)
        ensure(checked == parsed and sum(size for _, size in independent.read_log) == parsed.layout.payload_base,
               "independent setup did not read exactly the archive directory")
        for observed, start in zip(arm["requests"], REQUESTS, strict=True):
            output, reading, fields = C010.exact_request(independent, oracle, mode, start)
            expected = native_counts(fields, mode)
            ensure(output == raw[start * 4:(start + 64) * 4] and observed["lookup"] == expected
                   and all(observed[key] == value for key, value in reading.items()),
                   f"{mode} request {start} exact bytes, unbuffered seek spans or lookup counts differ")
            payment = {**dict.fromkeys(cold, 0), "payload_bytes": reading["payload_bytes"]}
            check_bytes(observed, payment, mode + " request")
            verified_rows.update(output)
            payload += reading["payload_bytes"]
            rows += reading["decoded_rows"]
            seen_frames += len(reading["payload_spans"])
            accumulated = expected.copy() if accumulated is None else {key: accumulated[key] + value for key, value in expected.items()}
            maximum = expected.copy() if maximum is None else {key: max(maximum[key], value) for key, value in expected.items()}
    logical = sum(cold.values()) + payload
    check_bytes(arm["totals"], {**cold, "payload_bytes": payload}, mode + " totals")
    ensure(arm["totals"]["lookup"] == accumulated and arm["totals"]["decoded_rows"] == rows,
           "native aggregate lookup or decoded rows differ")
    with path.open("rb", buffering=0) as handle:
        independent = C008.PhysicalReads(handle)
        C008.directory(independent)
        past_directory = len(independent.read_log)
        full_raw, _ = C009.whole(independent, oracle)
        full_payload_spans = [list(pair) for pair in independent.read_log[past_directory:]]
    check_bytes(full, costs, mode + " full restore")
    verify_setup_timing(full)
    ensure(full_raw == raw and full["sha256"] == sha(full_raw) and full["payload_spans"] == full_payload_spans
           and full["restore_ns"] >= 0 and full["setup_ns"] + full["restore_ns"] == full["total_ns"],
           "native full restore exact bytes, physical spans or elapsed split differ")
    each = [native_counts(oracle.fetch(i)[1], mode) for i in range(oracle.frames)]
    max_frame = {key: max(count[key] for count in each) for key in accumulated}
    if mode == "packed":
        ensure(max_frame["prefix_gap_fields"] <= 7 and max_frame["end_gap_fields"] <= 1 and max_frame["restart_fields"] <= 1,
               "native packed checkpoint walking exceeds bounds")
    elif mode == "adaptive":
        ensure(max_frame["prefix_gap_fields"] == 0 and max_frame["offset_words"] <= 2 and max_frame["restart_words"] <= 1,
               "native adaptive geometry violates direct lookups")
    return {"retained": memory, "selection": selection, "setup_metadata_bytes": sum(cold.values()),
            "logical_read_bytes": logical, "payload_read_bytes": payload, "touched_frames": seen_frames, "decoded_rows": rows,
            "exact_verified_requests": len(REQUESTS), "chunk_sequence_sha256": verified_rows.hexdigest(),
            "full_restore_sha256": sha(full_raw), "workload_lookup": accumulated, "max_work_per_request": maximum,
            "max_work_per_frame": max_frame, **verify_timings(arm["measurements"])}


def verify_archive(path, raw, size, report, pin_sha=None):
    blob = path.read_bytes()
    ensure(len(blob) <= 32 * 1024 and blob == C009.control_wire(raw, size)
           and (pin_sha is None or sha(blob) == pin_sha), "regenerated complete DFR8 archive differs from exact control")
    with path.open("rb", buffering=0) as raw_file:
        independent = C008.PhysicalReads(raw_file)
        parsed = C008.directory(independent)
    archive = report["archive"]
    ensure(parsed.restart_mode == "global" and parsed.layout.frame_size == size and parsed.layout.samples == len(raw) // 4,
           "archive framing, samples or restart method differs")
    ledger = C008.breakdown(parsed)
    check_bytes(archive, ledger, "complete native archive")
    expected_tags = C009.packed_ledger(parsed)
    ensure(archive["archive_sha256"] == sha(blob) and archive["restored_sha256"] == sha(raw)
           and archive["fingerprint_read_bytes"] == len(blob) and report["reference_raw_read_bytes"] == len(raw)
           and archive["serialized_checkpoint_bytes"] == 0 and archive["serialized_selector_bytes"] == 0
           and tuple(archive["frame_lengths"]) == parsed.layout.frame_lengths
           and archive["packed_component_accounting"] == expected_tags, "native archive digest, extents or wire bytes differ")
    ensure(not report["failures"] and 0 < report["peak_rss_bytes"] <= RSS_LIMIT
           and 0 < report["receiver_elapsed_ns"] <= WALL_LIMIT_NS and report["frame_size"] == size
           and report["source_samples"] == len(raw) // 4 and report["input_sha256"] == sha(raw)
           and report["zstandard_version"] == "1.5.7", "native scope, codec, exact data or resource limits differ")
    ensure(set(report["arms"]) == set(report["full_restores"]) == set(VARIANTS), "missing one or more preregistered native strategies")
    audited = {mode: verified_arm(path, raw, parsed, mode, report["arms"][mode], report["full_restores"][mode]) for mode in VARIANTS}
    ensure(len({cell["retained"]["inline_bytes"] for cell in audited.values()}) == 1,
           "the common Rust Directory type reported inconsistent inline size")
    return {"archive_sha256": sha(blob), "archive_bytes": len(blob), "serialized_checkpoint_bytes": 0, "serialized_selector_bytes": 0,
            "untimed_preflight_read_bytes": {"archive_fingerprint": len(blob), "expected_reference": len(raw)},
            "packed_offset_restart_wire": expected_tags, "native_peak_rss_bytes": report["peak_rss_bytes"],
            "arms": audited, "timing_and_logical_crossover_contrasts_verified": crossovers(report)}


def native_synthetic(binary):
    matches = {}
    with tempfile.TemporaryDirectory(prefix="compress011-independent-synthetic-") as temp:
        root = Path(temp)
        for size in FRAME_SIZES:
            raw = forced_restart_source(size)
            raw_path = root / f"{size}.raw"
            archive_path = root / f"{size}.dfr8"
            raw_path.write_bytes(raw)
            archive_path.write_bytes(C009.control_wire(raw, size))
            process = subprocess.run([binary, archive_path, raw_path, str(size)], capture_output=True, timeout=30, check=True)
            report = json.loads(process.stdout)
            verified = verify_archive(archive_path, raw, size, report)
            selection = verified["arms"]["adaptive"]["selection"]
            ensure(selection["offset"]["mode"] == "u16_absolute" and selection["restart"]["mode"] == "u32_absolute",
                   "valid synthetic DFR8 did not exercise native restart fallback independently of offsets")
            matches[str(size)] = {"selection": selection, "verified_variants": list(verified["arms"]),
                                  "archive_sha256": verified["archive_sha256"],
                                  "full_restores": len(verified["arms"]),
                                  "seeks": sum(arm["exact_verified_requests"] for arm in verified["arms"].values())}
    return matches


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--source", type=Path)
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--frozen-commit")
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    if args.self_test:
        result = synthetic_arithmetic()
        if args.binary:
            result["actual_native_restart_fallback"] = native_synthetic(args.binary.resolve(strict=True))
        print(json.dumps(result, indent=2))
        return
    if not all((args.source, args.scratch, args.primary, args.binary, args.frozen_commit, args.receipt)):
        cli.error("verification requires source, scratch files, native binary, primary receipt, exact freeze and output receipt")
    output = {"frozen_commit": args.frozen_commit, "held_out_scored": False, "sizes": {}, "failures": []}
    try:
        output["protocol_sha256"] = frozen(args.frozen_commit)
        binary = args.binary.resolve(strict=True)
        output["binary_sha256"] = sha(binary.read_bytes())
        output["synthetic_arithmetic_controls"] = synthetic_arithmetic()
        primary_bytes = args.primary.read_bytes()
        primary = json.loads(primary_bytes)
        output["primary_receipt_sha256"] = sha(primary_bytes)
        output["primary_failures"] = primary["failures"]
        ensure(primary["frozen_commit"] == args.frozen_commit and primary["protocol_sha256"] == output["protocol_sha256"]
               and not primary["held_out_scored"] and primary["input_sha256"] == SOURCE.VOLTAGE_DIGEST
               and primary["source_zip_sha256"] == SOURCE.SOURCE_DIGEST and primary["source_rows"] == 4096
               and primary["binary_sha256"] == output["binary_sha256"]
               and 0 < primary["maximum_receiver_rss_bytes"] <= RSS_LIMIT
               and 0 < primary["wrapper_elapsed_ns"] <= WALL_LIMIT_NS
               and 0 < primary["wrapper_peak_rss_bytes"] <= RSS_LIMIT, "primary pins, data scope, binary or resources differ")
        ensure(primary["maximum_receiver_rss_bytes"] == max(size["peak_rss_bytes"] for size in primary["sizes"].values()),
               "wrapper peak native resident set differs from observed sizes")
        registered_bytes = (PARENT / "receipts" / "independent.json").read_bytes()
        prior = json.loads(registered_bytes)
        output["predecessor_receipt_sha256"] = sha(registered_bytes)
        ensure(not prior["held_out_scored"] and not prior["failures"] and prior["input_sha256"] == SOURCE.VOLTAGE_DIGEST,
               "predecessor source pin or scope differs")
        raw = SOURCE.derive_voltage(args.source)
        ensure(len(raw) == primary["input_bytes"] and sha(raw) == primary["input_sha256"]
               and raw == (args.scratch / "voltage.i32le").read_bytes(), "native comparison bytes differ from independent source projection")
        output["input_sha256"] = sha(raw)
        for size in FRAME_SIZES:
            try:
                name = str(size)
                result = verify_archive(args.scratch / f"{size}-global.dfr8", raw, size, primary["sizes"][name],
                                        prior["sizes"][name]["archive_sha256"])
                output["sizes"][name] = result
            except (KeyError, OSError, TypeError, ValueError, struct.error) as error:
                output["failures"].append({"frame_samples": size, "reason": str(error)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as error:
        output["failures"].append({"stage": "preflight", "reason": str(error)})
    output["independent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["independent_peak_rss_bytes"] > RSS_LIMIT:
        output["failures"].append({"stage": "resources", "reason": "independent process exceeded the 64 MiB bound"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(output['sizes'])} independently verified native sizes, {len(output['failures'])} failures")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
