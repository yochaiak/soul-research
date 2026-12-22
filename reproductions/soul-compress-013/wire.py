"""Standalone four-lane PIR1 interaction-program archive."""

import hashlib
import importlib.util
from itertools import islice
from pathlib import Path
import struct
from typing import NamedTuple
import zlib

MAGIC = b"PIR1"
HEADER = struct.Struct("<4sHHBH5II")
WORD = struct.Struct("<i")
ROW = struct.Struct("<4i")
MAX_ROWS = 2048
MAX_NODES = 4
MAX_DEPTH = 2
MAX_ARCHIVE_BYTES = 64 * 1024
MAX_FRAME_BYTES = MAX_ROWS * 4 * 5
ADD, SUB, MUL64 = range(3)
MODES = {"raw_literal": 0, "raw_zstd": 1, "lane_delta_zstd": 2, "fixed_split": 3,
         "model_split": 4, "unshared_split": 5, "lane_raw_zstd": 6}
MODE_NAMES = {tag: mode for mode, tag in MODES.items()}
MODELS = ("model_split", "unshared_split")
SPLIT = ("fixed_split", *MODELS)
SEGMENTS = ("a_all", "b_all", "cd_prefix", "c_suffix", "d_suffix")

_spec = importlib.util.spec_from_file_location(
    "compress013_paid_residual", Path(__file__).resolve().parents[1] / "soul-compress-012/wire.py"
)
_paid = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_paid)

I32_MIN = _paid.I32_MIN
I32_MAX = _paid.I32_MAX
MAX_INTEGER_BYTES = _paid.MAX_INTEGER_BYTES
ZSTD_VERSION = _paid.ZSTD_VERSION
ZSTD_LEVEL = _paid.ZSTD_LEVEL
encode_integer = _paid.encode_integer
decode_integer = _paid.decode_integer
require = _paid.require


class Graph(NamedTuple):
    nodes: tuple[tuple[int, int, int], ...]
    root_c: int
    root_d: int


def _i32(value):
    return type(value) is int and I32_MIN <= value <= I32_MAX


def _rows(rows):
    result = tuple(tuple(islice(row, 5)) for row in islice(rows, MAX_ROWS + 1))
    require(1 <= len(result) <= MAX_ROWS, "invalid PIR1 row count")
    require(all(len(row) == 4 and all(map(_i32, row)) for row in result),
            "PIR1 rows must contain four signed i32 words")
    return result


def _row_bytes(rows):
    return b"".join(ROW.pack(*row) for row in rows)


def _lanes(rows):
    return tuple(zip(*rows))


def _checked_graph(model, shared):
    nodes = tuple(islice(model.nodes, MAX_NODES + 1))
    require(len(nodes) <= MAX_NODES, "too many PIR1 graph nodes")
    node_end = 4 + len(nodes)
    used = [0] * node_end
    depths = [0] * 4
    keys = [(ref,) for ref in range(4)]
    canonical = []
    for index, node in enumerate(nodes, 4):
        parts = tuple(islice(node, 4))
        require(len(parts) == 3 and all(type(value) is int for value in parts),
                "PIR1 opcode node requires three integer fields")
        op, left, right = parts
        require(op in (ADD, SUB, MUL64) and 0 <= left < index and 0 <= right < index,
                "invalid PIR1 opcode or nonbackward reference")
        require(left < 4 or right < 4, "PIR1 node requires at least one leaf operand")
        depth = max(depths[left], depths[right]) + 1
        require(depth <= MAX_DEPTH, "PIR1 graph depth exceeds two")
        require(op == SUB or keys[left] <= keys[right], "noncanonical commutative operand order")
        depths.append(depth)
        keys.append((4 + op, keys[left], keys[right]))
        used[left] += 1
        used[right] += 1
        canonical.append(parts)
    for root in (model.root_c, model.root_d):
        require(type(root) is int and 0 <= root < node_end, "invalid PIR1 root selector")
        used[root] += 1
    # Both roots use the same canonical child-before-parent traversal.
    order = []
    visited = set()

    def visit(ref):
        if ref < 4 or ref in visited:
            return
        visited.add(ref)
        _, left, right = canonical[ref - 4]
        visit(left)
        visit(right)
        order.append(ref)

    visit(model.root_c)
    visit(model.root_d)
    require(order == list(range(4, node_end)), "unreachable or noncanonical PIR1 graph node order")
    if shared:
        require(len(set(keys[4:])) == len(nodes), "duplicate PIR1 node in shared graph")
    else:
        require(all(visits == 1 for visits in used[4:]), "shared PIR1 node in unshared graph")
    return Graph(tuple(canonical), model.root_c, model.root_d)


def _model_bytes(graph):
    return bytes((len(graph.nodes), graph.root_c, graph.root_d, *(part for node in graph.nodes for part in node)))


def serialize_model(model, *, shared=True):
    return _model_bytes(_checked_graph(model, shared))


