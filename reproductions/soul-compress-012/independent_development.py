#!/usr/bin/env python3
"""Audit the one pinned development Voltage window and every full comparison wire."""

import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import importlib.util
import io
from itertools import islice, pairwise
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib


HERE = Path(__file__).resolve().parent
SOURCE_SHA = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
VOLTAGE_SHA = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
SOURCE_MEMBER = "household_power_consumption.txt"
ROWS = 4096
SENTINEL = -(2**31)
MASK32 = 2**32 - 1
TIMEOUT = 30
MAX_MEMORY = 64 * 1024**2
SPRINTZ_REV = "a056cdb67d049669875ab5487359aca99ae873ea"
SPRINTZ_SHA = "c17d1695b3b544660518b3162b53e1b6a47c606b7191a0a4f77ee033f2875e81"
OLD_SPRINTZ = HERE.parent / "soul-compress-002" / "paid-residual" / "receipts" / "sprintz-rosetta-functional.json"
SYNTHETIC_COMMIT = "affa498fc6c891b94ec20e00d23d765c3f36a4ad"
ARCHIVES = {"mod32_delta_zstd": "baseline-mod32_delta_zstd.bin", "sprintz_delta": "baseline-sprintz_delta.bin"}
DECIMAL = re.compile(r"([+-]?)([0-9]+)(?:\.([0-9]+))?")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PSD = load("compress012_development_independent_psd", HERE / "independent.py")
require = PSD.require
sha = PSD.sha


def millivolts(token):
    if token in ("", "?"):
        return SENTINEL
    matched = DECIMAL.fullmatch(token)
    require(matched is not None, "unexpected nondecimal Voltage token")
    sign, whole, fraction = matched.groups()
    fraction = fraction or ""
    require(not fraction[3:].strip("0"), "Voltage not exactly expressible in millivolts")
    amount = (int(whole) * 1000 + int((fraction[:3] + "000")[:3])) * (-1 if sign == "-" else 1)
    require(SENTINEL < amount < 2**31, "Voltage token out of signed i32 bounds or collides with missing sentinel")
    return amount


def first_voltage(text, count):
    reader = csv.reader(text, delimiter=";")
    header = next(reader)
    require(all(header.count(name) == 1 for name in ("Date", "Time", "Voltage")), "expected unique membership and Voltage columns")
    date, minute, voltage = (header.index(key) for key in ("Date", "Time", "Voltage"))
    values = []
    first = previous = None
    gaps = 0
    for fields in islice(reader, count):
        require(len(fields) == len(header), "development row field count differs from original header")
        timestamp = datetime.strptime(f"{fields[date]} {fields[minute]}", "%d/%m/%Y %H:%M:%S")
        require(timestamp.second == 0 and (previous is None or timestamp > previous),
                "development chronology is not strictly increasing on the minute grid")
        if previous is not None and timestamp != previous + timedelta(minutes=1):
            gaps += 1
        first = timestamp if first is None else first
        previous = timestamp
        values.append(millivolts(fields[voltage]))
    require(len(values) == count, "bounded production prefix incomplete")
    return tuple(values), {"rows": count, "source_row_start_one_based": 1, "source_row_end_inclusive": count,
                           "source_order_unchanged": True, "first_timestamp": first.isoformat(),
                           "last_timestamp": previous.isoformat(), "nonunit_minute_gaps": gaps,
                           "missing_voltage": sum(value == SENTINEL for value in values)}


def extract(zip_path):
    with zip_path.open("rb") as stream:
        def identity():
            status = os.fstat(stream.fileno())
            return (status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns)

        before = identity()
        require(hashlib.file_digest(stream, "sha256").hexdigest() == SOURCE_SHA, "source ZIP digest differs")
        stream.seek(0)
        with zipfile.ZipFile(stream) as zip_file:
            require(zip_file.namelist().count(SOURCE_MEMBER) == 1, "unexpected source ZIP membership")
            with zip_file.open(SOURCE_MEMBER) as raw:
                values, membership = first_voltage(io.TextIOWrapper(raw, encoding="ascii", newline=""), ROWS)
        require(identity() == before, "source ZIP changed during the bounded audit")
    require(sha(PSD.sample_bytes(values)) == VOLTAGE_SHA, "typed development Voltage digest differs")
    return values, membership


def read_bytes(stream, size):
    data = stream.read(size)
    require(len(data) == size, "truncated conventional codec frame")
    return data


def unsigned_u32s(data):
    return (word for word, in struct.iter_unpack("<I", data))


def modular_differences(raw):
    return b"".join(((now - before) & MASK32).to_bytes(4, "little") for before, now in pairwise((0, *unsigned_u32s(raw))))


