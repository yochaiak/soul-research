"""Retained DFR8 directory representations after common archive validation."""

import struct
import sys
from typing import NamedTuple


WORD = struct.Struct("<I")
HALF = struct.Struct("<H")
STRIDE = 8
MAX_FRAMES = 64
OFFSET_HEADER = 4
RESTART_HEADER = 6
STRATEGIES = ("expanded", "typed", "packed")
WORK_FIELDS = (
    "offset_words", "length_words", "checkpoint_words", "prefix_gap_fields", "end_gap_fields",
    "restart_words", "restart_fields", "checksum_words", "payload_extent_fields",
)


class TypedLayout(NamedTuple):
    frame_size: int
    samples: int
    archive_crc: int
    payload_base: int
    payload_extent: int
    offset_words: bytes
    restart_words: bytes
    crc_words: bytes


class PackedLayout(NamedTuple):
    frame_size: int
    samples: int
    archive_crc: int
    payload_base: int
    payload_extent: int
    offset_wire: bytes
    restart_wire: bytes
    crc_words: bytes
    checkpoint_words: bytes


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _word_bytes(values):
    return struct.pack(f"<{len(values)}I", *values)


def _word_at(words, index):
    return WORD.unpack_from(words, WORD.size * index)[0]


def _packed_at(wire, header_bytes, width, index):
    if width == 0:
        return 0
    byte, skip = divmod(width * index, 8)
    start = header_bytes + byte
    end = start + (skip + width + 7) // 8
    bits = int.from_bytes(wire[start:end], "little")
    return (bits >> skip) & ((1 << width) - 1)


def frame_count(state):
    return (state.samples + state.frame_size - 1) // state.frame_size


def _wire_geometry(wire, header_bytes, tag, max_width, words):
    if not words:
        require(not wire, "unexpected packed fields for an implied directory")
        return
    require(len(wire) >= header_bytes and wire[0] == tag, "unexpected packed directory tag")
    width = wire[header_bytes - 1]
    bits = words * width
    require(width <= max_width and len(wire) == header_bytes + (bits + 7) // 8,
            "incorrect packed directory extent or width")
    if bits % 8:
        require(wire[-1] >> (bits % 8) == 0, "nonzero packed directory padding")


def _verify_packed(layout, offset_wire, restart_wire):
    if not offset_wire:
        return
    minimum = HALF.unpack_from(offset_wire, 1)[0]
    origin = WORD.unpack_from(restart_wire, 1)[0]
    offset_width = offset_wire[OFFSET_HEADER - 1]
    restart_width = restart_wire[RESTART_HEADER - 1]
    gaps = layout.frame_lengths[:-1]
    restarts = layout.predecessors[1:]
    require(minimum == min(gaps) and offset_width == (max(gaps) - minimum).bit_length(),
            "noncanonical cached offset width or minimum")
    require(origin == min(restarts) and restart_width == (max(restarts) - origin).bit_length(),
            "noncanonical cached restart width or minimum")
    for index, (length, previous) in enumerate(zip(gaps, restarts, strict=True)):
        require(minimum + _packed_at(offset_wire, OFFSET_HEADER, offset_width, index) == length,
                "cached packed offset differs from validated directory")
        require(origin + _packed_at(restart_wire, RESTART_HEADER, restart_width, index) == previous,
                "cached packed restart differs from validated directory")


def build(strategy, layout, offset_wire, restart_wire, checksum_wire):
    """Keep only this strategy's state from a validated C008 layout and captured wire.

    The caller supplies exact immutable bytes assembled during the common archive
    validation and releases both the transient expanded layout and wire capture.
    """
    require(strategy in STRATEGIES, "unknown retained directory strategy")
    frames = frame_count(layout)
    require(0 <= frames <= MAX_FRAMES, "retained directory exceeds the frame limit")
    later = max(frames - 1, 0)
    _wire_geometry(offset_wire, OFFSET_HEADER, 0x03, 16, later)
    _wire_geometry(restart_wire, RESTART_HEADER, 0x10, 32, later)
    require(type(checksum_wire) is bytes and checksum_wire == _word_bytes(layout.frame_crcs),
            "cached checksum bytes differ from validated directory")
    if strategy == "expanded":
        return layout
    payload_extent = layout.frame_offsets[-1] + layout.frame_lengths[-1] if frames else 0
    fixed = (layout.frame_size, layout.samples, layout.archive_crc, layout.payload_base, payload_extent)
    if strategy == "typed":
        return TypedLayout(*fixed, _word_bytes(layout.frame_offsets[1:]),
                           _word_bytes(layout.predecessors[1:]), checksum_wire)
    require(type(offset_wire) is bytes and type(restart_wire) is bytes, "cached wire must be immutable bytes")
    _verify_packed(layout, offset_wire, restart_wire)
    checkpoints = _word_bytes(layout.frame_offsets[STRIDE::STRIDE])
    return PackedLayout(*fixed, offset_wire, restart_wire, checksum_wire, checkpoints)


