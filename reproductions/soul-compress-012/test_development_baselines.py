"""Synthetic controls for complete DLZ1 and optional specialist receipts."""

from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

import development_baselines as baselines
import wire


class DevelopmentBaselineTests(unittest.TestCase):
    def test_wrap_and_checked_historical_cli_frame(self):
        lo, hi = -(1 << 31), (1 << 31) - 1
        raw = struct.pack("<5i", lo, hi, -1, 0, lo)
        expected = struct.pack("<5I", 0x80000000, 0xFFFFFFFF, 0x80000000, 1, 0x80000000)
        archive = baselines.encode_mod32_delta_zstd(raw)
        self.assertEqual(archive[:4], b"DLZ1")
        self.assertEqual(archive[-4:], struct.pack("<I", zlib.crc32(raw)))
        self.assertEqual(archive[8] & 7, 4)
        copied = subprocess.run(["zstd", "-q", "-d", "-c"], input=archive[4:-4], capture_output=True,
                                check=True, timeout=30).stdout
        self.assertEqual(copied, expected)
        reference = subprocess.run(["zstd", "-3", "-T1", "--check", "-q", "-c"], input=expected,
                                   capture_output=True, check=True, timeout=30).stdout
        self.assertEqual(archive[4:-4], reference)
        self.assertEqual(baselines.decode_mod32_delta_zstd(archive), raw)
        self.assertEqual(baselines.decode_mod32_delta_zstd(archive, 5), raw)

    def test_extent_and_integrity_failures(self):
        raw = struct.pack("<2i", -1, 34)
        archive = baselines.encode_mod32_delta_zstd(raw)
        with self.assertRaisesRegex(ValueError, "word count"):
            baselines.decode_mod32_delta_zstd(archive, 3)
        with self.assertRaisesRegex(ValueError, "source CRC"):
            changed_crc = archive[:-1] + bytes([archive[-1] ^ 1])
            baselines.decode_mod32_delta_zstd(changed_crc)
        with self.assertRaisesRegex(ValueError, "trailing bytes"):
            baselines.decode_mod32_delta_zstd(archive[:-4] + archive[4:])
        with self.assertRaisesRegex(ValueError, "checked regular"):
            frame_without_check = wire.compress_frame(b"zero")
            baselines.decode_mod32_delta_zstd(b"DLZ1" + frame_without_check + archive[-4:])
        with self.assertRaisesRegex(ValueError, "invalid DLZ1"):
            baselines.decode_mod32_delta_zstd(b"SD16" + archive[4:])
        for invalid_source in (b"abc", bytes(baselines.MAX_RAW + 4)):
            with self.assertRaisesRegex(ValueError, "complete little-endian"):
                baselines.encode_mod32_delta_zstd(invalid_source)

    def test_maximum_empty_and_complete_byte_receipts(self):
        raw = struct.pack("<4i", 23, -2, 0, -1) * 1_024
        restored_empty = baselines.decode_mod32_delta_zstd(baselines.encode_mod32_delta_zstd(b""), 0)
        self.assertEqual(restored_empty, b"")
        with tempfile.TemporaryDirectory() as scratch:
            receipts, archives = baselines.measure(raw, Path(scratch), None)
        delta = receipts["mod32_delta_zstd"]
        archive = archives["mod32_delta_zstd"]
        self.assertEqual(delta["status"], "qualified")
        self.assertTrue(delta["exact"])
        self.assertEqual(delta["archive_sha256"], baselines.sprintz.sha256(archive))
        self.assertEqual(delta["normalized_bytes"], len(archive))
        self.assertEqual(delta["native_bytes"], len(archive) - 8)
        self.assertEqual(delta["wire_bytes"], len(archive) - 4)
        self.assertEqual(sum(delta["accounting"].values()), len(archive))
        self.assertEqual(baselines.decode_mod32_delta_zstd(archive), raw)
        self.assertEqual(receipts["sprintz_delta"]["status"], "unavailable")
        self.assertNotIn("sprintz_delta", archives)

    def test_unpinned_sprintz_bridge_qualification_stops(self):
        with tempfile.TemporaryDirectory() as scratch:
            binary = Path(scratch) / "bridge"
            binary.write_bytes(b"different bridge")
            result = baselines.qualify_sprintz(binary)
            self.assertEqual(result["controls"], {})
            self.assertEqual(result["status"], "failed")
            self.assertIn("SHA-256 differs", result["failure"])
        self.assertEqual(baselines.qualify_sprintz(None)["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
