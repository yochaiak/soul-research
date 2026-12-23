#!/usr/bin/env python3
"""Independent archive and evidence verifier for COMPRESS-013 external data."""

import argparse
import bz2
from collections import Counter
import csv
from ctypes import (
    CDLL, POINTER, byref, c_int, c_size_t, c_uint8, c_void_p, cast, create_string_buffer,
)
import ctypes.util
from datetime import datetime, timedelta
from fractions import Fraction
from functools import cache
from hashlib import sha1, sha256
from io import TextIOWrapper
import json
import lzma
from math import gcd, lcm
from pathlib import Path
import re
import resource
import shutil
import struct
import subprocess
import sys
from time import perf_counter_ns
from zipfile import ZipFile
import zlib

import independent as pir


PSD = pir.PSD
require = pir.require


HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUTER = struct.Struct("<4sBBII")
POLYNOMIAL = struct.Struct("<H5I")
ARCHIVE_LIMIT = 65_536
SOURCE_LIMIT = 32_768
PREFIX = 512
ZERO_GRAPH = bytes((1, 4, 4, 1, 0, 0))
VENDOR = ("raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11", "xz_6", "xz_9e", "lzma_9e", "bzip2_9")
PIR_MODES = {9: 2, 10: 3, 11: 4, 12: 4, 13: 5}
BEIJING_MEMBER = "PRSA_Data_Aotizhongxin_20130301-20170228.csv"
BEIJING_COLUMNS = ("PM2.5", "PM10", "SO2", "NO2")
BEIJING_START = datetime(2013, 3, 1)