def _typed_frame(state, index, last):
    start = _word_at(state.offset_words, index - 1) if index else 0
    end = state.payload_extent if last else _word_at(state.offset_words, index)
    previous = _word_at(state.restart_words, index - 1) if index else 0
    return start, end - start, previous, _word_at(state.crc_words, index)


def _packed_frame(state, index, last):
    block, gaps = divmod(index, STRIDE)
    start = _word_at(state.checkpoint_words, block - 1) if block else 0
    if gaps or not last:
        minimum = HALF.unpack_from(state.offset_wire, 1)[0]
        width = state.offset_wire[OFFSET_HEADER - 1]
        for i in range(index - gaps, index):
            start += minimum + _packed_at(state.offset_wire, OFFSET_HEADER, width, i)
    if last:
        length = state.payload_extent - start
    else:
        length = minimum + _packed_at(state.offset_wire, OFFSET_HEADER, width, index)
    previous = 0
    if index:
        base = WORD.unpack_from(state.restart_wire, 1)[0]
        width = state.restart_wire[RESTART_HEADER - 1]
        previous = base + _packed_at(state.restart_wire, RESTART_HEADER, width, index - 1)
    return start, length, previous, _word_at(state.crc_words, index)


def _position(state, index):
    frames = frame_count(state)
    require(type(index) is int and 0 <= index < frames, "frame index outside retained directory")
    return index + 1 == frames


def frame(state, index):
    """Return relative payload offset, compressed byte length, restart and CRC."""
    last = _position(state, index)
    if isinstance(state, TypedLayout):
        return _typed_frame(state, index, last)
    if isinstance(state, PackedLayout):
        return _packed_frame(state, index, last)
    return (state.frame_offsets[index], state.frame_lengths[index], state.predecessors[index],
            state.frame_crcs[index])


def lookup_work(state, index):
    """Count the actual bounded field operations specified by this lookup schedule.

    A zero-width packed field still supplies its implied minimum but reads no
    packed payload bytes. Scalar bases and widths are not counted as table fields.
    """
    last = _position(state, index)
    work = dict.fromkeys(WORK_FIELDS, 0)
    work["checksum_words"] = 1
    if isinstance(state, TypedLayout):
        work.update(offset_words=int(index > 0) + int(not last), restart_words=int(index > 0),
                    payload_extent_fields=int(last))
    elif isinstance(state, PackedLayout):
        work.update(checkpoint_words=int(index >= STRIDE), prefix_gap_fields=index % STRIDE,
                    end_gap_fields=int(not last), restart_fields=int(index > 0),
                    payload_extent_fields=int(last))
    else:
        work.update(offset_words=1, length_words=1, restart_words=1)
    return work


def memory(state):
    """Aggregate the actual retained object graph and the fixed-width field ledger."""
    seen = set()

    def attributed(value):
        if id(value) in seen:
            return 0
        seen.add(id(value))
        descendants = sum(map(attributed, value)) if isinstance(value, tuple) else 0
        return sys.getsizeof(value) + descendants

    accounting = dict.fromkeys((
        "fixed_metadata_bytes", "offset_bytes", "length_bytes", "restart_bytes", "checksum_bytes",
        "checkpoint_bytes",
    ), 0)
    if isinstance(state, TypedLayout):
        accounting.update(fixed_metadata_bytes=20, offset_bytes=len(state.offset_words),
                          restart_bytes=len(state.restart_words), checksum_bytes=len(state.crc_words))
    elif isinstance(state, PackedLayout):
        accounting.update(fixed_metadata_bytes=20, offset_bytes=len(state.offset_wire),
                          restart_bytes=len(state.restart_wire), checksum_bytes=len(state.crc_words),
                          checkpoint_bytes=len(state.checkpoint_words))
    else:
        accounting.update(fixed_metadata_bytes=16, offset_bytes=4 * len(state.frame_offsets),
                          length_bytes=4 * len(state.frame_lengths), restart_bytes=4 * len(state.predecessors),
                          checksum_bytes=4 * len(state.frame_crcs))
    return {"semantic_bytes": sum(accounting.values()), "attributed_python_bytes": attributed(state),
            "accounting": accounting}
