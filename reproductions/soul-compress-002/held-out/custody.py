#!/usr/bin/env python3
"""Materialize the four approved voltage panels in the hosted receiver's scratch."""

import argparse
from collections import Counter
import csv
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import zipfile


HERE = Path(__file__).resolve().parent
SOURCE_SHA256 = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
DEVELOPMENT_VOLTAGE_SHA256 = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
DEVELOPMENT_CLOCK_SHA256 = "8c855f3b0d09012c31bc9c763c399a83b71fb6582983c2bef1c246a828526f69"
SOURCE_MEMBER = "household_power_consumption.txt"
SAMPLES = 4096
PANEL_IDS = ("2009-01-15", "2009-04-15", "2009-07-15", "2009-10-15")
EPOCH = datetime(1970, 1, 1)
MISSING = -(1 << 31)
INTEGER = struct.Struct("<i")
RECEIVER = {
    "GITHUB_ACTIONS": "true",
    "RUNNER_OS": "Linux",
    "RUNNER_ARCH": "X64",
    "GITHUB_REPOSITORY": "yochaiak/soul-compress",
    "GITHUB_REF": "refs/heads/codex/research-58-held-receiver",
}
VOLTAGE = re.compile(r"([+-]?)([0-9]+)(?:\.([0-9]+))?")
CLOCK = re.compile(r"([0-9]{1,2}):([0-9]{2}):([0-9]{2})")


class CustodyError(ValueError):
    """A predefined refusal or source-validation failure."""


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.DEVNULL)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def verify_review(commit):
    if re.fullmatch("[0-9a-f]{40}", commit) is None:
        raise CustodyError("review_commit_not_full_sha")
    try:
        repo = Path(os.fsdecode(git(HERE, "rev-parse", "--show-toplevel").strip()))
        if git(repo, "rev-parse", "HEAD").decode().strip() != commit:
            raise CustodyError("checkout_does_not_match_review_commit")
        if git(repo, "status", "--porcelain", "--untracked-files=no"):
            raise CustodyError("reviewed_checkout_has_changes")

        def frozen(path):
            expected = git(repo, "show", f"{commit}:{path.relative_to(repo).as_posix()}")
            if path.read_bytes() != expected:
                raise CustodyError("reviewed_files_differ_from_checkout")
            return expected

        protocol = digest(frozen(HERE.parent / "HELD-OUT-PROTOCOL.md"))
        review_bytes = frozen(HERE / "review.md")
        review = digest(review_bytes)
        frozen(HERE / "custody.py")
        for name, target, expected_hash in (
            ("protocol.sha256", "../HELD-OUT-PROTOCOL.md", protocol),
            ("review.sha256", "review.md", review),
        ):
            fields = frozen(HERE / name).decode("ascii").strip().split()
            if len(fields) != 2 or fields[0] != expected_hash or fields[1].lstrip("*") != target:
                raise CustodyError("review_manifest_mismatch")
        lines = review_bytes.decode("utf-8").splitlines()
        if "APPROVED" not in lines or f"Protocol SHA-256: {protocol}" not in lines:
            raise CustodyError("independent_approval_missing_or_for_wrong_protocol")
        evaluators = [line.removeprefix("Evaluator commit: ")
                      for line in lines if line.startswith("Evaluator commit: ")]
        if len(evaluators) != 1 or re.fullmatch("[0-9a-f]{40}", evaluators[0]) is None:
            raise CustodyError("independent_approval_missing_evaluator_commit")
        evaluator = evaluators[0]
        if git(repo, "rev-list", "--parents", "-n", "1", commit).decode().split() != [commit, evaluator]:
            raise CustodyError("approval_is_not_child_of_reviewed_evaluator_commit")
        changes = git(repo, "diff", "--name-only", "--no-renames", "-z", evaluator, commit)
        expected_changes = {
            os.fsencode((HERE / name).relative_to(repo))
            for name in ("review.md", "review.sha256")
        }
        if set(changes.rstrip(b"\0").split(b"\0")) != expected_changes:
            raise CustodyError("approval_commit_changed_evaluator_tree")
    except (subprocess.CalledProcessError, OSError, UnicodeError):
        raise CustodyError("committed_review_unavailable") from None
    return {
        "reviewed_commit": commit, "evaluator_commit": evaluator,
        "protocol_sha256": protocol, "review_sha256": review,
    }


def verify_receiver():
    if any(os.environ.get(key) != expected for key, expected in RECEIVER.items()):
        raise CustodyError("receiver_not_authorized")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise CustodyError("native_linux_x86_64_required")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    role = os.environ.get("HELD_RECEIVER_ROLE", "")
    if (role not in {"primary", "replay"} or not run_id.isdecimal()
            or not attempt.isdecimal() or "RUNNER_TEMP" not in os.environ):
        raise CustodyError("receiver_metadata_incomplete")
    return (
        Path(os.environ["RUNNER_TEMP"]).resolve(strict=True),
        {"platform": platform.platform(), "run_id": run_id, "run_attempt": attempt, "role": role},
    )


