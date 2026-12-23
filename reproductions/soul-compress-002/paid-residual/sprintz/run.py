#!/usr/bin/env python3
"""Qualify the pinned native Sprintz Delta and XFF/FIRE comparison arms."""

import argparse
import hashlib
import json
from pathlib import Path
import os
import platform
import resource
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
SPRINTZ_URL = "https://github.com/dblalock/sprintz.git"
SPRINTZ_REV = "a056cdb67d049669875ab5487359aca99ae873ea"
SOURCES = (
    "sprintz.cpp", "format.cpp", "sprintz_delta_rle.cpp", "sprintz_delta_lowdim.cpp",
    "sprintz_xff_rle.cpp", "sprintz_xff_lowdim.cpp",
)
SOURCE_FLAGS = ("-O3", "-std=c++14", "-march=haswell", "-fno-strict-aliasing")
ARMS = {"delta": b"SD16", "xff": b"SX16"}
TPR_IDS = {"delta": 5, "xff": 6}
PANEL_NAMES = ("voltage", "clock", "altered_voltage", "pseudorandom",
               "quadratic_control", "jittered_clock")
MAX_RAW = 16_384
MAX_NATIVE = 4 * MAX_RAW + 256
MAX_MEMORY = 64 * 1024 * 1024
TIMEOUT_SECONDS = 30


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def native_end(stream, sample_count):
    """Walk Sprintz's two-lane 16-bit RLE headers and count actual frame bytes."""
    if not 0 <= sample_count <= MAX_RAW // 4 or len(stream) < 8:
        raise ValueError("invalid bounded Sprintz input")
    groups, tail_words, lanes = struct.unpack_from("<IHH", stream)
    if lanes != 2 or groups > sample_count // 8 + 1 or tail_words > sample_count * 2:
        raise ValueError("invalid two-lane Sprintz metadata")
    cursor = 8
    block_rows = 0

    def take(count):
        nonlocal cursor
        if count > len(stream) - cursor:
            raise ValueError("truncated Sprintz frame")
        start = cursor
        cursor += count
        return stream[start:cursor]

    for _ in range(groups):
        for width_codes in take(2):
            low, high = width_codes & 15, width_codes >> 4
            if low or high:
                take(low + high + (low == 15) + (high == 15))
                block_rows += 8
            else:
                count = take(1)[0]
                if count & 128:
                    high_count = take(1)[0]
                    if high_count == 0:
                        raise ValueError("invalid Sprintz two-byte run")
                    count = (count & 127) | (high_count << 7)
                block_rows += 8 * count
            if block_rows * 2 + tail_words > sample_count * 2:
                raise ValueError("Sprintz frame expands beyond the expected sample count")
    if block_rows * 2 + tail_words != sample_count * 2:
        raise ValueError("Sprintz decoded word count disagrees with the input")
    take(tail_words * 2)
    return cursor


def limit_codec():
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY, MAX_MEMORY))


def bridge_call(binary, operation, arm, payload):
    child = subprocess.run([str(binary), operation, arm], input=payload,
                           capture_output=True, timeout=TIMEOUT_SECONDS,
                           preexec_fn=limit_codec)
    if child.returncode:
        detail = child.stderr.decode(errors="replace").strip()
        raise ValueError(f"Sprintz bridge {operation} {arm} returned {child.returncode}: {detail}")
    return child.stdout


