#!/usr/bin/env python3
"""Produce the UCI #447 sealed observation and reference envelopes offline."""
import argparse
import hashlib
import json
import os
import resource
import sys
import time
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

CYCLE_COUNT = 2205
SAMPLES_PER_CYCLE = 6000
BLOCK_WIDTH = 500
DEVELOPMENT = tuple(range(1, 257))
HELD = tuple(cycle for start in (641, 1281, 1921) for cycle in range(start, start + 64))
REGISTERED_CYCLES = frozenset(DEVELOPMENT + HELD)


@dataclass
class ReadAccount:
    uncompressed_bytes: int = 0
    rows: int = 0


def rows(archive, basename, account):
    matches = [entry for entry in archive.infolist()
               if not entry.is_dir() and PurePosixPath(entry.filename).name == basename]
    if len(matches) != 1:
        raise ValueError(f"expected one archive member named {basename}, got {len(matches)}")
    with archive.open(matches[0]) as member:
        for cycle, line in enumerate(member, 1):
            account.rows += 1
            account.uncompressed_bytes += len(line)
            if cycle in REGISTERED_CYCLES:
                yield cycle, line
    if account.rows != CYCLE_COUNT or account.uncompressed_bytes != matches[0].file_size:
        raise ValueError(f"{basename} row count or member size disagrees with the protocol")


def profile_records(archive, account):
    records = {}
    for cycle, row in rows(archive, "profile.txt", account):
        fields = list(map(int, row.split()))
        if len(fields) != 5 or fields[1] not in (73, 80, 90, 100) or fields[4] not in (0, 1):
            raise ValueError(f"invalid provider profile on registered cycle {cycle}")
        records[cycle] = (fields[4], fields[1])
    if records.keys() != REGISTERED_CYCLES:
        raise ValueError("registered cycles missing a profile")
    return records


def block_maxima(tokens):
    samples = tuple(Decimal(token.decode("ascii")) for token in tokens)
    if not all(sample.is_finite() for sample in samples):
        raise ValueError("nonfinite PS1 token in registered row")
    return [str(max(samples[start:start + BLOCK_WIDTH]))
            for start in range(0, SAMPLES_PER_CYCLE, BLOCK_WIDTH)]


def independent_row_peak(tokens):
    # Compare the original lexemes as exact rationals over the full row.
    # No use of block summaries or the tested reader's numeric conversion.
    return max(tokens, key=lambda token: Fraction(token.decode("ascii"))).decode("ascii")


def save_json(path, fields):
    text = json.dumps(fields, ensure_ascii=True, sort_keys=True, indent=2) + "\n"
    with path.open("x", encoding="ascii") as file:
        file.write(text)
    os.chmod(path, 0o600)


def check_archive_digest(path):
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("pinned_sha256")
    parser.add_argument("provider", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    digest = check_archive_digest(args.archive)
    if digest != args.pinned_sha256:
        raise ValueError("opaque archive does not match the recorded digest")

    profiles_account = ReadAccount()
    pressure_account = ReadAccount()
    observations = {}
    reference = {}
    held_set = set(HELD)
    reference_wall_seconds = 0.0
    reference_cpu_seconds = 0.0
    with ZipFile(args.archive) as archive:
        profiles = profile_records(archive, profiles_account)
        for cycle, row in rows(archive, "PS1.txt", pressure_account):
            tokens = row.split()
            if len(tokens) != SAMPLES_PER_CYCLE:
                raise ValueError(f"incorrect PS1 row width on registered cycle {cycle}")
            flag, valve = profiles[cycle]
            observations[cycle] = dict(cycle=cycle, flag=flag, blocks=block_maxima(tokens))
            if cycle in held_set:
                reference_wall_start = time.perf_counter()
                reference_cpu_start = time.process_time()
                peak = independent_row_peak(tokens)
                reference[cycle] = dict(cycle=cycle, flag=flag, peak=peak, valve=valve)
                reference_wall_seconds += time.perf_counter() - reference_wall_start
                reference_cpu_seconds += time.process_time() - reference_cpu_start
    if observations.keys() != REGISTERED_CYCLES or reference.keys() != held_set:
        raise ValueError("registered observation and reference membership disagrees")

    os_peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    save_json(args.provider, dict(
        source_sha256=digest,
        calibration=[observations[cycle] for cycle in DEVELOPMENT],
        held=[observations[cycle] for cycle in HELD],
        preparation=dict(
            pressure_channel="PS1",
            native_unit="bar",
            source_archive_bytes=args.archive.stat().st_size,
            source_profile_member_bytes_read=profiles_account.uncompressed_bytes,
            source_pressure_member_bytes_read=pressure_account.uncompressed_bytes,
            source_profile_rows_read=profiles_account.rows,
            source_pressure_rows_read=pressure_account.rows,
            calibration_scalar_tokens_parsed=len(DEVELOPMENT) * SAMPLES_PER_CYCLE,
            held_scalar_tokens_parsed=len(HELD) * SAMPLES_PER_CYCLE,
            independent_reference_rational_comparisons=len(HELD) * (SAMPLES_PER_CYCLE - 1),
            timed_scope="integrity read, profile and PS1 streaming, registered conversion, and full-row reference generation",
            wall_seconds=time.perf_counter() - wall_start,
            cpu_seconds=time.process_time() - cpu_start,
            independent_reference_wall_seconds=reference_wall_seconds,
            independent_reference_cpu_seconds=reference_cpu_seconds,
            custodian_peak_rss_bytes=os_peak_rss if sys.platform == "darwin" else os_peak_rss * 1024,
        ),
    ))
    save_json(args.reference, dict(source_sha256=digest, held=[reference[cycle] for cycle in HELD]))


if __name__ == "__main__":
    main()
