"""Independent DFA4 encoder and bounded full and chunk readers."""

import hashlib
import importlib.util
import io
import itertools
from pathlib import Path
import struct
from typing import NamedTuple
import zlib


HERE = Path(__file__).resolve().parent
ADAPTER_PATH = HERE.parent / "soul-compress-003/verify.py"
ADAPTER_SPEC = importlib.util.spec_from_file_location("compress004_entropy_adapter", ADAPTER_PATH)
ADAPTER = importlib.util.module_from_spec(ADAPTER_SPEC)
ADAPTER_SPEC.loader.exec_module(ADAPTER)

HEADER = struct.Struct("<4sBII")
WORD = struct.Struct("<I")
MAGIC = b"DFA4"
SIZES = {6: 64, 8: 256, 10: 1024, 12: 4096}
EXPONENTS = {size: exponent for exponent, size in SIZES.items()}
SAMPLE_LIMIT = 4096
MASK = (1 << 32) - 1


class Layout(NamedTuple):
    frame_size: int
    samples: int
    archive_crc: int
    payload_base: int
    frame_lengths: tuple[int, ...]
    frame_offsets: tuple[int, ...]
    predecessors: tuple[int, ...]
    frame_crcs: tuple[int, ...]

    def frame_rows(self, index):
        return min(self.frame_size, self.samples - index * self.frame_size)


def _read_exact(stream, count):
    data = stream.read(count)
    if len(data) != count:
        raise ValueError("Truncated DFA4 header, metadata or payload")
    return data


def _word_array(stream, count):
    raw = _read_exact(stream, count * WORD.size)
    return struct.unpack(f"<{count}I", raw)


def _layout(stream):
    end = stream.seek(0, io.SEEK_END)
    stream.seek(0)
    magic, exponent, count, checksum = HEADER.unpack(_read_exact(stream, HEADER.size))
    if magic != MAGIC or exponent not in SIZES or count > SAMPLE_LIMIT:
        raise ValueError("Invalid DFA4 header")
    size = SIZES[exponent]
    frames = (count + size - 1) // size
    later = max(frames - 1, 0)
    offset_entries = _word_array(stream, later)
    predecessor_entries = _word_array(stream, later)
    checksums = _word_array(stream, frames)
    base = stream.tell()

    if not frames:
        if end != base:
            raise ValueError("Unexpected payload for an empty DFA4 archive")
        return Layout(size, count, checksum, base, (), (), (), ())

    offsets = (0, *offset_entries)
    lengths = tuple(right - left for left, right in itertools.pairwise((*offsets, end - base)))
    zstd = ADAPTER.BACKEND._zstd()
    for frame, length in enumerate(lengths):
        rows = min(size, count - frame * size)
        if not 0 < length <= zstd.ZSTD_compressBound(rows * WORD.size):
            raise ValueError("Invalid DFA4 offset or frame span")
    return Layout(size, count, checksum, base, lengths, offsets, (0, *predecessor_entries), checksums)


def _residuals(raw):
    if len(raw) % WORD.size or len(raw) // WORD.size > SAMPLE_LIMIT:
        raise ValueError("Expected at most 4,096 complete i32 words")
    words = tuple(word for (word,) in WORD.iter_unpack(raw))
    return b"".join(WORD.pack((second - first) & MASK)
                    for first, second in itertools.pairwise((0, *words)))