def read_beijing(path):
    with ZipFile(path) as bundle:
        names = [entry for entry in bundle.infolist() if entry.filename.split("/")[-1] == BEIJING_MEMBER]
        require(len(names) == 1 and 0 < names[0].file_size <= 8 * 1024**2, "missing or invalid Beijing member")
        with bundle.open(names[0]) as packed, TextIOWrapper(packed, encoding="ascii", newline="") as stream:
            source = csv.DictReader(stream)
            require(source.fieldnames is not None and set(("No", "year", "month", "day", "hour", "station",
                                                            *BEIJING_COLUMNS)) <= set(source.fieldnames),
                    "Beijing row schema differs")
            rows = []
            for number in range(2048):
                row = next(source, None)
                require(row is not None and row.get("station") == "Aotizhongxin", "missing Beijing observed row")
                stamp = datetime(*(int(row[key]) for key in ("year", "month", "day", "hour")))
                require(int(row["No"]) == number + 1 and stamp == BEIJING_START + timedelta(hours=number),
                        "Beijing record order or clock differs")
                parsed = []
                for key in BEIJING_COLUMNS:
                    field = row[key]
                    if field == "NA":
                        parsed.append(PSD.I32_MIN)
                    else:
                        require(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", field) is not None, "invalid observed field")
                        value = Fraction(field) * 10_000
                        require(value.denominator == 1 and PSD.I32_MIN < value.numerator <= PSD.I32_MAX,
                                "nonexact Beijing integer ten-thousandths")
                        parsed.append(value.numerator)
                rows.append(parsed)
    return pir.encode_rows(rows)


def transport_identity(path, git_blob):
    total = path.stat().st_size
    require(0 < total <= 64 * 1024**2, "source transport exceeds the registered bound")
    digestor = sha256()
    git = sha1(f"blob {total}\0".encode("ascii")) if git_blob else None
    with path.open("rb") as stream:
        while chunk := stream.read(256 * 1024):
            digestor.update(chunk)
            if git is not None:
                git.update(chunk)
    if git is not None:
        require(git.hexdigest() == git_blob, "download does not match pinned Git blob object")
    return total, digestor.hexdigest()


def source_bytes(path, spec):
    extent, transport_sha = transport_identity(path, spec.get("git_blob"))
    require(extent == spec.get("transport_bytes", extent), "transport extent differs from the frozen registry")
    require(transport_sha == spec.get("transport_sha256", transport_sha), "transport hash differs from the frozen registry")
    if spec.get("local"):
        build = subprocess.check_output(("sw_vers", "-buildVersion"), text=True).strip()
        require(build == spec["build"] and (extent, transport_sha) == transport_identity(Path(spec["local"]), None),
                "system binary build or bytes differ from the frozen member")
    if spec["kind"] == "slice":
        with path.open("rb") as stream:
            stream.seek(spec["offset"])
            original = stream.read(8192)
        require(len(original) == 8192 and spec["view"] == 0, "frozen byte slice could not be read")
    elif spec["kind"] == "beijing":
        original = read_beijing(path)
        require(len(original) == 32768 and spec["view"] == 1, "frozen Beijing projection could not be read")
    else:
        raise ValueError("unknown frozen source kind")
    return original, {"transport_bytes": extent, "transport_sha256": transport_sha,
                      "source_bytes": len(original), "source_sha256": digest(original), "view": spec["view"]}


def digest(blob):
    return sha256(blob).hexdigest()


@cache
def brotli_library():
    executable = shutil.which("brotli")
    linked = Path(executable).resolve().parent.parent / "lib" if executable else None
    candidates = [] if linked is None else [linked / "libbrotlidec.dylib", linked / "libbrotlidec.so.1"]
    located = ctypes.util.find_library("brotlidec")
    if located:
        candidates.append(located)
    for candidate in candidates:
        try:
            library = CDLL(str(candidate))
        except OSError:
            continue
        octets = POINTER(c_uint8)
        sizes = POINTER(c_size_t)
        library.BrotliDecoderCreateInstance.argtypes = (c_void_p, c_void_p, c_void_p)
        library.BrotliDecoderCreateInstance.restype = c_void_p
        library.BrotliDecoderDecompressStream.argtypes = (
            c_void_p, sizes, POINTER(octets), sizes, POINTER(octets), sizes,
        )
        library.BrotliDecoderDecompressStream.restype = c_int
        library.BrotliDecoderDestroyInstance.argtypes = (c_void_p,)
        library.BrotliDecoderDestroyInstance.restype = None
        return library
    raise RuntimeError("independent Brotli library is unavailable")


def brotli_decode(frame, limit):
    library = brotli_library()
    decoder = library.BrotliDecoderCreateInstance(None, None, None)
    require(decoder is not None, "independent Brotli decoder allocation failed")
    try:
        encoded = create_string_buffer(frame)
        plain = create_string_buffer(limit + 1)
        source = cast(encoded, POINTER(c_uint8))
        destination = cast(plain, POINTER(c_uint8))
        remaining_input = c_size_t(len(frame))
        remaining_output = c_size_t(limit + 1)
        restored = c_size_t()
        status = library.BrotliDecoderDecompressStream(
            decoder, byref(remaining_input), byref(source), byref(remaining_output),
            byref(destination), byref(restored),
        )
        require(status == 1 and remaining_input.value == 0 and restored.value <= limit,
                "Brotli frame truncated, trailing, invalid or oversized")
        return plain.raw[:restored.value]
    finally:
        library.BrotliDecoderDestroyInstance(decoder)


def vendor_payload(mode, frame, limit):
    require(type(limit) is int and limit >= 0, "invalid independent output bound")
    if mode.startswith("zstd_"):
        require(len(frame) >= 5 and frame[4] & 7 == 4,
                "expected one checksum-bearing, dictionary-free Zstandard frame")
        return PSD.ENTROPY._inflate(frame, limit)
    if mode.startswith("brotli_"):
        return brotli_decode(frame, limit)
    if mode.startswith("bzip2_"):
        decoder = bz2.BZ2Decompressor()
    elif mode.startswith("xz_") or mode.startswith("lzma_"):
        fmt = lzma.FORMAT_XZ if mode.startswith("xz_") else lzma.FORMAT_ALONE
        decoder = lzma.LZMADecompressor(format=fmt, memlimit=256 * 1024**2)
    else:
        raise ValueError(f"unknown mode {mode}")
    result = decoder.decompress(frame, max_length=limit + 1)
    require(decoder.eof and not decoder.unused_data and len(result) <= limit,
            "external baseline frame truncated, trailing or oversized")
    return result


def check_stride16_filter(frame):
    """Read the two registered first-block filters from an independently valid XZ frame."""
    require(len(frame) >= 24 and frame.startswith(b"\xfd7zXZ\x00"), "invalid typed XZ classifier")
    block_end = 12 + (frame[12] + 1) * 4
    flags = frame[13]
    require(block_end <= len(frame) and flags & 0x3f == 1, "expected two typed XZ block filters")
    cursor = 14

    def vli():
        nonlocal cursor
        result = 0
        for shift in range(0, 63, 7):
            require(cursor < block_end - 4, "truncated XZ block field")
            byte = frame[cursor]
            cursor += 1
            result |= (byte & 127) << shift
            if byte < 128:
                require(shift == 0 or byte != 0, "noncanonical XZ block field")
                return result
        raise ValueError("oversized XZ block field")

    for mask in (64, 128):
        if flags & mask:
            vli()
    require(vli() == 3 and vli() == 1 and frame[cursor:cursor + 1] == b"\x0f",
            "typed XZ delta filter is missing or its stride differs")
    cursor += 1
    require(vli() == 0x21 and vli() == 1, "typed XZ LZMA2 filter differs")


def checked_freeze(revision, paths):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected signed frozen revision")
    tree = subprocess.check_output(["git", "rev-parse", revision + "^{commit}"], cwd=REPO, text=True)
    require(tree.strip() == revision, "freeze commit identity differs")
    for item in paths:
        path = (HERE / item).resolve()
        name = path.relative_to(REPO)
        committed = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=REPO)
        require(committed == path.read_bytes(), f"{name} has changed since the external freeze")


