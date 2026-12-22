"""Synthetic verified descriptors and guarded direct reads for COMPRESS-010."""

from itertools import pairwise
import struct
import sys
from typing import NamedTuple
import unittest
from unittest.mock import patch

import directory


MAX = (1 << 32) - 1


class ExpandedLayout(NamedTuple):
    frame_size: int
    samples: int
    archive_crc: int
    payload_base: int
    frame_lengths: tuple[int, ...]
    frame_offsets: tuple[int, ...]
    predecessors: tuple[int, ...]
    frame_crcs: tuple[int, ...]


def packed(values, tag, base_bytes):
    if not values:
        return b""
    minimum = min(values)
    width = (max(values) - minimum).bit_length()
    fields = sum((value - minimum) << (width * i) for i, value in enumerate(values))
    return (bytes([tag]) + minimum.to_bytes(base_bytes, "little") + bytes([width])
            + fields.to_bytes((width * len(values) + 7) // 8, "little"))


def fixture(offsets, restarts, last_length=1, frame_size=64):
    frames = len(offsets)
    gaps = tuple(right - left for left, right in pairwise(offsets))
    offsets_wire = packed(gaps, 3, 2)
    restarts_wire = packed(restarts[1:], 0x10, 4)
    checksums = tuple(0xABC01DE0 + i for i in range(frames))
    crcs_wire = struct.pack(f"<{frames}I", *checksums)
    lengths = (*gaps, last_length) if frames else ()
    samples = (frames - 1) * frame_size + 11 if frames else 0
    payload_base = 13 + len(offsets_wire) + len(restarts_wire) + len(crcs_wire)
    layout = ExpandedLayout(frame_size, samples, 0xABCDABCD, payload_base, lengths, offsets, restarts, checksums)
    return layout, offsets_wire, restarts_wire, crcs_wire


def expected_frame(layout, index):
    return (layout.frame_offsets[index], layout.frame_lengths[index], layout.predecessors[index],
            layout.frame_crcs[index])


class ReadLog:
    """Record which bytes each actual fixed-width read touches."""

    def __init__(self, code):
        self.codec = struct.Struct(code)
        self.size = self.codec.size
        self.reads = []

    def unpack_from(self, blob, offset):
        self.reads.append((blob, offset))
        return self.codec.unpack_from(blob, offset)


class NarrowDirectoryControls(unittest.TestCase):
    def test_thresholds_and_all_four_paired_selections(self):
        for offset_max in (65_535, 65_536):
            for restart_range in (65_535, 65_536):
                with self.subTest(offset_max=offset_max, restart_range=restart_range):
                    offsets = (0, 32_768, offset_max)
                    restarts = (0, MAX - restart_range, MAX)
                    args = fixture(offsets, restarts, last_length=23)
                    state = directory.build("adaptive", *args)
                    outcome = directory.selection(state)
                    ow = 2 if offset_max == 65_535 else 4
                    rw = 2 if restart_range == 65_535 else 4
                    self.assertEqual(state.selectors[:2], bytes([ow, rw]))
                    self.assertEqual(state.selectors[2:], struct.pack("<I", restarts[1]) if rw == 2 else b"")
                    self.assertEqual(outcome["offset"], {
                        "mode": "u16_absolute" if ow == 2 else "u32_absolute", "width_bytes": ow,
                        "fallback_reason": None if ow == 2 else "offset_exceeds_u16",
                    })
                    self.assertEqual(outcome["restart"], {
                        "mode": "u16_centered" if rw == 2 else "u32_absolute", "width_bytes": rw,
                        "minimum": restarts[1] if rw == 2 else None,
                        "fallback_reason": None if rw == 2 else "restart_range_exceeds_u16",
                    })
                    self.assertEqual(state.offset_words, struct.pack("<2H" if ow == 2 else "<2I", *offsets[1:]))
                    self.assertEqual(state.restart_words, struct.pack("<2H", 0, 65_535) if rw == 2
                                     else struct.pack("<2I", *restarts[1:]))
                    self.assertIs(state.crc_words, args[3])
                    self.assertEqual(state.payload_extent, offset_max + 23)
                    for i in range(3):
                        self.assertEqual(directory.frame(state, i), expected_frame(args[0], i))
                    memory = directory.memory(state)
                    expected_bytes = 20 + 2 * ow + 2 * rw + 12 + 2 + (4 if rw == 2 else 0)
                    self.assertEqual(memory["semantic_bytes"], expected_bytes)
                    self.assertEqual(memory["selection"], outcome)
                    graph = {id(x): x for x in (state, *state)}
                    self.assertEqual(memory["attributed_python_bytes"], sum(map(sys.getsizeof, graph.values())))
                    self.assertEqual(sum(memory["accounting"].values()), expected_bytes)

    def test_empty_one_frame_and_implied_entries(self):
        for offsets in ((), (0,)):
            with self.subTest(offsets=offsets):
                args = fixture(offsets, offsets)
                state = directory.build("adaptive", *args)
                self.assertEqual(state.selectors, b"\0\0")
                self.assertEqual((state.offset_words, state.restart_words), (b"", b""))
                self.assertEqual(directory.memory(state)["semantic_bytes"], 22 + 4 * len(offsets))
                self.assertEqual(directory.selection(state)["restart"]["mode"], "implicit")
                if offsets:
                    self.assertEqual(directory.frame(state, 0), expected_frame(args[0], 0))
                    work = directory.lookup_work(state, 0)
                    self.assertEqual(work["selector_bytes_read"], 0)
                    self.assertEqual(work["payload_extent_fields"], 1)
                for invalid in (-1, len(offsets), False):
                    with self.assertRaisesRegex(ValueError, "frame index outside"):
                        directory.frame(state, invalid)

    def test_unsigned_u32_extremes_and_invalid_values(self):
        args = fixture((0, 31, 83, 161), (0, 0, 0x80000000, MAX))
        state = directory.build("adaptive", *args)
        self.assertEqual(state.selectors, b"\x02\x04")
        self.assertEqual(state.restart_words, struct.pack("<3I", 0, 0x80000000, MAX))
        for i in range(4):
            self.assertEqual(directory.frame(state, i), expected_frame(args[0], i))
        wide = args[0]._replace(frame_lengths=(1, MAX - 3, 1, 1), frame_offsets=(0, 1, MAX - 2, MAX - 1))
        wide_state = directory._adaptive(wide, args[3])
        self.assertEqual(wide_state.payload_extent, MAX)
        self.assertEqual(directory.frame(wide_state, 3), (MAX - 1, 1, MAX, wide.frame_crcs[3]))
        for word in (-1, MAX + 1, True, 5.0):
            invalid_offset = wide._replace(frame_offsets=(0, 1, MAX - 2, word))
            with self.assertRaisesRegex(ValueError, "explicit offset outside unsigned 32-bit range"):
                directory._adaptive(invalid_offset, args[3])
            invalid_restart = wide._replace(predecessors=(0, 0, 0x80000000, word))
            with self.assertRaisesRegex(ValueError, "explicit restart outside unsigned 32-bit range"):
                directory._adaptive(invalid_restart, args[3])

    def test_exact_direct_lookup_work_without_scans(self):
        narrow_offsets = tuple(97 * i for i in range(64))
        wide_offsets = tuple(1311 * i for i in range(64))
        centered_restarts = (0, *(MAX - 100 * i for i in range(1, 64)))
        raw_restarts = (0, *(7_000_000 * i for i in range(1, 64)))
        for offsets, restarts in ((narrow_offsets, centered_restarts), (wide_offsets, raw_restarts)):
            args = fixture(offsets, restarts)
            state = directory.build("adaptive", *args)
            for index in (0, 8, 48, 63):
                half = ReadLog("<H")
                word = ReadLog("<I")
                with patch("directory.HALF", half), patch("directory.WORD", word), patch.object(
                    directory.prior, "_word_at", wraps=directory.prior._word_at,
                ) as old_word:
                    self.assertEqual(directory.frame(state, index), expected_frame(args[0], index))
                work = directory.lookup_work(state, index)
                expected_reads = (
                    [(index - 1) * state.selectors[0]] * (index > 0)
                    + [index * state.selectors[0]] * (index < 63)
                )
                actual = [pos for blob, pos in half.reads + word.reads if blob is state.offset_words]
                self.assertEqual(actual, expected_reads)
                self.assertEqual(work["offset_words"], len(actual))
                self.assertEqual(work["selector_bytes_read"], 1 + int(index > 0))
                actual_minima = [pos for blob, pos in word.reads if blob is state.selectors]
                self.assertEqual(work["restart_minimum_words"], len(actual_minima))
                typed_restart = [pos for blob, pos in half.reads if blob is state.restart_words]
                raw_restart = [call.args[1] for call in old_word.call_args_list if call.args[0] is state.restart_words]
                self.assertEqual(work["restart_words"], len(typed_restart) + len(raw_restart))
                self.assertEqual(work["checkpoint_words"], 0)
                self.assertEqual(work["prefix_gap_fields"], 0)
                self.assertEqual(work["checksum_words"], 1)

    def test_baseline_delegation_preserves_states_and_reports(self):
        args = fixture((0, 40, 89, 143), (0, 240_998, 240_999, 245_000))
        for strategy in ("typed", "packed"):
            state = directory.build(strategy, *args)
            old = directory.prior.build(strategy, *args)
            self.assertEqual(state, old)
            self.assertEqual(directory.memory(state), directory.prior.memory(old))
            self.assertIsNone(directory.selection(state))
            for i in range(directory.frame_count(state)):
                self.assertEqual(directory.frame(state, i), directory.prior.frame(old, i))
                self.assertEqual(directory.lookup_work(state, i), directory.prior.lookup_work(old, i))


if __name__ == "__main__":
    unittest.main()