def _parse_model(data, shared):
    require(3 <= len(data) <= 3 + 3 * MAX_NODES, "invalid PIR1 model extent")
    count, root_c, root_d = data[:3]
    require(count <= MAX_NODES and len(data) == 3 + 3 * count, "invalid PIR1 model node count")
    nodes = tuple(tuple(data[start:start + 3]) for start in range(3, len(data), 3))
    return _checked_graph(Graph(nodes, root_c, root_d), shared)


def model_cost(model, *, shared=True):
    return len(serialize_model(model, shared=shared))


def predict_pair(model, a, b, prev_a, prev_b):
    """Evaluate a previously validated graph with exact integer operations."""
    values = [a, b, prev_a, prev_b]
    for op, left, right in model.nodes:
        x, y = values[left], values[right]
        if op == ADD:
            result = x + y
        elif op == SUB:
            result = x - y
        else:
            result = (x * y) // 64
        values.append(min(I32_MAX, max(I32_MIN, result)))
    return values[model.root_c], values[model.root_d]


def compress_frame(data):
    require(isinstance(data, bytes) and 1 <= len(data) <= MAX_FRAME_BYTES, "invalid PIR1 Zstandard input extent")
    return _paid._backend._deflate(data)


def _inflate(frame, minimum, maximum):
    require(0 < minimum <= maximum <= MAX_FRAME_BYTES, "invalid PIR1 Zstandard output bounds")
    return _paid._decompress_frame(frame, minimum, maximum)


def _delta(values, previous=0):
    result = bytearray()
    for value in values:
        result.extend(encode_integer(value - previous))
        previous = value
    return bytes(result)


def _rebuild_deltas(data, counts, predecessors):
    cursor = 0
    lanes = []
    for count, previous in zip(counts, predecessors, strict=True):
        lane = []
        for _ in range(count):
            difference, cursor = decode_integer(data, cursor)
            previous += difference
            require(_i32(previous), "restored PIR1 delta word exceeds signed i32")
            lane.append(previous)
        lanes.append(tuple(lane))
    require(cursor == len(data), "trailing PIR1 delta bytes")
    return tuple(lanes)


def _model_residuals(lanes, start, model):
    a, b, c, d = lanes
    c_codes = bytearray()
    d_codes = bytearray()
    previous_a = a[start - 1] if start else 0
    previous_b = b[start - 1] if start else 0
    for index in range(start, len(a)):
        pc, pd = predict_pair(model, a[index], b[index], previous_a, previous_b)
        c_codes.extend(encode_integer(c[index] - pc))
        d_codes.extend(encode_integer(d[index] - pd))
        previous_a, previous_b = a[index], b[index]
    return bytes(c_codes), bytes(d_codes)


def _rebuild_model(codes_c, codes_d, a, b, start, model):
    cursor_c = cursor_d = 0
    output_c, output_d = [], []
    previous_a, previous_b = a[start - 1], b[start - 1]
    for index in range(start, len(a)):
        pc, pd = predict_pair(model, a[index], b[index], previous_a, previous_b)
        c_error, cursor_c = decode_integer(codes_c, cursor_c)
        d_error, cursor_d = decode_integer(codes_d, cursor_d)
        c, d = pc + c_error, pd + d_error
        require(_i32(c) and _i32(d), "restored PIR1 graph word exceeds signed i32")
        output_c.append(c)
        output_d.append(d)
        previous_a, previous_b = a[index], b[index]
    require(cursor_c == len(codes_c) and cursor_d == len(codes_d), "trailing PIR1 graph residual bytes")
    return tuple(output_c), tuple(output_d)


def training_cost(prefix, model, *, shared=True):
    rows = _rows(prefix)
    graph = _checked_graph(model, shared)
    complete_model = 3 + 3 * len(graph.nodes)
    return complete_model + sum(len(compress_frame(codes)) for codes in _model_residuals(_lanes(rows), 0, graph))


def encode(rows, mode, *, prefix_count=0, model=None):
    rows = _rows(rows)
    require(mode in MODES, "unknown PIR1 mode")
    count = len(rows)
    is_split = mode in SPLIT
    require(type(prefix_count) is int and (0 < prefix_count < count if is_split else prefix_count == 0),
            "invalid PIR1 prefix count")
    require((model is not None) == (mode in MODELS), "wrong PIR1 model presence")
    raw = _row_bytes(rows)
    model_data = b""
    segments = [b""] * len(SEGMENTS)
    if mode == "raw_literal":
        segments[0] = raw
    elif mode == "raw_zstd":
        segments[0] = compress_frame(raw)
    elif mode == "lane_raw_zstd":
        segments[0] = compress_frame(b"".join(WORD.pack(word) for lane in _lanes(rows) for word in lane))
    elif mode == "lane_delta_zstd":
        segments[0] = compress_frame(b"".join(_delta(lane) for lane in _lanes(rows)))
    else:
        a, b, c, d = lanes = _lanes(rows)
        segments[0] = compress_frame(_delta(a))
        segments[1] = compress_frame(_delta(b))
        segments[2] = compress_frame(_delta(c[:prefix_count]) + _delta(d[:prefix_count]))
        if model is None:
            codes_c = _delta(c[prefix_count:], c[prefix_count - 1])
            codes_d = _delta(d[prefix_count:], d[prefix_count - 1])
        else:
            graph = _checked_graph(model, mode == "model_split")
            model_data = _model_bytes(graph)
            codes_c, codes_d = _model_residuals(lanes, prefix_count, graph)
        segments[3] = compress_frame(codes_c)
        segments[4] = compress_frame(codes_d)
    header = HEADER.pack(MAGIC, count, prefix_count, MODES[mode], len(model_data),
                         *map(len, segments), zlib.crc32(raw))
    archive = header + model_data + b"".join(segments)
    require(len(archive) <= MAX_ARCHIVE_BYTES, "PIR1 archive exceeds cap")
    return archive


