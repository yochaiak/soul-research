"""Independent DF31 predictor, wire encoder and decoder for COMPRESS-003."""

import ctypes
import hashlib
import importlib.util
import itertools
from pathlib import Path
import struct
import zlib


HERE = Path(__file__).resolve().parent
LIBRARY_ADAPTER = HERE.parent / "soul-compress-002/paid-residual/independent.py"
SAVED_BACKEND = importlib.util.spec_from_file_location("compress_003_zstd_adapter", LIBRARY_ADAPTER)
BACKEND = importlib.util.module_from_spec(SAVED_BACKEND)
SAVED_BACKEND.loader.exec_module(BACKEND)

HEADER = struct.Struct("<4sBII")
LENGTH = struct.Struct("<H")
WORD = struct.Struct("<I")
MAGIC = b"DF31"
BLOCK = 64
SAMPLE_LIMIT = 4096
MASK = (1 << 32) - 1
RESET_BLOCK = 1
FRAME_BLOCK = 2


def _check_mode(mode):
    if type(mode) is not int or not 0 <= mode <= RESET_BLOCK | FRAME_BLOCK:
        raise ValueError("Unknown DF31 mode")


def _words(data):
    if len(data) % WORD.size or len(data) // WORD.size > SAMPLE_LIMIT:
        raise ValueError("Expected no more than 4096 complete i32 words")
    return tuple(word for (word,) in WORD.iter_unpack(data))


def _groups(words, block_policy):
    stride = BLOCK if block_policy else SAMPLE_LIMIT
    return (words[start:start + stride] for start in range(0, len(words), stride))


def residuals(raw, mode):
    """Project i32 bit patterns to modular first differences on the reset schedule."""
    _check_mode(mode)
    return b"".join(
        WORD.pack((current - previous) & MASK)
        for group in _groups(_words(raw), mode & RESET_BLOCK)
        for previous, current in itertools.pairwise((0, *group))
    )


def _restore(data, mode):
    return b"".join(
        WORD.pack(running_sum & MASK)
        for group in _groups(_words(data), mode & RESET_BLOCK)
        for running_sum in itertools.accumulate(group)
    )


def _frame_sizes(count, mode):
    stride = BLOCK if mode & FRAME_BLOCK else SAMPLE_LIMIT
    return (min(stride, count - start) * WORD.size for start in range(0, count, stride))


def encode(raw, mode):
    """Build one canonical archive without using the scored implementation."""
    projected = residuals(raw, mode)
    count = len(raw) // WORD.size
    archive = bytearray(HEADER.pack(MAGIC, mode, count, zlib.crc32(raw)))
    offset = 0
    for size in _frame_sizes(count, mode):
        frame = BACKEND._deflate(projected[offset:offset + size])
        archive.extend(LENGTH.pack(len(frame)))
        archive.extend(frame)
        offset += size
    return bytes(archive)


def _inflate(frame, expected):
    if len(frame) < 5 or not frame.startswith(BACKEND.ZSTD_MAGIC):
        raise ValueError("Expected a regular Zstandard frame")
    if frame[4] & 0b111:
        raise ValueError("Native checksum and dictionary fields are disabled for DF31 frames")
    zstd = BACKEND._zstd()
    get_size = zstd.ZSTD_getFrameContentSize
    get_size.argtypes = ctypes.c_void_p, ctypes.c_size_t
    get_size.restype = ctypes.c_ulonglong
    if get_size(frame, len(frame)) != expected:
        raise ValueError("Missing or incorrect Zstandard frame content size")
    return BACKEND._inflate(frame, expected)


def _parse(archive):
    if len(archive) < HEADER.size:
        raise ValueError("Truncated DF31 header")
    magic, mode, count, checksum = HEADER.unpack_from(archive)
    if magic != MAGIC or count > SAMPLE_LIMIT:
        raise ValueError("Invalid DF31 header")
    _check_mode(mode)

    cursor = HEADER.size
    projected = bytearray()
    frames = []
    for size in _frame_sizes(count, mode):
        if len(archive) - cursor < LENGTH.size:
            raise ValueError("Truncated DF31 frame length")
        frame_length, = LENGTH.unpack_from(archive, cursor)
        cursor += LENGTH.size
        end = cursor + frame_length
        if not frame_length or end > len(archive):
            raise ValueError("Missing or truncated DF31 frame")
        frame = archive[cursor:end]
        projected.extend(_inflate(frame, size))
        frames.append(frame)
        cursor = end
    if cursor != len(archive):
        raise ValueError("Unexpected data after the last DF31 frame")
    restored = _restore(projected, mode)
    if zlib.crc32(restored) != checksum:
        raise ValueError("DF31 archive CRC mismatch")
    return mode, count, restored, bytes(projected), frames


def decode(archive):
    """Validate and independently reconstruct the original bytes."""
    return _parse(archive)[2]


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def audit(archive, raw, mode):
    """Check both readers' input contract and count all serialized bytes."""
    _check_mode(mode)
    observed_mode, count, restored, projected, frames = _parse(archive)
    if observed_mode != mode:
        raise ValueError("DF31 archive uses a different factorial cell")
    if restored != raw or projected != residuals(raw, mode):
        raise ValueError("Independent reconstruction or residual projection differs")
    if encode(raw, mode) != archive:
        raise ValueError("Complete archive differs from the independent DF31 encoder")
    frame_lengths = list(map(len, frames))
    return {
        "mode": mode,
        "samples": count,
        "input_bytes": len(raw),
        "input_sha256": _sha(raw),
        "archive_bytes": len(archive),
        "archive_sha256": _sha(archive),
        "residual_bytes": len(projected),
        "residual_sha256": _sha(projected),
        "frame_count": len(frames),
        "frame_lengths": frame_lengths,
        "frame_sha256": [_sha(frame) for frame in frames],
        "header_bytes": HEADER.size,
        "length_bytes": len(frames) * LENGTH.size,
        "frame_bytes": sum(frame_lengths),
        "exact": True,
    }