def modular_rebuild(residuals):
    current = 0
    raw = bytearray()
    for delta in unsigned_u32s(residuals):
        current = (current + delta) & MASK32
        raw.extend(current.to_bytes(4, "little"))
    return bytes(raw)


def conventional_result(data, raw, native_extent):
    return {"archive_sha256": sha(data), "input_bytes": len(raw), "input_sha256": sha(raw), "exact": True,
            "normalized_bytes": len(data), "native_bytes": native_extent, "wire_bytes": len(data) - 4}


def checked_cli_frame(data, cli):
    with tempfile.TemporaryFile() as stream:
        stream.write(data)
        stream.seek(0)
        return subprocess.run([cli, "-3", "-T1", "--check", "-q", "-c"], stdin=stream,
                              capture_output=True, check=True, timeout=TIMEOUT).stdout


def modular_baseline(archive, raw, cli):
    require(len(archive) > 12 and archive[:4] == b"DLZ1", "unexpected modular delta archive header")
    frame = archive[4:-4]
    require(frame[:4] == PSD.ENTROPY.ZSTD_MAGIC and frame[4] & 7 == 4,
            "modular delta frame is missing its pinned Zstandard checksum or has a dictionary")
    residuals = PSD.ENTROPY._inflate(frame, len(raw))
    restored = modular_rebuild(residuals)
    require(restored == raw and int.from_bytes(archive[-4:], "little") == zlib.crc32(restored),
            "modular delta exact output or source CRC differs")
    require(residuals == modular_differences(raw), "modular first-difference encoding differs")
    expected = checked_cli_frame(residuals, cli)
    require(expected == frame, "pinned modular delta compression did not reproduce the exact frame")
    return conventional_result(archive, raw, len(frame))


def sprintz_wire_geometry(native, sample_count):
    stream = io.BytesIO(native)
    group_count, tail_count, column_count = struct.unpack("<IHH", read_bytes(stream, 8))
    require(column_count == 2 and 0 <= group_count <= sample_count // 8 + 1 and 0 <= tail_count <= 2 * sample_count,
            "Sprintz native metadata exceeds its two-lane bounds")
    row_count = 0
    for _ in range(group_count):
        for widths in read_bytes(stream, 2):
            if widths:
                one = widths % 16
                two = widths // 16
                read_bytes(stream, sum(16 if width == 15 else width for width in (one, two)))
                row_count += 8
            else:
                count = read_bytes(stream, 1)[0]
                if count >= 128:
                    higher = read_bytes(stream, 1)[0]
                    require(higher > 0, "noncanonical two-byte Sprintz run length")
                    count = count % 128 + 128 * higher
                row_count += 8 * count
            require(2 * row_count + tail_count <= 2 * sample_count, "Sprintz frame reconstructs beyond source length")
    require(2 * row_count + tail_count == 2 * sample_count, "Sprintz frame reconstructs a different source count")
    read_bytes(stream, 2 * tail_count)
    return stream.tell()