def scratch_paths(runner_temp, source, scratch, receipt):
    paths = [path.resolve() for path in (source, scratch, receipt)]
    if any(path == runner_temp or not path.is_relative_to(runner_temp) for path in paths):
        raise CustodyError("source_scratch_and_receipt_must_be_under_runner_temp")
    source, scratch, receipt = paths
    if len(set(paths)) != len(paths) or source.is_relative_to(scratch) or receipt.is_relative_to(scratch):
        raise CustodyError("conflicting_scratch_or_receipt_path")
    if scratch.exists() or receipt.exists():
        raise CustodyError("scratch_or_receipt_already_exists")
    if not scratch.parent.is_dir() or not receipt.parent.is_dir():
        raise CustodyError("scratch_or_receipt_parent_missing")
    return source, scratch, receipt


def day_from_label(label):
    return datetime.strptime(label, "%d/%m/%Y").date()


def time_from_label(day, label):
    match = CLOCK.fullmatch(label)
    if match is None:
        raise ValueError("invalid station clock")
    return datetime(day.year, day.month, day.day, *map(int, match.groups()))


def sample_from_token(token):
    if token in ("", "?"):
        return MISSING
    match = VOLTAGE.fullmatch(token)
    if match is None:
        raise ValueError("invalid voltage token")
    sign, whole, frac = match.groups()
    frac = frac or ""
    if any(digit != "0" for digit in frac[3:]):
        raise ValueError("nonintegral millivolts")
    value = (int(whole) * 1000 + int(frac[:3].ljust(3, "0"))) * (-1 if sign == "-" else 1)
    if not MISSING < value <= (1 << 31) - 1:
        raise ValueError("voltage exceeds reserved i32 range")
    return value


@dataclass
class Panel:
    ident: str
    begin: datetime = field(init=False)
    end: datetime = field(init=False)
    raw: bytearray = field(default_factory=lambda: bytearray(SAMPLES * INTEGER.size))
    mask: bytearray = field(default_factory=lambda: bytearray(SAMPLES))
    issues: Counter = field(default_factory=Counter)
    last: int = -1
    observed: int = 0
    sentinels: int = 0
    first_row: int | None = None
    last_row: int | None = None
    membership: object = field(default_factory=hashlib.sha256)

    def __post_init__(self):
        self.begin = datetime.fromisoformat(self.ident)
        self.end = self.begin + timedelta(minutes=SAMPLES)

    def add(self, stamp, token, row_number):
        self.observed += 1
        if self.first_row is None:
            self.first_row = row_number
        self.last_row = row_number
        if stamp.second:
            self.issues["off_minute_grid"] += 1
            return
        index = (stamp - self.begin) // timedelta(minutes=1)
        if index < self.last:
            self.issues["out_of_order_minutes"] += 1
        self.last = index
        if self.mask[index]:
            self.issues["duplicate_minutes"] += 1
            return
        self.mask[index] = 1
        self.membership.update(struct.pack("<Q", row_number))
        self.membership.update(stamp.isoformat(timespec="minutes").encode("ascii"))
        try:
            sample = sample_from_token(token)
        except (ValueError, TypeError):
            self.issues["invalid_voltage"] += 1
            return
        INTEGER.pack_into(self.raw, index * INTEGER.size, sample)
        self.sentinels += sample == MISSING

    def receipt(self):
        ready = not self.issues
        return {
            "status": "ready" if ready else "failed",
            "first_minute_inclusive": self.begin.isoformat(timespec="minutes"),
            "end_minute_exclusive": self.end.isoformat(timespec="minutes"),
            "expected_minutes": SAMPLES,
            "observed_rows": self.observed,
            "distinct_minutes": sum(self.mask),
            "missing_voltage_sentinels": self.sentinels,
            "source_row_first_1_based": self.first_row,
            "source_row_last_1_based": self.last_row,
            "input_bytes": len(self.raw) if ready else None,
            "input_sha256": digest(self.raw) if ready else None,
            "membership_sha256": self.membership.hexdigest() if ready else None,
            "failures": dict(sorted(self.issues.items())),
        }


def initialize_panels():
    return {ident: Panel(ident) for ident in PANEL_IDS}


