#!/usr/bin/env python3
"""Synthetic-only accounting, independent reconstruction and seek checks."""

import io
import struct
import unittest

from verify import ADAPTER, HEADER, WORD, audit, chunk, chunk_stream, decode, encode


def words(rows):
    return b"".join(WORD.pack(word) for word in rows)


def flip(archive, offset):
    return archive[:offset] + bytes([archive[offset] ^ 1]) + archive[offset + 1:]


class AllowedReads(io.BytesIO):
    """Fail a test if a slice reader touches an unrelated payload frame."""

    def __init__(self, archive, spans):
        super().__init__(archive)
        self.spans = spans
        self.read_bytes = 0

    def read(self, count=-1):
        start = self.tell()
        if count < 0 or not any(lo <= start <= start + count <= hi for lo, hi in self.spans):
            raise AssertionError(f"Unexpected read of {count} bytes from {start}")
        self.read_bytes += count
        return super().read(count)


class IndependentDFA4(unittest.TestCase):
    def test_wrap_partial_and_empty_archives(self):
        values = [0, 0xFFFFFFFF, 0x80000000, 1, 0x7FFFFFFF] * 820
        for size in (64, 256, 1024, 4096):
            for count in (0, 1, size - 1, size, min(size + 1, 4096), 4095, 4096):
                with self.subTest(size=size, count=count):
                    raw = words(values[:count])
                    archive = encode(raw, size)
                    facts = audit(archive, raw, size)
                    self.assertEqual(decode(archive), raw)
                    self.assertEqual(facts["frame_count"], (count + size - 1) // size)
                    cost = sum(facts[f"{kind}_bytes"] for kind in
                               ("header", "index", "restart", "frame_crc", "payload"))
                    self.assertEqual(cost, len(archive))
                    if count:
                        restored, trace = chunk(archive, count - 1, 1)
                        self.assertEqual(restored, raw[-4:])
                        self.assertEqual(trace["decoded_rows"], (count - 1) % size + 1)
                    else:
                        with self.assertRaises(ValueError):
                            chunk(archive, 0, 1)

    def test_endpoint_payloads_match_df31_carry(self):
        raw = words((index * index * 0xFFFFFFFF) & 0xFFFFFFFF for index in range(4096))
        for size, df31_mode in ((64, 2), (4096, 0)):
            expect = ADAPTER.audit(ADAPTER.encode(raw, df31_mode), raw, df31_mode)
            actual = audit(encode(raw, size), raw, size)
            self.assertEqual(actual["frame_sha256"], expect["frame_sha256"])
            self.assertEqual(actual["residual_sha256"], expect["residual_sha256"])

    def test_seeks_only_to_the_requested_frames(self):
        raw = words((index * 0xABCDEF) & 0xFFFFFFFF for index in range(4096))
        for size in (64, 256, 1024, 4096):
            archive = encode(raw, size)
            facts = audit(archive, raw, size)
            lengths = facts["frame_lengths"]
            base = len(archive) - facts["payload_bytes"]
            for start, count in ((0, 64), (1023, 64), (1024, 64), (4032, 64)):
                first = start // size
                last = (start + count - 1) // size
                frames = list(range(first, last + 1))
                spans = [(0, base)]
                spans.extend((base + sum(lengths[:i]), base + sum(lengths[:i + 1])) for i in frames)
                stream = AllowedReads(archive, spans)
                restored, trace = chunk_stream(stream, start, count)
                self.assertEqual(restored, raw[start * 4:(start + count) * 4])
                self.assertEqual(trace["frames_read"], frames)
                self.assertEqual(trace["decoded_rows"], size * len(frames))
                self.assertEqual(trace["payload_bytes_read"], sum(lengths[i] for i in frames))
                self.assertEqual(stream.read_bytes, base + trace["payload_bytes_read"])

    def test_touched_crc_or_predecessor_refuses_unrelated_payload_is_skipped(self):
        raw = words(range(160))
        archive = encode(raw, 64)
        facts = audit(archive, raw, 64)
        base = len(archive) - facts["payload_bytes"]
        changed_first_payload = flip(archive, base)
        with self.assertRaises(ValueError):
            decode(changed_first_payload)
        self.assertEqual(chunk(changed_first_payload, 64, 64)[0], raw[256:512])
        with self.assertRaises(ValueError):
            chunk(changed_first_payload, 0, 64)
        changed_first_restart = flip(archive, HEADER.size + facts["index_bytes"])
        changed_second_crc = flip(archive, HEADER.size + facts["index_bytes"]
                                  + facts["restart_bytes"] + WORD.size)
        for damaged in (changed_first_restart, changed_second_crc):
            with self.assertRaises(ValueError):
                chunk(damaged, 64, 64)
        changed_global_crc = flip(archive, HEADER.size - 1)
        with self.assertRaises(ValueError):
            decode(changed_global_crc)
        self.assertEqual(chunk(changed_global_crc, 64, 64)[0], raw[256:512])

    def test_bad_offsets_frames_counts_and_requests(self):
        raw = words(range(160))
        archive = encode(raw, 64)
        first = struct.unpack_from("<I", archive, HEADER.size)[0]
        zero_offset = archive[:HEADER.size] + WORD.pack(0) + archive[HEADER.size + WORD.size:]
        shifted_offset = archive[:HEADER.size] + WORD.pack(first + 1) + archive[HEADER.size + WORD.size:]
        for damaged in (zero_offset, shifted_offset, archive[:-1], archive + b"\x00",
                        archive[:4] + b"\x07" + archive[5:],
                        archive[:5] + WORD.pack(4097) + archive[9:]):
            with self.assertRaises(ValueError):
                decode(damaged)
        for start, count in ((-1, 16), (0, 0), (159, 2), (160, 1), (False, 5), (0, True)):
            with self.assertRaises(ValueError):
                chunk(archive, start, count)
        for invalid in (b"\x03", bytes(4 * 4097)):
            with self.assertRaises(ValueError):
                encode(invalid, 64)


if __name__ == "__main__":
    unittest.main()
