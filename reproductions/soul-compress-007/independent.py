#!/usr/bin/env python3
"""Independently expand DFP7, audit exact restores and count bounded reads."""

import argparse
import hashlib
import importlib.util
import io
from itertools import accumulate, pairwise
import json
import math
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
FRAME_SIZES = (64, 256)
REQUESTS = tuple(range(0, 4096, 64)) + (1023,)
HEADER = struct.Struct("<4sBII")
PACKED = struct.Struct("<BHB")
MEMORY_CAP = 64 * 1024**2


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LEGACY = load("compress007_dfa4_oracle", HERE.parent / "soul-compress-004" / "verify.py")
SOURCE = load("compress007_voltage_oracle", HERE.parent / "soul-compress-005" / "independent.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact protocol commit")
    relative = "reproductions/soul-compress-007/"
    for name in ("PROTOCOL.md", "independent.py"):
        reference = subprocess.check_output(["git", "show", f"{revision}:{relative}{name}"], cwd=HERE)
        require(reference == (HERE / name).read_bytes(), f"{name} differs from the reviewed revision")
    return sha((HERE / "PROTOCOL.md").read_bytes())


class ReadLog(io.BytesIO):
    """Record actual positive byte reads, excluding offset-only seek calls."""

    def __init__(self, archive):
        super().__init__(archive)
        self.read_log = []

    def read(self, size=-1):
        start = self.tell()
        data = super().read(size)
        if data:
            self.read_log.append((start, len(data)))
        return data


class PackedDirectory(NamedTuple):
    layout: LEGACY.Layout
    index_bytes: int
    width: int
    padding_bits: int


def read_pack(stream):
    end = stream.seek(0, io.SEEK_END)
    require(HEADER.size <= end <= 32 * 1024, "DFP7 archive extent outside limits")
    stream.seek(0)
    signature, exponent, samples, checksum = HEADER.unpack(LEGACY._read_exact(stream, HEADER.size))
    require(signature == b"DFP7" and 2**exponent in FRAME_SIZES and 0 <= samples <= 4096,
            "invalid DFP7 header")
    frame_size = 2**exponent
    frames = (samples + frame_size - 1) // frame_size
    later = max(frames - 1, 0)
    offsets = ()
    width = packed_extent = pad = index_bytes = 0
    if later:
        mode, minimum, width = PACKED.unpack(LEGACY._read_exact(stream, PACKED.size))
        require(mode == 3 and minimum > 0 and width <= 16, "invalid DFP7 index parameters")
        packed_extent = (later * width + 7) // 8
        values = LEGACY._read_exact(stream, packed_extent)
        full = int.from_bytes(values, "little")
        pad = packed_extent * 8 - later * width
        require(full >> (later * width) == 0, "nonzero DFP7 index padding")
        mask = (1 << width) - 1
        gaps = tuple(minimum + ((full >> (width * i)) & mask) for i in range(later))
        require(min(gaps) == minimum and max(gaps) <= 65535
                and (max(gaps) - minimum).bit_length() == width, "noncanonical DFP7 gap parameters")
        offsets = tuple(accumulate(gaps))
        index_bytes = PACKED.size + packed_extent
    predecessors = LEGACY._word_array(stream, later)
    checksums = LEGACY._word_array(stream, frames)
    base = stream.tell()
    starts = (0, *offsets) if frames else ()
    lengths = tuple(b - a for a, b in pairwise((*starts, end - base)))
    require(frames or end == base, "unexpected empty DFP7 payload")
    bound = LEGACY.ADAPTER.BACKEND._zstd().ZSTD_compressBound
    for i, length in enumerate(lengths):
        rows = min(frame_size, samples - i * frame_size)
        require(0 < length <= bound(rows * 4), "invalid DFP7 frame span")
    layout = LEGACY.Layout(frame_size, samples, checksum, base, lengths, starts,
                           (0, *predecessors) if frames else (), checksums)
    return PackedDirectory(layout, index_bytes, width, pad)


