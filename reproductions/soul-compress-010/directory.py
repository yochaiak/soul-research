"""Unsigned narrow typed slabs over the validated DFR8 directory."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import struct
import sys
from typing import NamedTuple


PREVIOUS = Path(__file__).resolve().parent.parent / "soul-compress-009/directory.py"
spec = spec_from_file_location("compress009_retained_directory", PREVIOUS)
prior = module_from_spec(spec)
spec.loader.exec_module(prior)

STRATEGIES = ("typed", "packed", "adaptive")
EXTRA_WORK = ("selector_bytes_read", "restart_minimum_words")
WORK_FIELDS = prior.WORK_FIELDS + EXTRA_WORK
HALF = prior.HALF
WORD = prior.WORD
U16_MAX = (1 << 16) - 1
U32_MAX = (1 << 32) - 1
require = prior.require
frame_count = prior.frame_count


class NarrowLayout(NamedTuple):
    frame_size: int
    samples: int
    archive_crc: int
    payload_base: int
    payload_extent: int
    offset_words: bytes
    restart_words: bytes
    crc_words: bytes
    selectors: bytes


def _validate_u32(values, field):
    require(all(type(value) is int and 0 <= value <= U32_MAX for value in values),
            f"{field} outside unsigned 32-bit range")


def _narrow_offset_words(offsets):
    if not offsets:
        return 0, b""
    _validate_u32(offsets, "explicit offset")
    if max(offsets) <= U16_MAX:
        return 2, struct.pack(f"<{len(offsets)}H", *offsets)
    return 4, prior._word_bytes(offsets)


def _narrow_restart_words(restarts):
    if not restarts:
        return 0, b"", b""
    _validate_u32(restarts, "explicit restart")
    minimum = min(restarts)
    if max(restarts) - minimum <= U16_MAX:
        deltas = (word - minimum for word in restarts)
        return 2, struct.pack(f"<{len(restarts)}H", *deltas), WORD.pack(minimum)
    return 4, prior._word_bytes(restarts), b""


def _adaptive(layout, checksum_wire):
    """Convert a validated expanded descriptor, including synthetic range controls."""
    frames = frame_count(layout)
    require(len(layout.frame_offsets) == len(layout.frame_lengths) == len(layout.predecessors) == frames,
            "inconsistent validated frame table lengths")
    if frames:
        require(layout.frame_offsets[0] == layout.predecessors[0] == 0, "invalid implicit frame zero words")
    offset_width, offsets = _narrow_offset_words(layout.frame_offsets[1:])
    restart_width, restarts, minimum = _narrow_restart_words(layout.predecessors[1:])
    extent = layout.frame_offsets[-1] + layout.frame_lengths[-1] if frames else 0
    _validate_u32((extent,), "relative payload extent")
    selectors = bytes([offset_width, restart_width]) + minimum
    return NarrowLayout(layout.frame_size, layout.samples, layout.archive_crc, layout.payload_base,
                        extent, offsets, restarts, checksum_wire, selectors)


def build(strategy, layout, offset_wire, restart_wire, checksum_wire):
    """Preserve qualified baseline states and validate before narrow conversion."""
    require(strategy in STRATEGIES, "unknown retained directory strategy")
    common = "expanded" if strategy == "adaptive" else strategy
    state = prior.build(common, layout, offset_wire, restart_wire, checksum_wire)
    return _adaptive(state, checksum_wire) if strategy == "adaptive" else state


def frame(state, index):
    """Read a constant number of typed words at their exact frame positions."""
    if not isinstance(state, NarrowLayout):
        return prior.frame(state, index)
    last = prior._position(state, index)
    start = 0
    end = state.payload_extent
    if index or not last:
        offset_word = HALF if state.selectors[0] == 2 else WORD
        if index:
            start = offset_word.unpack_from(state.offset_words, (index - 1) * offset_word.size)[0]
        if not last:
            end = offset_word.unpack_from(state.offset_words, index * offset_word.size)[0]
    previous = 0
    if index:
        if state.selectors[1] == 2:
            delta = HALF.unpack_from(state.restart_words, (index - 1) * HALF.size)[0]
            previous = WORD.unpack_from(state.selectors, 2)[0] + delta
        else:
            previous = prior._word_at(state.restart_words, index - 1)
    return start, end - start, previous, prior._word_at(state.crc_words, index)


def lookup_work(state, index):
    if not isinstance(state, NarrowLayout):
        return prior.lookup_work(state, index)
    last = prior._position(state, index)
    explicit_start = int(index > 0)
    explicit_end = int(not last)
    work = dict.fromkeys(WORK_FIELDS, 0)
    work.update(offset_words=explicit_start + explicit_end, restart_words=explicit_start, checksum_words=1,
                payload_extent_fields=int(last), selector_bytes_read=int(index > 0 or not last) + explicit_start,
                restart_minimum_words=int(index > 0 and state.selectors[1] == 2))
    return work


def selection(state):
    if not isinstance(state, NarrowLayout):
        return None
    offset_width, restart_width = state.selectors[:2]
    return {
        "offset": {"mode": {0: "implicit", 2: "u16_absolute", 4: "u32_absolute"}[offset_width],
                   "width_bytes": offset_width,
                   "fallback_reason": "offset_exceeds_u16" if offset_width == 4 else None},
        "restart": {"mode": {0: "implicit", 2: "u16_centered", 4: "u32_absolute"}[restart_width],
                    "width_bytes": restart_width,
                    "minimum": WORD.unpack_from(state.selectors, 2)[0] if restart_width == 2 else None,
                    "fallback_reason": "restart_range_exceeds_u16" if restart_width == 4 else None},
    }


def memory(state):
    if not isinstance(state, NarrowLayout):
        return prior.memory(state)
    values = {id(value): value for value in state}
    attributed = sys.getsizeof(state) + sum(map(sys.getsizeof, values.values()))
    accounting = {
        "fixed_metadata_bytes": 20,
        "offset_bytes": len(state.offset_words),
        "length_bytes": 0,
        "restart_bytes": len(state.restart_words),
        "checksum_bytes": len(state.crc_words),
        "checkpoint_bytes": 0,
        "selector_bytes": 2,
        "restart_minimum_bytes": len(state.selectors) - 2,
    }
    return {"semantic_bytes": sum(accounting.values()), "attributed_python_bytes": attributed,
            "accounting": accounting, "selection": selection(state)}