LAW = struct.Struct("<4q")


def exact_law(points):
    """Independently interpolate with Lagrange basis and verify all supplied points."""
    observations = {}
    for x, y in points:
        if x in observations and observations[x] != y:
            return None
        observations[x] = y
    if len(observations) < 4:
        return None
    first = tuple(observations.items())[:3]
    a = b = c = Fraction(0)
    for i, (x, y) in enumerate(first):
        u, v = (prior[0] for j, prior in enumerate(first) if i != j)
        weight = Fraction(y, (x - u) * (x - v))
        a += weight
        b -= weight * (u + v)
        c += weight * u * v
    if any((a*x + b)*x + c != y for x, y in observations.items()):
        return None
    scale = lcm(*(term.denominator for term in (a, b, c)))
    return (*(int(term * scale) for term in (a, b, c)), scale)


def polynomial_descriptor(data):
    if not data:
        return ((0, (), b""), (0, (), b""))
    cursor = 0
    targets = []
    while len(targets) < 2:
        require(cursor + 2 <= len(data), "truncated polynomial descriptor")
        start = cursor
        leaf, length = data[cursor:cursor + 2]
        cursor += 2
        require(leaf < 4 and length <= 2 and (length > 0 or leaf == 0),
                "invalid polynomial driver or depth")
        require(cursor + length * LAW.size <= len(data), "missing polynomial instructions")
        laws = []
        for _ in range(length):
            law = LAW.unpack_from(data, cursor)
            require(law[-1] > 0 and gcd(*law) == 1, "noncanonical exact law")
            laws.append(law)
            cursor += LAW.size
        targets.append((leaf, tuple(laws), data[start:cursor]))
    require(cursor == len(data), "unpaid trailing polynomial instructions")
    require(any(laws for _, laws, _ in targets), "redundant instructions for fixed zero")
    return tuple(targets)


