#!/usr/bin/env python3
"""Independent PIR1 interaction-grammar, paid wire and restoration audit."""

import argparse
from collections import Counter
from functools import lru_cache
import importlib.util
import io
from itertools import pairwise, product
import json
from pathlib import Path
import platform
import re
import resource
import struct
import subprocess
import sys
from time import perf_counter_ns
from typing import NamedTuple
import zlib


HERE = Path(__file__).resolve().parent
OLDER = HERE.parent / "soul-compress-012"
HEADER = struct.Struct("<4sHHBH5II")
ROW = struct.Struct("<4i")
I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
MODES = {0: "raw_literal", 1: "raw_zstd", 2: "lane_delta_zstd", 3: "fixed_split", 4: "model_split",
         5: "unshared_split", 6: "lane_raw_zstd"}
OPERATIONS = {0: "add", 1: "sub", 2: "mul"}
LEAVES = tuple((i,) for i in range(4))
PREFIX = 512
ROW_COUNT = 2048
SEEDS = range(13001, 13005)
ARCHIVE_CAP = 64 * 1024
SEGMENTS = ("a_all", "b_all", "cd_prefix", "c_suffix", "d_suffix")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PSD = load("compress013_psd_oracle", OLDER / "independent.py")
ENTROPY = PSD.ENTROPY
require = PSD.require
sha = PSD.sha


def encode_rows(rows):
    return b"".join(ROW.pack(*row) for row in rows)


def decode_rows(data, count):
    require(len(data) == count * ROW.size, "raw PIR1 row extent differs")
    return tuple(ROW.iter_unpack(data))


def op_result(op, a, b):
    if op == 0:
        value = a + b
    elif op == 1:
        value = a - b
    elif op == 2:
        value = a * b // 64
    else:
        raise ValueError("invalid expression operation")
    return max(I32_MIN, min(I32_MAX, value))


def expression_depth(expression):
    return 0 if len(expression) == 1 else 1 + max(expression_depth(expression[1]), expression_depth(expression[2]))


def expression_key(expression):
    if len(expression) == 1:
        return expression
    op, left, right = expression
    return (4 + op, expression_key(left), expression_key(right))


def combine(op, a, b):
    if op != 1 and expression_key(a) > expression_key(b):
        a, b = b, a
    return op, a, b


@lru_cache(maxsize=1)
def grammar():
    linear = {combine(op, a, b) for op in OPERATIONS for a, b in product(LEAVES, repeat=2)}
    recursive = {combine(op, a, b) for op in OPERATIONS for left, right in product(LEAVES, linear)
                 for a, b in ((left, right), (right, left))}
    require(len(linear) == 36 and len(recursive) == 576, "canonical bounded grammar cardinality differs")
    return tuple(sorted(set(LEAVES) | linear | recursive, key=expression_key))


def close_nodes(expression):
    if len(expression) == 1:
        return frozenset()
    return close_nodes(expression[1]) | close_nodes(expression[2]) | {expression}


def dag(root_c, root_d, shared):
    nodes = []
    memo = {}

    def insert(expression):
        if len(expression) == 1:
            return expression[0]
        if expression in memo:
            return memo[expression]
        op, left, right = expression
        lref, rref = insert(left), insert(right)
        identifier = 4 + len(nodes)
        nodes.append((op, lref, rref))
        memo[expression] = identifier
        return identifier

    c = insert(root_c)
    if not shared:
        memo.clear()
    d = insert(root_d)
    return c, d, tuple(nodes)


def model_bytes(graph):
    c, d, nodes = graph
    return bytes([len(nodes), c, d, *(field for node in nodes for field in node)])


def read_model(data, shared):
    require(3 <= len(data) <= 15, "graph extent outside 0–4 operation records")
    n, c, d = data[:3]
    require(n <= 4 and len(data) == 3 + 3 * n and c < 4 + n and d < 4 + n,
            "invalid row count, graph roots or graph extent")
    nodes = tuple(tuple(data[i:i + 3]) for i in range(3, len(data), 3))
    resolved = list(LEAVES)
    for i, (operation, left, right) in enumerate(nodes, 4):
        require(operation in OPERATIONS and left < i and right < i, "invalid operation or forward reference in graph")
        expression = combine(operation, resolved[left], resolved[right])
        require(expression_depth(expression) <= 2, "operation graph exceeds the maximum depth")
        require(len(expression[1]) == 1 or len(expression[2]) == 1, "PIR1 node requires at least one leaf operand")
        resolved.append(expression)
    wanted = dag(resolved[c], resolved[d], shared)
    require(wanted == (c, d, nodes), "noncanonical, unreachable or improperly duplicated operation graph")
    return wanted, (resolved[c], resolved[d])


