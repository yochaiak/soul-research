"""Synthetic controls for exact bounded retained-directory access."""

from itertools import accumulate
import struct
import sys
from typing import NamedTuple
import unittest
from unittest.mock import patch

import directory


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
    base = min(values)
    width = (max(values) - base).bit_length()
    bits = 0
    for i, value in enumerate(values):
        bits |= (value - base) << (width * i)
    return (bytes([tag]) + base.to_bytes(base_bytes, "little") + bytes([width])
            + bits.to_bytes((width * len(values) + 7) // 8, "little"))


def fixture(frames, *, uniform=False):
    gaps = tuple(51 if uniform else 31 + (73 * i) % 101 for i in range(max(0, frames - 1)))
    restarts = tuple(0xCAFEBABE if uniform else (881_788_401 * i) & 0xFFFFFFFF for i in range(len(gaps)))
    crcs = tuple((0xA1B2C300 + 13 * i) & 0xFFFFFFFF for i in range(frames))
    offsets = (0, *accumulate(gaps)) if frames else ()
    lengths = (*gaps, 23) if frames else ()
    predecessors = (0, *restarts) if frames else ()
    woffset = packed(gaps, 0x03, 2)
    wrestart = packed(restarts, 0x10, 4)
    wcrc = struct.pack(f"<{frames}I", *crcs)
    payload_base = 13 + len(woffset) + len(wrestart) + len(wcrc)
    samples = 64 * (frames - 1) + 27 if frames else 0
    common = ExpandedLayout(64, samples, 0xDEADBEEF, payload_base, lengths, offsets, predecessors, crcs)
    return common, woffset, wrestart, wcrc


class DirectoryControls(unittest.TestCase):
    def test_all_frame_geometries_and_large_unsigned_fields(self):
        for frames in range(65):
            args = fixture(frames)
            common = args[0]
            for strategy in directory.STRATEGIES:
                with self.subTest(frames=frames, strategy=strategy):
                    state = directory.build(strategy, *args)
                    self.assertEqual(directory.frame_count(state), frames)
                    self.assertEqual((state.frame_size, state.samples, state.archive_crc, state.payload_base),
                                     common[:4])
                    if strategy == "expanded":
                        self.assertIs(state, common)
                    for index in range(frames):
                        self.assertEqual(directory.frame(state, index),
                                         tuple(table[index] for table in (common.frame_offsets, common.frame_lengths,
                                                                         common.predecessors, common.frame_crcs)))
                    for index in (-1, frames, True):
                        with self.assertRaisesRegex(ValueError, "frame index outside"):
                            directory.frame(state, index)

    def test_packed_schedule_matches_executed_reads(self):
        args = fixture(64, uniform=True)
        state = directory.build("packed", *args)
        self.assertEqual(state.offset_wire[3], 0)
        self.assertEqual(state.restart_wire[5], 0)
        self.assertEqual(struct.unpack("<7I", state.checkpoint_words), args[0].frame_offsets[8::8])
        for index in (0, 1, 7, 8, 9, 15, 16, 55, 56, 62, 63):
            with patch("directory._packed_at", wraps=directory._packed_at) as extract:
                directory.frame(state, index)
            index_fields = [call.args[3] for call in extract.call_args_list if call.args[1] == 4]
            restart_fields = [call.args[3] for call in extract.call_args_list if call.args[1] == 6]
            work = directory.lookup_work(state, index)
            self.assertEqual(len(index_fields), work["prefix_gap_fields"] + work["end_gap_fields"])
            self.assertEqual(len(restart_fields), work["restart_fields"])
            self.assertEqual(index_fields, list(range(index - index % 8, min(index + 1, 63))))
            self.assertEqual(restart_fields, [index - 1] if index else [])
            self.assertEqual(work["checkpoint_words"], int(index >= 8))
            self.assertEqual(work["payload_extent_fields"], int(index == 63))
            self.assertLessEqual(work["prefix_gap_fields"], 7)
            self.assertLessEqual(work["end_gap_fields"], 1)

    def test_typed_implied_words_and_last_checkpoint(self):
        args = fixture(9)
        common = args[0]
        typed = directory.build("typed", *args)
        compact = directory.build("packed", *args)
        self.assertEqual(struct.unpack("<8I", typed.offset_words), common.frame_offsets[1:])
        self.assertEqual(struct.unpack("<8I", typed.restart_words), common.predecessors[1:])
        self.assertIs(typed.crc_words, args[-1])
        self.assertIs(compact.crc_words, args[-1])
        self.assertEqual(directory.lookup_work(typed, 0)["offset_words"], 1)
        self.assertEqual(directory.lookup_work(typed, 0)["restart_words"], 0)
        self.assertEqual(directory.lookup_work(typed, 1)["offset_words"], 2)
        self.assertEqual(directory.lookup_work(typed, 8)["offset_words"], 1)
        self.assertEqual(directory.lookup_work(compact, 8)["checkpoint_words"], 1)
        self.assertEqual(directory.lookup_work(compact, 8)["prefix_gap_fields"], 0)
        self.assertEqual(directory.lookup_work(compact, 8)["end_gap_fields"], 0)

    def test_memory_charges_actual_graph_and_all_arrays(self):
        for frames in (0, 1, 16, 64):
            args = fixture(frames)
            later = max(0, frames - 1)
            for strategy, expected in (
                ("expanded", 16 + 16 * frames),
                ("typed", 20 + 8 * later + 4 * frames),
                ("packed", 20 + len(args[1]) + len(args[2]) + 4 * frames + 4 * (later // 8)),
            ):
                with self.subTest(frames=frames, strategy=strategy):
                    state = directory.build(strategy, *args)
                    receipt = directory.memory(state)
                    self.assertEqual(receipt["semantic_bytes"], expected)
                    self.assertEqual(sum(receipt["accounting"].values()), expected)
                    graph = (state, *state)
                    if strategy == "expanded":
                        graph += tuple(word for table in state[4:] for word in table)
                    self.assertEqual(receipt["attributed_python_bytes"],
                                     sum(sys.getsizeof(value) for value in {id(v): v for v in graph}.values()))
                    if strategy != "expanded":
                        self.assertTrue(all(type(table) is bytes for table in state[5:]))

    def test_malformed_captured_wire_is_rejected(self):
        common, offsets, restarts, crcs = fixture(16)
        damaged_offsets = offsets[:4] + bytes([offsets[4] ^ 1]) + offsets[5:]
        damaged_restarts = restarts[:6] + bytes([restarts[6] ^ 1]) + restarts[7:]
        for altered_offsets, altered_restarts, altered_crcs, error in (
            (b"\x04" + offsets[1:], restarts, crcs, "unexpected packed directory tag"),
            (offsets, b"\x11" + restarts[1:], crcs, "unexpected packed directory tag"),
            (offsets[:-1], restarts, crcs, "incorrect packed directory extent"),
            (offsets[:-1] + bytes([offsets[-1] | 0x80]), restarts, crcs, "nonzero packed directory padding"),
            (damaged_offsets, restarts, crcs, "cached packed offset differs"),
            (offsets, damaged_restarts, crcs, "cached packed restart differs"),
            (offsets, restarts, crcs[:-1], "cached checksum bytes differ"),
        ):
            with self.subTest(error=error):
                with self.assertRaisesRegex(ValueError, error):
                    directory.build("packed", common, altered_offsets, altered_restarts, altered_crcs)
        one, _, _, crcs = fixture(1)
        with self.assertRaisesRegex(ValueError, "unexpected packed fields"):
            directory.build("typed", one, b"\0", b"", crcs)


if __name__ == "__main__":
    unittest.main()