def encode_from_dfa4(dfa):
    layout = LEGACY._layout(io.BytesIO(dfa))
    gaps = layout.frame_lengths[:-1]
    new_index = b""
    if gaps:
        minimum = min(gaps)
        width = (max(gaps) - minimum).bit_length()
        bits = sum((value - minimum) << (width * i) for i, value in enumerate(gaps))
        new_index = PACKED.pack(3, minimum, width) + bits.to_bytes((width * len(gaps) + 7) // 8, "little")
    return b"DFP7" + dfa[4:HEADER.size] + new_index + dfa[HEADER.size + 4 * len(gaps):]


def expand_to_dfa4(blob, directory):
    layout, index_bytes, _, _ = directory
    offsets = layout.frame_offsets[1:]
    payload = blob[HEADER.size + index_bytes:]
    return b"DFA4" + blob[4:HEADER.size] + struct.pack(f"<{len(offsets)}I", *offsets) + payload


def read_frame(stream, layout, frame):
    stream.seek(layout.payload_base + layout.frame_offsets[frame])
    wire = LEGACY._read_exact(stream, layout.frame_lengths[frame])
    decoded = LEGACY.ADAPTER._inflate(wire, layout.frame_rows(frame) * 4)
    word = layout.predecessors[frame]
    values = []
    for residual, in struct.iter_unpack("<I", decoded):
        word = (word + residual) % 2**32
        values.append(word)
    raw = struct.pack(f"<{len(values)}I", *values)
    require(zlib.crc32(raw) == layout.frame_crcs[frame], "DFP7 local CRC differs")
    return raw


def full_restore(stream, directory):
    layout = directory.layout
    result = bytearray()
    for frame in range(len(layout.frame_lengths)):
        previous = int.from_bytes(result[-4:], "little")
        require(previous == layout.predecessors[frame], "DFP7 restart word differs from preceding frame")
        result.extend(read_frame(stream, layout, frame))
    require(zlib.crc32(result) == layout.archive_crc, "DFP7 archive CRC differs")
    return bytes(result)


def chunk(stream, start, rows, directory=None):
    parsed = read_pack(stream) if directory is None else directory
    layout = parsed.layout
    end = start + rows
    require(0 <= start < end <= layout.samples, "DFP7 request outside declared samples")
    indices = list(range(start // layout.frame_size, (end - 1) // layout.frame_size + 1))
    result = bytearray()
    trace_at_payload = len(stream.read_log)
    for frame in indices:
        raw = read_frame(stream, layout, frame)
        base = frame * layout.frame_size
        result.extend(raw[max(0, start - base) * 4:min(len(raw), (end - base) * 4)])
    payload_ranges = [(layout.payload_base + layout.frame_offsets[i], layout.frame_lengths[i]) for i in indices]
    require(stream.read_log[trace_at_payload:] == payload_ranges, "read span does not match requested frames")
    reads = {
        "start": start, "rows": rows, "touched_frames": indices,
        "decoded_rows": sum(layout.frame_rows(i) for i in indices),
        "metadata_bytes": sum(length for _, length in stream.read_log[:trace_at_payload]),
        "payload_bytes": sum(length for _, length in payload_ranges), "payload_spans": payload_ranges,
    }
    return bytes(result), reads


def changed(archive, index, scalar):
    return archive[:index] + bytes([archive[index] ^ scalar]) + archive[index + 1:]


def expect_rejection(operation, text):
    try:
        operation()
    except ValueError as error:
        require(text in str(error), f"wrong corruption rejection: {error}")
    else:
        raise ValueError("corrupt input passed the requested verification")


def check_corruption(packed, raw, directory):
    layout = directory.layout
    if len(layout.frame_lengths) < 2:
        return {}
    detect = {}
    for name, mutation, reason in (
        ("bad_magic", changed(packed, 0, 1), "header"),
        ("unknown_index_mode", changed(packed, HEADER.size, 1), "index parameters"),
        ("zero_index_minimum", packed[:HEADER.size + 1] + bytes(2) + packed[HEADER.size + 3:], "index parameters"),
        ("width_out_of_range", changed(packed, HEADER.size + 3, 128), "index parameters"),
    ):
        expect_rejection(lambda: read_pack(ReadLog(mutation)), reason)
        detect[name] = "rejected during setup"
    expect_rejection(lambda: read_pack(ReadLog(packed[:HEADER.size + 2])), "Truncated")
    detect["truncated_index"] = "rejected during setup"
    expect_rejection(lambda: read_pack(ReadLog(packed[:layout.payload_base])), "frame span")
    detect["missing_all_payload"] = "rejected during setup"
    for start, rows in ((-1, 1), (0, 0), (layout.samples - 1, 2)):
        expect_rejection(lambda: chunk(ReadLog(packed), start, rows), "outside declared samples")
    detect["invalid_request_ranges"] = "rejected before payload reads"
    if directory.padding_bits:
        mutation = changed(packed, HEADER.size + directory.index_bytes - 1, 128)
        expect_rejection(lambda: read_pack(ReadLog(mutation)), "index padding")
        detect["nonzero_packing_pad"] = "rejected during setup"
    second_frame = layout.payload_base + layout.frame_offsets[1]
    for name, location, reason in (
        ("second_frame_restart", HEADER.size + directory.index_bytes, "CRC"),
        ("second_frame_checksum", HEADER.size + directory.index_bytes + 4 * (len(layout.frame_lengths) - 1) + 4, "CRC"),
        ("second_frame_payload", second_frame, "regular Zstandard frame"),
    ):
        mutation = changed(packed, location, 1)
        first, first_reads = chunk(ReadLog(mutation), 0, layout.frame_size)
        require(first == raw[:layout.frame_size * 4] and first_reads["touched_frames"] == [0],
                "corruption in a skipped frame affected the selected range")
        expect_rejection(lambda: chunk(ReadLog(mutation), layout.frame_size, 1), reason)
        detect[name] = "first frame exact, corruption rejected when second frame touched"
    mutation = changed(packed, 9, 1)
    local, _ = chunk(ReadLog(mutation), 0, layout.frame_size)
    require(local == raw[:layout.frame_size * 4], "archive-wide checksum unexpectedly applies to chunk")
    expect_rejection(lambda: full_restore(ReadLog(mutation), read_pack(ReadLog(mutation))), "CRC")
    detect["whole_archive_checksum"] = "first frame exact, full restore rejected"
    return detect


def audit_size(packed, raw, size, previous):
    # Compare the entire layout and restorable recurrence with the frozen independent DFA4 writer.
    dfa = LEGACY.encode(raw, size)
    require(len(dfa) == previous["archive_bytes"] and sha(dfa) == previous["archive_sha256"],
            "registered DFA4 archive identity differs")
    setup = ReadLog(packed)
    directory = read_pack(setup)
    layout = directory.layout
    require(layout.frame_size == size and layout.samples == len(raw) // 4,
            "packed archive covers wrong source rows or partition")
    require(expand_to_dfa4(packed, directory) == dfa and encode_from_dfa4(dfa) == packed,
            "DFP7 does not pay for the expected canonical packed directory and unchanged tail")
    require(full_restore(ReadLog(packed), directory) == LEGACY.decode(dfa) == raw, "full exact restore differs")
    metadata = sum(length for _, length in setup.read_log)
    require(metadata == layout.payload_base and sum(layout.frame_lengths) + metadata == len(packed),
            "serialized metadata extent or payload count differs")
    frame_hashes = [sha(packed[layout.payload_base + off:layout.payload_base + off + length])
                    for off, length in zip(layout.frame_offsets, layout.frame_lengths, strict=True)]
    require(frame_hashes == previous["frame_sha256"], "one or more original residual frames changed")
    output = bytearray()
    traces = []
    for start in REQUESTS:
        fresh, trace = chunk(ReadLog(packed), start, 64)
        reused, reused_trace = chunk(ReadLog(packed), start, 64, directory=directory)
        source = raw[start * 4:(start + 64) * 4]
        legacy, legacy_trace = LEGACY.chunk(dfa, start, 64)
        require(fresh == reused == source == legacy, "fresh/reused/canonical reference chunk differs")
        paid = trace["payload_bytes"]
        require(reused_trace == {**trace, "metadata_bytes": 0} == {
            "start": start, "rows": legacy_trace["request_rows"], "touched_frames": legacy_trace["frames_read"],
            "decoded_rows": legacy_trace["decoded_rows"], "payload_bytes": legacy_trace["payload_bytes_read"],
            "metadata_bytes": 0, "payload_spans": trace["payload_spans"],
        } and trace["metadata_bytes"] == metadata and paid > 0, "chunk read accounting differs")
        traces.append({**trace, "chunk_sha256": sha(fresh)})
        output.extend(fresh)
    number = len(traces)
    payload = sum(row["payload_bytes"] for row in traces)
    original_metadata = metadata + len(dfa) - len(packed)
    return {
        "archive_bytes": len(packed), "archive_sha256": sha(packed), "full_exact": True,
        "source_dfa4_archive_bytes": len(dfa), "source_dfa4_archive_sha256": sha(dfa),
        "input_sha256": sha(raw),
        "index_bytes": directory.index_bytes, "offset_tag_bytes": int(bool(directory.index_bytes)),
        "offset_minimum_bytes": 2 * bool(directory.index_bytes), "offset_width_bytes": int(bool(directory.index_bytes)),
        "offset_bits_per_delta": directory.width, "offset_padding_bits": directory.padding_bits,
        "packed_directory_bytes": metadata, "dfa4_directory_bytes": original_metadata,
        "restart_bytes": 4 * (len(layout.frame_lengths) - 1), "frame_crc_bytes": 4 * len(layout.frame_lengths),
        "payload_bytes": sum(layout.frame_lengths), "all_prior_frame_digests_match": True,
        "independent_attributed_layout_bytes": {
            "packed": measured_python_graph(layout), "raw": measured_python_graph(LEGACY._layout(io.BytesIO(dfa))),
        },
        "exact_request_count_per_strategy": number, "request_output_sha256": sha(output),
        "payload_read_bytes_per_strategy": payload, "touched_frames_per_strategy": sum(len(r["touched_frames"]) for r in traces),
        "decoded_rows_per_strategy": sum(r["decoded_rows"] for r in traces),
        "logical_reads": {
            "dfa4_reread": original_metadata * number + payload, "dfa4_reuse": original_metadata + payload,
            "dfp7_reread": metadata * number + payload, "dfp7_reuse": metadata + payload,
        },
        "requests": traces,
    }


def measured_python_graph(layout):
    sizes = {}
    waiting = [layout]
    while waiting:
        node = waiting.pop()
        if id(node) not in sizes:
            sizes[id(node)] = sys.getsizeof(node)
            if isinstance(node, tuple):
                waiting.extend(node)
    return sum(sizes.values())


def read_breakdown(row, expected, label):
    require(all(row.get(field, 0) == count for field, count in expected.items()),
            f"{label} component read count differs")
    require(row.get("total_bytes", 0) == sum(expected.values()), f"{label} total bytes differs")


def audit_receiver(primary, verified):
    arms = primary["arms"]
    methods = {"raw_reread", "raw_reuse", "packed_reread", "packed_reuse"}
    require(set(arms) == methods, "receiver did not score all four expected arms")
    restored, streams = {}, {}
    require(set(primary["archives"]) == {"raw", "packed"}, "primary archives do not match required layouts")
    for archive_kind, archive in primary["archives"].items():
        packed = archive_kind == "packed"
        indexed = verified["index_bytes"] if packed else verified["restart_bytes"]
        parts = {"header_bytes": HEADER.size, "index_bytes": indexed, "restart_bytes": verified["restart_bytes"],
                 "checksum_bytes": verified["frame_crc_bytes"], "payload_bytes": verified["payload_bytes"]}
        read_breakdown(archive, parts, archive_kind + " full restore")
        require(archive["archive_sha256"] == verified["archive_sha256" if packed else "source_dfa4_archive_sha256"]
                and archive["restored_sha256"] == verified["input_sha256"] and archive["restored_ns"] >= 0,
                f"{archive_kind} full restoration digest or timing differs")
    require(primary["archives"]["raw"]["frame_lengths"] == primary["archives"]["packed"]["frame_lengths"],
            "primary archive frame extent changed")
    for name, arm in arms.items():
        kind, mode = name.split("_")
        identifier = f"{'dfp7' if kind == 'packed' else 'dfa4'}_{mode}"
        directory_bytes = verified["packed_directory_bytes" if kind == "packed" else "dfa4_directory_bytes"]
        parts = {
            "header_bytes": HEADER.size,
            "index_bytes": directory_bytes - HEADER.size - verified["restart_bytes"] - verified["frame_crc_bytes"],
            "restart_bytes": verified["restart_bytes"],
            "checksum_bytes": verified["frame_crc_bytes"],
        }
        no_metadata = dict.fromkeys(parts, 0)
        setup = arm["setup_reads"] or {}
        read_breakdown(setup, {**(parts if mode == "reuse" else no_metadata), "payload_bytes": 0}, name + " setup")
        semantic_bytes = HEADER.size + verified["restart_bytes"] * 2 + verified["frame_crc_bytes"] + 8
        require(arm["retained"]["semantic_bytes"] == (semantic_bytes if mode == "reuse" else 0),
                f"{name} defined logical cache state differs")
        by_graph = verified["independent_attributed_layout_bytes"][kind] if mode == "reuse" else 0
        require(arm["retained"]["attributed_python_bytes"] == by_graph,
                f"{name} attributed Python layout differs")
        cumulative = setup.get("total_bytes", 0)
        first_total = None
        for actual, expected in zip(arm["requests"], verified["requests"], strict=True):
            immutable = {
                "start": expected["start"], "rows": expected["rows"],
                "first_frame": expected["touched_frames"][0], "last_frame": expected["touched_frames"][-1],
                "decoded_rows": expected["decoded_rows"], "sha256": expected["chunk_sha256"],
            }
            require(all(actual.get(key) == value for key, value in immutable.items()),
                    f"{name} request frame boundaries or exact bytes differ")
            offset_change = directory_bytes - verified["packed_directory_bytes"]
            require(actual["payload_spans"] == [[start + offset_change, length] for start, length in expected["payload_spans"]],
                    f"{name} absolute read-span coordinates touch unrelated bytes")
            read_breakdown(actual, {**(parts if mode == "reread" else no_metadata),
                                    "payload_bytes": expected["payload_bytes"]}, name + " chunk")
            cumulative += actual["total_bytes"]
            if first_total is None:
                first_total = cumulative
        require(cumulative == verified["logical_reads"][identifier], f"{name} aggregate reads differ")
        read_breakdown(arm["totals"], {component: setup.get(component, 0) + sum(row[component] for row in arm["requests"])
                                      for component in (*parts, "payload_bytes")}, name + " whole workload")
        require(arm["totals"]["decoded_rows"] == verified["decoded_rows_per_strategy"], "workload decoded row total differs")
        require(len(arm["measurements"]) == 5, f"{name} timing count differs")
        for timing in arm["measurements"]:
            measured = timing["request_ns"]
            require(len(measured) == len(verified["requests"]) and all(value >= 0 for value in measured),
                    f"{name} requests timed incorrectly")
            require(timing["validation_ns"] >= 0 and (mode == "reuse" or timing["validation_ns"] == 0)
                    and timing["open_ns"] >= 0 and timing["setup_ns"] == timing["open_ns"] + timing["validation_ns"]
                    and timing["workload_ns"] == timing["setup_ns"] + sum(measured)
                    and 30_000_000_000 >= timing["harness_ns"] >= timing["workload_ns"], f"{name} timing boundaries differ")
        streams[name] = arm["measurements"]
        restored[name] = {"exact_chunk_digests": len(verified["requests"]),
                          "cold_first_request_bytes": first_total, "logical_read_bytes": cumulative,
                          "median_validation_ns": statistics.median(row["validation_ns"] for row in arm["measurements"]),
                          "median_setup_ns": statistics.median(row["setup_ns"] for row in arm["measurements"]),
                          "median_workload_ns": statistics.median(row["workload_ns"] for row in arm["measurements"]),
                          "median_harness_ns": statistics.median(row["harness_ns"] for row in arm["measurements"]),
                          "attributed_python_bytes": by_graph,
                          "semantic_bytes": semantic_bytes if mode == "reuse" else 0}
    for name, (left, right) in {
        "reuse_raw": ("raw_reread", "raw_reuse"), "reuse_packed": ("packed_reread", "packed_reuse"),
        "pack_reread": ("raw_reread", "packed_reread"), "pack_reuse": ("raw_reuse", "packed_reuse"),
    }.items():
        def logical(arm):
            before = arm["setup_reads"]["total_bytes"]
            return list(accumulate([r["total_bytes"] for r in arm["requests"]], initial=before))[1:]

        def temporal(timing):
            return list(accumulate(timing["request_ns"], initial=timing["setup_ns"]))[1:]

        def crossing(left_prefix, right_prefix):
            differences = [a - b for a, b in zip(left_prefix, right_prefix, strict=True)]
            strict = [i for i, delta in enumerate(differences, 1) if delta > 0]
            last_tie_or_loss = max((i for i, delta in enumerate(differences, 1) if delta <= 0), default=0)
            return {"first_strict": strict[0] if strict else None,
                    "strict_for_suffix": last_tie_or_loss + 1 if last_tie_or_loss < len(differences) else None,
                    "left_minus_right": differences[-1]}

        require(crossing(logical(arms[left]), logical(arms[right])) == primary["logical_crossovers"][name],
                f"{name} logical crossover differs")
        timelines = [crossing(temporal(a), temporal(b)) for a, b in zip(streams[left], streams[right], strict=True)]
        require(timelines == primary["timing_crossovers"][name], f"{name} timing crossover differs")
    return restored


def verify_previous_reuse(verified, previous):
    required = {
        "archive_bytes": verified["source_dfa4_archive_bytes"],
        "archive_sha256": verified["source_dfa4_archive_sha256"],
        "serialized_directory_bytes": verified["dfa4_directory_bytes"],
        "output_sha256": verified["request_output_sha256"],
        "verified_requests_per_arm": verified["exact_request_count_per_strategy"],
        "decoded_rows_per_arm": verified["decoded_rows_per_strategy"],
        "frame_reads_per_arm": verified["touched_frames_per_strategy"],
        "logical_payload_bytes_per_arm": verified["payload_read_bytes_per_strategy"],
    }
    require(all(previous[field] == value for field, value in required.items()), "COMPRESS-005 DFA4 workload disagrees")
    for mode in ("reread", "reuse"):
        require(previous["logical_read_bytes"][mode] == verified["logical_reads"][f"dfa4_{mode}"],
                f"COMPRESS-005 raw {mode} total disagrees")
    fields = ("start", "rows", "touched_frames", "decoded_rows", "payload_bytes")
    for old, actual in zip(previous["independent_expected_requests"], verified["requests"], strict=True):
        require(all(old[field] == actual[field] for field in fields)
                and old["metadata_bytes"] == verified["dfa4_directory_bytes"], "COMPRESS-005 request trace differs")


def self_test():
    corruptions = {}
    for size in FRAME_SIZES:
        for n in (0, 1, size, size + 1, size * 4 + 9):
            raw = struct.pack(f"<{n}I", *(i * i if i < size * 2 else i * 61 for i in range(n)))
            dfa = LEGACY.encode(raw, size)
            archive = encode_from_dfa4(dfa)
            directory = read_pack(ReadLog(archive))
            require(expand_to_dfa4(archive, directory) == dfa and LEGACY.decode(dfa) == raw,
                    "small or partial synthetic DFP7 inverse differs")
            if n > size:
                require(chunk(ReadLog(archive), size - 1, 2)[0] == raw[(size - 1) * 4:(size + 1) * 4],
                        "cross-frame synthetic restore differs")
                corruptions.update(check_corruption(archive, raw, directory))
        raw = struct.pack("<4096I", *(int(math.sin(i / 13)*32_000) % 2**32 for i in range(4096)))
        old = LEGACY.encode(raw, size)
        metadata = LEGACY.audit(old, raw, size)
        archive = encode_from_dfa4(old)
        audit_size(archive, raw, size, metadata)
        corruptions.update(check_corruption(archive, raw, read_pack(ReadLog(archive))))
    print("Synthetic DFP7 full, bounded chunk, corruption and logical-read checks passed.")
    return corruptions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--frozen-commit")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--primary", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not all((args.frozen_commit, args.source, args.archives, args.primary, args.receipt)):
        parser.error("independent scoring requires freeze, source, scratch archives and both receipts")
    protocol = verify_freeze(args.frozen_commit)
    controls = self_test()
    raw = SOURCE.derive_voltage(args.source)
    previous = json.loads((HERE.parent / "soul-compress-004" / "receipts" / "independent.json").read_bytes())
    require(previous["input_sha256"] == SOURCE.VOLTAGE_DIGEST, "legacy independent input pin differs")
    reuse_receipt = (HERE.parent / "soul-compress-005" / "receipts" / "independent.json").read_bytes()
    reuse_ref = json.loads(reuse_receipt)
    require(reuse_ref["input_sha256"] == SOURCE.VOLTAGE_DIGEST and not reuse_ref["held_out_scored"]
            and not reuse_ref["failures"], "COMPRESS-005 independent workload scope differs")
    primary_bytes = args.primary.read_bytes()
    primary = json.loads(primary_bytes)
    require(primary["frozen_commit"] == args.frozen_commit and primary["protocol_sha256"] == protocol
            and not primary["held_out_scored"] and primary["input_sha256"] == SOURCE.VOLTAGE_DIGEST
            and primary["input_bytes"] == len(raw) and 0 < primary["peak_rss_bytes"] <= MEMORY_CAP
            and 0 < primary["receiver_elapsed_ns"] <= 30_000_000_000, "primary receipt freeze, scope or resources differ")
    results, failures = {}, []
    for size in FRAME_SIZES:
        try:
            packed = (args.archives / f"{size}.dfp7").read_bytes()
            verified = audit_size(packed, raw, size, previous["sizes"][str(size)])
            reference = (args.archives / f"{size}.dfa4").read_bytes()
            require(sha(reference) == verified["source_dfa4_archive_sha256"], "native baseline archive digest differs")
            verify_previous_reuse(verified, reuse_ref["results"][str(size)])
            verified["previous_dfa4_workload_match"] = True
            verified["receiver_audit"] = audit_receiver(primary["sizes"][str(size)], verified)
            results[str(size)] = verified
        except (KeyError, ValueError, OSError, struct.error) as error:
            failures.append({"frame_size": size, "reason": str(error)})
    rss_unit = 1 if platform.system() == "Darwin" else 1024
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * rss_unit
    if peak > MEMORY_CAP:
        failures.append({"reason": "independent receiver exceeded the prescribed 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps({
        "frozen_commit": args.frozen_commit, "protocol_sha256": protocol, "held_out_scored": False,
        "source_sha256": SOURCE.SOURCE_DIGEST, "input_sha256": SOURCE.VOLTAGE_DIGEST, "scored_voltage_rows": 4096,
        "independent_peak_rss_bytes": peak, "primary_receipt_sha256": sha(primary_bytes),
        "comp005_independent_receipt_sha256": sha(reuse_receipt), "synthetic_corruptions": controls,
        "sizes": results, "primary_failures": primary["failures"], "failures": failures,
    }, indent=2) + "\n")
    print(f"{len(results)} independently verified DFP7 layouts, {len(failures)} failures")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