def driver_prediction(graph, a, b, prev_a, prev_b):
    c, d, nodes = graph
    registers = [a, b, prev_a, prev_b]
    for op, left, right in nodes:
        registers.append(op_result(op, registers[left], registers[right]))
    return registers[c], registers[d]


def read_words(port, count, previous=0, predicted=None):
    values = []
    if predicted is None:
        for _ in range(count):
            previous += PSD.take_difference(port)
            require(I32_MIN <= previous <= I32_MAX, "exact delta reconstruction exceeds i32")
            values.append(previous)
    else:
        require(len(predicted) == count, "predictor count differs from residual cardinality")
        for value in predicted:
            word = value + PSD.take_difference(port)
            require(I32_MIN <= word <= I32_MAX, "exact interaction reconstruction exceeds i32")
            values.append(word)
    return tuple(values)


def read_single(frame, count, previous=0, predicted=None):
    plain = PSD.frame_bytes(frame, 5 * count)
    stream = io.BytesIO(plain)
    words = read_words(stream, count, previous, predicted)
    require(not stream.read(1), "trailing exact signed residual bytes")
    return words, len(plain)


def read_multiple(frame, count, lanes):
    plain = PSD.frame_bytes(frame, 5 * count * lanes)
    stream = io.BytesIO(plain)
    values = tuple(read_words(stream, count) for _ in range(lanes))
    require(not stream.read(1), "trailing multi-lane signed residual bytes")
    return values, len(plain)


