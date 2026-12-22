import hashlib
import io
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import development


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BoundedProjection(unittest.TestCase):
    def test_first_row_cap_and_only_selected_column_decoding(self):
        rows = (
            b"Other;Voltage;Unscored\r\n"
            b"\xff;235.780;opaque\r\n"
            b"2025-01-01;?;\xfe\r\n"
            b"discard;\xff;discard\r\n"
        )
        stream = io.BytesIO(rows)
        self.assertEqual(development.read_voltage_prefix(stream, 2), (235780, development.MISSING))
        self.assertEqual(stream.readline(), b"discard;\xff;discard\r\n")
        with self.assertRaisesRegex(ValueError, "invalid Voltage at source row 3"):
            development.read_voltage_prefix(io.BytesIO(rows), 3)

    def test_registered_cap_does_not_interpret_row_4097(self):
        stream = io.BytesIO(b"Neighbor;Voltage\n" + b"opaque;1.020\n" * 4096 + b"outside;bad\n")
        values = development.read_voltage_prefix(stream)
        self.assertEqual(len(values), 4096)
        self.assertEqual(set(values), {1020})
        self.assertEqual(stream.readline(), b"outside;bad\n")

    def test_exact_signed_decimal_and_sentinel(self):
        for token, mV in ((b"-0.001", -1), (b"-0", 0), (b"+2.5000", 2500), (b"5", 5000),
                          (b"", development.MISSING), (b"?", development.MISSING),
                          (b"2147483.647", 2147483647), (b"-2147483.647", -2147483647)):
            with self.subTest(token=token):
                self.assertEqual(development.millivolts(token), mV)
        for token in (b"-2147483.648", b"2147483.648", b"1.0001", b"NaN", b"-Infinity",
                      b"1e-999999999", b"1e999999999", b"\xff", b"invalid!"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                development.millivolts(token)

    def test_source_and_typed_hash_gate_without_reading_extra_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toy.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(development.SOURCE_MEMBER, b"Voltage;Unscored\n1.005;\x81\n-0.025;?\ninvalid-row\n")
                archive.writestr("ignored.txt", b"Voltage\nnot-data!!\n")
            source = digest(path.read_bytes())
            typed = digest(struct.pack("<ii", 1005, -25))
            self.assertEqual(development.extract_voltage(path, source_sha256=source, voltage_sha256=typed, count=2),
                             (1005, -25))
            with self.assertRaisesRegex(ValueError, "source ZIP SHA"):
                development.extract_voltage(path, source_sha256="0" * 64, voltage_sha256=typed, count=2)
            with self.assertRaisesRegex(ValueError, "typed Voltage SHA"):
                development.extract_voltage(path, source_sha256=source, voltage_sha256="0" * 64, count=2)

    def test_rejects_missing_duplicate_short_oversized_and_malformed_member_rows(self):
        for input_bytes, error in (
            (b"NotVoltage\n123\n", "missing or duplicate"),
            (b"Voltage;Voltage\n123;123\n", "missing or duplicate"),
            (b"Voltage\n", "missing or oversized"),
            (b"Voltage;Other\n123\n", "unexpected field count"),
            (b"Voltage\n" + b"1" * (development.MAX_LINE_BYTES + 1), "missing or oversized"),
            (b"Voltage\nsecret-invalid-token\n", "malformed Voltage decimal"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error) as refused:
                development.read_voltage_prefix(io.BytesIO(input_bytes), 1)
            self.assertNotIn("secret-invalid-token", str(refused.exception))

    def test_unqualified_sprintz_never_opens_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root / "unexpected-sprintz"
            bad.write_bytes(b"not the frozen binary")
            for binary in (None, bad):
                scratch = root / ("missing" if binary is None else "wrong")
                args = SimpleNamespace(source=root / "must-not-be-opened", scratch=scratch, sprintz_binary=binary)
                result = {}
                with patch.object(development, "extract_voltage", side_effect=AssertionError("premature source open")):
                    with self.assertRaisesRegex(ValueError, "Sprintz"):
                        development.run_voltage(args, result)
                self.assertEqual(result["sprintz_preflight"]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
