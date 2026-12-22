"""Synthetic controls for the independently seekable restart component."""

import io
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import restart


ENGINE = Path(__file__).resolve().parent / "engine_probe/target/release/compress008-engine-probe"
MODES = ("raw", "global", "block", "law")


class RestartControls(unittest.TestCase):
    def test_roundtrip_extent_and_ledger(self):
        for n in (0, 1, 2, 3, 4, 7, 8, 9, 63):
            words = tuple((i * 747_796_405) & restart.MAX_WORD for i in range(n))
            for mode in MODES:
                with self.subTest(n=n, mode=mode):
                    encoded, receipt = restart.encode_details(mode, words)
                    self.assertEqual(receipt["bytes"], len(encoded))
                    self.assertEqual(sum(receipt["accounting"].values()), len(encoded))
                    self.assertEqual(receipt["exception_bytes"], 0)
                    self.assertEqual(restart.restore(encoded, n, tagged=mode != "raw"), words)
                    stream = io.BytesIO(encoded + b"next")
                    self.assertEqual(restart.decode(stream.read, n, tagged=mode != "raw"), words)
                    self.assertEqual(stream.read(), b"next")

    def test_short_groups_and_maximum_attempts(self):
        self.assertEqual(restart.encode("raw", ()), b"")
        self.assertEqual(restart.encode("global", ()), b"\x10\0\0\0\0\0")
        self.assertEqual(restart.encode("block", ()), b"\x11")
        self.assertEqual(restart.encode("law", ()), b"\x12")
        for n, attempts in ((0, 0), (1, 0), (2, 0), (3, 1), (4, 2), (63, 16)):
            with self.subTest(n=n):
                self.assertEqual(restart.direct(tuple(range(n)))["attempted"], attempts)
        for n, record in ((2, b"\x12\x02\0\0"), (3, b"\x12\x03\0\0\0")):
            with self.assertRaisesRegex(ValueError, "insufficient law support"):
                restart.restore(record, n)
        with self.assertRaisesRegex(ValueError, "count over limit"):
            restart.encode("raw", [0] * 64)
        for word in (-1, restart.MAX_WORD + 1, True):
            with self.assertRaisesRegex(ValueError, "invalid restart word"):
                restart.encode("raw", [word])

    def test_affine_quadratic_and_fallback_selection(self):
        maximum = restart.MAX_WORD
        affine = tuple(100 - i * 2 for i in range(8))
        quadratic = tuple(50 - i * (i + 1) // 2 for i in range(8))
        centered = tuple(maximum - i for i in (2, 1, 2, 0, 1, 2, 0, 1))
        raw = (0, maximum) * 4
        words = affine + quadratic + centered + raw
        encoded, receipt = restart.encode_details("law", words)
        self.assertEqual(restart.restore(encoded, len(words)), words)
        self.assertEqual([group["selected"] for group in receipt["groups"]],
                         ["affine", "quadratic", "centered", "raw"])
        self.assertEqual(receipt["law_attempts"], 8)
        self.assertEqual(receipt["law_refusals"], 5)
        self.assertEqual(receipt["laws_selected"], 2)
        self.assertEqual(receipt["accounting"], {
            "mode_tag_bytes": 1, "group_tag_bytes": 4, "raw_word_bytes": 32,
            "base_bytes": 4, "width_bytes": 1, "packed_bytes": 2,
            "coefficient_bytes": 6, "exception_bytes": 0,
        })
        self.assertEqual(restart.encode("block", centered)[1:], restart.encode("law", centered)[1:])
        _, tie = restart.encode_details("block", (0, 1024))
        self.assertEqual(tie["groups"][0]["candidate_bytes"], {"raw": 9, "centered": 9})
        self.assertEqual(tie["groups"][0]["selected"], "raw")

    def test_wide_valid_intermediate_and_u32_bounds(self):
        maximum = restart.MAX_WORD
        words = (0, maximum, maximum, 0)
        signed = lambda value: restart._uleb(restart._zigzag(value))
        exact = b"\x12\x03" + signed(0) + signed(maximum) + signed(-maximum)
        self.assertEqual(restart.restore(exact, 4), words)
        out_of_range = b"\x12\x02" + signed(maximum) + signed(1)
        with self.assertRaisesRegex(ValueError, "overflows u32"):
            restart.restore(out_of_range, 3)
        oversized = b"\x12\x02" + signed(maximum + 1) + signed(0)
        with self.assertRaisesRegex(ValueError, "outside bounded"):
            restart.restore(oversized, 3)

    def test_decoder_rejects_corruption(self):
        zero = struct.pack("<I", 0)
        max_base = struct.pack("<I", restart.MAX_WORD)
        cases = (
            (b"\xff", 0, "invalid restart section tag"),
            (b"\x11\x02", 3, "invalid restart group tag"),
            (b"\x10" + zero + b"\x21", 2, "invalid centered width"),
            (b"\x10" + zero + b"\x01\x82", 2, "nonzero centered padding"),
            (b"\x10" + zero + b"\x01\x03", 2, "noncanonical centered base or width"),
            (b"\x10" + zero + b"\x02\x04", 2, "noncanonical centered base or width"),
            (b"\x10" + max_base + b"\x01\x02", 2, "centered restart overflow"),
            (b"\x10" + zero + b"\x01", 2, "truncated restart bytes"),
            (b"\x12\x02\x80\x00\x00", 3, "noncanonical model coefficient"),
            (b"\x12\x02" + b"\x80" * 5, 3, "exceeds five ULEB128 bytes"),
            (restart.encode("block", (4,)) + b"\0", 1, "trailing restart section bytes"),
        )
        for encoded, n, error in cases:
            with self.subTest(encoded=encoded, n=n):
                with self.assertRaisesRegex(ValueError, error):
                    restart.restore(encoded, n)

    def test_proposal_mismatch_keeps_independent_valid_choices(self):
        words = tuple(range(8))
        conventional = restart.direct(words)
        engine = {"attempted": 2, "refused": 2, "proposals": []}
        mock_result = {"words": len(words), "engine": engine, "conventional": conventional,
                       "engine_ns": 1, "conventional_ns": 1}
        with patch("restart.subprocess.run") as run:
            run.return_value.stdout = json.dumps(mock_result).encode()
            probe = restart.probe("test-probe", words)
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertEqual(probe["status"], "proposal_mismatch")
        self.assertFalse(probe["matched"])
        with patch("restart.direct", side_effect=AssertionError("re-fit the direct witness")):
            encoded = restart.encode("law", words, probe["engine"]["proposals"])
        self.assertEqual(encoded[1:], restart.encode("block", words)[1:])
        self.assertEqual(restart.restore(encoded, len(words)), words)
        with self.assertRaisesRegex(ValueError, "does not restore every restart word"):
            wrong = dict(conventional["proposals"][0], coefficients=[0, 2])
            restart.encode("law", words, [wrong])

    @unittest.skipUnless(ENGINE.is_file(), "build the pinned Rust release probe to run this parity control")
    def test_pinned_engine_proposals_match_direct(self):
        words = tuple(i * i for i in range(8)) + (1, 3, 5, 8, 9, 11, 13, 15) + (0, 4, 8)
        receipt = restart.probe(ENGINE, words)
        self.assertEqual(receipt["status"], "matched")
        self.assertGreater(receipt["subprocess_wall_ns"], 0)
        self.assertEqual(receipt["engine"]["attempted"], 5)
        self.assertEqual(receipt["engine"]["refused"], 3)
        self.assertEqual(restart.encode("law", words, receipt["engine"]["proposals"]),
                         restart.encode("law", words))


if __name__ == "__main__":
    unittest.main()
