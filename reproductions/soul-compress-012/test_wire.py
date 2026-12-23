import itertools
import struct
from types import SimpleNamespace
import unittest

import wire


def planted(prefix, increments):
    states = len(increments)
    assert states in (1, 9)
    partition = (0,) * 9 if states == 1 else tuple(range(9))
    transitions = tuple(partition[3 * (history % 3) + z]
                        for history in range(states) for z in range(3))
    penultimate = recent = 1
    previous = 0
    for sample in prefix:
        sign = 0 if sample < previous else 2 if sample > previous else 1
        penultimate, recent = recent, sign
        previous = sample
    return SimpleNamespace(partition=partition, transitions=transitions, increments=increments,
                           initial_state=partition[3 * penultimate + recent])


def changed(data, index, mask):
    variant = bytearray(data)
    variant[index] ^= mask
    return bytes(variant)


def delta_frame(residuals, count):
    compressed = wire.compress_frame(residuals)
    return wire.HEADER.pack(wire.MAGIC, count, 0, wire.MODES["delta_zstd"], 0, len(compressed), 0) + compressed


class PaidWireTests(unittest.TestCase):
    def test_all_modes_and_complete_ledger(self):
        extremes = (wire.I32_MAX, wire.I32_MIN, 0, -42, -42, 74, wire.I32_MAX, wire.I32_MIN)
        identity = planted(extremes[:3], (0, 5, -5, 27, -23, 0, 1000, -wire.MAX_SIGNED_VALUE, wire.MAX_SIGNED_VALUE))
        for mode in wire.MODES:
            split = mode.endswith("_split")
            chosen = identity if mode == "model_split" else None
            archive = wire.encode(extremes, mode, prefix_count=3 if split else 0, model=chosen)
            info = wire.audit(archive)
            self.assertEqual(wire.decode(archive), extremes)
            self.assertEqual(info["archive_bytes"], len(archive))
            self.assertEqual(sum(info[key] for key in ("header_bytes", "model_bytes", "prefix_bytes", "suffix_bytes")),
                             len(archive))
            self.assertEqual(sum(info[key] for key in ("model_header_bytes", "transition_bytes", "increment_bytes")),
                             info["model_bytes"])
            if chosen:
                self.assertEqual(info["model_bytes"], wire.model_cost(chosen))
                self.assertEqual((info["states"], info["transition_bytes"], info["transition_padding_bits"]), (9, 14, 4))
                self.assertEqual(info["initial_state"], chosen.initial_state)

    def test_training_model_cost_and_zero_width(self):
        samples = (0, 5, 10, 15, 12)
        model = planted(samples[:3], (5,))
        archive = wire.encode(samples, "model_split", prefix_count=3, model=model)
        info = wire.audit(archive)
        self.assertEqual(wire.decode(archive), samples)
        self.assertEqual(info["transition_bytes"], 0)
        self.assertEqual(info["model_bytes"], 3)
        expected_residuals = b"\x09\x00\x00"
        self.assertEqual(wire.training_cost(samples[:3], model), 3 + len(wire.compress_frame(expected_residuals)))
        fixed = wire.encode(samples, "fixed_split", prefix_count=3)
        suffix = fixed[-wire.audit(fixed)["suffix_bytes"]:]
        self.assertEqual(wire._decompress_frame(suffix, 2, 10), b"\x0a\x05")

    def test_canonical_signed_integer_bounds(self):
        values = (0, 1, -1, -64, 63, 64, -65, wire.MAX_SIGNED_VALUE, -wire.MAX_SIGNED_VALUE)
        packed = b"".join(map(wire.encode_integer, values))
        cursor = 0
        for expected in values:
            value, cursor = wire.decode_integer(packed, cursor)
            self.assertEqual(value, expected)
        self.assertEqual(cursor, len(packed))
        for invalid in (b"\x80", b"\x81\x00", b"\x80" * 6, b"\xff\xff\xff\xff\x3f"):
            with self.subTest(invalid=invalid):
                self.assertRaises(ValueError, wire.decode_integer, invalid)
        for invalid in (True, -(1 << 32), 1 << 32):
            self.assertRaises(ValueError, wire.encode_integer, invalid)

    def test_malformed_model_padding_target_and_extents(self):
        samples = (2, 2, -1, -2, 0, 3)
        chosen = planted(samples[:2], tuple(range(9)))
        archive = wire.encode(samples, "model_split", prefix_count=2, model=chosen)
        body = wire.HEADER.size
        for invalid in (
            changed(archive, 0, 1),
            changed(archive, 12, 255),
            changed(archive, body, 16),
            changed(archive, body + 1, 32),
            changed(archive, body + 2, 15),
            changed(archive, body + 2 + 13, 128),
            archive[:-1],
            archive + b"\x00",
        ):
            self.assertRaises(ValueError, wire.decode, invalid)
        wrong_state = SimpleNamespace(**{**vars(chosen), "initial_state": (chosen.initial_state + 1) % 9})
        self.assertRaises(ValueError, wire.encode, samples, "model_split", prefix_count=2, model=wrong_state)

    def test_residual_cardinality_range_concat_and_crc(self):
        for blob in (
            delta_frame(b"\x00\x00", 1),
            delta_frame(b"\x00", 2),
            delta_frame(b"\x81\x00", 1),
            delta_frame(wire.encode_integer(wire.MAX_SIGNED_VALUE), 1),
        ):
            self.assertRaises(ValueError, wire.decode, blob)
        a = wire.encode((0, 1, 2), "delta_zstd")
        magic, count, prefix, mode, prefix_bytes, suffix_bytes, checksum = wire.HEADER.unpack_from(a)
        suffix = a[wire.HEADER.size:]
        joined = wire.HEADER.pack(magic, count, prefix, mode, prefix_bytes, 2 * suffix_bytes, checksum) + suffix * 2
        self.assertRaises(ValueError, wire.decode, joined)
        self.assertRaisesRegex(ValueError, "CRC", wire.decode, changed(a, 21, 1))

    def test_bounded_input_and_mode_counts(self):
        self.assertRaises(ValueError, wire.encode, itertools.repeat(0), "raw_literal")
        self.assertRaises(ValueError, wire.encode, (), "raw_literal")
        self.assertRaises(ValueError, wire.encode, (1,), "fixed_split", prefix_count=1)
        self.assertRaises(ValueError, wire.encode, (1,), "raw_zstd", prefix_count=1)
        self.assertRaises(ValueError, wire.encode, (1, 2), "model_split", prefix_count=1)
        self.assertRaises(ValueError, wire.encode, (wire.I32_MAX + 1,), "delta_zstd")
        singleton = wire.encode((-1,), "raw_zstd")
        self.assertEqual(wire.decode(singleton), (-1,))
        self.assertEqual(wire.HEADER.size, struct.calcsize("<4sIIBIII"))


if __name__ == "__main__":
    unittest.main()
