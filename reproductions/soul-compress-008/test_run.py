import io
from pathlib import Path
import random
import struct
import tempfile
import unittest

import run


def binary(words):
    return b"".join(struct.pack("<I", word & 0xFFFFFFFF) for word in words)


def synthetic(rows):
    rnd = random.Random(7049)
    return binary([0x80000000 + n * 4096 + (n % 64) + rnd.randrange(128) for n in range(rows)])


def parsed(blob):
    reader = run.Reader(io.BytesIO(blob))
    return reader, run.directory(reader, len(blob))


def mutate(blob, offset):
    return blob[:offset] + bytes([blob[offset] ^ 0xFF]) + blob[offset + 1:]


def candidates(original):
    prefix, tail, restarts = run.prepare_archive(original)
    return [original, *(run.make_archive(prefix, tail, run.restart.encode(mode, restarts))
                        for mode in ("global", "block", "law"))]


class RestartArchiveTests(unittest.TestCase):
    def test_full_crc_and_chunk_spans(self):
        raw = synthetic(290)
        original = run.base.repack(run.codec.encode(raw, 64))
        for archive in candidates(original):
            reader, layout = parsed(archive)
            self.assertEqual(run.base.full(reader, layout), raw)
            self.assertEqual(sum(reader.reads.values()), len(archive))
            reader.reset()
            restored, first, last, rows = run.base.chunk(reader, layout, 63, 64)
            self.assertEqual((restored, first, last, rows), (raw[252:508], 0, 1, 128))
            self.assertEqual(reader.payload_spans, [[layout.payload_base + layout.frame_offsets[i],
                                                     layout.frame_lengths[i]] for i in (0, 1)])
            self.assertEqual(run.base.chunk(reader, layout, 280, 10)[0], raw[1120:])
            self.assertRaises(ValueError, run.base.chunk, reader, layout, 289, 2)

    def test_empty_and_implied_zero_restart(self):
        for raw in (b"", binary([0x80000000, 0x7FFFFFFF, 0])):
            original = run.base.repack(run.codec.encode(raw, 64))
            for archive in candidates(original):
                reader, layout = parsed(archive)
                self.assertEqual(run.base.full(reader, layout), raw)
                self.assertEqual(sum(reader.reads.values()), len(archive))

    def test_untouched_payload_damage_and_restart_damage(self):
        raw = synthetic(256)
        original = run.base.repack(run.codec.encode(raw, 64))
        prefix, _, _ = run.prepare_archive(original)
        for archive in candidates(original):
            _, layout = parsed(archive)
            damage = layout.payload_base + layout.frame_offsets[2]
            reader, damaged = parsed(mutate(archive, damage))
            self.assertEqual(run.base.chunk(reader, damaged, 0, 64)[0], raw[:256])
            with self.assertRaises(ValueError):
                run.base.chunk(reader, damaged, 128, 64)
            with self.assertRaises(ValueError):
                run.base.full(reader, damaged)
            reader, damaged = parsed(mutate(archive, 9))
            self.assertEqual(run.base.chunk(reader, damaged, 0, 64)[0], raw[:256])
            with self.assertRaises(ValueError):
                run.base.full(reader, damaged)
        variant = candidates(original)[1]
        with self.assertRaises(ValueError):
            parsed(mutate(variant, 4 + len(prefix)))

    def test_all_untimed_and_timed_arms_on_real_scratch(self):
        raw = synthetic(4096)
        for size in run.base.FRAME_SIZES:
            original = run.base.repack(run.codec.encode(raw, size))
            with tempfile.TemporaryDirectory() as tmp:
                result = run.benchmark(size, raw, Path(tmp), {"archive_sha256": run.sha(original)})
            self.assertEqual(len(result["archives"]), 4)
            self.assertGreaterEqual(result["control_dfa4_encode_ns"], 0)
            self.assertGreaterEqual(result["control_repack_ns"], 0)
            self.assertEqual(result["control_dfa4_encode_ns"] + result["control_repack_ns"],
                             result["archives"][run.CONTROL]["encode_ns"])
            self.assertEqual(len(result["arms"]), 8)
            for name, arm in result["arms"].items():
                self.assertEqual(len(arm["requests"]), 65)
                self.assertEqual(len(arm["measurements"]), 5)
                if name.endswith("_reuse"):
                    self.assertEqual(result["logical_crossovers"][f"reuse_{name[:-6]}"]["first_strict"], 2)


if __name__ == "__main__":
    unittest.main()
