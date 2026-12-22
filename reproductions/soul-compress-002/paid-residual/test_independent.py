"""Protocol fixtures for the independent reader and finite-difference oracle."""

import random
import struct
import unittest
import zlib

from independent import (
    BLOCK_HEADER,
    HEADER,
    MISSING,
    _candidates,
    _deflate,
    decode,
    encode_conventional,
    verify,
)


def _raw(values):
    return struct.pack("<" + "i" * len(values), *values)


def _frame(mode, original, payload):
    return (HEADER.pack(b"RPR1", len(original) // 4, zlib.crc32(original))
            + BLOCK_HEADER.pack(mode, len(payload)) + payload)


class IndependentProtocolTests(unittest.TestCase):
    def test_partial_blocks_and_signed_wraparound(self):
        generator = random.Random(20261222)
        values = [MISSING, (1 << 31) - 1, -1, 0, 1]
        words = [generator.choice(values) for _ in range(129)]
        for count in (0, 1, 3, 4, 15, 16, 17, 63, 64, 65, 129):
            for arm in ("literal", "delta", "delta2", "conventional"):
                raw = _raw(words[:count])
                with self.subTest(count=count, arm=arm):
                    archive = encode_conventional(raw, arm)
                    verified = verify(archive, raw, arm)
                    self.assertEqual(sum(verified["accounting"].values()), len(archive))
                    self.assertEqual(decode(archive), raw)
                    self.assertEqual(archive, encode_conventional(raw, arm))

    def test_later_groups_keep_original_indices_and_deduplicate(self):
        values = [100_000 + 7 * i + 3 * i * (i - 1) // 2 for i in range(64)]
        values[0] = MISSING
        values[17] += 3
        values[36] += 3
        values[55] += 3
        self.assertEqual(list(_candidates(values)), [(4, 4, (100_000, 7, 3))])
        raw = _raw(values)
        archive = encode_conventional(raw, "force-quadratic")
        checked = verify(archive, raw, "force-quadratic")
        self.assertEqual(checked["blocks"][0]["coefficients"], [100_000, 7, 3])
        self.assertEqual(checked["blocks"][0]["mode"], 4)

    def test_ties_choose_lower_mode(self):
        values = [0] * 64
        self.assertEqual(list(_candidates(values)), [(0, 3, (0, 0)), (0, 4, (0, 0, 0))])
        raw = _raw(values)
        archive = encode_conventional(raw, "engine")
        verified = verify(archive, raw, "conventional")
        self.assertEqual(verified["blocks"][0]["mode"], 1)

    def test_reject_malformed_archives(self):
        raw = _raw([0] * 64)
        valid = encode_conventional(raw, "delta")
        frame = valid[HEADER.size + BLOCK_HEADER.size:]
        mutations = [
            b"",
            b"RPX1" + valid[4:],
            HEADER.pack(b"RPR1", 4097, 0),
            valid[:-1],
            valid + b"\x00",
            valid[:HEADER.size] + bytes([9]) + valid[HEADER.size + 1:],
            _frame(0, raw, raw[:-4]),
            _frame(1, raw, frame + frame),
            _frame(1, raw, b"\x50\x2a\x4d\x18\x00\x00\x00\x00" + frame),
            _frame(1, raw, _deflate(raw[:-4])),
            _frame(1, raw, _deflate(raw + b"\x00" * 4)),
            _frame(3, raw, b"\x00" * 16),
            _frame(3, raw, b"\x00" * 15 + frame),
            valid[:8] + bytes([valid[8] ^ 1]) + valid[9:],
        ]
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode(mutation)

    def test_reconstruction_alone_does_not_pass_oracle(self):
        raw = _raw([0] * 64)
        literal = encode_conventional(raw, "literal")
        self.assertEqual(decode(literal), raw)
        with self.assertRaisesRegex(ValueError, "oracle differs"):
            verify(literal, raw, "conventional")


if __name__ == "__main__":
    unittest.main()