def fixture(seed):
    random = PSD.splitmix64(seed)
    flat, recursive = [], []
    past_a = 0
    for _ in range(ROW_COUNT):
        a, b = next(random) % 256 - 128, next(random) % 256 - 128
        c_jitter, d_jitter = next(random) % 7 - 3, next(random) % 7 - 3
        product_value = a * b // 64
        c = product_value + c_jitter
        flat.append((a, b, c, past_a + b + d_jitter))
        recursive.append((a, b, c, product_value * past_a // 64 + d_jitter))
        past_a = a
    targets = [row[2:] for row in recursive]
    permuted = targets.copy()
    random = PSD.splitmix64(seed ^ 0xD1B54A32D192ED03)
    for start, end in ((0, PREFIX), (PREFIX, ROW_COUNT)):
        for i in range(end - 1, start, -1):
            j = start + next(random) % (i - start + 1)
            permuted[i], permuted[j] = permuted[j], permuted[i]
        require(Counter(permuted[start:end]) == Counter(targets[start:end]), "null changed paired C/D segment membership")
    null = tuple((*row[:2], *outcome) for row, outcome in zip(recursive, permuted, strict=True))
    return {f"{seed}-flat": tuple(flat), f"{seed}-recursive": tuple(recursive), f"{seed}-null": null}


def suffix_predictions(graph, a, b, prefix):
    return tuple(zip(*(driver_prediction(graph, a[i], b[i], a[i-1] if i else 0, b[i-1] if i else 0)
                       for i in range(prefix, len(a))), strict=True))


def decode(blob):
    require(HEADER.size <= len(blob) <= ARCHIVE_CAP, "complete PIR1 archive outside extent limits")
    magic, n, prefix, method, graph_size, *lengths, checksum = HEADER.unpack_from(blob)
    require(magic == b"PIR1" and method in MODES and 1 <= n <= ROW_COUNT, "invalid PIR1 magic, mode or row count")
    require(HEADER.size + graph_size + sum(lengths) == len(blob), "PIR1 charged sections do not fill archive exactly")
    model = blob[HEADER.size:HEADER.size + graph_size]
    segments = []
    offset = HEADER.size + graph_size
    for length in lengths:
        segments.append(blob[offset:offset + length])
        offset += length
    decoded_sizes = [0] * len(SEGMENTS)
    graph = roots = None
    if method in (0, 1, 2, 6):
        require(prefix == graph_size == 0 and all(length == 0 for length in lengths[1:]) and lengths[0] > 0,
                "whole-stream PIR1 uses only its first segment")
        if method == 2:
            lanes, decoded_sizes[0] = read_multiple(segments[0], n, 4)
            rows = tuple(zip(*lanes, strict=True))
        elif method == 6:
            source = PSD.frame_bytes(segments[0], n * ROW.size)
            require(len(source) == n * ROW.size, "incorrect raw lane source extent")
            decoded_sizes[0] = len(source)
            rows = tuple(zip(*(PSD.samples(source[4*n*i:4*n*(i+1)]) for i in range(4)), strict=True))
        else:
            source = segments[0] if method == 0 else PSD.frame_bytes(segments[0], n * ROW.size)
            decoded_sizes[0] = len(source)
            rows = decode_rows(source, n)
    else:
        require(0 < prefix < n and all(lengths), "invalid split prefix, suffix or segment extent")
        if method in (4, 5):
            graph, roots = read_model(model, method == 4)
        else:
            require(graph_size == 0, "fixed-split must not contain a model")
        a, decoded_sizes[0] = read_single(segments[0], n)
        b, decoded_sizes[1] = read_single(segments[1], n)
        (c_before, d_before), decoded_sizes[2] = read_multiple(segments[2], prefix, 2)
        estimates = suffix_predictions(graph, a, b, prefix) if graph is not None else (None, None)
        c_after, decoded_sizes[3] = read_single(segments[3], n - prefix, c_before[-1], estimates[0])
        d_after, decoded_sizes[4] = read_single(segments[4], n - prefix, d_before[-1], estimates[1])
        rows = tuple(zip(a, b, c_before + c_after, d_before + d_after, strict=True))
    raw = encode_rows(rows)
    require(zlib.crc32(raw) == checksum, "original PIR1 row CRC differs")
    return raw, {"mode": MODES[method], "mode_id": method, "row_count": n, "prefix_rows": prefix,
                 "header_bytes": HEADER.size, "model_bytes": graph_size, "model_header_bytes": 3 if graph is not None else 0,
                 "node_bytes": 3 * len(graph[2]) if graph is not None else 0, "archive_bytes": len(blob),
                 "segment_bytes": dict(zip(SEGMENTS, lengths, strict=True)), "decoded_segment_bytes": dict(zip(SEGMENTS, decoded_sizes, strict=True)),
                 "archive_sha256": sha(blob), "restored_sha256": sha(raw), "original_crc32": checksum,
                 "graph": graph, "roots": roots}


def differences(values, previous=0):
    return b"".join(PSD.difference_wire(b-a) for a, b in pairwise((previous, *values)))


def standalone(rows, method, prefix=0, graph=None):
    raw = encode_rows(rows)
    a, b, c, d = tuple(zip(*rows, strict=True))
    stages = [b""] * len(SEGMENTS)
    if method in (0, 1, 2, 6):
        plain = {0: raw, 1: raw}
        if method == 2:
            plain[2] = b"".join(differences(lane) for lane in (a, b, c, d))
        if method == 6:
            plain[6] = b"".join(PSD.sample_bytes(lane) for lane in (a, b, c, d))
        stages[0] = plain[method] if method == 0 else ENTROPY._deflate(plain[method])
    else:
        for i, lane in enumerate((a, b)):
            stages[i] = ENTROPY._deflate(differences(lane))
        stages[2] = ENTROPY._deflate(differences(c[:prefix]) + differences(d[:prefix]))
        if graph is None:
            for i, lane in enumerate((c, d), 3):
                stages[i] = ENTROPY._deflate(differences(lane[prefix:], lane[prefix-1]))
        else:
            for i, (lane, expected) in enumerate(zip((c, d), suffix_predictions(graph, a, b, prefix), strict=True), 3):
                encoded = b"".join(PSD.difference_wire(x - y) for x, y in zip(lane[prefix:], expected, strict=True))
                stages[i] = ENTROPY._deflate(encoded)
    model = model_bytes(graph) if graph is not None else b""
    outer = HEADER.pack(b"PIR1", len(rows), prefix, method, len(model), *map(len, stages), zlib.crc32(raw))
    return outer + model + b"".join(stages)


def lift(expression):
    if len(expression) == 1:
        return expression[0]
    op, a, b = expression
    return [op, lift(a), lift(b)]


def row_predictions(prefix):
    old_a = old_b = 0
    base_rows = []
    for a, b, _, _ in prefix:
        base_rows.append((a, b, old_a, old_b))
        old_a, old_b = a, b
    leaves = tuple(zip(*base_rows, strict=True))

    @lru_cache(maxsize=None)
    def candidates(expression):
        if len(expression) == 1:
            return leaves[expression[0]]
        op, a, b = expression
        return tuple(op_result(op, x, y) for x, y in zip(candidates(a), candidates(b), strict=True))
    return candidates


class Candidate(NamedTuple):
    root: tuple
    nodes: int
    mask: int
    bytes_: int
    frame_cost: int
    entropy: int
    residual_sha256: str
    occupied_bins: int


def candidate_table(prefix):
    expressions = grammar()
    predict = row_predictions(prefix)
    bit_positions = {expression: bit for bit, expression in enumerate(expressions)}
    masks = {expression: sum(1 << bit_positions[node] for node in close_nodes(expression)) for expression in expressions}
    targets = tuple(zip(*prefix, strict=True))[2:]
    result = []
    for truth in targets:
        candidates = []
        for expression in expressions:
            residual = b"".join(PSD.difference_wire(actual - estimate)
                                for actual, estimate in zip(truth, predict(expression), strict=True))
            mask = masks[expression]
            counts = Counter(residual)
            candidates.append(Candidate(expression, mask.bit_count(), mask, len(residual), len(ENTROPY._deflate(residual)),
                                        PSD.symbol_entropy(counts), sha(residual), len(counts)))
        result.append(tuple(candidates))
    predict.cache_clear()
    return tuple(result)


def compare_nodes(c, d, shared):
    return (c.mask | d.mask).bit_count() if shared else c.nodes + d.nodes


def full_pair_cost(c, d, shared):
    return c.frame_cost + d.frame_cost + 3 + 3 * compare_nodes(c, d, shared)


def order_zero(roots):
    return tuple(sorted(((value.entropy + 6144 * value.nodes, value, None) for value in roots),
                        key=lambda row: (row[0], expression_key(row[1].root))))


def joint_order(candidates):
    first, second = candidates
    projections_c = [float("inf")] * len(first)
    projections_d = [float("inf")] * len(second)
    partners_c = [None] * len(first)
    partners_d = [None] * len(second)
    for i, c in enumerate(first):
        for j, d in enumerate(second):
            score = c.entropy + d.entropy + 6144 * (1 + compare_nodes(c, d, True))
            if score < projections_c[i]:
                projections_c[i] = score
                partners_c[i] = d.root
            if score < projections_d[j]:
                projections_d[j] = score
                partners_d[j] = c.root

    def ordered(roots, scores, partners):
        return tuple(sorted(zip(scores, roots, partners, strict=True), key=lambda row: (row[0], expression_key(row[1].root))))

    return ordered(first, projections_c, partners_c), ordered(second, projections_d, partners_d)


def choose(candidates, shared):
    a, b = candidates
    selected = None
    best = None
    for c in a:
        c_key = expression_key(c.root)
        for d in b:
            count = compare_nodes(c, d, shared)
            score = c.frame_cost + d.frame_cost + 3 + 3 * count
            if best is None or (score, count) <= best[:2]:
                rank = (score, count, c_key, expression_key(d.root))
                if best is None or rank < best:
                    best, selected = rank, (c, d)
    require(selected is not None, "empty approved root set")
    graph = dag(*(x.root for x in selected), shared=shared)
    require(best[1] == len(graph[2]), "selected prefix cost did not pay for every operator record")
    return selected, graph, best[0]


def self_test():
    classes = Counter(map(expression_depth, grammar()))
    require(HEADER.size == 35 and classes == {0: 4, 1: 36, 2: 576}, "whole grammar depth or header wire differs")
    require(op_result(2, -1, 63) == -1 and op_result(0, I32_MAX, 1) == I32_MAX
            and op_result(1, I32_MIN, 1) == I32_MIN, "math operation rounding or saturation differs")
    rows = ((I32_MIN, -1, I32_MAX, 0), (0, 2, I32_MIN, I32_MAX), (-45, 7, 12, -23), (72, -9, 0, -1))
    p = combine(2, LEAVES[0], LEAVES[1])
    q = combine(2, LEAVES[2], p)
    shared, duplicated = dag(p, q, True), dag(p, q, False)
    require(len(model_bytes(duplicated)) - len(model_bytes(shared)) == 3, "common toy subexpression did not save three paid bytes")
    for mode in (0, 1, 2, 3, 4, 5, 6):
        graph = shared if mode == 4 else duplicated if mode == 5 else None
        prefix = 2 if mode in (3, 4, 5) else 0
        blob = standalone(rows, mode, prefix, graph)
        raw, facts = decode(blob)
        require(raw == encode_rows(rows) and facts["mode_id"] == mode and facts["archive_bytes"] == len(blob),
                "independent toy full i32 wire failed exact restore")
    valid = standalone(rows, 4, 2, shared)
    PSD.negative(lambda: decode(valid + b"\0"), "do not fill archive")
    PSD.negative(lambda: decode(valid[:-1]), "do not fill archive")
    PSD.negative(lambda: decode(valid[:31] + bytes([valid[31] ^ 1]) + valid[32:]), "CRC")
    PSD.negative(lambda: read_model(bytes((1,4,0,0,4,1)), True), "forward reference")
    PSD.negative(lambda: read_model(bytes((1,4,0,3,0,1)), True), "invalid operation")
    PSD.negative(lambda: read_model(bytes((1,8,0,0,0,1)), True), "graph roots")
    PSD.negative(lambda: read_model(model_bytes(duplicated), True), "noncanonical")
    PSD.negative(lambda: read_model(model_bytes(shared), False), "noncanonical")
    over_depth = (6, 0, ((0,0,1), (0,2,4), (0,3,5)))
    PSD.negative(lambda: read_model(model_bytes(over_depth), True), "maximum depth")
    both_composite = dag(combine(0, combine(1, LEAVES[0], LEAVES[2]), combine(0, LEAVES[2], LEAVES[3])), LEAVES[0], True)
    PSD.negative(lambda: read_model(model_bytes(both_composite), True), "leaf operand")
    frame = ENTROPY._deflate(bytes(len(rows) * ROW.size))
    two_frames = HEADER.pack(b"PIR1", len(rows), 0, 1, 0, 2*len(frame), 0, 0, 0, 0, zlib.crc32(encode_rows(rows))) + frame * 2
    PSD.negative(lambda: decode(two_frames), "Unexpected data after the Zstandard frame")
    return {"grammar_by_depth": dict(classes), "seven_exact_i32_toy_wires": True,
            "forward_reference_depth_duplicate_counts_crc_and_extent_rejections": True,
            "common_residual_varints_and_integrity": PSD.self_test()}


CONTROLS = ("raw_literal", "raw_zstd", "lane_delta_zstd", "lane_raw_zstd", "fixed_split")
EXHAUSTIVE = {"leaf_exhaustive": (0, True), "flat_exhaustive": (1, True), "exhaustive": (2, True),
              "unshared_exhaustive": (2, False)}
SHORTLISTS = {f"{method}_{cap}": (method, cap) for method in ("order0", "joint") for cap in (16, 64)}
PAID_METHODS = set(EXHAUSTIVE) | set(SHORTLISTS) | {"unshared_same_roots"}
KIND = {name: k for k, name in MODES.items()}
PLANTED_PRODUCT = combine(2, LEAVES[0], LEAVES[1])
PLANTED = {"flat": (PLANTED_PRODUCT, combine(0, LEAVES[1], LEAVES[2])),
           "recursive": (PLANTED_PRODUCT, combine(2, LEAVES[2], PLANTED_PRODUCT))}


def json_shape(value):
    return json.loads(json.dumps(value))


def audit_ranking(measured, model, method):
    def serial(row):
        score, candidate, partner = row
        return {"root": lift(candidate.root), "score_units": score, "partner": lift(partner) if partner is not None else None}

    ordered = {lane: [serial(row) for row in rows] for rows, lane in zip(model, ("c", "d"), strict=True)}
    paid = {"method": method, "max_depth": 2, "share": True, "pair_evaluations": 616**2 if method == "joint" else 0,
            "candidate_roots": [616, 616], "ordered_scores_sha256": sha(json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode()),
            "shortlist_c": ordered["c"][:64], "shortlist_d": ordered["d"][:64]}
    require(measured["ranking_ns"] >= 0 and {k: v for k, v in measured.items() if k != "ranking_ns"} == paid,
            f"{method} proxy rank, projected partner or work differs")
    return {key: paid[key] for key in ("method", "pair_evaluations", "ordered_scores_sha256")}


def record_graph(graph):
    return None if graph is None else {"root_c": graph[0], "root_d": graph[1], "nodes": [list(item) for item in graph[2]]}


def audit_archive(receipt, path, rows, mode, prefix, graph=None):
    started = perf_counter_ns()
    wire = path.read_bytes()
    raw, ledger = decode(wire)
    require(raw == encode_rows(rows) and wire == standalone(rows, KIND[mode], prefix, graph), "canonical independent paid archive bytes differ")
    for key in ("archive_sha256", "restored_sha256", "mode"):
        require(receipt[key] == ledger[key], f"reported {key} differs from independently restored archive")
    require(receipt["complete_bytes"] == len(wire) and ledger["graph"] == graph and receipt["model"] == record_graph(graph)
            and min(receipt[key] for key in ("encode_ns", "decode_ns")) >= 0, "archive model, extent or timings differ")
    normalized = {k: v for k, v in ledger.items() if k not in ("row_count", "roots", "graph")}
    normalized.update(rows=ledger["row_count"], graph=record_graph(graph),
                      segment_scope="split" if prefix else "first_segment_whole_stream")
    require(receipt["accounting"] == normalized, "full native row, model or segment byte ledger differs")
    require(len(wire) == ledger["header_bytes"] + ledger["model_bytes"] + sum(ledger["segment_bytes"].values()),
            "one whole archive component is unpaid")
    return {"exact_standalone": True, "complete_bytes": len(wire), "accounting": normalized,
            "roots": [lift(x) for x in ledger["roots"]] if ledger["roots"] else None,
            "independent_archive_verification_ns": perf_counter_ns() - started}


def audit_selection(observed, candidates, count, depth, shared, budget=None, ranking=None):
    (c, d), graph, cost = choose(candidates, shared)
    m = len(candidates[0])
    n = len(candidates[1])
    evaluated_mask = 0
    for first in candidates:
        for root in first:
            evaluated_mask |= root.mask
    work = {"c_candidates": m, "d_candidates": n, "frame_encodes": m + n, "pair_evaluations": m*n,
            "node_applications": evaluated_mask.bit_count() * count, "residual_values": (m+n)*count,
            "residual_bytes": sum(value.bytes_ for collection in candidates for value in collection)}
    expected = {"roots": [lift(c.root), lift(d.root)], "training_bytes": cost, "training_model_bytes": len(model_bytes(graph)),
                "training_frame_bytes": [c.frame_cost, d.frame_cost], "node_count": len(graph[2]), "work": work,
                "max_depth": depth, "share": shared, "budget_per_target": budget, "ranking": ranking}
    require(observed["selection_ns"] >= 0 and {k: v for k, v in observed.items() if k != "selection_ns"} == expected,
            "shortlist or exhaustive minimum, exact prefix charge, pair budget or work differ")
    return (c.root, d.root), graph, {**expected, "prefix_residual_sha256": [c.residual_sha256, d.residual_sha256]}


def audit_member(rows, folder, measured, prefix_count=PREFIX, planted=None):
    start = perf_counter_ns()
    prefix = rows[:prefix_count]
    require(not measured["failures"] and measured["rows"] == len(rows) and measured["prefix_rows"] == len(prefix)
            and measured["source_sha256"] == sha(encode_rows(rows)) and measured["prefix_sha256"] == sha(encode_rows(prefix))
            and 0 < measured["member_elapsed_ns"] <= 30 * 10**9 and 0 < measured["peak_rss_bytes"] <= 64 * 1024**2
            and measured["preparation_ns"] >= 0, "primary scope, full or prefix digest, or resource limits differ")
    require(set(measured["arms"]) == set(CONTROLS) | PAID_METHODS and set(measured["rankings"]) == {"order0", "joint"},
            "missing or extra frozen arms")
    base = candidate_table(prefix)
    preparation = {"prefix_rows": len(prefix), "grammar_roots": 616, "evaluated_roots": 616, "rejected_roots": 0,
                   "node_applications": (36+576)*len(prefix), "residual_values": 2*616*len(prefix),
                   "residual_bytes": sum(row.bytes_ for target in base for row in target)}
    require(measured["preparation_work"] == preparation, "prefix work or accounting differs")
    ordered = {"order0": tuple(order_zero(target) for target in base), "joint": joint_order(base)}
    rankings = {name: audit_ranking(measured["rankings"][name], table, name) for name, table in ordered.items()}
    output = {}
    for name in CONTROLS:
        part = prefix_count if name == "fixed_split" else 0
        output[name] = audit_archive(measured["arms"][name], folder/f"{name}.pir1", rows, name, part)
    for name, (limit, share) in EXHAUSTIVE.items():
        candidates = tuple(tuple(record for record in table if expression_depth(record.root) <= limit) for table in base)
        recorded = measured["arms"][name]
        roots, graph, scoring = audit_selection(recorded["selection"], candidates, len(prefix), limit, share)
        output[name] = {**audit_archive(recorded, folder/f"{name}.pir1", rows, "model_split" if share else "unshared_split",
                                        prefix_count, graph), "selection": scoring, "matches_planted": None if planted is None else roots == planted}
    for name, (ranking, cap) in SHORTLISTS.items():
        candidates = tuple(tuple(entry[1] for entry in target[:cap]) for target in ordered[ranking])
        recorded = measured["arms"][name]
        roots, graph, scoring = audit_selection(recorded["selection"], candidates, len(prefix), 2, True, cap, ranking)
        output[name] = {**audit_archive(recorded, folder/f"{name}.pir1", rows, "model_split", prefix_count, graph),
                        "selection": scoring, "matches_planted": None if planted is None else roots == planted}
    winner = output["exhaustive"]
    named = output["exhaustive"]["roots"]
    roots = tuple(next(c.root for c in col if lift(c.root) == tag) for tag, col in zip(named, base, strict=True))
    duplicated = dag(*roots, shared=False)
    arm = measured["arms"]["unshared_same_roots"]
    require(arm["roots"] == named and arm["shared_selection_source"] == "exhaustive" and "selection" not in arm,
            "unshared same-roots control changed acquired instructions or trained again")
    compare = audit_archive(arm, folder/"unshared_same_roots.pir1", rows, "unshared_split", prefix_count, duplicated)
    require(compare["accounting"]["segment_bytes"] == winner["accounting"]["segment_bytes"]
            and compare["complete_bytes"] - winner["complete_bytes"] == compare["accounting"]["node_bytes"] - winner["accounting"]["node_bytes"],
            "isolated operator duplication did not charge exactly its additional node bytes")
    with_share = (folder / "exhaustive.pir1").read_bytes()[HEADER.size + winner["accounting"]["model_bytes"]:]
    with_copy = (folder / "unshared_same_roots.pir1").read_bytes()[HEADER.size + compare["accounting"]["model_bytes"]:]
    require(with_share == with_copy, "isolated reuse counterfactual changed exact residual or driver frames")
    output["unshared_same_roots"] = {**compare, "matches_planted": winner["matches_planted"]}
    require(set(p.name for p in folder.iterdir()) == {f"{key}.pir1" for key in output}, "unexpected private scratch files")
    elapsed = perf_counter_ns() - start
    require(elapsed <= 30 * 10**9, "independent bounded member verification took over 30 seconds")
    return {"arms": output, "rankings": rankings, "preparation_work": preparation,
            "source_sha256": sha(encode_rows(rows)), "prefix_sha256": sha(encode_rows(prefix)), "independent_member_ns": elapsed,
            "independent_archive_verification_ns": sum(value["independent_archive_verification_ns"] for value in output.values())}


def cohort_summary(members):
    groups = {}
    for category in ("flat", "recursive", "null"):
        included = {name: cell for name, cell in members.items() if name.endswith("-" + category)}
        summary = {"scored": len(included), "failed_or_unverified": len(SEEDS) - len(included),
                   "engine_specific_bytes": None, "members": {}}
        for name, cell in included.items():
            arms = cell["arms"]
            costs = {key: value["complete_bytes"] for key, value in arms.items()}
            conventional = min((tag for tag in CONTROLS if tag != "fixed_split"), key=lambda tag: (costs[tag], tag))
            one = summary["members"].setdefault(name, {})
            one["complete_bytes"] = costs
            one["strongest_whole_stream"] = conventional
            diffs = {"joint16_minus_order0_16": costs["joint_16"] - costs["order0_16"],
                     "joint64_minus_order0_64": costs["joint_64"] - costs["order0_64"],
                     "exhaustive_minus_flat": costs["exhaustive"] - costs["flat_exhaustive"],
                     "exhaustive_minus_leaf": costs["exhaustive"] - costs["leaf_exhaustive"],
                     "exhaustive_minus_unshared_exhaustive": costs["exhaustive"] - costs["unshared_exhaustive"],
                     "exhaustive_minus_unshared_same_roots": costs["exhaustive"] - costs["unshared_same_roots"]}
            for method in (*EXHAUSTIVE, *SHORTLISTS):
                diffs[f"{method}_minus_acquisition_off"] = costs[method] - costs["fixed_split"]
                diffs[f"{method}_minus_strongest_whole_stream"] = costs[method] - costs[conventional]
            one["signed_candidate_minus_alternative_bytes"] = diffs
        if included:
            named_totals = next(iter(summary["members"].values()))
            summary["complete_totals"] = {arm: sum(c["complete_bytes"][arm] for c in summary["members"].values())
                                          for arm in named_totals["complete_bytes"]}
            summary["planted_pair_recoveries"] = None if category == "null" else {
                arm: sum(entry["arms"][arm]["matches_planted"] for entry in included.values())
                for arm in (*EXHAUSTIVE, *SHORTLISTS)}
            summary["contrast_totals"] = {}
            for metric in named_totals["signed_candidate_minus_alternative_bytes"]:
                values = [c["signed_candidate_minus_alternative_bytes"][metric] for c in summary["members"].values()]
                summary["contrast_totals"][metric] = {"wins": sum(x < 0 for x in values), "ties": values.count(0),
                                                       "losses": sum(x > 0 for x in values), "total_bytes": sum(values)}
        groups[category] = summary
    return groups


def checked_freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact signed synthetic revision")
    paths = ("PROTOCOL.md", "protocol.sha256", "fixtures.py", "learn.py", "test_learn.py", "wire.py", "test_wire.py",
             "run.py", "independent.py", "../soul-compress-012/wire.py", "../soul-compress-012/independent.py",
             "../soul-compress-002/paid-residual/independent.py")
    for relative in paths:
        path = (HERE / relative).resolve()
        name = path.relative_to(HERE.parent.parent)
        committed = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=HERE)
        require(committed == path.read_bytes(), f"{name} does not match signed freeze")
    expected = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [expected, "PROTOCOL.md"],
            "frozen experiment protocol hash mismatch")
    return expected


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--frozen-commit")
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), indent=2))
        return
    if not all((args.frozen_commit, args.scratch, args.primary, args.receipt)):
        cli.error("verification requires signed synthetic revision, scratch, and primary and independent receipts")
    output = {"frozen_commit": args.frozen_commit, "synthetic_only": True, "engine_execution": False,
              "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "independent receiver requires registered CPython 3.11.13")
        output["protocol_sha256"] = checked_freeze(args.frozen_commit)
        output["toy_controls"] = self_test()
        receipt_data = args.primary.read_bytes()
        primary = json.loads(receipt_data)
        output["primary_receipt_sha256"] = sha(receipt_data)
        output["primary_failures"] = primary["failures"]
        require(primary["frozen_commit"] == args.frozen_commit and primary["protocol_sha256"] == output["protocol_sha256"]
                and primary["synthetic_only"] and not primary["engine_execution"] and primary["zstandard"] == "1.5.7"
                and primary["python"] == "3.11.13" and 0 < primary["peak_rss_bytes"] <= 64 * 1024**2,
                "primary pin, entropy backend, declared data scope or RSS differ")
        names = {f"{seed}-{kind}" for seed in SEEDS for kind in ("flat", "recursive", "null")}
        require(set(primary["members"]).issubset(names) and {p.name for p in args.scratch.iterdir()}.issubset(names),
                "primary expanded the registered synthetic cohort")
        for seed in SEEDS:
            for name, values in fixture(seed).items():
                try:
                    planted = PLANTED.get(name.split("-", 1)[1])
                    output["members"][name] = audit_member(values, args.scratch/name, primary["members"][name], PREFIX, planted)
                except (KeyError, OSError, TypeError, ValueError, struct.error) as error:
                    output["failures"].append({"member": name, "reason": str(error)})
    except (KeyError, OSError, TypeError, ValueError, struct.error, subprocess.SubprocessError) as error:
        output["failures"].append({"stage": "preflight", "reason": str(error)})
    output["cohorts"] = cohort_summary(output["members"])
    output["independent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["independent_peak_rss_bytes"] > 64 * 1024**2:
        output["failures"].append({"stage": "resources", "reason": "independent RSS exceeded 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"{len(output['members'])} independently verified members, {len(output['failures'])} failures")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