def _decode_split(segments, count, prefix_count, model):
    tail = count - prefix_count
    decoded = tuple(_inflate(frame, words, words * MAX_INTEGER_BYTES)
                    for frame, words in zip(segments, (count, count, 2 * prefix_count, tail, tail), strict=True))
    a, = _rebuild_deltas(decoded[0], (count,), (0,))
    b, = _rebuild_deltas(decoded[1], (count,), (0,))
    c0, d0 = _rebuild_deltas(decoded[2], (prefix_count, prefix_count), (0, 0))
    if model is None:
        c1, = _rebuild_deltas(decoded[3], (tail,), (c0[-1],))
        d1, = _rebuild_deltas(decoded[4], (tail,), (d0[-1],))
    else:
        c1, d1 = _rebuild_model(decoded[3], decoded[4], a, b, prefix_count, model)
    return tuple(zip(a, b, c0 + c1, d0 + d1, strict=True)), tuple(map(len, decoded))


def _decode_whole(segment, count, mode):
    raw_bytes = ROW.size * count
    if mode == "lane_delta_zstd":
        decoded = _inflate(segment, 4 * count, 4 * count * MAX_INTEGER_BYTES)
        lanes = _rebuild_deltas(decoded, (count,) * 4, (0,) * 4)
        rows = tuple(zip(*lanes, strict=True))
    else:
        decoded = segment if mode == "raw_literal" else _inflate(segment, raw_bytes, raw_bytes)
        require(len(decoded) == raw_bytes, "wrong PIR1 literal byte count")
        if mode == "lane_raw_zstd":
            words = tuple(word for (word,) in WORD.iter_unpack(decoded))
            rows = tuple(zip(*(words[i * count:(i + 1) * count] for i in range(4)), strict=True))
        else:
            rows = tuple(ROW.iter_unpack(decoded))
    return rows, (len(decoded), 0, 0, 0, 0)


def _decode(archive):
    require(isinstance(archive, bytes) and HEADER.size <= len(archive) <= MAX_ARCHIVE_BYTES,
            "invalid PIR1 archive extent")
    magic, count, prefix_count, tag, model_size, *lengths, crc = HEADER.unpack_from(archive)
    require(magic == MAGIC and tag in MODE_NAMES and 1 <= count <= MAX_ROWS, "invalid PIR1 header")
    mode = MODE_NAMES[tag]
    is_split = mode in SPLIT
    if is_split:
        require(0 < prefix_count < count and all(lengths), "invalid PIR1 split extent")
    else:
        require(prefix_count == 0 and lengths[0] > 0 and not any(lengths[1:]), "invalid PIR1 whole-stream extent")
    require(HEADER.size + model_size + sum(lengths) == len(archive), "incomplete or trailing PIR1 archive bytes")
    cursor = HEADER.size + model_size
    require((model_size > 0) == (mode in MODELS), "wrong PIR1 model extent for mode")
    graph = _parse_model(archive[HEADER.size:cursor], mode == "model_split") if model_size else None
    segments = []
    for length in lengths:
        segments.append(archive[cursor:cursor + length])
        cursor += length
    if is_split:
        rows, decoded_sizes = _decode_split(segments, count, prefix_count, graph)
    else:
        rows, decoded_sizes = _decode_whole(segments[0], count, mode)
    raw = _row_bytes(rows)
    require(len(rows) == count and zlib.crc32(raw) == crc, "PIR1 reconstructed count or CRC mismatch")
    return rows, {
        "mode": mode, "mode_id": tag, "rows": count, "prefix_rows": prefix_count,
        "header_bytes": HEADER.size, "model_bytes": model_size,
        "model_header_bytes": 3 if graph is not None else 0,
        "node_bytes": 3 * len(graph.nodes) if graph is not None else 0,
        "segment_bytes": dict(zip(SEGMENTS, lengths, strict=True)),
        "decoded_segment_bytes": dict(zip(SEGMENTS, decoded_sizes, strict=True)),
        "segment_scope": "split" if is_split else "first_segment_whole_stream",
        "archive_bytes": len(archive), "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "restored_sha256": hashlib.sha256(raw).hexdigest(), "original_crc32": crc,
        "graph": graph._asdict() if graph is not None else None,
    }


def decode(archive):
    return _decode(archive)[0]


def audit(archive):
    return _decode(archive)[1]
