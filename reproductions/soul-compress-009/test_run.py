import io
from pathlib import Path
import random
import struct
import tempfile
import unittest

import run


def fixture(rows):
    rng = random.Random(9609)
    return b"".join(struct.pack("<I", (0x80000001 + index * 73 + rng.randrange(2048)) & 0xFFFFFFFF)
                    for index in range(rows))


def ready(blob, strategy):
    reader = run.SetupReader(io.BytesIO(blob))
    directory, validation_ns, build_ns = run.setup(reader, len(blob), strategy)
    return reader, directory, validation_ns, build_ns


def mutate(blob, offset):
    return blob[:offset] + bytes([blob[offset] ^ 0xFF]) + blob[offset + 1:]


class DirectoryTrials(unittest.TestCase):
    def test_empty_singleton_and_partial_final_frame(self):
        for rows in (0, 1, 63, 64, 65, 64 * 9 + 7):
            raw = fixture(rows)
            blob = run.global_archive(raw, 64)
            for strategy in run.STRATEGIES:
                with self.subTest(rows=rows, strategy=strategy):
                    reader, directory, validation_ns, build_ns = ready(blob, strategy)
                    self.assertGreaterEqual(validation_ns, 0)
                    self.assertGreaterEqual(build_ns, 0)
                    self.assertEqual(run.restore_full(reader, directory), raw)
                    self.assertEqual(sum(reader.reads.values()), len(blob))
                    if rows:
                        restored, _, _, count = run.restore_chunk(reader, directory, rows - 1, 1)
                        self.assertEqual(restored, raw[-4:])
                        self.assertGreaterEqual(count, 1)
                    for start, length in ((0, 0), (rows, 1), (-1, 1), (True, 1)):
                        self.assertRaises(ValueError, run.restore_chunk, reader, directory, start, length)

    def test_checkpoint_crossing_and_only_selected_spans(self):
        raw = fixture(640)
        blob = run.global_archive(raw, 64)
        parsed = run.prior.directory(run.base.Reader(io.BytesIO(blob)), len(blob))
        for strategy in run.STRATEGIES:
            reader, directory, _, _ = ready(blob, strategy)
            reader.reset()
            restored, first, last, rows = run.restore_chunk(reader, directory, 511, 64)
            self.assertEqual((restored, first, last, rows), (raw[511 * 4:575 * 4], 7, 8, 128))
            self.assertEqual(reader.payload_spans,
                             [[parsed.payload_base + parsed.frame_offsets[i], parsed.frame_lengths[i]] for i in (7, 8)])
            self.assertEqual(sum(reader.reads.values()), sum(parsed.frame_lengths[7:9]))

    def test_rejected_metadata_and_touched_corruption(self):
        raw = fixture(640)
        blob = run.global_archive(raw, 64)
        layout = run.prior.directory(run.base.Reader(io.BytesIO(blob)), len(blob))
        invalid_header = run.base.PACKED + blob[4:]
        touched_payload = mutate(blob, layout.payload_base + layout.frame_offsets[8])
        for strategy in run.STRATEGIES:
            for invalid in (invalid_header, mutate(blob, 13), blob[:16]):
                with self.assertRaises(ValueError):
                    ready(invalid, strategy)
            reader, directory, _, _ = ready(touched_payload, strategy)
            self.assertEqual(run.restore_chunk(reader, directory, 0, 64)[0], raw[:256])
            with self.assertRaises(ValueError):
                run.restore_chunk(reader, directory, 512, 64)
            with self.assertRaises(ValueError):
                run.restore_full(reader, directory)
            reader, directory, _, _ = ready(mutate(blob, 9), strategy)
            self.assertEqual(run.restore_chunk(reader, directory, 0, 64)[0], raw[:256])
            with self.assertRaises(ValueError):
                run.restore_full(reader, directory)

    def test_shared_real_file_workload_and_all_timing_splits(self):
        raw = fixture(4096)
        for size in run.base.FRAME_SIZES:
            blob = run.global_archive(raw, size)
            with tempfile.TemporaryDirectory() as temp:
                result = run.benchmark(size, raw, Path(temp), {"archive_sha256": run.sha(blob)})
            self.assertEqual(len(result["arms"]), 3)
            self.assertEqual(result["archive"]["serialized_checkpoint_bytes"], 0)
            self.assertGreaterEqual(result["archive"]["encode_ns"], 0)
            for item in result["full_restores"].values():
                terms = [item[key] for key in ("validation_ns", "build_ns", "restore_ns")]
                self.assertTrue(all(term >= 0 for term in terms))
                self.assertEqual(sum(terms), item["total_ns"])
            for arm in result["arms"].values():
                self.assertEqual(len(arm["requests"]), 65)
                self.assertEqual(len(arm["measurements"]), 5)
                for sample in arm["measurements"]:
                    terms = [sample[key] for key in ("open_ns", "validation_ns", "build_ns")]
                    self.assertTrue(all(term >= 0 for term in (*terms, *sample["request_ns"])))
                    self.assertEqual(sum(terms), sample["setup_ns"])
                    self.assertEqual(sample["setup_ns"] + sum(sample["request_ns"]), sample["workload_ns"])
                    self.assertGreaterEqual(sample["harness_ns"], sample["workload_ns"])


if __name__ == "__main__":
    unittest.main()
