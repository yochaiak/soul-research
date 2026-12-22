#!/usr/bin/env python3
"""Independently audit DFR8 selection, complete archives and direct read spans."""

import argparse
import hashlib
import importlib.util
import io
from itertools import accumulate, pairwise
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


HERE = Path(__file__).resolve().parent
OLDER = HERE.parent / "soul-compress-007"
FRAME_SIZES = (64, 256)
REQUEST_STARTS = tuple(range(0, 4096, 64)) + (1023,)
RUNTIME = "3.11.13"
MEMORY_LIMIT = 64 * 1024**2
WALL_LIMIT_NS = 30 * 10**9
U32 = 2**32
HEADER = struct.Struct("<4sBII")
OFFSET_PARAMETERS = struct.Struct("<BHB")
GROUP_WORDS = 8
RESTART_MODES = {0x10: "global", 0x11: "block", 0x12: "law"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C007 = load("compress008_prior_independent", OLDER / "independent.py")
SOURCE = C007.SOURCE
DFA4 = C007.LEGACY


def ensure(assertion, reason):
    if not assertion:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def frozen(revision):
    ensure(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact protocol commit")
    for path in (HERE / "PROTOCOL.md", HERE / "independent.py", OLDER / "independent.py",
                 OLDER / "receipts" / "independent.json", OLDER.parent / "soul-compress-005" / "independent.py",
                 OLDER.parent / "soul-compress-004" / "verify.py"):
        relative = path.relative_to(HERE.parent.parent)
        pinned = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=HERE)
        ensure(sha(pinned) == sha(path.read_bytes()), f"{relative} differs from frozen revision")
    code = load("compress008_primary", HERE / "run.py")
    digest = sha((HERE / "PROTOCOL.md").read_bytes())
    ensure(code.assert_frozen(revision) == digest, "producer protocol commitment differs")
    return digest, code


class PhysicalReads:
    """Observe actual unbuffered reads, including their physical file coordinates."""

    def __init__(self, handle):
        self.handle = handle
        self.read_log = []

    def seek(self, offset, whence=0):
        return self.handle.seek(offset, whence)

    def tell(self):
        return self.handle.tell()

    def read(self, size=-1):
        begin = self.tell()
        result = self.handle.read(size)
        if result:
            self.read_log.append((begin, len(result)))
        return result


class SectionReads:
    def __init__(self, stream):
        self.stream = stream
        self.wire = bytearray()

    def read(self, count):
        result = self.stream.read(count)
        self.wire.extend(result)
        return result


def exact(stream, size):
    value = stream.read(size)
    ensure(len(value) == size, "short directory or frame read")
    return value


def words(wire):
    return tuple(word for word, in struct.iter_unpack("<I", wire))


def word_bytes(values):
    return b"".join(value.to_bytes(4, "little") for value in values)


def take_centered(stream, count, minimum, width, word_limit):
    ensure(count > 0 and 0 <= width <= word_limit.bit_length(), "invalid centered field width or count")
    used_bits = count * width
    width_mask = (1 << width) - 1
    wire = exact(stream, (used_bits + 7) // 8)
    body = int.from_bytes(wire, "little")
    ensure(body >> used_bits == 0, "nonzero canonical packed padding")
    values = tuple(minimum + ((body >> (width * i)) & width_mask) for i in range(count))
    ensure(min(values) == minimum and max(values) <= word_limit
           and (max(values) - minimum).bit_length() == width, "centered width or minimum is noncanonical")
    return values


def put_centered(values):
    minimum = min(values)
    width = (max(values) - minimum).bit_length()
    body = sum((word - minimum) << (i * width) for i, word in enumerate(values))
    return struct.pack("<IB", minimum, width) + body.to_bytes((len(values) * width + 7) // 8, "little")


def unsigned_vint(value):
    out = bytearray()
    while value >= 128:
        value, low = divmod(value, 128)
        out.append(128 + low)
    out.append(value)
    return bytes(out)


def write_signed(coefficient):
    ensure(-2**63 <= coefficient < 2**63, "coefficient outside signed 64-bit range")
    return unsigned_vint(2 * coefficient if coefficient >= 0 else -2 * coefficient - 1)


def take_signed(stream):
    digits = bytearray()
    for _ in range(5):
        byte = exact(stream, 1)[0]
        digits.append(byte)
        if byte < 128:
            number = sum((digit & 127) * 128**i for i, digit in enumerate(digits))
            ensure(number < 2**64 and unsigned_vint(number) == digits, "noncanonical or oversized law coefficient")
            return number // 2 if number % 2 == 0 else -(number + 1) // 2
    raise ValueError("unterminated law coefficient")


def blocks(values):
    return ((i, values[i:i + GROUP_WORDS]) for i in range(0, len(values), GROUP_WORDS))


def direct_witness(values):
    attempts, proposals = 0, []
    for offset, group in blocks(values):
        first = tuple(b - a for a, b in pairwise(group))
        second = tuple(b - a for a, b in pairwise(first))
        for degree, differences in ((1, first), (2, second)):
            if len(group) < degree + 2:
                continue
            attempts += 1
            if len(set(differences)) == 1:
                coefficients = [group[0], first[0]] + ([second[0]] if degree == 2 else [])
                proposals.append({"scope": "group", "start": offset, "count": len(group),
                                  "degree": degree, "coefficients": coefficients})
    ensure(attempts <= 16, "law attempt cap exceeded")
    return {"attempted": attempts, "refused": attempts - len(proposals), "proposals": proposals}


def group_law(coefficients, count):
    first, delta = coefficients[:2]
    change = coefficients[2] if len(coefficients) == 3 else 0
    ensure(0 <= first < U32 and abs(delta) < U32 and abs(change) < 2 * U32 - 1,
           "law parameters outside frozen witness bounds")
    out = []
    for _ in range(count):
        ensure(0 <= first < U32, "nonwrapping law emitted a value outside u32")
        out.append(first)
        first += delta
        delta += change
    return tuple(out)


def candidate_wires(mode, values, proposals=None):
    if proposals is None:
        proposals = direct_witness(values)["proposals"]
    result = []
    for start, group in blocks(values):
        trials = {0: bytes([0]) + word_bytes(group), 1: bytes([1]) + put_centered(group)}
        if mode in ("law", "engine"):
            for proposal in proposals:
                if proposal["start"] != start:
                    continue
                tag = 1 + proposal["degree"]
                cof = proposal["coefficients"]
                ensure(tag in (2, 3) and group_law(cof, len(group)) == tuple(group), "reconstruction differs from witnesses")
                trials[tag] = bytes([tag]) + b"".join(write_signed(value) for value in cof)
        chosen = min(trials, key=lambda tag: (len(trials[tag]), tag))
        result.append((start, len(group), chosen, trials))
    return result


def encode_restart(mode, values, proposals=None):
    if mode == "dfp7":
        return word_bytes(values)
    if not values:
        return b""
    if mode == "global":
        return bytes([0x10]) + put_centered(values)
    ensure(mode in ("block", "law", "engine"), "unexpected restart mode")
    tag = 0x11 if mode == "block" else 0x12
    return bytes([tag]) + b"".join(trials[selected] for _, _, selected, trials in candidate_wires(mode, values, proposals))


def take_centered_words(stream, count):
    minimum, width = struct.unpack("<IB", exact(stream, 5))
    return take_centered(stream, count, minimum, width, U32 - 1)


def decode_restart(stream, count):
    if not count:
        return "empty", ()
    outer = exact(stream, 1)[0]
    ensure(outer in RESTART_MODES, "unknown restart table mode")
    mode = RESTART_MODES[outer]
    if mode == "global":
        return mode, take_centered_words(stream, count)
    out = []
    while len(out) < count:
        length = min(GROUP_WORDS, count - len(out))
        tag = exact(stream, 1)[0]
        if tag == 0:
            out.extend(words(exact(stream, 4 * length)))
        elif tag == 1:
            out.extend(take_centered_words(stream, length))
        else:
            ensure(mode == "law" and tag in (2, 3) and length >= tag + 1, "invalid or underspecified block law tag")
            out.extend(group_law([take_signed(stream) for _ in range(tag)], length))
    return mode, tuple(out)


class Directory(NamedTuple):
    layout: DFA4.Layout
    index_wire: bytes
    restart_wire: bytes
    restart_mode: str


def offsets(stream, count):
    if not count:
        return (), b""
    prefix = exact(stream, OFFSET_PARAMETERS.size)
    mode, minimum, width = OFFSET_PARAMETERS.unpack(prefix)
    ensure(mode == 3 and minimum > 0, "invalid offset mode or minimum")
    gaps = take_centered(stream, count, minimum, width, 65535)
    absolute = tuple(accumulate(gaps))
    ensure(absolute[-1] < U32, "expanded frame offset out of range")
    packed = put_centered(gaps)
    ensure(packed[:2] + packed[4:5] == prefix[1:], "offset minimum or width bytes differ")
    return absolute, prefix + packed[5:]


def assemble_layout(stream, end, size, samples, checksum, starts, restart_values):
    frames = (samples + size - 1) // size
    checksums = words(exact(stream, 4 * frames))
    base = stream.tell()
    ensure(end == base or frames > 0, "unexpected payload in empty archive")
    coordinates = (0, *starts) if frames else ()
    lengths = tuple(right - left for left, right in pairwise((*coordinates, end - base)))
    for i, length in enumerate(lengths):
        bound = DFA4.ADAPTER.BACKEND._zstd().ZSTD_compressBound(4 * min(size, samples - i * size))
        ensure(0 < length <= bound, "invalid frame extent")
    return DFA4.Layout(size, samples, checksum, base, lengths, coordinates,
                       (0, *restart_values) if frames else (), checksums)


def directory(stream):
    end = stream.seek(0, 2)
    stream.seek(0)
    ensure(HEADER.size <= end <= 32 * 1024, "archive extent outside declared limits")
    magic, exponent, samples, checksum = HEADER.unpack(exact(stream, HEADER.size))
    ensure(magic in (b"DFP7", b"DFR8") and exponent in (6, 8) and samples <= 4096, "invalid archive header")
    size = 1 << exponent
    count = max(0, (samples + size - 1) // size - 1)
    starts, indexed = offsets(stream, count)
    if magic == b"DFP7":
        original = exact(stream, 4 * count)
        restart = words(original)
        mode = "dfp7"
    else:
        section = SectionReads(stream)
        mode, restart = decode_restart(section, count)
        original = bytes(section.wire)
    layout = assemble_layout(stream, end, size, samples, checksum, starts, restart)
    return Directory(layout, indexed, original, mode)


def restored_parent(wire, parsed):
    origin = HEADER.size + len(parsed.index_wire)
    restarts = word_bytes(parsed.layout.predecessors[1:])
    return b"DFP7" + wire[4:origin] + restarts + wire[origin + len(parsed.restart_wire):]


def frame_span(layout, index):
    return layout.payload_base + layout.frame_offsets[index], layout.frame_lengths[index]


def expected_frames(layout, start, rows):
    return range(start // layout.frame_size, (start + rows - 1) // layout.frame_size + 1)


def requested(stream, start, rows, cached=None):
    initial = len(stream.read_log)
    parsed = directory(stream) if cached is None else cached
    elapsed_meta = stream.read_log[initial:]
    layout = parsed.layout
    ensure(0 <= start < start + rows <= layout.samples, "invalid requested range")
    takes = expected_frames(layout, start, rows)
    body_at = len(stream.read_log)
    result = bytearray()
    for index in takes:
        output = C007.read_frame(stream, layout, index)
        word_origin = index * layout.frame_size
        result.extend(output[4 * max(0, start - word_origin):4 * (start + rows - word_origin)])
    spans = list(map(list, stream.read_log[body_at:]))
    ensure(spans == [list(frame_span(layout, i)) for i in takes], "read touched an unrelated frame or span")
    ensure(sum(length for _, length in elapsed_meta) == (layout.payload_base if cached is None else 0),
           "unexpected repeated metadata reads")
    summary = {"start": start, "rows": rows, "first_frame": takes[0], "last_frame": takes[-1],
               "decoded_rows": sum(layout.frame_rows(i) for i in takes), "sha256": sha(result),
               "payload_spans": spans, "payload_bytes": sum(read for _, read in spans)}
    return bytes(result), summary


def breakdown(parsed):
    return {"header_bytes": HEADER.size, "index_bytes": len(parsed.index_wire),
            "restart_bytes": len(parsed.restart_wire), "checksum_bytes": 4 * len(parsed.layout.frame_lengths),
            "payload_bytes": sum(parsed.layout.frame_lengths)}


def timing_series(cells):
    ensure(len(cells) == 5, "expected five measured repetitions")
    for bench in cells:
        times = bench["request_ns"]
        ensure(len(times) == len(REQUEST_STARTS) and all(value >= 0 for value in times), "invalid request timing count")
        ensure(bench["setup_ns"] == bench["open_ns"] + bench["validation_ns"]
               and bench["workload_ns"] == bench["setup_ns"] + sum(times)
               and 0 <= bench["workload_ns"] <= bench["harness_ns"] <= WALL_LIMIT_NS,
               "invalid measured setup, work or harness boundary")
    return {f"median_{name}": statistics.median([bench[name] for bench in cells])
            for name in ("validation_ns", "setup_ns", "workload_ns", "harness_ns")}


def check_components(observed, expected, name):
    ensure(all(observed[key] == value for key, value in expected.items())
           and observed["total_bytes"] == sum(expected.values()), f"{name} complete byte total differs")


def variants_from(control, parsed, engine_proposals=None):
    prefix_end = HEADER.size + len(parsed.index_wire)
    predecessors = parsed.layout.predecessors[1:]
    return {mode: b"DFR8" + control[4:prefix_end] + encode_restart(mode, predecessors, engine_proposals if mode == "engine" else None)
            + control[prefix_end + len(parsed.restart_wire):] for mode in ("global", "block", "law", "engine")}


def audit_archive(path, mode, raw, control, primary, primary_code):
    archive = path.read_bytes()
    with path.open("rb", buffering=0) as handle:
        file_read = PhysicalReads(handle)
        parsed = directory(file_read)
        metadata = list(file_read.read_log)
        header = parsed.layout
        ensure(parsed.restart_mode == ("law" if mode == "engine" else mode), "unexpected restart wire identifier")
        ensure(sum(length for _, length in metadata) == header.payload_base, "directory overreads")
        restart_start = HEADER.size + len(parsed.index_wire)
        ensure(archive[HEADER.size:restart_start] == parsed.index_wire
               and archive[restart_start:header.payload_base - 4 * len(header.frame_lengths)] == parsed.restart_wire,
               "restart or index wire differs from the exact canonical representation")
        ensure(restored_parent(archive, parsed) == control, "DFR8 did not restore exact original DFP7 bytes")
        ensure(C007.full_restore(file_read, parsed) == raw, "independent full reconstruction differs")
        ensure(file_read.read_log[len(metadata):] == [frame_span(header, i) for i in range(len(header.frame_lengths))],
               "full restoration skipped or duplicated a frame read")
    fields = breakdown(parsed)
    ensure(sum(fields.values()) == len(archive), "one or more archive sections unaccounted")
    check_components(primary, fields, mode + " archive")
    ensure(primary["archive_sha256"] == sha(archive) and primary["restored_sha256"] == sha(raw)
           and tuple(primary["frame_lengths"]) == header.frame_lengths
           and primary["restored_ns"] >= 0 and primary["encode_ns"] >= 0,
           "archive receipt digest, extents or timing differs")
    ensure(primary["wire_id"] == (None if mode == "dfp7" else parsed.restart_wire[0]), "archive wire tag differs")
    with path.open("rb", buffering=0) as handle:
        primary_layout = primary_code.directory(primary_code.Reader(handle), len(archive))
    ensure(primary_layout == header, "actual receiver did not retain the independently reconstructed directory values")
    graph = C007.measured_python_graph(primary_layout)
    reference_state = HEADER.size + (len(header.predecessors) - 1) * 8 + 4 * len(header.frame_crcs) + 8
    return parsed, fields, {"all_sections_verified": True, "archive_sha256": sha(archive), "complete_archive_bytes": len(archive),
                            "restart_bytes": len(parsed.restart_wire), "full_exact": True,
                            "restored_dfp7_sha256": sha(control), "attributed_python_bytes": graph,
                            "semantic_bytes": reference_state, "reference_graph_bytes": C007.measured_python_graph(header)}


def audit_arm(path, cache, physical, expected_fields, raw, receipt, retained):
    meta_fields = {**expected_fields, "payload_bytes": 0}
    without_metadata = dict.fromkeys(meta_fields, 0)
    actual_setup = meta_fields if cache else without_metadata
    check_components(receipt["setup_reads"], actual_setup, "reader setup")
    sizes = {name: amount if cache else 0 for name, amount in retained.items()}
    ensure(receipt["retained"] == sizes, "primary attributed or semantic retained directory differs")
    hashed_requests = hashlib.sha256()
    totals = dict(actual_setup)
    decoded_rows = 0
    with path.open("rb", buffering=0) as handle:
        reader = PhysicalReads(handle)
        cached = directory(reader) if cache else None
        if cache:
            ensure(cached == physical and sum(length for _, length in reader.read_log) == physical.layout.payload_base,
                   "unexpected metadata read set for cached arm")
        for request, start in zip(receipt["requests"], REQUEST_STARTS, strict=True):
            output, trace = requested(reader, start, 64, cached=cached)
            ensure(output == raw[start * 4:(start + 64) * 4], "independently requested bytes differ from source")
            ensure(all(request[field] == value for field, value in trace.items()), "primary request spans or chunk digest differs")
            charges = {**(without_metadata if cache else meta_fields), "payload_bytes": trace["payload_bytes"]}
            check_components(request, charges, "per-request logical reads")
            for section, length in charges.items():
                totals[section] += length
            decoded_rows += trace["decoded_rows"]
            hashed_requests.update(output)
    ensure(receipt["totals"]["decoded_rows"] == decoded_rows, "decoded work total differs")
    check_components(receipt["totals"], totals, "whole workload")
    return {"verified_exact_requests": len(REQUEST_STARTS), "request_output_sha256": hashed_requests.hexdigest(),
            "logical_read_bytes": sum(totals.values()), "setup_metadata_bytes": sum(actual_setup.values()),
            "payload_bytes": totals["payload_bytes"], "decoded_rows": decoded_rows,
            "retained": sizes, **timing_series(receipt["measurements"])}


def crossover(left, right):
    advantages = [a - b for a, b in zip(left, right, strict=True)]
    misses = [i for i, change in enumerate(advantages, 1) if change <= 0]
    strict = next((i for i, change in enumerate(advantages, 1) if change > 0), None)
    last_miss = misses[-1] if misses else 0
    return {"first_strict": strict, "strict_for_suffix": last_miss + 1 if last_miss < len(advantages) else None,
            "left_minus_right": advantages[-1]}


def audit_crossovers(names, primary):
    arms = primary["arms"]
    contrasts = {f"reuse_{name}": (f"{name}_reread", f"{name}_reuse") for name in names}
    contrasts.update({f"{name}_{mode}_vs_dfp7": (f"dfp7_{mode}", f"{name}_{mode}") for name in names
                      if name != "dfp7" for mode in ("reread", "reuse")})
    for candidate, reference in (("law", "global"), ("law", "block"), ("engine", "law")):
        if candidate in names and reference in names:
            contrasts.update({f"{candidate}_{mode}_vs_{reference}": (f"{reference}_{mode}", f"{candidate}_{mode}")
                              for mode in ("reread", "reuse")})
    ensure(set(contrasts) == set(primary["logical_crossovers"]) == set(primary["timing_crossovers"]),
           "missing or extra crossover contrasts")

    def logical(arm):
        return tuple(accumulate((row["total_bytes"] for row in arm["requests"]), initial=arm["setup_reads"]["total_bytes"]))[1:]

    def measured(row):
        return tuple(accumulate(row["request_ns"], initial=row["setup_ns"]))[1:]

    for name, (first, second) in contrasts.items():
        left, right = arms[first], arms[second]
        ensure(crossover(logical(left), logical(right)) == primary["logical_crossovers"][name], "logical crossover differs")
        timed = [crossover(measured(a), measured(b)) for a, b in zip(left["measurements"], right["measurements"], strict=True)]
        ensure(timed == primary["timing_crossovers"][name], "measured crossover differs")
    return len(contrasts)


def model_audit(values, primary):
    direct = direct_witness(values)
    probe = primary["engine_probe"]
    engine_proposals = None
    equal_law_sets = None
    if probe is not None:
        engine_proposals = probe["engine"]["proposals"]
        allowed = {(p["start"], p["degree"]): p for p in direct["proposals"]}
        proposed = {(p["start"], p["degree"]): p for p in engine_proposals}
        ensure(probe["conventional"] == direct and len(proposed) == len(engine_proposals)
               and all(allowed.get(key) == proposal for key, proposal in proposed.items()),
               "direct native proof, Engine admissibility or unique witness rule differed")
        ensure(probe["engine"]["attempted"] == direct["attempted"] and
               probe["engine"]["refused"] == direct["attempted"] - len(engine_proposals), "probe attempt accounting differs")
        equal_law_sets = engine_proposals == direct["proposals"]
        ensure(probe["status"] == ("matched" if equal_law_sets else "proposal_mismatch")
               and probe["matched"] == equal_law_sets and probe["words"] == len(values)
               and 0 <= probe["subprocess_wall_ns"] <= probe["elapsed_ns"] <= WALL_LIMIT_NS,
               "probe parity marker, witness count or resource boundaries differ")
    group_facts = {}
    group_names = ("raw", "centered", "affine", "quadratic")
    modes = ("dfp7", "global", "block", "law", "engine") if probe is not None else ("dfp7", "global", "block", "law")
    ensure(set(primary["restart_models"]) == set(modes), "restart candidate ledger incomplete")
    for mode in modes:
        report = primary["restart_models"][mode]
        proposals = engine_proposals if mode == "engine" else direct["proposals"]
        ledger = dict.fromkeys(("mode_tag_bytes", "group_tag_bytes", "raw_word_bytes", "base_bytes",
                                "width_bytes", "packed_bytes", "coefficient_bytes", "exception_bytes"), 0)
        ledger["mode_tag_bytes"] = int(mode != "dfp7")

        def center_cost(total_bytes, count, width):
            ledger["base_bytes"] += 4
            ledger["width_bytes"] += 1
            ledger["packed_bytes"] += total_bytes - 5
            return 8 * (total_bytes - 5) - count * width

        padding = selected_laws = 0
        groups = []
        if mode == "dfp7":
            ledger["raw_word_bytes"] = 4 * len(values)
        elif mode == "global":
            encoded = put_centered(values)
            padding = center_cost(len(encoded), len(values), encoded[4])
        else:
            for start, count, selected, encodings in candidate_wires(mode, values, proposals):
                choice = encodings[selected][1:]
                ledger["group_tag_bytes"] += 1
                if selected == 0:
                    ledger["raw_word_bytes"] += len(choice)
                elif selected == 1:
                    padding += center_cost(len(choice), count, choice[4])
                else:
                    ledger["coefficient_bytes"] += len(choice)
                    selected_laws += 1
                exact = {str(p["degree"]): p["coefficients"] for p in proposals if p["start"] == start}
                groups.append({"start": start, "words": count, "selected": group_names[selected], "selected_tag": selected,
                               "bytes": len(encodings[selected]),
                               "candidate_bytes": {group_names[tag]: len(value) for tag, value in encodings.items()},
                               "exact_laws": exact if mode in ("law", "engine") else {}})
        has_law = mode in ("law", "engine")
        total = len(encode_restart(mode, values, proposals))
        expected = {"mode": "raw" if mode == "dfp7" else ("law" if mode == "engine" else mode),
                    "words": len(values), "groups": groups, "packed_padding_bits": padding,
                    "law_attempts": direct["attempted"] if has_law else 0,
                    "law_refusals": direct["attempted"] - len(proposals) if has_law else 0, "laws_selected": selected_laws,
                    "bytes": total, "accounting": ledger, "exception_bytes": 0}
        ensure(report == expected and sum(ledger.values()) == total,
               f"{mode}: complete restart accounting or block choice differs")
        group_facts[mode] = expected
    return {"equal_admissible_law_sets": equal_law_sets, "matched_attribution_eligible": equal_law_sets,
            "engine_proposals": engine_proposals, "admissible_law_witnesses": direct, **group_facts}


def audit_size(scratch, size, raw, prior, reported, primary_code):
    control_path = scratch / f"{size}-dfp7.dfp7"
    old = C007.encode_from_dfa4(DFA4.encode(raw, size))
    ensure(sha(old) == prior["archive_sha256"] and old == control_path.read_bytes(), "frozen DFP7 control differs")
    with control_path.open("rb", buffering=0) as handle:
        parsed = directory(PhysicalReads(handle))
    names = ("dfp7", "global", "block", "law", "engine") if reported["engine_probe"] is not None else ("dfp7", "global", "block", "law")
    ensure(set(reported["archives"]) == set(names) and set(reported["arms"]) == {f"{n}_{s}" for n in names for s in ("reread", "reuse")},
           "missing or extra scored layouts or arms")
    models = model_audit(parsed.layout.predecessors[1:], reported)
    variants = variants_from(old, parsed, models["engine_proposals"])
    archive_facts, arm_facts = {}, {}
    for mode in names:
        path = control_path if mode == "dfp7" else scratch / f"{size}-{mode}.dfr8"
        if mode != "dfp7":
            ensure(path.read_bytes() == variants[mode], f"{mode} wire differs from independently selected exact bytes")
        physical, parts, audited = audit_archive(path, mode, raw, old, reported["archives"][mode], primary_code)
        archive_facts[mode] = audited
        for cache in (False, True):
            key = f"{mode}_{'reuse' if cache else 'reread'}"
            keep = {k: audited[k] for k in ("attributed_python_bytes", "semantic_bytes")}
            arm_facts[key] = audit_arm(path, cache, physical, parts, raw, reported["arms"][key], keep)
    sizes = {name: archive_facts[name]["complete_archive_bytes"] for name in names}
    strongest = min(names[:3], key=sizes.get)
    qualified = min(names, key=sizes.get)
    law = min(names[3:], key=sizes.get)
    ensure((strongest, qualified, law) == (reported["best_conventional"], reported["best_law_enabled"], reported["best_law_slot"]),
           "strongest complete selected modes differ")
    if "engine" in names:
        ensure(reported["engine_wire_matches_direct_law"] == (variants["law"] == variants["engine"]), "law archive equality differs from receipt")
        ensure(not models["matched_attribution_eligible"] or variants["law"] == variants["engine"], "matched law archive attribution differs")
    return {"archive_bytes": sizes, "complete_strongest_conventional": strongest,
            "complete_selected": qualified, "strongest_law_slot": law,
            "law_slot_minus_strongest_conventional_bytes": sizes[law] - sizes[strongest],
            "restart_models": models, "archives": archive_facts, "arms": arm_facts,
            "independent_crossover_contrasts_verified": audit_crossovers(names, reported)}


def rejected(callback, contains):
    try:
        callback()
    except ValueError as failure:
        ensure(contains in str(failure), f"unexpected corruption outcome: {failure}")
    else:
        raise ValueError("corrupt independent control was accepted")


def synthetic_checks():
    results = {}
    for description, data, count, expected in (
        ("unknown outer tag", b"\xff", 1, "unknown restart"),
        ("unknown block tag", b"\x11\xfe", 1, "invalid or underspecified"),
        ("invalid center width", b"\x10" + struct.pack("<IB", 0, 33), 1, "field width"),
        ("nonminimal centered range", b"\x10" + struct.pack("<IB", 1, 2) + b"\x05", 2, "noncanonical"),
        ("nonzero packed padding", b"\x10" + struct.pack("<IB", 8, 1) + b"\x82", 2, "padding"),
        ("truncated raw words", b"\x11\x00\xff", 2, "short directory"),
        ("underspecified law", b"\x12\x03", 3, "underspecified"),
        ("noncanonical law varint", b"\x12\x02\x80\x00\x00", 3, "noncanonical"),
        ("overlong law varint", b"\x12\x02\x80\x80\x80\x80\x80\x00\x00", 3, "unterminated"),
        ("negative reconstructed word", b"\x12\x02\x00\x01", 3, "outside u32"),
    ):
        rejected(lambda: decode_restart(io.BytesIO(data), count), expected)
        results[description] = "rejected"
    affine = tuple(i * 41 + 31 for i in range(GROUP_WORDS))
    quadratic = tuple(65_000 + i * 113 + i * (i - 1) * 4 for i in range(GROUP_WORDS))
    rejected_group = (1, 273, 75, 18, 44444, 291, 3, 977191)
    proof = direct_witness(affine + quadratic + rejected_group + (1, 10))
    ensure(proof["attempted"] == 6 and proof["refused"] == 3
           and [(p["start"], p["degree"]) for p in proof["proposals"]] == [(0, 1), (0, 2), (8, 2)],
           "paired exact witness support, refusal or partial remainder differs")
    for mode in ("global", "block", "law"):
        fixture = affine + quadratic + rejected_group + (1, 10)
        ensure(decode_restart(io.BytesIO(encode_restart(mode, fixture)), len(fixture)) == (mode, fixture),
               "synthetic canonical restart representation is not exactly reversible")
    results["bounded direct witness positive, negative and tail controls"] = "verified"
    for size in FRAME_SIZES:
        for count in (0, 1, size, size + 1, 5 * size + 3):
            raw = word_bytes(i * i if i < size * 3 else 7000 + i * 83 for i in range(count))
            reference = C007.encode_from_dfa4(DFA4.encode(raw, size))
            original = directory(PhysicalReads(io.BytesIO(reference)))
            for name, data in variants_from(reference, original).items():
                reader = PhysicalReads(io.BytesIO(data))
                parsed = directory(reader)
                ensure(restored_parent(data, parsed) == reference and C007.full_restore(reader, parsed) == raw,
                       f"{name} synthetic complete inverse differs")
                if count > size:
                    reader = PhysicalReads(io.BytesIO(data))
                    cross, measured = requested(reader, size - 1, 2)
                    ensure(cross == raw[4*(size - 1):4*(size + 1)] and measured["last_frame"] == 1,
                           "crossing range failed on a partial final frame")
                    second = sum(frame_span(parsed.layout, 0))
                    mutation = data[:second] + bytes([data[second] ^ 1]) + data[second+1:]
                    early, _ = requested(PhysicalReads(io.BytesIO(mutation)), 0, size)
                    ensure(early == raw[:4*size], "unselected corruption affected first frame")
                    rejected(lambda: requested(PhysicalReads(io.BytesIO(mutation)), size, 1), "regular Zstandard")
                    rejected(lambda: C007.full_restore(PhysicalReads(io.BytesIO(mutation)), parsed), "regular Zstandard")
                    rejected(lambda: requested(PhysicalReads(io.BytesIO(data)), count, 1), "invalid requested")
    results["zero and one frame with omitted table"] = "verified"
    results["partial final frame and direct crossing"] = "verified"
    results["skipped compressed corruption then touched and full rejection"] = "verified"
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--source", type=Path)
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--engine-probe", type=Path)
    cli.add_argument("--frozen-commit")
    cli.add_argument("--receipt", type=Path)
    arg = cli.parse_args()
    if arg.self_test:
        print(json.dumps(synthetic_checks(), indent=2))
        return
    if not all((arg.source, arg.scratch, arg.primary, arg.engine_probe, arg.frozen_commit, arg.receipt)):
        cli.error("scoring requires source, scratch archives, primary receipt, exact Engine probe, frozen commit and output receipt")
    output = {"frozen_commit": arg.frozen_commit, "held_out_scored": False, "python": platform.python_version(),
              "sizes": {}, "failures": []}
    entered = False
    try:
        ensure(platform.python_implementation() == "CPython" and platform.python_version() == RUNTIME,
               "requires matching CPython 3.11.13 for attributed memory")
        output["protocol_sha256"], primary_code = frozen(arg.frozen_commit)
        output["synthetic_controls"] = synthetic_checks()
        primary_raw = arg.primary.read_bytes()
        primary = json.loads(primary_raw)
        output["primary_receipt_sha256"] = sha(primary_raw)
        output["primary_failures"] = primary["failures"]
        binary = arg.engine_probe.read_bytes()
        ensure(primary["protocol_sha256"] == output["protocol_sha256"] and primary["frozen_commit"] == arg.frozen_commit
               and not primary["held_out_scored"] and primary["python"] == RUNTIME
               and primary["zstandard_version"] == "1.5.7" and primary["input_sha256"] == SOURCE.VOLTAGE_DIGEST
               and primary["engine_probe_binary_sha256"] == sha(binary)
               and 0 < primary["peak_rss_bytes"] <= MEMORY_LIMIT and 0 < primary["receiver_elapsed_ns"] <= WALL_LIMIT_NS,
               "primary pins, runtime, input scope or receiver bounds differ")
        prior = json.loads((OLDER / "receipts" / "independent.json").read_bytes())
        ensure(not prior["held_out_scored"] and prior["input_sha256"] == SOURCE.VOLTAGE_DIGEST and not prior["failures"],
               "unqualified COMPRESS-007 baseline")
        entered = True
        raw = SOURCE.derive_voltage(arg.source)
        ensure(sha(raw) == primary["input_sha256"] and len(raw) == primary["input_bytes"], "source prefix projection differs")
        for size in FRAME_SIZES:
            try:
                audited = audit_size(arg.scratch, size, raw, prior["sizes"][str(size)], primary["sizes"][str(size)], primary_code)
                output["sizes"][str(size)] = audited
                if not audited["restart_models"]["matched_attribution_eligible"]:
                    output["failures"].append({"size": size, "phase": "matched attribution",
                                               "error": "Engine did not report the same exact admissible proposals"})
            except (KeyError, OSError, TypeError, ValueError, struct.error) as exc:
                output["failures"].append({"size": size, "error": str(exc)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as exc:
        output["failures"].append({"phase": "scored verification" if entered else "preflight", "error": str(exc)})
    output["independent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["independent_peak_rss_bytes"] > MEMORY_LIMIT:
        output["failures"].append({"phase": "resources", "error": "independent RSS exceeded 64 MiB"})
    arg.receipt.parent.mkdir(parents=True, exist_ok=True)
    arg.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(output['sizes'])} independent frame-size verifications, {len(output['failures'])} failures")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
