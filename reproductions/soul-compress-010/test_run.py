import importlib.util
import io
from pathlib import Path
import random
import struct
import tempfile
import unittest

import run


def fixture(rows, wide=False):
    rng = random.Random(10075)
    step = 3001 if wide else 3
    return b"".join(struct.pack("<I", 0x70000000 + index * step + rng.randrange(250)) for index in range(rows))


def ready(blob, strategy):
    reader = run.receiver.SetupReader(io.BytesIO(blob))
    state, validate_ns, build_ns = run.receiver.setup(reader, len(blob), strategy)
    return reader, state, validate_ns, build_ns


def mutate(blob, offset):
    return blob[:offset] + bytes([blob[offset] ^ 0xFF]) + blob[offset + 1:]


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, run.REFERENCE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AdaptiveDirectoryTrials(unittest.TestCase):
    def test_real_archive_restarts_select_narrow_and_wide(self):
        for size in run.base.FRAME_SIZES:
            for wide in (False, True):
                raw = fixture(640, wide)
                blob = run.receiver.global_archive(raw, size)
                for strategy in run.STRATEGIES:
                    with self.subTest(size=size, wide=wide, strategy=strategy):
                        reader, state, validate_ns, build_ns = ready(blob, strategy)
                        self.assertGreaterEqual(validate_ns, 0)
                        self.assertGreaterEqual(build_ns, 0)
                        if strategy == "adaptive":
                            restart_start = reader.reads["header_bytes"] + reader.reads["index_bytes"]
                            self.assertEqual(blob[restart_start + 5] > 16, wide)
                            selected = run.directories.selection(state)
                            self.assertEqual(selected["offset"]["mode"], "u16_absolute")
                            self.assertEqual(selected["restart"]["width_bytes"], 4 if wide else 2)
                            self.assertEqual(selected["restart"]["fallback_reason"],
                                             "restart_range_exceeds_u16" if wide else None)
                            self.assertEqual(run.directories.memory(state)["selection"], selected)
                            if wide:
                                self.assertIsNone(selected["restart"]["minimum"])
                        self.assertEqual(run.receiver.restore_full(reader, state), raw)
                        self.assertEqual(sum(reader.reads.values()), len(blob))
                        reader.reset()
                        start = size - 1
                        result, first, last, decoded = run.receiver.restore_chunk(reader, state, start, 64)
                        self.assertEqual((result, first, last, decoded),
                                         (raw[4 * start:4 * (start + 64)], 0, 1, 2 * size))
                        self.assertEqual(len(reader.payload_spans), 2)

    def test_empty_singleton_partial_and_invalid_ranges(self):
        for rows in (0, 1, 63, 65, 577):
            raw = fixture(rows)
            blob = run.receiver.global_archive(raw, 64)
            for strategy in run.STRATEGIES:
                reader, state, _, _ = ready(blob, strategy)
                self.assertEqual(run.receiver.restore_full(reader, state), raw)
                self.assertEqual(sum(reader.reads.values()), len(blob))
                if rows:
                    self.assertEqual(run.receiver.restore_chunk(reader, state, rows - 1, 1)[0], raw[-4:])
                for start, length in ((-1, 1), (0, 0), (rows, 1), (True, 1)):
                    self.assertRaises(ValueError, run.receiver.restore_chunk, reader, state, start, length)

    def test_rejected_metadata_touched_damage_and_exact_skip(self):
        raw = fixture(640, wide=True)
        blob = run.receiver.global_archive(raw, 64)
        layout = run.prior.directory(run.base.Reader(io.BytesIO(blob)), len(blob))
        damage = layout.payload_base + layout.frame_offsets[8]
        for strategy in run.STRATEGIES:
            for invalid in (mutate(blob, 0), mutate(blob, 13), blob[:16]):
                self.assertRaises(ValueError, ready, invalid, strategy)
            reader, state, _, _ = ready(mutate(blob, damage), strategy)
            self.assertEqual(run.receiver.restore_chunk(reader, state, 0, 64)[0], raw[:256])
            self.assertEqual(reader.payload_spans, [[layout.payload_base, layout.frame_lengths[0]]])
            self.assertRaises(ValueError, run.receiver.restore_chunk, reader, state, 512, 64)
            self.assertRaises(ValueError, run.receiver.restore_full, reader, state)
            reader, state, _, _ = ready(mutate(blob, 9), strategy)
            self.assertRaises(ValueError, run.receiver.restore_full, reader, state)

    def test_real_synthetic_timing_and_exact_predecessor_control_receipt(self):
        predecessor = load("compress010_test_previous_receiver", "run.py")
        predecessor.directories = load("compress010_test_previous_directory", "directory.py")
        raw = fixture(4096)
        for size in run.base.FRAME_SIZES:
            blob = run.receiver.global_archive(raw, size)
            published = {"archive_sha256": run.sha(blob)}
            with tempfile.TemporaryDirectory() as old_temp, tempfile.TemporaryDirectory() as new_temp:
                old = predecessor.benchmark(size, raw, Path(old_temp), published)
                result = run.benchmark(size, raw, Path(new_temp), published, old["arms"])
            self.assertEqual(set(result["arms"]), set(run.STRATEGIES))
            self.assertEqual(result["archive"]["serialized_checkpoint_bytes"], 0)
            self.assertGreaterEqual(result["archive"]["encode_ns"], 0)
            for strategy in ("typed", "packed"):
                self.assertEqual(result["arms"][strategy]["requests"], old["arms"][strategy]["requests"])
            for crossover in result["logical_crossovers"].values():
                self.assertEqual(crossover, {"first_strict": None, "strict_for_suffix": None, "left_minus_right": 0})
            for item in result["full_restores"].values():
                terms = [item[key] for key in ("validation_ns", "build_ns", "restore_ns")]
                self.assertTrue(all(term >= 0 for term in terms))
                self.assertEqual(sum(terms), item["total_ns"])
            for arm in result["arms"].values():
                self.assertEqual(len(arm["requests"]), 65)
                self.assertEqual(len(arm["measurements"]), 5)
                for entry in arm["measurements"]:
                    terms = [entry[key] for key in ("open_ns", "validation_ns", "build_ns")]
                    self.assertTrue(all(term >= 0 for term in (*terms, *entry["request_ns"])))
                    self.assertEqual(sum(terms), entry["setup_ns"])
                    self.assertEqual(entry["setup_ns"] + sum(entry["request_ns"]), entry["workload_ns"])
                    self.assertGreaterEqual(entry["harness_ns"], entry["workload_ns"])


if __name__ == "__main__":
    unittest.main()
