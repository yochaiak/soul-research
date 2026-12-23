#!/usr/bin/env python3
"""Reproduce the frozen COMPRESS-002 paid-residual development intervention."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
from time import perf_counter_ns
import zlib

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))
import run as original  # reuse the preregistered extractor, including its row cap

LIMIT = 64 * 1024 * 1024
REPEATS = 5
TIMEOUT_SECONDS = 30
MASK = (1 << 32) - 1
ARMS = ("literal", "delta", "delta2", "engine", "conventional")
TAGS = {"delta_zstd": b"DLZ1", "delta2_zstd": b"D2Z1"}
IDS = {"raw": 0, "zstd": 1, "delta_zstd": 2, "delta2_zstd": 3,
       "rpr1": 4, "sprintz_delta": 5, "sprintz_xff": 6, "tck": 7}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1 << 20):
            checksum.update(chunk)
    return checksum.hexdigest()


def fixtures(zip_path):
    require(file_sha(zip_path) == original.SOURCE_SHA256, "upstream ZIP digest changed")
    panels, missing = original.extract(zip_path)
    previous = json.loads((STUDY / "development.json").read_text())
    for name, raw in panels.items():
        require(sha(raw) == previous["results"][name]["input_sha256"], f"{name} drift")
    quadratic = [
        100_000 + 7 * i + 3 * i * (i - 1) // 2 + (3 if i in (17, 36, 55) else 0)
        for i in range(64)
    ] * 64
    clock = list(struct.unpack("<4096i", panels["clock"]))
    for index in (16, 272, 2064, 4080):
        clock[index] += 1
    panels["quadratic_control"] = struct.pack("<4096i", *quadratic)
    panels["jittered_clock"] = struct.pack("<4096i", *clock)
    return panels, missing


def crc(raw):
    return struct.pack("<I", zlib.crc32(raw))


def rss_bytes(usage):
    return usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def limited_run(argv, raw, deadline):
    seconds = (deadline - perf_counter_ns()) / 1e9
    if seconds <= 0:
        raise TimeoutError(f"{argv[0]} exceeded the repetition budget")
    with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        source.write(raw)
        source.seek(0)
        process = subprocess.Popen(argv, stdin=source, stdout=output, stderr=errors)
        timed_out = threading.Event()

        def kill_on_timeout():
            timed_out.set()
            try:
                os.kill(process.pid, 9)
            except ProcessLookupError:
                pass

        timer = threading.Timer(seconds, kill_on_timeout)
        timer.start()
        try:
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = os.waitstatus_to_exitcode(status)
        finally:
            timer.cancel()
            timer.join()
        if timed_out.is_set():
            raise TimeoutError(f"{argv[0]} exceeded the repetition budget")
        if process.returncode:
            errors.seek(0)
            raise ValueError(f"{argv[0]} exited {process.returncode}: {errors.read(4000).decode(errors='replace')}")
        observed_rss = rss_bytes(usage) + rss_bytes(resource.getrusage(resource.RUSAGE_SELF))
        require(observed_rss <= LIMIT, f"combined RSS upper bound exceeded 64 MiB: {observed_rss}")
        output.seek(0)
        return output.read(), observed_rss


def diff(raw, order, inverse=False):
    result = bytearray()
    last = older = 0
    for (word,) in struct.iter_unpack("<I", raw):
        prediction = (2 * last - older) if order == 2 else last
        source = (word + prediction) & MASK if inverse else word
        output = source if inverse else (word - prediction) & MASK
        result.extend(struct.pack("<I", output))
        older, last = last, source
    return bytes(result)


def clock_encode(raw):
    rows = [word for (word,) in struct.iter_unpack("<i", raw)]
    if not rows:
        return None
    stride = rows[1] - rows[0] if len(rows) > 1 else 0
    if not -(1 << 31) <= stride < 1 << 31:
        return None
    if any(word != rows[0] + i * stride for i, word in enumerate(rows)):
        return None
    return struct.pack("<4sIii", b"TCK1", len(rows), rows[0], stride) + crc(raw)


def clock_decode(archive):
    require(len(archive) == 20, "invalid TCK1 length")
    magic, count, first, stride = struct.unpack("<4sIii", archive[:16])
    require(magic == b"TCK1" and 0 < count <= 4096, "invalid TCK1 header")
    raw = b"".join(struct.pack("<i", first + i * stride) for i in range(count))
    require(archive[16:] == crc(raw), "TCK1 integrity check failed")
    return raw


def baseline_encode(method, raw, deadline):
    if method == "raw":
        return raw, 0
    if method == "tck":
        return clock_encode(raw), 0
    order = {"delta_zstd": 1, "delta2_zstd": 2}.get(method)
    prepared = raw if order is None else diff(raw, order)
    frame, rss = limited_run(["zstd", "-3", "-T1", "--check", "-q", "-c"], prepared, deadline)
    return TAGS.get(method, b"") + frame, rss


def baseline_decode(method, archive, deadline):
    if method == "raw":
        return archive, 0
    if method == "tck":
        return clock_decode(archive), 0
    marker = TAGS.get(method, b"")
    require(archive.startswith(marker), "incorrect delta archive marker")
    restored, rss = limited_run(["zstd", "-d", "-q", "-c"], archive[len(marker):], deadline)
    order = {"delta_zstd": 1, "delta2_zstd": 2}.get(method)
    return (restored if order is None else diff(restored, order, True)), rss


def native_crc(method):
    return method in ("rpr1", "tck", "zstd")


def normalized(method, archive, raw):
    return archive if native_crc(method) else archive + crc(raw)


def restore_normalized(method, archive, deadline, decode_rpr):
    if method == "rpr1":
        return decode_rpr(archive)
    native, checksum = (archive, None) if native_crc(method) else (archive[:-4], archive[-4:])
    raw = baseline_decode(method, native, deadline)[0]
    require(checksum is None or checksum == crc(raw), "standalone CRC mismatch")
    return raw


def timing(values):
    return {"median_ms": statistics.median(values) / 1e6, "min_ms": min(values) / 1e6,
            "max_ms": max(values) / 1e6, "samples_ns": values}


def measure(raw, mode, encode, decode):
    times = {key: [] for key in ("encode", "decode", "total")}
    observed = []
    reference = None
    traces = []
    for repetition in range(REPEATS + 1):
        start = perf_counter_ns()
        deadline = start + TIMEOUT_SECONDS * 10**9
        archive, trace, encode_rss = encode(raw, deadline)
        if archive is None:
            require(mode == "tck" and not repetition, "unexpected encoder refusal")
            return {"status": "refused", "reason": "timestamps are not a uniform signed i32 run"}, None, None
        packed = normalized(mode, archive, raw)
        encode_end = perf_counter_ns()
        restored, decode_rss = decode(archive, deadline)
        require(restored == raw, "byte reconstruction mismatch")
        if not native_crc(mode):
            require(packed[-4:] == crc(restored), "normalized restoration CRC mismatch")
        end = perf_counter_ns()
        require(end <= deadline, "end-to-end repetition exceeded 30 seconds")
        observed.append(max(encode_rss, decode_rss, rss_bytes(resource.getrusage(resource.RUSAGE_SELF))))
        require(observed[-1] <= LIMIT, "64 MiB working memory budget exceeded")
        if reference is None:
            reference = (archive, packed)
        require(reference == (archive, packed), "archive bytes drift between repeated runs")
        if repetition:
            times["encode"].append(encode_end - start)
            times["decode"].append(end - encode_end)
            times["total"].append(end - start)
            traces.append(trace)
    result = {
        "status": "verified", "exact": True, "native_bytes": len(archive),
        "normalized_bytes": len(packed), "native_sha256": sha(archive), "normalized_sha256": sha(packed),
        "restored_sha256": sha(raw), "integrity_bytes_added": len(packed) - len(archive),
        "rss_bound_bytes": max(observed), "timings": {key: timing(series) for key, series in times.items()},
    }
    return result, reference, traces


def stable_trace(trace):
    return {**trace, "blocks": [{key: val for key, val in block.items()
                                  if key not in ("acquisition_ns", "selection_ns")} for block in trace["blocks"]]}


def account(trace):
    blocks = trace["blocks"]
    choices = Counter(str(block["selected_mode"]) for block in blocks)
    pieces = {key: sum(block[key] for block in blocks)
              for key in ("model_bytes", "residual_frame_bytes", "literal_payload_bytes", "header_bytes")}
    pieces["header_bytes"] += trace["header_bytes"]
    require(sum(pieces.values()) == trace["archive_bytes"], "trace disagrees with archive size")
    require(all(b["fit_attempts"] <= 8 and b["frame_evaluations"] <= 10 for b in blocks),
            "per-block fit/frame count exceeded")
    return {"selected_modes": dict(choices), "wire_bytes": pieces,
            "fit_attempts": sum(b["fit_attempts"] for b in blocks),
            "frame_evaluations": sum(b["frame_evaluations"] for b in blocks)}


def paired(value_raw, clock_raw, value_kind, clock_kind, value, clock, decode_rpr):
    header = struct.pack("<4sBBI", b"TPR1", IDS[value_kind], IDS[clock_kind], len(value))
    archive = header + value + clock
    magic, value_id, clock_id, size = struct.unpack("<4sBBI", archive[:10])
    require(magic == b"TPR1" and (value_id, clock_id) == (IDS[value_kind], IDS[clock_kind]),
            "invalid pair header")
    deadline = perf_counter_ns() + TIMEOUT_SECONDS * 10**9
    restored_value = restore_normalized(value_kind, archive[10:10 + size], deadline, decode_rpr)
    restored_clock = restore_normalized(clock_kind, archive[10 + size:], deadline, decode_rpr)

    def interleave(a, b):
        return b"".join(struct.pack("<II", x, y)
                        for (x,), (y,) in zip(struct.iter_unpack("<I", a), struct.iter_unpack("<I", b), strict=True))

    require(interleave(restored_value, restored_clock) == interleave(value_raw, clock_raw),
            "paired inverse mismatch")
    return {"exact": True, "source_bytes": len(value_raw) + len(clock_raw), "archive_bytes": len(archive),
            "value_bytes": len(value), "clock_bytes": len(clock), "pair_header_bytes": 10, "sha256": sha(archive)}


def score(source, binary, export_clocks):
    import independent

    protocol = STUDY / "PAID-RESIDUAL-PROTOCOL.md"
    protocol_digest = file_sha(protocol)
    require(protocol_digest == (STUDY / "paid-residual-protocol.sha256").read_text().split()[0],
            "frozen paid-residual protocol digest changed")
    zstd = subprocess.check_output(["zstd", "--version"], text=True).strip()
    require("v1.5.7" in zstd, "requires Zstandard 1.5.7")
    panels, missing = fixtures(source)
    failures = []
    results = {}
    traces = {}
    archives = {}
    with tempfile.TemporaryDirectory(prefix="paid-residual-") as directory:
        trace_path = Path(directory) / "trace.json"

        def rust_encode(raw, deadline, arm):
            archive, rss = limited_run([binary, "encode", arm, trace_path], raw, deadline)
            return archive, json.loads(trace_path.read_text()), rss

        def rust_decode(archive, deadline):
            return limited_run([binary, "decode"], archive, deadline)

        for panel, raw in panels.items():
            methods = {}
            archives[panel] = {}
            traces[panel] = {}
            arms = list(ARMS)
            if panel == "quadratic_control":
                arms.append("force-quadratic")
            for arm in arms:
                try:
                    measured, encoded, timed_traces = measure(
                        raw, "rpr1", lambda data, deadline: rust_encode(data, deadline, arm), rust_decode)
                    candidate = encoded[0]
                    audited = independent.verify(candidate, raw, arm, trace=timed_traces[0])
                    canonical = stable_trace(timed_traces[0])
                    require(all(stable_trace(trace) == canonical for trace in timed_traces), "classification drift")
                    measured.update(account(canonical))
                    wire_bytes = measured["wire_bytes"]
                    require(audited["accounting"] == {
                        "framing_bytes": wire_bytes["header_bytes"],
                        "model_bytes": wire_bytes["model_bytes"],
                        "residual_frame_bytes": wire_bytes["residual_frame_bytes"],
                        "literal_bytes": wire_bytes["literal_payload_bytes"],
                    }, "independent byte accounting disagrees")
                    if arm == "force-quadratic":
                        require(measured["selected_modes"] == {"4": 64}, "forced control did not select all quadratic")
                    measured["independent_byte_match"] = True
                    for component in ("acquisition_ns", "selection_ns"):
                        measured[component.removesuffix("_ns")] = timing(
                            [sum(block[component] for block in trace["blocks"]) for trace in timed_traces])
                    traces[panel][arm] = canonical
                    archives[panel][arm] = ("rpr1", encoded[1])
                    methods[arm] = measured
                except (ValueError, OSError, TimeoutError) as error:
                    failures.append({"panel": panel, "arm": arm, "reason": str(error)})
                    methods[arm] = {"status": "failed", "reason": str(error)}
            for method in ("raw", "zstd", "delta_zstd", "delta2_zstd", "tck"):
                if method == "tck" and panel not in ("clock", "jittered_clock"):
                    continue

                def encode(data, deadline):
                    archive, rss = baseline_encode(method, data, deadline)
                    return archive, None, rss

                try:
                    measured, encoded, _ = measure(
                        raw, method, encode, lambda archive, deadline: baseline_decode(method, archive, deadline))
                    methods[method] = measured
                    if encoded:
                        archives[panel][method] = (method, encoded[1])
                except (ValueError, OSError, TimeoutError) as error:
                    failures.append({"panel": panel, "arm": method, "reason": str(error)})
                    methods[method] = {"status": "failed", "reason": str(error)}
            parity = "engine" in archives[panel] and "conventional" in archives[panel] and (
                archives[panel]["engine"][1] == archives[panel]["conventional"][1])
            if not parity:
                failures.append({"panel": panel, "arm": "attribution", "reason": "Engine and conventional archives differ or unavailable"})
            decision_parity = parity and (
                traces[panel]["engine"]["blocks"] == traces[panel]["conventional"]["blocks"])
            if parity and not decision_parity:
                failures.append({"panel": panel, "arm": "attribution",
                                 "reason": "matched proposal or selection traces differ"})
            results[panel] = {"input_bytes": len(raw), "input_sha256": sha(raw), "attribution_parity": parity,
                              "proposal_and_selection_parity": decision_parity, "methods": methods}

    paired_results = {}
    for clock_name in ("clock", "jittered_clock"):
        if not archives[clock_name]:
            failures.append({"panel": clock_name, "arm": "paired", "reason": "no verified clock archive"})
            continue
        clock_method, (kind, clock_archive) = min(archives[clock_name].items(), key=lambda item: len(item[1][1]))
        if export_clocks is not None:
            (export_clocks / f"{clock_name}.{clock_method}").write_bytes(clock_archive)
        values = {name: paired(panels["voltage"], panels[clock_name], value_kind, kind, payload, clock_archive,
                               independent.decode) for name, (value_kind, payload) in archives["voltage"].items()}
        paired_results[clock_name] = {"selected_clock_method": clock_method, "values": values}

    voltage = results["voltage"]["methods"]
    engine = voltage.get("engine", {})
    fixed = voltage.get("delta2", {})
    full_delta = voltage.get("delta_zstd", {})
    positive = (all(row["status"] == "verified" for row in (engine, fixed, full_delta))
                and bool({"3", "4"} & set(engine["selected_modes"]))
                and engine["normalized_bytes"] < min(fixed["normalized_bytes"], full_delta["normalized_bytes"]))
    for name, expected_status in (("clock", "verified"), ("jittered_clock", "refused")):
        if results[name]["methods"]["tck"]["status"] != expected_status:
            failures.append({"panel": name, "arm": "tck-gate", "reason": f"expected {expected_status}"})
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    return {
        "protocol_sha256": protocol_digest, "source_zip_sha256": original.SOURCE_SHA256,
        "voltage_missing": missing, "held_data_scored": False, "commit": commit, "binary_sha256": file_sha(binary),
        "system": platform.platform(), "machine": platform.machine(), "zstd": zstd,
        "measurement": "Five warm repetitions after one unscored warm-up, including child startup, pipe-equivalent file I/O, transforms, archive transfer and byte comparison. Child peak RSS plus parent cumulative peak RSS is a conservative upper bound. Independent checks are untimed.",
        "results": results, "paired": paired_results, "failures": failures,
        "development_acquisition_positive": positive,
    }, traces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fixture = sub.add_parser("fixtures")
    fixture.add_argument("source", type=Path)
    fixture.add_argument("directory", type=Path)
    trial = sub.add_parser("score")
    trial.add_argument("source", type=Path)
    trial.add_argument("--binary", type=Path, default=HERE / "target/release/paid-residual")
    trial.add_argument("--receipt", type=Path, required=True)
    trial.add_argument("--trace", type=Path, required=True)
    trial.add_argument("--export-clocks", type=Path)
    args = parser.parse_args()
    if args.command == "fixtures":
        args.directory.mkdir(parents=True, exist_ok=True)
        for name, raw in fixtures(args.source)[0].items():
            (args.directory / f"{name}.bin").write_bytes(raw)
        return
    if args.export_clocks is not None:
        args.export_clocks.mkdir(parents=True, exist_ok=True)
    receipt, traces = score(args.source, args.binary.resolve(), args.export_clocks)
    packed = json.dumps(traces, sort_keys=True, separators=(",", ":")).encode()
    args.trace.write_bytes(gzip.compress(packed, mtime=0))
    receipt["trace_json_sha256"] = sha(packed)
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Recorded {len(receipt['results'])} panels and {len(receipt['failures'])} execution failures")
    if receipt["failures"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
