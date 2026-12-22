import itertools
from pathlib import Path
import unittest

import metadata as m


class FrozenMetadataSynthetic(unittest.TestCase):
    def test_canonical_centered_wire_and_padding(self):
        offsets = [33, 67, 103]
        wire = bytes.fromhex("03 21 00 02 34")
        self.assertEqual(m.offset_bytes(offsets, "packed"), wire)
        self.assertEqual(m.restore_offsets(wire, 3, "packed"), offsets)
        with self.assertRaisesRegex(ValueError, "padding"):
            m.restore_offsets(wire[:-1] + b"\xf4", 3, "packed")
        zero_width = m.offset_bytes([22, 44, 66], "packed")
        self.assertEqual(zero_width, bytes.fromhex("03 16 00 00"))
        self.assertEqual(m.restore_offsets(zero_width, 3, "packed"), [22, 44, 66])

    def test_all_tables_and_actual_seek_with_paid_checkpoints(self):
        lengths = [51 + i % 5 for i in range(64)]
        offsets = list(itertools.accumulate(lengths[:-1]))
        ends = [0, *offsets, sum(lengths)]
        for name in m.INDEX_NAMES:
            full, _ = m.timed_index(offsets, name)
            self.assertEqual(m.restore_offsets(full, len(offsets), name), offsets)
            self.assertEqual(m.offset_bytes([], name), b"")
            self.assertEqual(m.restore_offsets(b"", 0, name), [])
        small = m.offset_bytes(offsets, "packed")
        sampled = m.offset_bytes(offsets, "packed_stride8")
        self.assertEqual(len(sampled) - len(small), 7 * 4)
        max_fields = []
        for stride, wire in [(False, small), (True, sampled)]:
            queries = [m.seek_packed_archive(wire, len(offsets), i, sum(lengths), stride) for i in range(64)]
            self.assertEqual([(a, b) for a, b, _ in queries], list(itertools.pairwise(ends)))
            max_fields.append(max(c for _, _, c in queries))
        self.assertEqual(max_fields, [63, 7])
        corrupted = sampled[:-1] + bytes([sampled[-1] ^ 8])
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            m.restore_offsets(corrupted, len(offsets), "packed_stride8")

    def test_canonical_word_modes_and_law_inverses(self):
        values = [21 + 8 * i for i in range(16)]
        for mode in m.WORD_MODES:
            row = m.qualified_description(m.word_codec(values, mode), values)
            self.assertTrue(row["exact"])
        for degree, law in [(1, [21, 8]), (2, [21, 8, 0])]:
            wire = m.plan_bytes({"degree": degree, "coefficients": law})
            self.assertTrue(m.qualified_description(wire, values)["exact"])
        mixed = b"\x22" + b"".join(m.word_codec(values[i:i + 4], 0x10) for i in range(0, len(values), 4))
        self.assertTrue(m.qualified_description(mixed, values)["exact"])
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            m.read_uleb(b"\x80\x00", 0)

    def test_released_engine_and_matched_positive_controls(self):
        binary = Path(__file__).parent / "engine_probe/target/release/compress006-engine-probe"
        for words in ([71 + 13 * i for i in range(16)],
                      [3 + 17 * i + 5 * i * (i - 1) // 2 for i in range(16)]):
            response = m.discover(words, binary, False, {})
            self.assertTrue(response["proposal_and_cost_parity"])
            self.assertTrue(response["engine"]["beats_strongest_conventional"])
            self.assertTrue(any(p["scope"] == "whole" for p in response["proposals"]))


if __name__ == "__main__":
    unittest.main()