def encode_archive(binary, arm, raw):
    if len(raw) > MAX_RAW or len(raw) % 4:
        raise ValueError("invalid bounded 32-bit source")
    staged = bridge_call(binary, "encode", arm, raw)
    end = native_end(staged, len(raw) // 4)
    if end not in {len(staged) - 1, len(staged)}:
        raise ValueError("Sprintz returned word count disagrees with its complete frame")
    native = staged[:end]
    wire = ARMS[arm] + native
    return wire + struct.pack("<I", zlib.crc32(raw))


def decode_archive(binary, arm, archive, sample_count):
    if len(archive) < 16 or len(archive) > MAX_NATIVE + 8 or archive[:4] != ARMS[arm]:
        raise ValueError("invalid Sprintz tagged archive")
    native = archive[4:-4]
    if native_end(native, sample_count) != len(native):
        raise ValueError("trailing Sprintz native bytes")
    restored = bridge_call(binary, "decode", arm, native)
    if len(restored) != sample_count * 4:
        raise ValueError("Sprintz bridge returned the wrong source length")
    if zlib.crc32(restored) != struct.unpack_from("<I", archive, len(archive) - 4)[0]:
        raise ValueError("Sprintz source CRC mismatch")
    return restored


def controls():
    values = [0, 1, -1, -2147483648, 2147483647, -65536, 65535, 65536, -32768, 32767]
    yield "bit_boundaries", struct.pack("<4096i", *(values[index % len(values)] for index in range(4096)))
    yield "partial_tail", struct.pack("<137i", *(values[index % len(values)] for index in range(137)))
    yield "missing_sentinel", struct.pack("<129i", *([-2147483648] * 129))
    yield "negative_ramp", struct.pack("<97i", *range(-129, -32))
    for count in (0, 1, 15, 16, 17, 63, 64, 65, 127, 128, 129):
        yield f"zero_{count}", bytes(count * 4)


def benchmark(binary, arm, raw, timed):
    archive = encode_archive(binary, arm, raw)
    if decode_archive(binary, arm, archive, len(raw) // 4) != raw:
        raise ValueError("Sprintz warm-up failed exact restoration")
    trials = []
    for _ in range(5 if timed else 2):
        start = time.perf_counter_ns()
        trial = encode_archive(binary, arm, raw)
        encoded = time.perf_counter_ns()
        restored = decode_archive(binary, arm, trial, len(raw) // 4)
        if trial != archive or restored != raw:
            raise ValueError("Sprintz repetition disagrees with its frozen archive or source")
        elapsed = time.perf_counter_ns()
        if elapsed - start > TIMEOUT_SECONDS * 1_000_000_000:
            raise TimeoutError("Sprintz repetition exceeded end-to-end budget")
        if timed:
            trials.append({
                "encode_ns": encoded - start, "decode_and_exactness_ns": elapsed - encoded,
                "total_ns": elapsed - start,
            })
    facts = {
        "exact": True,
        "input_bytes": len(raw),
        "input_sha256": sha256(raw),
        "archive_sha256": sha256(archive),
        "native_bytes": len(archive) - 8,
        "native_metadata_bytes": 8,
        "native_payload_bytes": len(archive) - 16,
        "wire_bytes": len(archive) - 4,
        "normalized_bytes": len(archive),
        "native_word_count": (len(archive) - 8) // 2,
        "extra_native_byte": bool((len(archive) - 8) % 2),
        "repetitions": 5 if timed else 2,
    }
    if timed:
        facts["timings"] = trials
        facts["timing_summary"] = {
            name: {"min_ns": min(row[name] for row in trials),
                   "median_ns": sorted(row[name] for row in trials)[2],
                   "max_ns": max(row[name] for row in trials)}
            for name in trials[0]
        }
    return facts, archive


def restore_clock(binary, clock_id, archive, count):
    if clock_id in TPR_IDS.values():
        arm = next(name for name, index in TPR_IDS.items() if index == clock_id)
        return decode_archive(binary, arm, archive, count)
    if clock_id == 7:
        magic, samples, start, stride, crc = struct.unpack("<4sIiiI", archive)
        if magic != b"TCK1" or samples != count:
            raise ValueError("invalid TCK1 clock reference")
        words = [start + stride * index for index in range(count)]
        if any(not -(1 << 31) <= sample < 1 << 31 for sample in words):
            raise ValueError("TCK1 expands beyond signed 32-bit timestamps")
        restored = struct.pack(f"<{count}i", *words)
    elif clock_id == 2:
        if len(archive) < 8 or archive[:4] != b"DLZ1":
            raise ValueError("invalid normalized DLZ1 clock reference")
        version = subprocess.check_output(["zstd", "--version"], text=True)
        if "v1.5.7" not in version:
            raise ValueError("DLZ1 clock verification requires Zstandard 1.5.7")
        residuals = subprocess.run(["zstd", "-q", "-d", "-c"], input=archive[4:-4],
                                  capture_output=True, timeout=TIMEOUT_SECONDS,
                                  check=True, preexec_fn=limit_codec).stdout
        if len(residuals) != count * 4:
            raise ValueError("DLZ1 clock expands to the wrong length")
        previous = 0
        words = []
        for (residual,) in struct.iter_unpack("<I", residuals):
            previous = (previous + residual) & 0xFFFFFFFF
            words.append(previous)
        restored = struct.pack(f"<{count}I", *words)
        crc = struct.unpack_from("<I", archive, len(archive) - 4)[0]
    else:
        raise ValueError("unsupported clock representation")
    if zlib.crc32(restored) != crc:
        raise ValueError("clock CRC mismatch")
    return restored


def paired_voltage(binary, arm, archive, clock_id, clock_archive, voltage, clock):
    if len(voltage) != len(clock):
        raise ValueError("clock and voltage inputs have different lengths")
    paired = struct.pack("<4sBBI", b"TPR1", TPR_IDS[arm], clock_id, len(archive)) + archive + clock_archive
    pair_magic, value_id, decoded_clock_id, value_length = struct.unpack_from("<4sBBI", paired)
    if (pair_magic, value_id, decoded_clock_id) != (b"TPR1", TPR_IDS[arm], clock_id):
        raise ValueError("invalid paired Sprintz representation IDs")
    count = len(clock) // 4
    restored_voltage = decode_archive(binary, arm, paired[10:10 + value_length], count)
    restored_clock = restore_clock(binary, decoded_clock_id, paired[10 + value_length:], count)

    def interleave(values, timestamps):
        return b"".join(values[pos:pos + 4] + timestamps[pos:pos + 4]
                        for pos in range(0, len(values), 4))

    source = interleave(voltage, clock)
    if interleave(restored_voltage, restored_clock) != source:
        raise ValueError("paired Sprintz archive differs from the interleaved source")
    return {
        "exact": True, "input_bytes": len(source), "input_sha256": sha256(source),
        "archive_bytes": len(paired), "archive_sha256": sha256(paired),
        "value_bytes": value_length, "clock_bytes": len(clock_archive), "framing_bytes": 10,
        "clock_id": clock_id,
    }, paired


def build(binary, supplied_source, translated, scratch):
    source = supplied_source
    if source is None:
        source = scratch / "upstream"
        subprocess.run(["git", "init", "-q", str(source)], check=True)
        subprocess.run(["git", "-C", str(source), "fetch", "-q", "--depth=1",
                        SPRINTZ_URL, SPRINTZ_REV], check=True)
        subprocess.run(["git", "-C", str(source), "checkout", "-q", "--detach", "FETCH_HEAD"],
                       check=True)
    commit = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True)
    if commit.strip() != SPRINTZ_REV:
        raise ValueError("Sprintz source checkout does not match the frozen commit")
    subprocess.run(["git", "-C", str(source), "diff", "--quiet", "HEAD", "--", "LICENSE", "cpp"],
                   check=True)
    src = source / "cpp/Compress"
    compiler = os.environ.get("CXX", "clang++")
    version = subprocess.check_output([compiler, "--version"], text=True).splitlines()[0]
    flags = [*SOURCE_FLAGS]
    if sys.platform == "darwin" and translated:
        flags[:0] = ["-arch", "x86_64"]
    subprocess.run([compiler, *flags, f"-I{src}", str(HERE / "bridge.cpp"),
                    *(str(src / name) for name in SOURCES), "-o", str(binary)], check=True)
    return {
        "source": SPRINTZ_URL, "commit": SPRINTZ_REV, "compiler": version, "flags": flags,
        "binary_sha256": sha256(binary.read_bytes()),
    }


def qualify(args, scratch):
    machine = platform.machine()
    native_linux = sys.platform.startswith("linux") and machine in {"x86_64", "AMD64"}
    native_darwin = (
        sys.platform == "darwin" and machine == "x86_64"
        and subprocess.run(["sysctl", "-n", "hw.optional.arm64"],
                           capture_output=True, text=True).stdout.strip() != "1"
    )
    timed = native_linux or native_darwin
    if not timed and not args.allow_translated:
        raise ValueError("native x86-64 receiver required for Sprintz qualification")
    cpuinfo = Path("/proc/cpuinfo")
    cpu = None
    if native_linux:
        info = cpuinfo.read_text()
        cpu = next((line.partition(":")[2].strip()
                    for line in info.splitlines() if line.startswith("model name")), None)
        flags = next((line.partition(":")[2].split()
                      for line in info.splitlines() if line.startswith("flags")), [])
        if not {"avx2", "bmi2"} <= set(flags):
            raise ValueError("x86-64 receiver lacks required AVX2 and BMI2")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    binary = scratch / "sprintz-bridge"
    provenance = build(binary, args.upstream, not timed, scratch)
    receipt = {
        "platform": platform.platform(), "machine": machine, "cpu": cpu,
        "qualified_native_receiver": timed, "build": provenance,
        "limits": {"timeout_seconds": TIMEOUT_SECONDS, "linux_codec_address_space_bytes": MAX_MEMORY,
                   "threads": 1, "max_source_bytes": MAX_RAW},
        "timing_scope": "archive wrapper, lane staging, native codec, pipe transport and verification",
        "controls": {}, "panels": {}, "archive_tags": {"delta": "SD16", "xff": "SX16"},
    }
    loaded = {}
    if args.panels is not None:
        for name in PANEL_NAMES:
            path = args.panels / f"{name}.bin"
            loaded[name] = path.read_bytes()
            if len(loaded[name]) != MAX_RAW:
                raise ValueError(f"wrong frozen panel length for {name}")

    all_controls = True
    archives = {}
    for namespace, datasets in (("controls", controls()), ("panels", loaded.items())):
        for name, raw in datasets:
            receipt[namespace][name] = {}
            for arm in ARMS:
                try:
                    facts, archive = benchmark(binary, arm, raw, timed)
                    if namespace == "panels":
                        archives[name, arm] = archive
                        if args.export is not None:
                            (args.export / f"{name}.{arm}.sprintz").write_bytes(archive)
                except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                    facts = {"exact": False, "input_bytes": len(raw), "input_sha256": sha256(raw),
                             "failure": str(error)}
                    if namespace == "controls":
                        all_controls = False
                receipt[namespace][name][arm] = facts
    receipt["paired"] = {}
    for name, clock_path, clock_id in (
        ("clock", args.clock_archive, 7),
        ("jittered_clock", args.jittered_clock_archive, 2),
    ):
        if clock_path is None:
            continue
        receipt["paired"][name] = {}
        supplied = clock_path.read_bytes()
        if restore_clock(binary, clock_id, supplied, len(loaded[name]) // 4) != loaded[name]:
            raise ValueError(f"reference clock does not match verified {name} source")
        options = [(len(supplied), clock_id, supplied)]
        if all_controls:
            options.extend((len(archives[name, arm]), index, archives[name, arm])
                           for arm, index in TPR_IDS.items() if (name, arm) in archives)
        _, selected_id, selected_archive = min(options)
        for arm in ARMS:
            if ("voltage", arm) not in archives:
                continue
            pair, paired = paired_voltage(binary, arm, archives["voltage", arm], selected_id,
                                          selected_archive, loaded["voltage"], loaded[name])
            receipt["paired"][name][arm] = pair
            if args.export is not None:
                (args.export / f"voltage-{name}.{arm}.tpr").write_bytes(paired)
    receipt["controls_passed"] = all_controls
    receipt["panels_passed"] = bool(loaded) and all(
        result["exact"] for arms in receipt["panels"].values() for result in arms.values()
    )
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panels", type=Path)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--upstream", type=Path)
    parser.add_argument("--clock-archive", type=Path, help="selected 20-byte TCK1 timestamp archive")
    parser.add_argument("--jittered-clock-archive", type=Path, help="normalized DLZ1 timestamp archive")
    parser.add_argument("--allow-translated", action="store_true", help="functional checks without timing")
    args = parser.parse_args()
    if (args.clock_archive is not None or args.jittered_clock_archive is not None) and args.panels is None:
        parser.error("clock references require --panels")
    if args.export is not None:
        args.export.mkdir(parents=True, exist_ok=False)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sprintz-paid-residual-") as tmp:
        try:
            receipt = qualify(args, Path(tmp))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            receipt = {"failure": str(error), "qualified_native_receiver": False}
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    if not receipt.get("controls_passed") or (args.panels is not None and not receipt.get("panels_passed")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