def extract(reader, panels, reference_voltage, reference_clock):
    columns = reader.fieldnames or []
    if any(columns.count(field) != 1 for field in ("Date", "Time", "Voltage")):
        raise CustodyError("source_schema_invalid")

    index_days = {}
    for panel in panels.values():
        current = panel.begin.date()
        while datetime.combine(current, datetime.min.time()) < panel.end:
            if current in index_days:
                raise CustodyError("held_windows_overlap")
            index_days[current] = panel
            current += timedelta(days=1)

    development_voltage = bytearray()
    development_clock = bytearray()
    development_first = development_last = None
    last_label = None
    cursor_day = None
    for row_number, row in enumerate(reader, start=1):
        try:
            if row["Date"] != last_label or cursor_day is None:
                last_label = row["Date"]
                cursor_day = day_from_label(last_label)
        except (TypeError, ValueError):
            raise CustodyError("source_date_invalid") from None

        panel = index_days.get(cursor_day)
        if row_number > SAMPLES and panel is None:
            continue

        try:
            stamp = time_from_label(cursor_day, row["Time"])
        except (TypeError, ValueError):
            if row_number <= SAMPLES:
                raise CustodyError("development_clock_invalid") from None
            panel.issues["invalid_time_label_on_window_day"] += 1
            continue

        if row_number <= SAMPLES:
            if stamp.second:
                raise CustodyError("development_clock_off_minute_grid")
            try:
                development_clock.extend(INTEGER.pack((stamp - EPOCH) // timedelta(minutes=1)))
                development_voltage.extend(INTEGER.pack(sample_from_token(row["Voltage"])))
            except (TypeError, ValueError, struct.error):
                raise CustodyError("development_stream_invalid") from None
            if development_first is None or stamp < development_first:
                development_first = stamp
            if development_last is None or stamp > development_last:
                development_last = stamp
            if panel is not None and panel.begin <= stamp < panel.end:
                panel.issues["development_clock_overlap"] += 1
            continue

        if panel.begin <= stamp < panel.end:
            panel.add(stamp, row["Voltage"], row_number)

    if len(development_voltage) != SAMPLES * INTEGER.size:
        raise CustodyError("development_prefix_incomplete")
    development_sha = digest(development_voltage)
    if development_sha != reference_voltage or digest(development_clock) != reference_clock:
        raise CustodyError("development_prefix_digest_mismatch")

    candidates = {}
    for panel in panels.values():
        absent = SAMPLES - sum(panel.mask)
        if absent:
            panel.issues["missing_minutes"] += absent
        if panel.begin <= development_last and development_first < panel.end:
            panel.issues["development_time_range_overlap"] += 1
        if not panel.issues:
            panel_sha = digest(panel.raw)
            if panel_sha == development_sha:
                panel.issues["duplicate_development_voltage_stream"] += 1
            candidates.setdefault(panel_sha, []).append(panel)

    for shared in candidates.values():
        if len(shared) > 1:
            for panel in shared:
                panel.issues["duplicate_held_voltage_stream"] += 1
    return {
        "rows": SAMPLES,
        "voltage_sha256": development_sha,
        "clock_sha256": reference_clock,
        "earliest_label": development_first.isoformat(timespec="minutes"),
        "latest_label": development_last.isoformat(timespec="minutes"),
    }


def read_source(source, panels):
    # Hash and open the ZIP through one descriptor, then scan the member once.
    try:
        with source.open("rb") as handle:
            hasher = hashlib.sha256()
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                hasher.update(chunk)
            if hasher.hexdigest() != SOURCE_SHA256:
                raise CustodyError("source_zip_digest_mismatch")
            handle.seek(0)
            with zipfile.ZipFile(handle) as archive:
                members = [entry for entry in archive.infolist() if entry.filename == SOURCE_MEMBER]
                if len(members) != 1:
                    raise CustodyError("source_member_missing_or_duplicated")
                with archive.open(members[0]) as member:
                    reader = csv.DictReader(io.TextIOWrapper(member, encoding="ascii", newline=""), delimiter=";")
                    return extract(reader, panels, DEVELOPMENT_VOLTAGE_SHA256, DEVELOPMENT_CLOCK_SHA256)
    except (OSError, zipfile.BadZipFile, UnicodeError, csv.Error):
        raise CustodyError("source_zip_read_or_parse_failed") from None


def holdout(source, scratch, receipt, reviewed_commit, *, preflight_only=False):
    runner_temp, receiver = verify_receiver()
    approval = verify_review(reviewed_commit)
    source, scratch, receipt = scratch_paths(runner_temp, source, scratch, receipt)
    if preflight_only:
        return

    scratch.mkdir(mode=0o700)
    panels = initialize_panels()
    source_failure = None
    development = None
    try:
        development = read_source(source, panels)
    except CustodyError as error:
        source_failure = str(error)
        for panel in panels.values():
            panel.issues["source_level_validation_failed"] += 1

    report = {
        **approval,
        "receiver": receiver,
        "source_member": SOURCE_MEMBER,
        "pinned_source_zip_sha256": SOURCE_SHA256,
        "source_failure": source_failure,
        "development_reference": development,
        "frozen_cohort_input_bytes": len(panels) * SAMPLES * INTEGER.size,
        "panels": {ident: panel.receipt() for ident, panel in panels.items()},
    }
    with receipt.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    for ident, panel in panels.items():
        if not panel.issues:
            with (scratch / f"{ident}.bin").open("xb") as handle:
                handle.write(panel.raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--reviewed-commit", required=True)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    try:
        holdout(args.source, args.scratch, args.receipt, args.reviewed_commit, preflight_only=args.preflight_only)
    except (CustodyError, OSError) as error:
        print(f"Custody gate refused the operation ({error})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
