import io
from pathlib import Path
import random
import struct
import tempfile
import unittest

import run


def words(values):
    return b"".join(struct.pack("<I", value & 0xFFFFFFFF) for value in values)


def fixture(rows):
    generator = random.Random(177)
    return words([0, -1, 1 << 31, (1 << 31) - 1, 0, *range(59),
                  *[generator.getrandbits(32) for _ in range(rows - 64)]][:rows])


def parsed(blob):
    stream = run.Reader(io.BytesIO(blob))
    return stream, run.directory(stream, len(blob))


def mutate(data, offset, mask=1):
    changed = bytearray(data)
    changed[offset] ^= mask
    return bytes(changed)


class SyntheticTests(unittest.TestCase):
    def test_full_and_crossing_with_final_partial_frame(self):
        raw = fixture(280)
        original = run.codec.encode(raw, 64)
        for archive in (original, run.repack(original)):
            reader, layout = parsed(archive)
            self.assertEqual(run.full(reader, layout), raw)
            reader.reset()
            restored, first, last, count = run.chunk(reader, layout, 60, 64)
            self.assertEqual((restored, first, last, count), (raw[240:496], 0, 1, 128))
            self.assertEqual(reader.payload_spans, [[layout.payload_base + layout.frame_offsets[i],
                                                     layout.frame_lengths[i]] for i in (0, 1)])
            self.assertEqual(run.chunk(reader, layout, 270, 10)[0], raw[1080:])
            for start, rows in ((-1, 1), (0, 0), (279, 2), (True, 1)):
                with self.assertRaises(ValueError):
                    run.chunk(reader, layout, start, rows)

    def test_zero_and_one_frame_omit_index_both_ways(self):
        for raw in (b"", words(range(12))):
            original = run.codec.encode(raw, 64)
            converted = run.repack(original)
            self.assertEqual(converted[4:], original[4:])
            reader, layout = parsed(converted)
            self.assertEqual(reader.reads["index_bytes"], 0)
            self.assertEqual(run.full(reader, layout), raw)

    def test_zero_width_and_metadata_rejections(self):
        empty_signal = words([0] * 192)
        original = run.codec.encode(empty_signal, 64)
        packed = run.repack(original)
        self.assertEqual((packed[13], packed[16]), (3, 0))
        header = run.codec.HEADER.pack(run.PACKED, 6, 192, 0)
        mixed = header + b"\x03\x40\x00\x01\x02" + bytes(20 + 64 + 65 + 65)
        self.assertEqual(parsed(mixed)[1].frame_lengths, (64, 65, 65))
        padding_end = 17
        variants = [mutate(mixed, 13), mixed[:14] + b"\x00\x00" + mixed[16:],
                    mutate(mixed, 16, 32), mutate(mixed, padding_end, 128), mixed[:18]]
        for invalid in variants:
            with self.subTest(invalid=invalid[:22]):
                with self.assertRaises(ValueError):
                    parsed(invalid)
        reader, layout = parsed(packed)
        self.assertEqual(run.full(reader, layout), empty_signal)

    def test_reject_corruption_only_in_selected_frame_and_in_full_restore(self):
        raw = fixture(192)
        original = run.codec.encode(raw, 64)
        for archive in (original, run.repack(original)):
            _, layout = parsed(archive)
            damaged = mutate(archive, layout.payload_base + layout.frame_offsets[2])
            reader, layout = parsed(damaged)
            self.assertEqual(run.chunk(reader, layout, 0, 64)[0], raw[:256])
            with self.assertRaises(ValueError):
                run.chunk(reader, layout, 128, 64)
            with self.assertRaises(ValueError):
                run.full(reader, layout)
            for corrupt in (mutate(archive, 9), mutate(archive, layout.payload_base - 4), archive[:-1]):
                reader, invalid = parsed(corrupt)
                with self.assertRaises(ValueError):
                    run.full(reader, invalid)

    def test_real_file_four_arms_and_register(self):
        raw = fixture(4096)
        for size in run.FRAME_SIZES:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                original = run.codec.encode(raw, size)
                result = run.benchmark(size, raw, root, {"archive_sha256": run.sha(original)})
                self.assertEqual(len(result["arms"]), 4)
                for arm in result["arms"].values():
                    self.assertEqual(len(arm["requests"]), 65)
                    self.assertEqual(len(arm["measurements"]), 5)
                self.assertEqual(result["logical_crossovers"]["reuse_raw"]["first_strict"], 2)
                self.assertEqual(result["logical_crossovers"]["reuse_packed"]["first_strict"], 2)


if __name__ == "__main__":
    unittest.main()