def polynomial_forecast(program, states):
    leaf, laws, _ = program
    if not laws:
        return 0
    x = Fraction(states[leaf])
    for a, b, c, d in laws:
        x = ((a*x + b)*x + c) / d
    return min(PSD.I32_MAX, max(PSD.I32_MIN, x.numerator // x.denominator))


def observe(prefix, positions):
    source, target = positions
    known = {}
    for position, row in enumerate(prefix, start=1):
        x, y = row[source], row[target]
        if x in known and known[x] != y:
            return None, "conflicting-repeat", position
        known[x] = y
        if len(known) == 4:
            return tuple(known.items()), None, position
    return None, "insufficient-distinct", len(prefix)


def wire_fit(law):
    return all(-(2**63) <= part < 2**63 for part in law)


def polynomial_prefix(rows, depth, enabled):
    previous_a = previous_b = 0
    series = []
    for a, b, c, d in rows:
        series.append((a, b, previous_a, previous_b, c, d))
        previous_a, previous_b = a, b
    edges, paired, solutions = [], {}, {}
    zero = (0, ())
    options = [{zero}, {zero}]
    for window in range(4 if enabled else 0):
        rows = series[window * len(series)//4:(window + 1) * len(series)//4]
        for first in range(4):
            for last in range(0 if depth == 2 else 4, 6):
                if first == last:
                    continue
                observations, reason, length = observe(rows, (first, last))
                rec = dict(window=window, source=first, target=last, observed_rows=length,
                           eligible_request=None, failure=reason)
                if observations is not None:
                    rec["eligible_request"] = len(paired)
                    key = (window, first, last)
                    paired[key] = True
                    law = exact_law(observations)
                    solutions[key] = law
                    if law is None:
                        rec["failure"] = "inconsistent"
                    elif not wire_fit(law):
                        rec["failure"] = "coefficient-overflow"
                    rec["law"] = law if rec["failure"] is None else None
                    if last >= 4 and rec["law"] is not None:
                        options[last-4].add((first, (law,)))
                edges.append(rec)
    paths = []
    if depth == 2:
        for window in range(4 if enabled else 0):
            for first in range(4):
                for middle in range(4):
                    if first == middle:
                        continue
                    for last in (4, 5):
                        left, right = (window, first, middle), (window, middle, last)
                        if left not in paired or right not in paired:
                            continue
                        laws = solutions[left], solutions[right]
                        rec = {"path": [window, first, middle, last], "failure": None}
                        if None in laws:
                            rec["failure"] = "unavailable-edge"
                        elif not all(map(wire_fit, laws)):
                            rec["failure"] = "coefficient-overflow"
                        else:
                            options[last - 4].add((first, laws))
                        paths.append(rec)

    def score_all(choices, column):
        witnesses = []
        for leaf, laws in choices:
            descriptor = bytes((leaf, len(laws))) + b"".join(LAW.pack(*law) for law in laws)
            program = leaf, laws, descriptor
            raw = b"".join(PSD.difference_wire(row[column] - polynomial_forecast(program, row)) for row in series)
            framed = len(PSD.ENTROPY._deflate(raw))
            witnesses.append((descriptor, framed, len(raw), len(laws)))
        desc, size, _, _ = min(witnesses, key=lambda row: (len(row[0]) + row[1], row[3], row[0]))
        return desc, {"tried": [[d.hex(), frames, residual] for d, frames, residual, _
                                in sorted(witnesses, key=lambda row: row[0])],
                      "frame_encodes": len(witnesses), "cost_bytes": len(desc) + size,
                      "zero_frame_bytes": next(frames for d, frames, _, _ in witnesses if d == b"\0\0")}

    programs, target_scores = zip(*(score_all(options[i], 4 + i) for i in range(2)), strict=True)
    zero_cost = sum(row["zero_frame_bytes"] for row in target_scores)
    paid_cost = sum(row["cost_bytes"] for row in target_scores)
    description = b"" if zero_cost <= paid_cost else b"".join(programs)
    return description, {"max_depth": depth, "pilot_edges": edges, "candidate_compositions": paths,
                         "edge_outcomes": dict(Counter(edge["failure"] or "accepted" for edge in edges)),
                         "composition_outcomes": dict(Counter(path["failure"] or "accepted" for path in paths)),
                         "target_scores": target_scores, "selected_training_bytes": min(zero_cost, paid_cost),
                         "off_training_bytes": zero_cost, "prefix_count": len(series)}


def polynomial_decode(blob, row_count):
    require(len(blob) >= POLYNOMIAL.size and row_count > PREFIX, "truncated polynomial split")
    model_size, *lengths = POLYNOMIAL.unpack_from(blob)
    require(all(lengths) and POLYNOMIAL.size + model_size + sum(lengths) == len(blob),
            "polynomial charges fail to fill the complete inner payload")
    cursor = POLYNOMIAL.size + model_size
    targets = polynomial_descriptor(blob[POLYNOMIAL.size:cursor])
    frames = []
    for length in lengths:
        frames.append(blob[cursor:cursor + length])
        cursor += length
    a, a_length = pir.read_single(frames[0], row_count)
    b, b_length = pir.read_single(frames[1], row_count)
    (prefix_c, prefix_d), prefix_length = pir.read_multiple(frames[2], PREFIX, 2)
    driver = tuple((a[i], b[i], a[i-1], b[i-1]) for i in range(PREFIX, row_count))
    c, c_length = pir.read_single(frames[3], row_count - PREFIX,
                                  predicted=tuple(polynomial_forecast(targets[0], row) for row in driver))
    d, d_length = pir.read_single(frames[4], row_count - PREFIX,
                                  predicted=tuple(polynomial_forecast(targets[1], row) for row in driver))
    rows = tuple(zip(a, b, prefix_c + c, prefix_d + d, strict=True))
    return rows, {"inner_header_bytes": POLYNOMIAL.size, "model_bytes": model_size,
                  "frame_bytes": lengths, "decoded_frame_bytes": (a_length, b_length, prefix_length, c_length, d_length),
                  "programs": [{"leaf": leaf, "laws": laws, "descriptor_hex": program.hex()}
                               for leaf, laws, program in targets]}


def proof_rows(original, view_id):
    width = (4, 16)[view_id]
    require(len(original) % width == 0, "original extent is not a complete external row")
    if view_id == 0:
        return tuple(tuple(value - 128 for value in original[i:i+width])
                     for i in range(0, len(original), width))
    return tuple(pir.ROW.iter_unpack(original))


def proof_bytes(rows, view_id):
    if view_id == 0:
        return bytes(symbol + 128 for row in rows for symbol in row)
    return pir.encode_rows(rows)


def decode_archive(archive):
    require(OUTER.size <= len(archive) <= ARCHIVE_LIMIT, "invalid complete EXR1 extent")
    magic, mode, view, extent, crc = OUTER.unpack_from(archive)
    require(magic == b"EXR1" and 0 <= mode <= 15 and view in (0, 1) and 0 < extent <= SOURCE_LIMIT,
            "invalid EXR1 header")
    require(extent == (8192, 32768)[view] and len(archive) > OUTER.size, "invalid EXR1 source extent for its view")
    payload = archive[OUTER.size:]
    if mode < len(VENDOR):
        restored = payload if mode == 0 else vendor_payload(VENDOR[mode], payload, extent)
        details = {"frame_bytes": [len(payload)]}
    elif mode == 15:
        require(view == 1, "stride-16 XZ is restricted to typed physical rows")
        restored = vendor_payload("xz_delta16_6", payload, extent)
        check_stride16_filter(payload)
        details = {"frame_bytes": [len(payload)]}
    elif mode in PIR_MODES:
        wire = payload if mode != 11 else payload[:pir.HEADER.size] + ZERO_GRAPH + payload[pir.HEADER.size:]
        typed, inner = pir.decode(wire)
        require(inner["mode_id"] == PIR_MODES[mode] and inner["prefix_rows"] == (0 if mode == 9 else PREFIX),
                "outer mode or prefix does not match PIR1 record")
        if mode == 11:
            require(inner["graph"] == (4, 4, ((1, 0, 0),)), "fixed zero has no custom instructions")
        restored = proof_bytes(tuple(pir.ROW.iter_unpack(typed)), view)
        details = {"inner_header_bytes": inner["header_bytes"], "model_bytes": inner["model_bytes"] if mode != 11 else 0,
                   "frame_bytes": list(inner["segment_bytes"].values()), "graph": inner["graph"] if mode != 11 else None,
                   "roots": [pir.lift(root) for root in inner["roots"]] if mode in (12, 13) else None}
    else:
        rows, details = polynomial_decode(payload, extent // (4, 16)[view])
        restored = proof_bytes(rows, view)
    require(len(restored) == extent and zlib.crc32(restored) == crc, "independent source extent or CRC differs")
    require(OUTER.size + details.get("inner_header_bytes", 0) +
            details.get("model_bytes", 0) + sum(details["frame_bytes"]) == len(archive),
            "byte ledger leaves an archive component unpaid")
    return restored, {**details, "mode_id": mode, "view_id": view, "source_bytes": extent, "source_sha256": digest(restored),
                      "archive_sha256": digest(archive), "outer_header_bytes": OUTER.size, "complete_bytes": len(archive)}


ARM_MODES = {**dict(zip(VENDOR, range(len(VENDOR)), strict=True)),
             "lane_delta_zstd": 9, "fixed_split": 10, "fixed_zero": 11,
             "flat_exhaustive": 12, "exhaustive": 12,
             "order0_16": 12, "joint_16": 12, "order0_64": 12, "joint_64": 12,
             "unshared_same_roots": 13,
             "engine_depth1": 14, "direct_depth1": 14, "engine_depth2": 14, "direct_depth2": 14, "scalar_off": 14}
SCALAR = {"engine_depth1": ("engine", 1), "direct_depth1": ("conventional", 1),
          "engine_depth2": ("engine", 2), "direct_depth2": ("conventional", 2), "scalar_off": ("off", 2)}
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_BINARY_SHA = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"


def exact_archive(blob, mode, expected_rows):
    payload = blob[OUTER.size:]
    if mode in PIR_MODES:
        wire = payload if mode != 11 else payload[:pir.HEADER.size] + ZERO_GRAPH + payload[pir.HEADER.size:]
        _, ledger = pir.decode(wire)
        canonical = pir.standalone(expected_rows, PIR_MODES[mode], ledger["prefix_rows"], ledger["graph"])
        require(wire == canonical, "external PIR1 encoding changes independently reproduced bytes")
    elif mode == 14:
        size, *lengths = POLYNOMIAL.unpack_from(payload)
        instructions = payload[POLYNOMIAL.size:POLYNOMIAL.size + size]
        targets = polynomial_descriptor(instructions)
        a, b, c, d = tuple(zip(*expected_rows, strict=True))
        drivers = [(a[i], b[i], a[i-1], b[i-1]) for i in range(PREFIX, len(a))]
        residual = [pir.differences(a), pir.differences(b), pir.differences(c[:PREFIX]) + pir.differences(d[:PREFIX])]
        for lane, program in zip((c, d), targets, strict=True):
            residual.append(b"".join(PSD.difference_wire(value - polynomial_forecast(program, observed))
                                     for value, observed in zip(lane[PREFIX:], drivers, strict=True)))
        frames = tuple(PSD.ENTROPY._deflate(section) for section in residual)
        require(lengths == list(map(len, frames)) and payload[POLYNOMIAL.size + size:] == b"".join(frames),
                "external scalar payload cannot be independently reproduced")


def priors(rows, recorded):
    candidate_tables = pir.candidate_table(rows[:PREFIX])
    work = {"prefix_rows": PREFIX, "grammar_roots": 616, "evaluated_roots": 616, "rejected_roots": 0,
            "node_applications": 612 * PREFIX, "residual_values": 2 * 616 * PREFIX,
            "residual_bytes": sum(item.bytes_ for lane in candidate_tables for item in lane)}
    require(recorded["preparation_work"] == work, "primary common candidate work differs")
    conventional = tuple(pir.order_zero(table) for table in candidate_tables)
    joint = pir.joint_order(candidate_tables)
    checks = {key: pir.audit_ranking(recorded["rankings"][key], entries, key)
              for key, entries in (("order0", conventional), ("joint", joint))}
    return candidate_tables, {"order0": conventional, "joint": joint}, checks


def chosen_pir(name, recorded, candidate_tables, sorted_rankings):
    if name == "exhaustive":
        return pir.audit_selection(recorded, candidate_tables, PREFIX, 2, True)
    if name == "flat_exhaustive":
        filtered = tuple(tuple(item for item in target if pir.expression_depth(item.root) <= 1) for target in candidate_tables)
        return pir.audit_selection(recorded, filtered, PREFIX, 1, True)
    ranking, _, limit = name.rpartition("_")
    budget = int(limit)
    candidates = tuple(tuple(entry[1] for entry in lane[:budget]) for lane in sorted_rankings[ranking])
    return pir.audit_selection(recorded, candidates, PREFIX, 2, True, budget, ranking)


def audit_scalar(name, blob, row_values, measured, binary_sha):
    backend, depth = SCALAR[name]
    descriptor, expected = polynomial_prefix(row_values[:PREFIX], depth, backend != "off")
    payload = blob[OUTER.size:]
    size, *_ = POLYNOMIAL.unpack_from(payload)
    actual = payload[POLYNOMIAL.size:POLYNOMIAL.size + size]
    require(actual == descriptor, "released or conventional scalar selection differs from independent paid fit")
    require(measured["backend"] == backend and all(measured[key] == pir.json_shape(value) for key, value in expected.items()),
            "scope or arithmetic of scalar acquisition/selection receipt differs")
    ran_engine = backend == "engine"
    require(measured["engine_batch_invoked"] is ran_engine and
            measured["engine_revision"] == (ENGINE_REVISION if ran_engine else None) and
            measured["engine_binary_sha256"] == (binary_sha if ran_engine else None),
            "actual released Engine intervention identity differs")
    if ran_engine:
        require(0 < measured["engine_batch_ns"] <= 10 * 10**9 and
                0 < measured["engine_child_peak_rss_bytes"] <= 1024**3, "unqualified released Engine process accounting")
    else:
        require(measured["engine_batch_ns"] is None and measured["engine_child_peak_rss_bytes"] is None,
                "acquisition-disabled or conventional path claims Engine resource use")
    return {**expected, "backend": backend, "description_hex": descriptor.hex(),
            "engine_batch_invoked": ran_engine, "engine_revision": ENGINE_REVISION if ran_engine else None}


def audit_member(name, spec, measured, scratch, binary_sha):
    started = perf_counter_ns()
    transport = scratch / "sources" / f"{name}.source"
    folder = scratch / "archives" / name
    original, provenance = source_bytes(transport, spec)
    rows = proof_rows(original, spec["view"])
    require(measured["input"] == provenance, "independently parsed input or custody ledger differs")
    prefix_sha256 = digest(proof_bytes(rows[:PREFIX], spec["view"]))
    require(measured["prefix_sha256"] == prefix_sha256 and measured["preparation_ns"] >= 0 and
            0 < measured["elapsed_ns"] <= 45 * 10**9 and 0 < measured["peak_rss_bytes"] <= 128 * 1024**2,
            "pre-score prefix identity or per-member scoring resources differ")
    prepared, order, rankings = priors(rows, measured)
    allowed = dict(ARM_MODES)
    if spec["view"] == 1:
        allowed["xz_delta16_6"] = 15
    output = {"input": provenance, "prefix_rows_sha256": prefix_sha256,
              "arms": {}, "rankings": rankings, "failures": []}
    if set(measured["arms"]) != set(allowed) or {file.name for file in folder.iterdir()} != {
        f"{arm}.exr1" for arm in allowed
    }:
        output["failures"].append({"reason": "primary archive arm membership differs from freeze"})
    for method, mode in allowed.items():
        try:
            claimed = measured["arms"][method]
            path = folder / f"{method}.exr1"
            require(path.stat().st_size <= ARCHIVE_LIMIT, "saved archive exceeds EXR1 cap")
            blob = path.read_bytes()
            restored, accounting = decode_archive(blob)
            require(restored == original and accounting["mode_id"] == mode and accounting["view_id"] == spec["view"],
                    "exact original bytes or archive mode differs")
            primary_ledger = {key: accounting.get(key, 0) for key in
                              ("outer_header_bytes", "inner_header_bytes", "model_bytes")}
            primary_ledger.update(segments=accounting["frame_bytes"], mode=mode, view=spec["view"])
            require(claimed["ledger"] == primary_ledger, "primary and independent archive component accounting differ")
            for key in ("complete_bytes", "archive_sha256"):
                require(claimed[key] == accounting[key], f"{key} differs from the measured archive")
            require(claimed["restored_sha256"] == provenance["source_sha256"],
                    "primary restored digest differs from independently selected source")
            require(all(0 < claimed[k] <= 45 * 10**9 for k in ("encode_ns", "decode_ns")),
                    "invalid primary archive encode or restore elapsed time")
            for key in ("encode_child_rss_bytes", "decode_child_rss_bytes"):
                peak = claimed[key]
                if mode in (0, 9, 10, 11, 12, 13, 14):
                    require(peak == (0 if mode == 0 else None), "unexpected child process RSS")
                else:
                    require(0 < peak <= 1024**3, "codec child resource evidence outside registered limits")
            exact_archive(blob, mode, rows)
            verification = {"exact": True, "accounting": accounting}
            if mode == 12:
                (c, d), graph, selection = chosen_pir(method, claimed["selection"], prepared, order)
                require((pir.lift(c), pir.lift(d)) == tuple(accounting["roots"]) and graph == accounting["graph"],
                        "external PIR1 archive paid a different graph from independent selection")
                verification["selection"] = selection
            if mode == 14:
                verification["engine_selection"] = audit_scalar(method, blob, rows, claimed["engine_selection"], binary_sha)
                require(0 < claimed["engine_selection_ns"] <= 45 * 10**9, "invalid scalar selection elapsed time")
            output["arms"][method] = verification
        except (OSError, KeyError, TypeError, ValueError, ArithmeticError, RuntimeError, struct.error) as error:
            output["failures"].append({"arm": method, "reason": str(error)})
    if {"exhaustive", "unshared_same_roots"} <= output["arms"].keys():
        shared, duplicated = (output["arms"][key]["accounting"] for key in ("exhaustive", "unshared_same_roots"))
        if shared["roots"] != duplicated["roots"] or shared["frame_bytes"] != duplicated["frame_bytes"]:
            output["failures"].append({"arm": "unshared_same_roots", "reason": "root or payload changed in the sharing ablation"})
        else:
            paths = [folder / f"{arm}.exr1" for arm in ("exhaustive", "unshared_same_roots")]
            first, second = (path.read_bytes()[OUTER.size + account["inner_header_bytes"] + account["model_bytes"]:]
                             for path, account in zip(paths, (shared, duplicated), strict=True))
            if first != second:
                output["failures"].append({"arm": "unshared_same_roots", "reason": "sharing comparison altered frame bytes"})
    output["verification_ns"] = perf_counter_ns() - started
    if not output["failures"]:
        outputs = {arm: evidence["accounting"]["complete_bytes"] for arm, evidence in output["arms"].items()}
        ordinary = {arm: outputs[arm] for arm in (*VENDOR, "lane_delta_zstd", "xz_delta16_6") if arm in outputs}
        whole = min(ordinary, key=lambda arm: (ordinary[arm], arm))
        output["comparison"] = {
            "strongest_ordinary_arm": whole,
            "complete_bytes": outputs,
            "candidate_minus_reference_bytes": {
                "joint_minus_order0_16": outputs["joint_16"] - outputs["order0_16"],
                "joint_minus_order0_64": outputs["joint_64"] - outputs["order0_64"],
                "graph_depth2_minus_depth1": outputs["exhaustive"] - outputs["flat_exhaustive"],
                "graph_depth2_minus_fixed_zero": outputs["exhaustive"] - outputs["fixed_zero"],
                "graph_depth2_minus_fixed_split": outputs["exhaustive"] - outputs["fixed_split"],
                "graph_depth2_minus_strongest_ordinary": outputs["exhaustive"] - outputs[whole],
                "engine_minus_direct_depth1": outputs["engine_depth1"] - outputs["direct_depth1"],
                "engine_minus_direct_depth2": outputs["engine_depth2"] - outputs["direct_depth2"],
                "engine_depth2_minus_engine_depth1": outputs["engine_depth2"] - outputs["engine_depth1"],
                "engine_depth2_minus_scalar_off": outputs["engine_depth2"] - outputs["scalar_off"],
                "engine_depth2_minus_strongest_ordinary": outputs["engine_depth2"] - outputs[whole],
            },
        }
    return output


FROZEN = (
    "EXTERNAL-PROTOCOL.md", "external-protocol.sha256", "external-sources.json", "external_sources.py", "external_wire.py",
    "external_codecs.py", "external_engine.py", "external_run.py", "external_independent.py",
    "external-engine/Cargo.toml", "external-engine/Cargo.lock", "external-engine/src/main.rs",
    "run.py", "wire.py", "learn.py", "independent.py", "fixtures.py",
    "../soul-compress-012/wire.py", "../soul-compress-012/independent.py",
    "../soul-compress-002/paid-residual/independent.py",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--member", choices=("beijing-air",), help="verify only the amended Beijing acquisition")
    parser.add_argument("--engine-bin", type=Path, default=HERE / "external-engine/target/release/compress013-engine")
    args = parser.parse_args()
    started = perf_counter_ns()
    result = {"frozen_commit": args.frozen_commit, "member_scope": args.member, "members": {}, "failures": []}
    failures = (OSError, KeyError, TypeError, ValueError, ArithmeticError, RuntimeError, struct.error,
                subprocess.SubprocessError)
    try:
        checked_freeze(args.frozen_commit, FROZEN)
        protocol_sha = digest((HERE / "EXTERNAL-PROTOCOL.md").read_bytes())
        require((HERE / "external-protocol.sha256").read_text().split() == [protocol_sha, "EXTERNAL-PROTOCOL.md"],
                "protocol checksum does not match freeze")
        raw_primary = args.primary.read_bytes()
        measured = json.loads(raw_primary)
        require(measured["frozen_commit"] == args.frozen_commit and measured["protocol_sha256"] == protocol_sha,
                "primary run is outside the exact independent freeze")
        require(measured.get("member_scope") == args.member, "primary and independent member scope differ")
        result["protocol_sha256"] = protocol_sha
        result["primary_receipt_sha256"] = digest(raw_primary)
        result["primary_failures"] = measured["failures"]
        binary_sha = digest(args.engine_bin.read_bytes())
        require(binary_sha == ENGINE_BINARY_SHA and measured["engine"]["sha256"] == binary_sha and
                measured["engine"]["revision"] == ENGINE_REVISION and
                measured["engine"]["encoder_binary_bytes"] == args.engine_bin.stat().st_size,
                "released Engine bridge or dependency accounting differs")
        require(not measured["synthetic_only"] and measured["engine_execution"] and measured["python"] == "3.11.13" and
                measured["codecs"] == {"zstd": "1.5.7", "brotli": "1.1.0", "xz": "5.8.4", "bzip2": "1.0.8"} and
                0 < measured["peak_rss_bytes"] <= 128 * 1024**2, "receiver or evaluation scope differs")
        result["engine_binary_sha256"] = binary_sha
        plan = json.loads((HERE / "external-sources.json").read_bytes())
        if args.member:
            plan = {args.member: plan[args.member]}
        require(set(measured["members"]) <= set(plan), "primary recorded unregistered external sources")
        for name, selected in plan.items():
            try:
                outcome = audit_member(name, selected, measured["members"][name], args.scratch, binary_sha)
                result["members"][name] = outcome
                result["failures"].extend({"member": name, **item} for item in outcome["failures"])
            except failures as error:
                result["failures"].append({"member": name, "reason": str(error)})
    except failures as error:
        result["failures"].append({"stage": "preflight", "reason": str(error)})
    result["exact_archives"] = sum(len(member["arms"]) for member in result["members"].values())
    result["verification_ns"] = perf_counter_ns() - started
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"{result['exact_archives']} independently verified archives and {len(result['failures'])} audit failures")
    return bool(result["failures"] or result.get("primary_failures"))


if __name__ == "__main__":
    sys.exit(main())