def sprintz_baseline(archive, raw, bridge):
    require(16 <= len(archive) <= 4 * len(raw) + 264 and archive[:4] == b"SD16", "unexpected Sprintz delta envelope")
    native = archive[4:-4]
    require(sprintz_wire_geometry(native, len(raw) // 4) == len(native), "trailing native Sprintz bytes")
    raw_result = subprocess.run([bridge, "decode", "delta"], input=native,
                                capture_output=True, check=True, timeout=TIMEOUT).stdout
    require(raw_result == raw and int.from_bytes(archive[-4:], "little") == zlib.crc32(raw_result),
            "Sprintz framing, exact decoding or CRC differs")
    repacked = subprocess.run([bridge, "encode", "delta"], input=raw,
                              capture_output=True, check=True, timeout=TIMEOUT).stdout
    extent = sprintz_wire_geometry(repacked, len(raw) // 4)
    require(len(repacked) - extent in (0, 1) and repacked[:extent] == native, "exact normalized Sprintz frame differs")
    return conventional_result(archive, raw, len(native))


def sprintz_bridge_archive(bridge, raw):
    staged = subprocess.run([bridge, "encode", "delta"], input=raw, capture_output=True, check=True, timeout=TIMEOUT).stdout
    end = sprintz_wire_geometry(staged, len(raw) // 4)
    require(len(staged) - end in (0, 1), "Sprintz padded length differs from native frame extent")
    return b"SD16" + staged[:end] + struct.pack("<I", zlib.crc32(raw))


def sprintz_toy_data():
    pattern = (0, 1, -1, SENTINEL, 2**31 - 1, -65536, 65535, 65536, -32768, 32767)
    yield "bit_boundaries", PSD.sample_bytes(pattern[i % len(pattern)] for i in range(ROWS))
    yield "partial_tail", PSD.sample_bytes(pattern[i % len(pattern)] for i in range(137))
    yield "missing_sentinel", PSD.sample_bytes((SENTINEL,) * 129)
    yield "negative_ramp", PSD.sample_bytes(range(-129, -32))
    for length in (0, 1, 15, 16, 17, 63, 64, 65, 127, 128, 129):
        yield f"zero_{length}", bytes(4 * length)


def checked_dependencies(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected full signed development revision")
    for path in (HERE / "DEVELOPMENT-PROTOCOL.md", HERE / "independent_development.py", HERE / "independent.py",
                 PSD.REFERENCE, OLD_SPRINTZ):
        name = path.relative_to(HERE.parent.parent)
        chosen = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=HERE)
        require(chosen == path.read_bytes(), f"{name} is not the signed development version")
    primary = load("compress012_development_primary", HERE / "development.py")
    digest = sha((HERE / "DEVELOPMENT-PROTOCOL.md").read_bytes())
    require(primary.assert_frozen(revision) == digest and primary.SYNTHETIC_REVISION == SYNTHETIC_COMMIT,
            "development evaluator or original synthetic pin differs")
    return digest


def assert_bridge(path):
    path = path.resolve(strict=True)
    require(sha(path.read_bytes()) == SPRINTZ_SHA, "Sprintz bridge binary does not match preset archived translated identity")
    return path


def qualify_independently(bridge):
    published = json.loads(OLD_SPRINTZ.read_bytes())
    require(published["build"]["binary_sha256"] == SPRINTZ_SHA and published["build"]["commit"] == SPRINTZ_REV,
            "published Sprintz control identity differs from frozen bridge")
    linked = subprocess.check_output(["otool", "-L", bridge], text=True, timeout=TIMEOUT).splitlines()[1:]
    dependencies = [entry.strip().split(maxsplit=1)[0] for entry in linked]
    require(dependencies == ["/usr/lib/libc++.1.dylib", "/usr/lib/libSystem.B.dylib"], "pinned bridge links unexpected dependencies")
    audited = {}
    for name, raw in sprintz_toy_data():
        archive = sprintz_bridge_archive(bridge, raw)
        facts = sprintz_baseline(archive, raw, bridge)
        old = published["controls"][name]["delta"]
        require(all(old[key] == value for key, value in facts.items()), f"historical Sprintz Delta control {name} differs")
        audited[name] = facts
    require(len(audited) == 15 and set(audited) == set(published["controls"]), "published Sprintz Delta control scope differs")
    return {"exact_controls": len(audited), "binary_sha256": SPRINTZ_SHA, "upstream_commit": SPRINTZ_REV,
            "timing_qualified": False, "dependencies": dependencies, "controls": audited}


class PaidArchiveView:
    """The frozen PSD1 auditor sees only PSD1 files in the shared scratch folder."""

    def __init__(self, directory):
        self.directory = directory

    def __truediv__(self, filename):
        return self.directory / filename

    def iterdir(self):
        return (path for path in self.directory.iterdir() if path.suffix == ".psd1")


def data_comparisons(audit, baselines):
    choices = audit["arms"]
    costs = {method: row["complete_bytes"] for method, row in choices.items() if row.get("exact_standalone")}
    whole_stream = {method: costs[method] for method in ("delta_zstd", "raw_zstd", "raw_literal")}
    whole_stream.update({name: result["normalized_bytes"] for name, result in baselines.items()})
    smallest = min(whole_stream, key=lambda name: (whole_stream[name], name))
    contrasts = {"conditional16_minus_order0_16": costs["conditional16"] - costs["order0_16"],
                 "conditional64_minus_order0_64": costs["conditional64"] - costs["order0_64"]}
    by_arm = {arm: {"minus_acquisition_off_bytes": costs[arm] - costs["fixed_split"],
                    "minus_exhaustive_bytes": costs[arm] - costs["exhaustive"],
                    "minus_strongest_whole_stream_bytes": costs[arm] - whole_stream[smallest]}
              for arm in PSD.SEARCH}
    return {"complete_archive_bytes": {**costs, **{name: result["normalized_bytes"] for name, result in baselines.items()}},
            "strongest_whole_stream_comparator": smallest, "strongest_whole_stream_complete_bytes": whole_stream[smallest],
            "ordering_only_signed_byte_differences": contrasts, "per_search_arm_signed_byte_differences": by_arm,
            "engine_specific_byte_difference": None}


def qualification_shape(primary, qualified):
    require(primary["status"] == "qualified" and primary["exact"] and primary["byte_only"] and primary["translated"]
            and primary["codec_architecture"] == "x86_64" and primary["source_revision"] == qualified["upstream_commit"]
            and primary["binary_sha256"] == qualified["binary_sha256"] and primary["dependencies"] == qualified["dependencies"],
            "primary archived Sprintz qualification identity differs")
    require(set(primary["controls"]) == set(qualified["controls"]) and all(
        all(primary["controls"][name][field] == value for field, value in ledger.items())
        for name, ledger in qualified["controls"].items()), "published Sprintz qualification controls differ from independent replay")


def extra_archives(path, info, raw, bridge, cli):
    require(set(info) == set(ARCHIVES), "primary conventional comparator coverage differs from preregistration")
    checked = {}
    for name, filename in ARCHIVES.items():
        native = (path / filename).read_bytes()
        require(0 < len(native) <= 64 * 1024, f"{name} archive exceeds the complete-wire bound")
        if name == "mod32_delta_zstd":
            facts = modular_baseline(native, raw, cli)
            ledger = {"tag_bytes": 4, "zstd_frame_bytes": len(native) - 8, "checksum_bytes": 4}
        else:
            facts = sprintz_baseline(native, raw, bridge)
            ledger = {"tag_bytes": 4, "native_metadata_bytes": 8, "native_payload_bytes": len(native) - 16, "checksum_bytes": 4}
        reported = info[name]
        require(reported["status"] == "qualified" and all(reported[key] == value for key, value in facts.items())
                and reported["accounting"] == ledger and sum(ledger.values()) == len(native),
                f"{name} complete tag, framing, native and source-integrity accounting differs")
        checked[name] = {**facts, "accounting": ledger}
    return checked


def self_test(cli, bridge=None):
    source = io.StringIO("Date;Time;Voltage;Other\n2/3/2001;07:00:00;234.123;ignore\n2/3/2001;07:01:00;?;ignore\n"
                         "2/3/2001;07:02:00;-0.001;ignore\n2/3/2001;07:03:00;broken;ignored\n")
    values, span = first_voltage(source, 3)
    require(values == (234123, SENTINEL, -1) and span["missing_voltage"] == 1
            and span["first_timestamp"] == "2001-03-02T07:00:00" and span["last_timestamp"] == "2001-03-02T07:02:00"
            and source.readline().startswith("2/3/2001;07:03:00;"), "registered order and bounded row parsing differ")
    backwards = io.StringIO("Date;Time;Voltage\n2/3/2001;07:01:00;1\n2/3/2001;07:00:00;2\n")
    PSD.negative(lambda: first_voltage(backwards, 2), "chronology")
    require(millivolts("3.100000") == 3100 and millivolts("+2147483.647") == 2**31 - 1, "exact marginal millivolt conversion differs")
    PSD.negative(lambda: millivolts("4.1001"), "not exactly expressible")
    PSD.negative(lambda: millivolts("-2147483.648"), "collides")
    PSD.negative(lambda: millivolts("1e900"), "nondecimal")
    extremes = PSD.sample_bytes((0, SENTINEL, 2**31 - 1, -1, 1, 123456, -234))
    frame = checked_cli_frame(modular_differences(extremes), cli)
    archive = b"DLZ1" + frame + struct.pack("<I", zlib.crc32(extremes))
    require(modular_baseline(archive, extremes, cli)["exact"], "independent modular-wrap archive did not restore")
    PSD.negative(lambda: modular_baseline(archive[:-1] + bytes([archive[-1] ^ 1]), extremes, cli), "source CRC")
    findings = {"integer_source_parser_and_row_bound": True, "modular_i32_overflow_and_crc": True, "psd1": PSD.self_test()}
    if bridge:
        normalized = sprintz_bridge_archive(bridge, extremes)
        require(sprintz_baseline(normalized, extremes, bridge)["exact"], "independent Sprintz extreme i32 test failed")
        PSD.negative(lambda: sprintz_baseline(normalized[:-1] + bytes([normalized[-1] ^ 1]), extremes, bridge), "CRC differs")
        findings["pinned_sprintz_exact_i32_and_crc"] = True
    return findings


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--self-test", action="store_true")
    cli.add_argument("--source", type=Path)
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--primary", type=Path)
    cli.add_argument("--sprintz-binary", type=Path)
    cli.add_argument("--frozen-commit")
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    zstd = shutil.which("zstd")
    if args.self_test:
        require(zstd is not None, "pinned Zstandard CLI not installed")
        bridge = assert_bridge(args.sprintz_binary) if args.sprintz_binary else None
        print(json.dumps(self_test(zstd, bridge), indent=2))
        return
    if not all((args.source, args.scratch, args.primary, args.sprintz_binary, args.frozen_commit, args.receipt)):
        cli.error("verification requires registered ZIP, scratch arms, Sprintz bridge, exact freeze and both receipts")
    output = {"frozen_commit": args.frozen_commit, "synthetic_freeze_commit": SYNTHETIC_COMMIT,
              "development_scope": "first-4096-voltage-rows", "held_out_scored": False, "engine_execution": False,
              "failures": []}
    phase = "preflight"
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "independent development evaluator requires CPython 3.11.13")
        output["protocol_sha256"] = checked_dependencies(args.frozen_commit)
        require(zstd is not None, "pinned Zstandard CLI not installed")
        version = subprocess.check_output([zstd, "--version"], text=True, timeout=TIMEOUT).strip()
        require(re.search(r"(?<![\d.])1\.5\.7(?![\d.])", version) is not None, "unexpected Zstandard CLI version")
        bridge = assert_bridge(args.sprintz_binary)
        output["toy_controls"] = self_test(zstd, bridge)
        qualification = qualify_independently(bridge)
        output["independent_sprintz_qualification"] = qualification
        receipt_raw = args.primary.read_bytes()
        primary = json.loads(receipt_raw)
        output["primary_receipt_sha256"] = sha(receipt_raw)
        output["primary_failures"] = primary["failures"]
        require(primary["frozen_commit"] == args.frozen_commit and primary["protocol_sha256"] == output["protocol_sha256"]
                and primary["synthetic_freeze_commit"] == SYNTHETIC_COMMIT and not primary["synthetic_only"]
                and not primary["engine_execution"] and not primary["held_out_scored"]
                and primary["development_scope"] == "first-4096-voltage-rows" and primary["source_member"] == SOURCE_MEMBER
                and primary["source_zip_sha256"] == SOURCE_SHA and primary["input_sha256"] == VOLTAGE_SHA
                and primary["source_rows"] == ROWS and primary["input_bytes"] == 4 * ROWS
                and primary["python"] == "3.11.13" and primary["zstandard"] == "1.5.7"
                and 0 < primary["peak_rss_bytes"] <= MAX_MEMORY and 0 < primary["elapsed_ns"] <= TIMEOUT * 10**9
                and min(primary[key] for key in ("grammar_prepare_ns", "projection_ns")) >= 0,
                "primary freeze, scope, identity, runtime or resource bounds differ")
        qualification_shape(primary["sprintz_preflight"], qualification)
        require(set(primary["members"]) == {"voltage"} and not primary["failures"], "registered member absent or primary failed")
        phase = "bounded development replay"
        words, membership = extract(args.source)
        raw = PSD.sample_bytes(words)
        require(membership["missing_voltage"] == primary["missing_voltage"], "missing-Voltage count mismatch")
        output["source_zip_sha256"] = SOURCE_SHA
        output["input_sha256"] = sha(raw)
        output["source_membership"] = membership
        require(set(path.name for path in args.scratch.iterdir()) == {"voltage"}, "unregistered scratch member")
        directory = args.scratch / "voltage"
        audit = PSD.member(PaidArchiveView(directory), words, primary["members"]["voltage"])
        require(set(p.name for p in directory.iterdir()) == set(ARCHIVES.values()) | {
            f"{method}.psd1" for method, known in audit["arms"].items() if known.get("exact_standalone")},
            "scratch contains an unexpected or missing archived representation")
        baselines = extra_archives(directory, primary["extra_baselines"], raw, bridge, zstd)
        for arm in audit["arms"].values():
            arm.pop("matches_planted_canonical_partition", None)
        audit.pop("planted_rule_history_coverage", None)
        output["voltage"] = audit
        output["conventional_baselines"] = baselines
        output["comparisons"] = data_comparisons(audit, baselines)
    except (OSError, ValueError, TypeError, KeyError, struct.error, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        output["failures"].append({"phase": phase, "reason": str(error)})
    output["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if output["peak_rss_bytes"] > MAX_MEMORY:
        output["failures"].append({"phase": "resource guard", "reason": "independent process exceeded 64 MiB"})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(output, indent=2) + "\n")
    print(f"independent development Voltage verified={bool(output.get('voltage'))}, failures={len(output['failures'])}")
    if output["failures"] or output.get("primary_failures"):
        sys.exit(1)


if __name__ == "__main__":
    main()
