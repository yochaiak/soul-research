"""Standalone MLR1 framing and reversible whole-file byte layouts."""

from itertools import accumulate, product
import struct
from typing import NamedTuple
import zlib


MAGIC = b"MLR1"
HEADER = struct.Struct("<4sBBBBII")
SOURCE_CAP = 1024**2
ARCHIVE_CAP = 2 * 1024**2
WIDTHS = (0, 2, 3, 4, 8, 16, 32, 64)
CODEC_MODES = range(12)
PNM_PNG_MODE = 11


class Layout(NamedTuple):
    width: int = 0
    bits: int = 0
    delta: int = 0


class Archive(NamedTuple):
    codec_id: int
    layout: Layout
    source_bytes: int
    source_crc32: int
    payload: bytes


IDENTITY = Layout()
LAYOUTS = tuple(Layout(*parts) for parts in product(WIDTHS, (0, 1), (0, 1)))


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _check_layout(layout):
    _require(isinstance(layout, Layout) and all(type(field) is int for field in layout)
             and layout in LAYOUTS, "unsupported MLR1 layout")


def _check_source(data):
    _require(isinstance(data, bytes) and 1 <= len(data) <= SOURCE_CAP, "invalid MLR1 source extent")


def _check_codec(codec_id, layout):
    _require(type(codec_id) is int and codec_id in CODEC_MODES, "unsupported MLR1 codec ID")
    _require(codec_id != PNM_PNG_MODE or layout == IDENTITY, "PNM PNG mode requires the identity view")


def _transpose_bits(data):
    """Transpose the complete 8×8 blocks without disturbing the final partial block."""
    out = bytearray(data)
    complete = len(data) // 8 * 8
    for index, (word,) in enumerate(struct.iter_unpack("<Q", memoryview(data)[:complete])):
        # Swap the row and column index bits one place at a time.
        exchange = (word ^ (word >> 7)) & 0x00AA00AA00AA00AA
        word ^= exchange ^ (exchange << 7)
        exchange = (word ^ (word >> 14)) & 0x0000CCCC0000CCCC
        word ^= exchange ^ (exchange << 14)
        exchange = (word ^ (word >> 28)) & 0x00000000F0F0F0F0
        word ^= exchange ^ (exchange << 28)
        struct.pack_into("<Q", out, index * 8, word)
    return bytes(out)


def _deinterleave(data, width):
    return b"".join(data[lane::width] for lane in range(width))


def _interleave(data, width):
    result = bytearray(len(data))
    full, tail = divmod(len(data), width)
    offset = 0
    for lane in range(width):
        length = full + (lane < tail)
        result[lane::width] = data[offset:offset + length]
        offset += length
    return bytes(result)


def forward(data, layout):
    """Apply byte lanes, bit transpose, and modular delta in that order."""
    _check_source(data)
    _check_layout(layout)
    if layout.width:
        data = _deinterleave(data, layout.width)
    if layout.bits:
        data = _transpose_bits(data)
    if layout.delta:
        data = data[:1] + bytes((new - old) & 255 for old, new in zip(data, memoryview(data)[1:]))
    return data


def inverse(data, layout):
    """Invert a registered layout using only its three fields and the byte length."""
    _check_source(data)
    _check_layout(layout)
    if layout.delta:
        data = bytes(prefix_sum & 255 for prefix_sum in accumulate(data))
    if layout.bits:
        data = _transpose_bits(data)
    if layout.width:
        data = _interleave(data, layout.width)
    return data


def pack(source, payload, codec_id, layout=IDENTITY):
    _check_source(source)
    _check_layout(layout)
    _check_codec(codec_id, layout)
    _require(isinstance(payload, bytes) and 1 <= len(payload) <= ARCHIVE_CAP - HEADER.size,
             "invalid MLR1 payload extent")
    return HEADER.pack(MAGIC, codec_id, *layout, len(source), zlib.crc32(source)) + payload


def unpack(blob):
    _require(isinstance(blob, bytes) and HEADER.size < len(blob) <= ARCHIVE_CAP, "invalid MLR1 archive extent")
    magic, codec_id, width, bits, delta, count, crc32 = HEADER.unpack_from(blob)
    _require(magic == MAGIC and 1 <= count <= SOURCE_CAP, "invalid MLR1 header")
    layout = Layout(width, bits, delta)
    _check_layout(layout)
    _check_codec(codec_id, layout)
    return Archive(codec_id, layout, count, crc32, blob[HEADER.size:])


def restore(blob, decompress):
    """Decode the bounded native payload, invert its layout, and check original bytes."""
    archive = unpack(blob)
    materialized = decompress(archive.codec_id, archive.payload, archive.source_bytes)
    _require(isinstance(materialized, bytes) and len(materialized) == archive.source_bytes,
             "wrong MLR1 materialized extent")
    result = inverse(materialized, archive.layout)
    _require(zlib.crc32(result) == archive.source_crc32, "MLR1 source CRC differs")
    return result
