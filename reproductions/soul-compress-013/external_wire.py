"""Paid and exactly reversible EXR1 archives for COMPRESS-013 real information."""

import struct
import zlib

import external_codecs as codecs
import external_engine as engine
import wire
from external_sources import POINT, PREFIX, ROWS


HEADER = struct.Struct("<4sBBII")
SCALAR = struct.Struct("<H5I")
ARCHIVE_CAP = 64 * 1024
VENDOR_IDS = dict(zip(("raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11",
                       "xz_6", "xz_9e", "lzma_9e", "bzip2_9"), range(9), strict=True))
VENDOR_IDS["xz_delta16_6"] = 15
VENDORS = {code: name for name, code in VENDOR_IDS.items()}
PIR = {9: "lane_delta_zstd", 10: "fixed_split", 11: "model_split", 12: "model_split", 13: "unshared_split"}
ZERO_GRAPH = wire.Graph(((wire.SUB, 0, 0),), 4, 4)
ZERO_NODE = wire.serialize_model(ZERO_GRAPH)


def rows_from(blob, view):
    wire.require(view in (0, 1) and len(blob) == ROWS * (4 if view == 0 else POINT.size),
                 "external view extent differs")
    if view == 0:
        lanes = (value - 128 for value in blob)
        return tuple(zip(lanes, lanes, lanes, lanes, strict=True))
    return tuple(POINT.iter_unpack(blob))


def rows_to(rows, view):
    if view == 0:
        wire.require(all(-128 <= value < 128 for row in rows for value in row), "decoded byte leaves raw view")
        return bytes(value + 128 for row in rows for value in row)
    return b"".join(POINT.pack(*row) for row in rows)


def _scalar_encode(rows, model):
    a, b, c, d = tuple(zip(*rows, strict=True))
    residual_c, residual_d = bytearray(), bytearray()
    for i in range(PREFIX, ROWS):
        x, y = engine.predict(model, a[i], b[i], a[i-1], b[i-1])
        residual_c.extend(wire.encode_integer(c[i] - x))
        residual_d.extend(wire.encode_integer(d[i] - y))
    frames = tuple(map(wire.compress_frame, (wire._delta(a), wire._delta(b),
                       wire._delta(c[:PREFIX]) + wire._delta(d[:PREFIX]), bytes(residual_c), bytes(residual_d))))
    descriptor = engine.model_bytes(model)
    return SCALAR.pack(len(descriptor), *map(len, frames)) + descriptor + b"".join(frames)


def _scalar_parts(payload):
    wire.require(len(payload) >= SCALAR.size, "truncated scalar extent table")
    model_length, *lengths = SCALAR.unpack_from(payload)
    end_model = SCALAR.size + model_length
    wire.require(end_model + sum(lengths) == len(payload) and all(lengths), "scalar payload extent differs")
    model = engine.read_model(payload[SCALAR.size:end_model])
    cursor = end_model
    frames = []
    for length in lengths:
        frames.append(payload[cursor:cursor + length])
        cursor += length
    return model, model_length, lengths, frames


def _scalar_decode(payload):
    model, _, _, frames = _scalar_parts(payload)
    tail = ROWS - PREFIX
    data = [wire._inflate(frame, n, n * 5)
            for frame, n in zip(frames, (ROWS, ROWS, PREFIX * 2, tail, tail), strict=True)]
    a, = wire._rebuild_deltas(data[0], (ROWS,), (0,))
    b, = wire._rebuild_deltas(data[1], (ROWS,), (0,))
    prefix_c, prefix_d = wire._rebuild_deltas(data[2], (PREFIX, PREFIX), (0, 0))
    c, d = list(prefix_c), list(prefix_d)
    cursor_c = cursor_d = 0
    for i in range(PREFIX, ROWS):
        x, y = engine.predict(model, a[i], b[i], a[i-1], b[i-1])
        dc, cursor_c = wire.decode_integer(data[3], cursor_c)
        dd, cursor_d = wire.decode_integer(data[4], cursor_d)
        c.append(x + dc)
        d.append(y + dd)
        wire.require(wire.I32_MIN <= c[-1] <= wire.I32_MAX and wire.I32_MIN <= d[-1] <= wire.I32_MAX,
                     "scalar inverse exceeds signed word extent")
    wire.require(cursor_c == len(data[3]) and cursor_d == len(data[4]), "trailing scalar residual bytes")
    return tuple(zip(a, b, c, d, strict=True))


def encode(source, rows, view, mode, model=None):
    measured = None
    if mode in VENDORS:
        measured = codecs.encode(VENDORS[mode], source)
        payload = measured.data
    elif mode == 14:
        payload = _scalar_encode(rows, model)
    else:
        prefix = 0 if mode == 9 else PREFIX
        actual_model = ZERO_GRAPH if mode == 11 else model
        payload = wire.encode(rows, PIR[mode], prefix_count=prefix, model=actual_model)
        if mode == 11:
            payload = payload[:wire.HEADER.size] + payload[wire.HEADER.size + len(ZERO_NODE):]
    output = HEADER.pack(b"EXR1", mode, view, len(source), zlib.crc32(source)) + payload
    wire.require(len(output) <= ARCHIVE_CAP, "external archive exceeds 64 KiB")
    return output, measured


def decode(archive):
    wire.require(HEADER.size < len(archive) <= ARCHIVE_CAP, "external archive extent differs")
    magic, mode, view, count, crc = HEADER.unpack_from(archive)
    wire.require(magic == b"EXR1" and view in (0, 1) and count == ROWS * (4 if view == 0 else POINT.size),
                 "external header or source view differs")
    payload = archive[HEADER.size:]
    measured = None
    ledger = {"outer_header_bytes": HEADER.size, "inner_header_bytes": 0, "model_bytes": 0,
              "segments": [len(payload)], "mode": mode, "view": view}
    if mode in VENDORS:
        wire.require(mode != 15 or view == 1, "physical stride profile used on raw bytes")
        measured = codecs.decode(VENDORS[mode], payload, expected_bytes=count)
        source = measured.data
    elif mode == 14:
        _, model_length, lengths, _ = _scalar_parts(payload)
        ledger.update(inner_header_bytes=SCALAR.size, model_bytes=model_length, segments=lengths)
        source = rows_to(_scalar_decode(payload), view)
    else:
        wire.require(mode in PIR, "unknown external codec")
        if mode == 11:
            payload = payload[:wire.HEADER.size] + ZERO_NODE + payload[wire.HEADER.size:]
        _, _, prefix, tag, model_length, *metadata = wire.HEADER.unpack_from(payload)
        wire.require(prefix == (0 if mode == 9 else PREFIX) and tag == wire.MODES[PIR[mode]],
                     "unexpected inner PIR1 member")
        ledger.update(inner_header_bytes=wire.HEADER.size, model_bytes=0 if mode == 11 else model_length,
                      segments=metadata[:-1])
        source = rows_to(wire.decode(payload), view)
    wire.require(len(source) == count and zlib.crc32(source) == crc, "external source size or CRC differs")
    wire.require(ledger["outer_header_bytes"] + ledger["inner_header_bytes"] + ledger["model_bytes"]
                 + sum(ledger["segments"]) == len(archive), "unpaid external archive bytes")
    return source, ledger, measured
