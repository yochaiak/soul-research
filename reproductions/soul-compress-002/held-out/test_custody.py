"""Synthetic-only checks of the temporal custody implementation."""

import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import custody


STARTS = tuple(datetime.fromisoformat(ident) for ident in custody.PANEL_IDS)
DEVELOPMENT = datetime(2006, 12, 16, 17, 24)
DEVELOPMENT_TOKENS = ("230.000", "", "?", "219.3990")


def rows(start, values=DEVELOPMENT_TOKENS):
    for index, token in enumerate(values):
        stamp = start + timedelta(minutes=index)
        yield f"{stamp:%d/%m/%Y};{stamp:%H:%M:%S};{token}\n"


def read(lines):
    voltage = struct.pack("<4i", 230_000, custody.MISSING, custody.MISSING, 219_399)
    clock = (DEVELOPMENT - custody.EPOCH) // timedelta(minutes=1)
    clock_bytes = struct.pack("<4i", *range(clock, clock + 4))
    reader = csv.DictReader(io.StringIO("Date;Time;Voltage\n" + "".join(lines)), delimiter=";")
    panels = custody.initialize_panels()
    custody.extract(reader, panels, hashlib.sha256(voltage).hexdigest(), hashlib.sha256(clock_bytes).hexdigest())
    return {name: panel.receipt() for name, panel in panels.items()}


@patch.object(custody, "SAMPLES", 4)
class CustodyTests(unittest.TestCase):
    def test_exact_membership_digest_and_preserved_sentinels(self):
        lines = list(rows(DEVELOPMENT))
        for index, start in enumerate(STARTS):
            lines.extend(rows(start, (f"{220 + index}.001", "?", "", "-0.0000")))
        for index, receipt in enumerate(read(lines).values()):
            self.assertEqual(receipt["status"], "ready")
            self.assertEqual(receipt["input_bytes"], 16)
            self.assertEqual(receipt["missing_voltage_sentinels"], 2)
            voltage = struct.pack("<4i", (220 + index)*1000 + 1, custody.MISSING, custody.MISSING, 0)
            self.assertEqual(receipt["input_sha256"], hashlib.sha256(voltage).hexdigest())
            membership = b"".join(
                struct.pack("<Q", 5 + 4 * index + offset)
                + (STARTS[index] + timedelta(minutes=offset)).isoformat(timespec="minutes").encode("ascii")
                for offset in range(4)
            )
            self.assertEqual(receipt["membership_sha256"], hashlib.sha256(membership).hexdigest())

    def test_eof_late_duplicate_gap_and_duplicate_complete_streams(self):
        spans = [
            list(rows(start, (f"{number}.001", "?", "", "0.000")))
            for number, start in zip((219, 220, 220, 221), STARTS)
        ]
        result = read([
            *rows(DEVELOPMENT), *spans[0], *spans[1], *spans[2], *spans[3][:3],
            "15/01/2010;00:00:00;unrelated voltage intentionally invalid\n", spans[0][0],
        ])
        self.assertEqual(result[custody.PANEL_IDS[0]]["failures"]["duplicate_minutes"], 1)
        self.assertEqual(result[custody.PANEL_IDS[3]]["failures"]["missing_minutes"], 1)
        for name in custody.PANEL_IDS[1:3]:
            self.assertEqual(result[name]["failures"]["duplicate_held_voltage_stream"], 1)
        self.assertTrue(all(row["status"] == "failed" and row["input_sha256"] is None for row in result.values()))

    def test_development_duplicate_and_verification(self):
        result = read([*rows(DEVELOPMENT), *rows(STARTS[0])])
        self.assertEqual(result[custody.PANEL_IDS[0]]["failures"]["duplicate_development_voltage_stream"], 1)
        altered = list(rows(DEVELOPMENT, ("229", "", "?", "219.3990")))
        with self.assertRaisesRegex(custody.CustodyError, "^development_prefix_digest_mismatch$"):
            read(altered)

    def test_signed_millivolts_representability(self):
        self.assertEqual(custody.sample_from_token("-2147483.647"), -2147483647)
        self.assertEqual(custody.sample_from_token("2147483.647"), 2147483647)
        self.assertEqual(custody.sample_from_token("-0.0010"), -1)
        for token in ("-2147483.648", "2147483.648", "0.0071", "invalid"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                custody.sample_from_token(token)

    @patch.object(custody, "read_source")
    def test_refused_review_and_successful_preflight_open_no_source(self, source):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            arguments = (root / "absent.zip", root / "scratch", root / "receipt.json", "example")
            with patch.object(custody, "verify_receiver", return_value=(root, {})):
                with patch.object(custody, "verify_review", side_effect=custody.CustodyError("review gate")):
                    with self.assertRaisesRegex(custody.CustodyError, "^review gate$"):
                        custody.holdout(*arguments)
                with patch.object(custody, "verify_review", return_value={"protocol_sha256": "example"}):
                    custody.holdout(*arguments, preflight_only=True)
            source.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])


class ReviewGateTests(unittest.TestCase):
    def test_committed_review_binds_evaluator_and_rejects_changed_blobs(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp).resolve()
            study = repo / "study"
            here = study / "held-out"
            here.mkdir(parents=True)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
                    cwd=repo, stderr=subprocess.DEVNULL,
                ).decode().strip()

            def manifest(name, label, body):
                (here / name).write_text(f"{hashlib.sha256(body).hexdigest()}  {label}\n")

            git("init", "-q")
            protocol = b"synthetic review protocol\n"
            (study / "HELD-OUT-PROTOCOL.md").write_bytes(protocol)
            (here / "custody.py").write_text("# synthetic custodian\n")
            manifest("protocol.sha256", "../HELD-OUT-PROTOCOL.md", protocol)
            git("add", ".")
            git("commit", "-qm", "Freeze synthetic evaluator A")
            evaluator = git("rev-parse", "HEAD")
            text = f"APPROVED\nProtocol SHA-256: {hashlib.sha256(protocol).hexdigest()}\nEvaluator commit: {evaluator}\n"
            (here / "review.md").write_text(text)
            manifest("review.sha256", "review.md", text.encode())
            git("add", ".")
            git("commit", "-qm", "Independent review B")
            approval = git("rev-parse", "HEAD")
            with patch.object(custody, "HERE", here):
                self.assertEqual(custody.verify_review(approval)["evaluator_commit"], evaluator)
                (here / "custody.py").write_text("# changed outside review\n")
                with self.assertRaisesRegex(custody.CustodyError, "^reviewed_checkout_has_changes$"):
                    custody.verify_review(approval)
                git("add", ".")
                git("commit", "--amend", "--no-edit", "-q")
                with self.assertRaisesRegex(custody.CustodyError, "^approval_commit_changed_evaluator_tree$"):
                    custody.verify_review(git("rev-parse", "HEAD"))

    def test_invalid_source_receipt_writes_no_raw_panels(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            scratch, receipt = root / "scratch", root / "receipt.json"
            with (
                patch.object(custody, "verify_receiver", return_value=(root, {})),
                patch.object(custody, "verify_review", return_value={"protocol_sha256": "example"}),
                patch.object(custody, "read_source", side_effect=custody.CustodyError("source_zip_digest_mismatch")),
            ):
                custody.holdout(root / "absent.zip", scratch, receipt, "example")
            result = json.loads(receipt.read_text())
            self.assertEqual(result["source_failure"], "source_zip_digest_mismatch")
            self.assertTrue(all(row["status"] == "failed" for row in result["panels"].values()))
            self.assertEqual(list(scratch.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