def encode(raw, size):
    """Generate a canonical DFA4 archive independently of the native encoder."""
    if type(size) is not int or size not in EXPONENTS:
        raise ValueError("Unknown DFA4 frame size")
    projected = _residuals(raw)
    stride = size * WORD.size
    starts = range(0, len(raw), stride)
    frames = tuple(ADAPTER.BACKEND._deflate(projected[start:start + stride]) for start in starts)
    offsets = tuple(itertools.accumulate(map(len, frames)))[:-1]
    predecessors = tuple(WORD.unpack_from(raw, start - WORD.size)[0] for start in starts[1:])
    checksums = tuple(zlib.crc32(raw[start:start + stride]) for start in starts)

    header = HEADER.pack(MAGIC, EXPONENTS[size], len(raw) // WORD.size, zlib.crc32(raw))
    metadata = b"".join(WORD.pack(word) for word in (*offsets, *predecessors, *checksums))
    return header + metadata + b"".join(frames)


def _restore_frame(stream, layout, index):
    stream.seek(layout.payload_base + layout.frame_offsets[index])
    compressed = _read_exact(stream, layout.frame_lengths[index])
    projected = ADAPTER._inflate(compressed, layout.frame_rows(index) * WORD.size)
    sums = itertools.accumulate(word for (word,) in WORD.iter_unpack(projected))
    predecessor = layout.predecessors[index]
    raw = b"".join(WORD.pack((predecessor + running) & MASK) for running in sums)
    if zlib.crc32(raw) != layout.frame_crcs[index]:
        raise ValueError("DFA4 reconstructed frame CRC mismatch")
    return compressed, projected, raw


def _full(stream):
    layout = _layout(stream)
    output = bytearray()
    residuals = bytearray()
    frames = []
    for index in range(len(layout.frame_lengths)):
        previous = WORD.unpack_from(output, len(output) - WORD.size)[0] if output else 0
        if previous != layout.predecessors[index]:
            raise ValueError("DFA4 restart word does not match the preceding original word")
        compressed, projected, raw = _restore_frame(stream, layout, index)
        output.extend(raw)
        residuals.extend(projected)
        frames.append(compressed)
    if zlib.crc32(output) != layout.archive_crc:
        raise ValueError("DFA4 original-byte CRC mismatch")
    return layout, bytes(output), bytes(residuals), frames


def decode(archive):
    """Restore all original words and verify both chunk and archive CRCs."""
    return _full(io.BytesIO(archive))[1]


def _sha(contents):
    return hashlib.sha256(contents).hexdigest()


def audit(archive, raw, size):
    """Independently verify the bytes and complete serialized accounting."""
    layout, restored, projected, frames = _full(io.BytesIO(archive))
    if layout.frame_size != size or restored != raw or projected != _residuals(raw):
        raise ValueError("DFA4 frame treatment, residuals or inverse disagree")
    if encode(raw, size) != archive:
        raise ValueError("DFA4 archive differs from the independent encoder")
    count = len(frames)
    return {
        "frame_size": size,
        "samples": layout.samples,
        "input_bytes": len(raw),
        "input_sha256": _sha(raw),
        "archive_bytes": len(archive),
        "archive_sha256": _sha(archive),
        "residual_bytes": len(projected),
        "residual_sha256": _sha(projected),
        "frame_count": count,
        "header_bytes": HEADER.size,
        "index_bytes": max(count - 1, 0) * WORD.size,
        "restart_bytes": max(count - 1, 0) * WORD.size,
        "frame_crc_bytes": count * WORD.size,
        "payload_bytes": sum(layout.frame_lengths),
        "frame_lengths": list(layout.frame_lengths),
        "frame_sha256": [_sha(frame) for frame in frames],
        "exact": True,
    }


def chunk_stream(stream, start, count):
    """Restore one range from a seekable archive without reading other frames."""
    layout = _layout(stream)
    if type(start) is not int or type(count) is not int:
        raise ValueError("DFA4 chunk coordinates must be integers")
    if start < 0 or count <= 0 or start + count > layout.samples:
        raise ValueError("DFA4 chunk request is out of range")
    end = start + count
    first = start // layout.frame_size
    last = (end - 1) // layout.frame_size
    restored = bytearray()
    frames_read = []
    decoded_rows = payload_read = 0
    for index in range(first, last + 1):
        compressed, _, raw = _restore_frame(stream, layout, index)
        base = index * layout.frame_size
        first_word = max(start - base, 0)
        end_word = min(end - base, len(raw) // WORD.size)
        restored.extend(raw[first_word * WORD.size:end_word * WORD.size])
        frames_read.append(index)
        decoded_rows += len(raw) // WORD.size
        payload_read += len(compressed)
    frame_count = len(layout.frame_lengths)
    return bytes(restored), {
        "frames_read": frames_read,
        "decoded_rows": decoded_rows,
        "payload_bytes_read": payload_read,
        "header_bytes_read": HEADER.size,
        "index_bytes_read": (frame_count - 1) * WORD.size,
        "restart_bytes_read": (frame_count - 1) * WORD.size,
        "frame_crc_bytes_read": frame_count * WORD.size,
        "request_start": start,
        "request_rows": count,
    }


def chunk(archive, start, count):
    """Restore only the intersecting DFA4 frames and report their reads."""
    return chunk_stream(io.BytesIO(archive), start, count)
