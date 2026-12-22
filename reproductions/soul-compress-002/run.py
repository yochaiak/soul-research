#!/usr/bin/env python3
"""Run the frozen COMPRESS-002 external-data development trial."""
import argparse
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import io
from itertools import islice
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
from time import perf_counter
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE_SHA256 = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
EPOCH = datetime(1970, 1, 1)
MISSING = -(1 << 31)
SAMPLES = 4096
MASK32 = (1 << 32) - 1
MASK64 = (1 << 64) - 1


def digest(data):
    return hashlib.sha256(data).hexdigest()


def extract(source):
    with zipfile.ZipFile(source) as upstream:
        with upstream.open("household_power_consumption.txt") as stream:
            rows = csv.DictReader(io.TextIOWrapper(stream, encoding="ascii"), delimiter=";")
            voltage = []
            clock = []
            for row in islice(rows, SAMPLES):
                token = row["Voltage"]
                if token in {"", "?"}:
                    voltage.append(MISSING)
                else:
                    millivolts = Decimal(token) * 1000
                    if millivolts != millivolts.to_integral_value() or not MISSING < millivolts <= (1 << 31) - 1:
                        raise ValueError(f"unrepresentable voltage: {token}")
                    voltage.append(int(millivolts))
                timestamp = datetime.strptime(f"{row['Date']} {row['Time']}", "%d/%m/%Y %H:%M:%S")
                offset = timestamp - EPOCH
                seconds = offset.days * 86400 + offset.seconds
                if seconds % 60:
                    raise ValueError("timestamp lies off the typed minute grid")
                clock.append(seconds // 60)
    if len(voltage) != SAMPLES:
        raise ValueError("incomplete development data")
    altered = voltage.copy()
    for index in (31, 95, 159):
        if altered[index] == MISSING:
            raise ValueError("preregistered alteration hits a missing sample")
        altered[index] += 1
    return {
        "voltage": struct.pack(f"<{SAMPLES}i", *voltage),
        "clock": struct.pack(f"<{SAMPLES}i", *clock),
        "altered_voltage": struct.pack(f"<{SAMPLES}i", *altered),
        "pseudorandom": struct.pack(f"<{SAMPLES}I", *pseudorandom()),
    }, voltage.count(MISSING)


def pseudorandom():
    state = 0xDD1930D396B4E2A1
    for _ in range(SAMPLES):
        state = (state + 0x9E3779B97F4A7C15) & MASK64
        first = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        second = ((first ^ (first >> 27)) * 0x94D049BB133111EB) & MASK64
        yield (second ^ (second >> 31)) & MASK32


def independent_decode(archive):
    magic, count = struct.unpack_from("<4sI", archive)
    if magic != b"SCL1" or count > SAMPLES:
        raise ValueError("bad trial frame")
    restored = bytearray()
    offset = 8
    modes = Counter()
    for start in range(0, count, 64):
        length = min(64, count - start)
        mode = archive[offset]
        offset += 1
        modes[mode] += 1
        if mode == 0:
            size = length * 4
            restored.extend(archive[offset:offset + size])
            offset += size
        elif mode in (1, 2):
            value, first = struct.unpack_from("<qq", archive, offset)
            offset += 16
            second = struct.unpack_from("<q", archive, offset)[0] if mode == 2 else 0
            offset += 8 if mode == 2 else 0
            for _ in range(length):
                restored.extend(struct.pack("<i", value))
                value += first
                first += second
        else:
            raise ValueError("bad trial block mode")
    if offset != len(archive) or len(restored) != 4 * count:
        raise ValueError("bad trial frame length")
    count_modes = {name: modes[i] for i, name in enumerate(("literal", "affine", "quadratic"))}
    return bytes(restored), count_modes


def run(command, data=None):
    start = perf_counter()
    output = subprocess.run(command, input=data, stdout=subprocess.PIPE, cwd=HERE, check=True, timeout=30).stdout
    return output, round(perf_counter() - start, 6)


def delta(data, inverse=False):
    previous = 0
    output = bytearray()
    for (value,) in struct.iter_unpack("<I", data):
        if inverse:
            previous = (value + previous) & MASK32
            output.extend(struct.pack("<I", previous))
        else:
            output.extend(struct.pack("<I", (value - previous) & MASK32))
            previous = value
    return bytes(output)


def baseline(data, differenced):
    transformed = delta(data) if differenced else data
    compressed, seconds = run(["zstd", "-3", "-T1", "-q", "-c"], transformed)
    # The outer marker defines the inverse transform and is counted in full.
    archive = b"DLZ1" + compressed if differenced else compressed
    payload = archive[4:] if differenced else archive
    restored, decode_time = run(["zstd", "-d", "-q", "-c"], payload)
    if differenced:
        restored = delta(restored, inverse=True)
    if restored != data:
        raise ValueError("Zstandard comparator reconstruction differs")
    return {
        "archive_bytes": len(archive),
        "archive_sha256": digest(archive),
        "codec_process_seconds": seconds,
        "decode_process_seconds": decode_time,
        "byte_exact": True,
    }


def score(source):
    frozen = (HERE / "protocol.sha256").read_text().split()[0]
    if digest((HERE / "PROTOCOL.md").read_bytes()) != frozen:
        raise ValueError("protocol digest changed")
    source_hasher = hashlib.sha256()
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            source_hasher.update(block)
    source_digest = source_hasher.hexdigest()
    if source_digest != SOURCE_SHA256:
        raise ValueError("upstream source digest differs from the recorded trial version")
    samples, missing = extract(source)
    run(["cargo", "build", "--release", "--locked"])
    suffix = ".exe" if platform.system() == "Windows" else ""
    executable = HERE / "target" / "release" / f"compress-002{suffix}"
    version = run(["zstd", "--version"])[0].decode().strip() if shutil.which("zstd") else None

    results = {}
    for name, data in samples.items():
        tested = {"raw": {"archive_bytes": len(data), "byte_exact": True}}
        reference = None
        counts = None
        for method in ("engine", "conventional"):
            archive, encode_time = run([executable, method], data)
            output, decode_time = run([executable, "decode"], archive)
            independent, counts = independent_decode(archive)
            if data != output or data != independent:
                raise ValueError(f"decode mismatch for {name}/{method}")
            if reference is not None and reference != archive:
                raise ValueError(f"exact classifiers disagree for {name}")
            reference = archive
            tested[method] = {
                "archive_bytes": len(archive),
                "archive_sha256": digest(archive),
                "codec_process_seconds": encode_time,
                "decode_process_seconds": decode_time,
                "byte_exact": True,
            }
        if version:
            tested["zstd"] = baseline(data, differenced=False)
            tested["delta_zstd"] = baseline(data, differenced=True)
        comparator = min((k for k in tested if k != "engine"), key=lambda k: tested[k]["archive_bytes"])
        results[name] = {
            "input_bytes": len(data),
            "input_sha256": digest(data),
            "mode_counts": counts,
            "best_comparator": comparator,
            "engine_savings": round(1 - tested["engine"]["archive_bytes"] / len(data), 9),
            "engine_advantage": round(1 - tested["engine"]["archive_bytes"] / tested[comparator]["archive_bytes"], 9),
            "methods": tested,
        }
    return {
        "protocol_sha256": frozen,
        "source_zip_sha256": source_digest,
        "voltage_missing": missing,
        "system": platform.system(),
        "machine": platform.machine(),
        "rustc": run(["rustc", "--version"])[0].decode().strip(),
        "zstd": version,
        "timing_scope": "Single subprocess, including startup and pipe I/O. Excludes Python delta transform and input construction.",
        "held_data_scored": False,
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="upstream household-power dataset ZIP")
    args = parser.parse_args()
    print(json.dumps(score(args.source.resolve()), indent=2))


if __name__ == "__main__":
    main()
