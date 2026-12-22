#!/usr/bin/env python3
"""Synthetic-only checks of the independent DF31 reader and encoder."""

import struct
import unittest
import zlib

from verify import HEADER, LENGTH, audit, decode, encode, residuals


def words(values):
    return struct.pack("<" + "I" * len(values), *values)


class IndependentDF31(unittest.TestCase):
    def test_two_factors_are_independent_at_the_boundary(self):
        values = [0] * 62 + [0x80000000, 0xFFFFFFFF, 0x80000000, 1]
        raw = words(values)
        self.assertEqual(residuals(raw, 0), residuals(raw, 2))
        self.assertEqual(residuals(raw, 1), residuals(raw, 3))
        intact = struct.unpack("<66I", residuals(raw, 0))
        restarted = struct.unpack("<66I", residuals(raw, 1))
        self.assertEqual(intact[62:66], (0x80000000, 0x7FFFFFFF, 0x80000001, 0x80000001))
        self.assertEqual(restarted[64], 0x80000000)
        for mode in (0, 1, 2, 3):
            archive = encode(raw, mode)
            result = audit(archive, raw, mode)
            self.assertEqual(decode(archive), raw)
            self.assertEqual(result["frame_count"], 2 if mode & 2 else 1)
            self.assertEqual(result["archive_bytes"],
                             result["header_bytes"] + result["length_bytes"] + result["frame_bytes"])

    def test_empty_and_partial_tails(self):
        for count in (0, 1, 63, 64, 65, 4095, 4096):
            raw = words([i * 12 for i in range(count)])
            for mode in range(4):
                with self.subTest(count=count, mode=mode):
                    archive = encode(raw, mode)
                    facts = audit(archive, raw, mode)
                    self.assertEqual(facts["samples"], count)
                    self.assertEqual(facts["frame_count"],
                                     (count + 63) // 64 if mode & 2 else int(bool(count)))

    def test_bad_headers_and_checksum(self):
        raw = words([100] * 65)
        archive = encode(raw, 3)
        _, _, count, checksum = HEADER.unpack_from(archive)
        for bad in (
            archive[:12],
            b"WRNG" + archive[4:],
            archive[:4] + b"\x04" + archive[5:],
            HEADER.pack(b"DF31", 3, 4097, checksum) + archive[HEADER.size:],
            HEADER.pack(b"DF31", 3, count, checksum ^ 1) + archive[HEADER.size:],
            archive + b"\x00",
        ):
            with self.assertRaises(ValueError):
                decode(bad)
        with self.assertRaises(ValueError):
            audit(archive, raw, 2)

    def test_bad_frame_sizes_and_options(self):
        raw = words(list(range(20)))
        archive = encode(raw, 0)
        frame = archive[HEADER.size + LENGTH.size:]
        with self.assertRaises(ValueError):
            decode(archive[:-1])
        with self.assertRaises(ValueError):
            decode(archive[:HEADER.size] + b"\x00\x00" + frame)
        with self.assertRaises(ValueError):
            decode(archive[:HEADER.size] + LENGTH.pack(2 * len(frame)) + frame + frame)
        with self.assertRaises(ValueError):
            decode(archive[:HEADER.size + LENGTH.size + 4]
                   + bytes([frame[4] | 4]) + frame[5:])
        head = HEADER.pack(b"DF31", 0, len(raw) // 4 + 1, zlib.crc32(raw))
        with self.assertRaises(ValueError):
            decode(head + archive[HEADER.size:])

    def test_reject_unaligned_or_oversize_source(self):
        for bad in (b"\x01", bytes(4 * 4097)):
            with self.assertRaises(ValueError):
                encode(bad, 0)
        with self.assertRaises(ValueError):
            encode(b"", 7)


if __name__ == "__main__":
    unittest.main()
