#!/usr/bin/env python3
"""Frozen COMPRESS-006 metadata reconstruction and matched law probe."""

import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import platform
import re
import resource
import statistics
import struct
import subprocess
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent / "soul-compress-004/receipts/development-macos-arm64.json"
BASELINE_COMMIT = "d3618229cd003279143df3fef3ebacba93593249"
DEVELOPMENT_DIGEST = "5b16d8d4295426d10de2f30895b71c1b3fb236dd0767baf99bac5f7928bd76f7"
ENGINE_REV = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
FRAME_SIZES = (64, 256, 1024, 4096)
PROPOSED = {64: 44, 256: 18, 1024: 7}
CAP = 64 * 1024**2
BUDGET_NS = 30 * 10**9
TABLE = {
    "absolute_u32": 0x00, "delta_u16": 0x01, "delta_uleb": 0x02, "packed": 0x03,
    "packed_stride8": 0x04, "zstd": 0x05, "absolute_u16": 0x06,
}
INDEX_NAMES = ["legacy", *TABLE]
WORD_MODES = (0x10, 0x11, 0x12, 0x13, 0x14)
SHA64 = re.compile("[0-9a-f]{40}")
FREEZE_PATHS = (
    "PROTOCOL.md", "protocol.sha256", "metadata.py", "engine_probe",
    "../soul-compress-002/paid-residual/independent.py",
    "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/run.py",
)
WORD = struct.Struct("<I")
HALF = struct.Struct("<H")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LIB = load_module("compress006_zstd", HERE.parent / "soul-compress-002/paid-residual/independent.py")
TIMING = load_module("compress006_measurement", HERE.parent / "soul-compress-002/paid-residual/experiment.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_frozen(commit):
    require(SHA64.fullmatch(commit) is not None, "expected exact reviewed commit")
    for filename in ("protocol.sha256", "metadata.py", "engine_probe/Cargo.lock", "engine_probe/src/main.rs"):
        subprocess.run(["git", "cat-file", "-e", f"{commit}:reproductions/soul-compress-006/{filename}"],
                       cwd=HERE, check=True)
    status = subprocess.run(["git", "diff", "--quiet", commit, "--", *FREEZE_PATHS], cwd=HERE)
    require(status.returncode == 0, "experiment differs from frozen commit")
    protocol = sha((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"],
            "protocol digest mismatch")
    compare = subprocess.run(["git", "diff", "--quiet", BASELINE_COMMIT, "--", str(BASELINE)], cwd=HERE)
    require(compare.returncode == 0, "published COMPRESS-004 receipt has changed")
    return protocol


def word_bytes(values, serializer=WORD):
    return b"".join(serializer.pack(value) for value in values)


def decode_words(data, serializer, n):
    require(len(data) == n * serializer.size, "wrong literal byte count")
    return [value for value, in serializer.iter_unpack(data)]


def uleb(value):
    require(0 <= value <= (1 << 64) - 1, "ULEB128 outside range")
    output = bytearray()
    while value >= 128:
        output.append((value & 127) | 128)
        value >>= 7
    output.append(value)
    return bytes(output)


def read_uleb(data, offset):
    start = offset
    result = 0
    for shift in range(0, 70, 7):
        require(offset < len(data), "truncated ULEB128")
        byte = data[offset]
        offset += 1
        result |= (byte & 127) << shift
        if byte < 128:
            require(data[start:offset] == uleb(result), "noncanonical ULEB128")
            return result, offset
    raise ValueError("unterminated ULEB128")


def read_ulebs(data, n):
    cursor = 0
    values = []
    for _ in range(n):
        value, cursor = read_uleb(data, cursor)
        values.append(value)
    require(cursor == len(data), "unexpected ULEB128 tail")
    return values


def packed_bytes(values, width):
    limit = 1 << width
    require(all(0 <= value < limit for value in values), "field cannot be packed")
    number = 0
    for i, value in enumerate(values):
        number |= value << (i * width)
    return number.to_bytes((width * len(values) + 7) // 8, "little")


def unpack(data, n, width, maxwidth):
    require(0 <= width <= maxwidth and len(data) == (n * width + 7) // 8, "wrong packed extent or width")
    number = int.from_bytes(data, "little")
    require(number >> (width * n) == 0, "nonzero packed padding")
    mask = (1 << width) - 1
    return [(number >> (i * width)) & mask for i in range(n)]


def delta(offsets):
    return [second - first for first, second in itertools.pairwise((0, *offsets))]


def offset_bytes(values, name):
    if name == "legacy":
        return word_bytes(values)
    if not values:
        return b""
    tag = bytes([TABLE[name]])
    if name == "absolute_u32":
        body = word_bytes(values)
    elif name == "absolute_u16":
        body = word_bytes(values, HALF)
    elif name == "zstd":
        body = LIB._deflate(word_bytes(values))
    else:
        lengths = delta(values)
        require(all(0 < length <= 65535 for length in lengths), "invalid positive delta")
        if name == "delta_u16":
            body = word_bytes(lengths, HALF)
        elif name == "delta_uleb":
            body = b"".join(uleb(length) for length in lengths)
        else:
            minimum = min(lengths)
            width = (max(lengths) - minimum).bit_length()
            body = HALF.pack(minimum) + bytes([width]) + packed_bytes([v - minimum for v in lengths], width)
            if name == "packed_stride8":
                body += word_bytes(values[i - 1] for i in range(8, len(values), 8))
    return tag + body


def packed_table_parts(body, n, stride8):
    require(len(body) >= 3, "truncated minimum-packed header")
    minimum, width = HALF.unpack_from(body)[0], body[2]
    require(0 < minimum <= 65535 and width <= 16, "invalid minimum or width")
    end = 3 + (n * width + 7) // 8
    count = (n - 1) // 8 if stride8 else 0
    require(len(body) == end + count * 4, "invalid packed/checkpoint extent")
    return minimum, width, body[3:end], decode_words(body[end:], WORD, count)


def restore_offsets(encoded, n, name):
    if name == "legacy":
        values = decode_words(encoded, WORD, n)
    elif not n:
        require(not encoded, "nonempty table for implied zero offsets")
        return []
    else:
        require(encoded and encoded[0] == TABLE[name], "unknown index transform")
        body = encoded[1:]
        if name == "absolute_u32":
            values = decode_words(body, WORD, n)
        elif name == "absolute_u16":
            values = decode_words(body, HALF, n)
        elif name == "zstd":
            values = decode_words(LIB._inflate(body, 4 * n), WORD, n)
        else:
            if name == "delta_u16":
                lengths = decode_words(body, HALF, n)
            elif name == "delta_uleb":
                lengths = read_ulebs(body, n)
            else:
                minimum, width, bits, checkpoints = packed_table_parts(body, n, name == "packed_stride8")
                lengths = [minimum + field for field in unpack(bits, n, width, 16)]
                require(min(lengths) == minimum and (max(lengths) - minimum).bit_length() == width,
                        "noncanonical centered range")
                sums = list(itertools.accumulate(lengths))
                require(not checkpoints or checkpoints == [sums[i - 1] for i in range(8, n, 8)],
                        "checkpoint differs from positive deltas")
            require(all(0 < length <= 65535 for length in lengths), "invalid decoded positive delta")
            values = list(itertools.accumulate(lengths))
    require(all(0 < value <= (1 << 32) - 1 for value in values) and all(v > 0 for v in delta(values)),
            "offsets are not strictly increasing u32 values")
    return values


def seek_packed_archive(encoded, n, frame, payload_end, stride8):
    require(0 <= frame <= n, "frame index outside packed directory")
    if not n:
        return 0, payload_end, 0
    name = "packed_stride8" if stride8 else "packed"
    require(encoded[0] == TABLE[name], "wrong seek transform")
    minimum, width, bits, checkpoints = packed_table_parts(encoded[1:], n, stride8)

    def read_delta(index):
        bit = index * width
        byte, skip = divmod(bit, 8)
        value = int.from_bytes(bits[byte:byte + (skip + width + 7) // 8], "little")
        return minimum + ((value >> skip) & ((1 << width) - 1))

    current = min(frame // 8, len(checkpoints)) * 8 if stride8 else 0
    start = checkpoints[(current // 8) - 1] if current else 0
    for index in range(current, frame):
        start += read_delta(index)
    fields = frame - current
    if frame == n:
        end = payload_end
    elif stride8 and (frame + 1) % 8 == 0 and (frame + 1) // 8 <= len(checkpoints):
        end = checkpoints[(frame + 1) // 8 - 1]
    else:
        end = start + read_delta(frame)
        fields += 1
    return start, end, fields


def ns_summary(samples):
    return {"median_ns": statistics.median(samples), "min_ns": min(samples),
            "max_ns": max(samples), "samples_ns": samples}


def timed_index(offsets, name):
    encode_ns, restore_ns = [], []
    reference = None
    for repeat in range(6):
        start = perf_counter_ns()
        wire = offset_bytes(offsets, name)
        mid = perf_counter_ns()
        require(restore_offsets(wire, len(offsets), name) == offsets, "offset rebuild differs")
        end = perf_counter_ns()
        require(end - start <= BUDGET_NS, "index codec exceeded repetition time")
        if reference is None:
            reference = wire
        require(reference == wire, "offset wire changed across repetitions")
        if repeat:
            encode_ns.append(mid - start)
            restore_ns.append(end - mid)
    return reference, {"encode": ns_summary(encode_ns), "restore_and_check": ns_summary(restore_ns)}


def signed_wire(coefficients):
    return b"".join(uleb((value << 1) ^ (value >> 63)) for value in coefficients)


def recurrence(model, n):
    y, d, *higher = model
    curvature = higher[0] if higher else 0
    values = [y + i * d + i * (i - 1) // 2 * curvature for i in range(n)]
    require(all(0 <= value <= (1 << 32) - 1 for value in values), "law exceeds u32 coordinates")
    return values


def word_codec(values, mode):
    raw = word_bytes(values)
    if mode == 0x10:
        body = raw
    elif mode == 0x11:
        body = word_bytes(values, HALF)
    elif mode == 0x12:
        body = b"".join(uleb(value) for value in values)
    elif mode == 0x13:
        minimum = min(values, default=0)
        width = (max(values, default=0) - minimum).bit_length()
        body = WORD.pack(minimum) + bytes([width]) + packed_bytes([v - minimum for v in values], width)
    elif mode == 0x14:
        body = LIB._deflate(raw)
    else:
        raise ValueError("unsupported literal representation")
    return bytes([mode]) + body


def take_description(encoded, cursor, n, groups=False):
    require(cursor < len(encoded), "missing word-description tag")
    mode = encoded[cursor]
    cursor += 1
    if groups:
        require(mode in (0x10, 0x20, 0x21), "unsupported group description")
    if mode in (0x10, 0x11):
        fmt = WORD if mode == 0x10 else HALF
        end = cursor + n * fmt.size
        return decode_words(encoded[cursor:end], fmt, n), end
    if mode == 0x12:
        return read_ulebs(encoded[cursor:], n), len(encoded)
    if mode == 0x13:
        require(len(encoded) >= cursor + 5, "truncated absolute packed header")
        minimum = WORD.unpack_from(encoded, cursor)[0]
        width = encoded[cursor + 4]
        values = [minimum + field for field in unpack(encoded[cursor + 5:], n, width, 32)]
        require(min(values, default=0) == minimum
                and (max(values, default=0) - minimum).bit_length() == width, "noncanonical absolute range")
        return values, len(encoded)
    if mode == 0x14:
        return decode_words(LIB._inflate(encoded[cursor:], 4 * n), WORD, n), len(encoded)
    if mode in (0x20, 0x21):
        coeffs = []
        for _ in range(2 + (mode == 0x21)):
            value, cursor = read_uleb(encoded, cursor)
            coeffs.append((value >> 1) ^ -(value & 1))
        return recurrence(coeffs, n), cursor
    if mode == 0x22:
        values = []
        for start in range(0, n, 4):
            block, cursor = take_description(encoded, cursor, min(n - start, 4), groups=True)
            values.extend(block)
        return values, cursor
    raise ValueError("unknown model tag")


def plan_bytes(proposal):
    return bytes([0x1F + proposal["degree"]]) + signed_wire(proposal["coefficients"])


def qualified_description(wire, values):
    decoded, end = take_description(wire, 0, len(values))
    require(end == len(wire) and decoded == values, "description failed exact restoration")
    return {"bytes": len(wire), "sha256": sha(wire), "mode": f"0x{wire[0]:02x}", "exact": True}


def discover(values, binary, at_offsets, index_baselines):
    start = perf_counter_ns()
    deadline = start + BUDGET_NS
    output, peak = TIMING.limited_run([binary], word_bytes(values), deadline)
    native_invocation = perf_counter_ns() - start
    result = json.loads(output)
    require(result["words"] == len(values), "probe reported incorrect word count")
    engine, matched = result["engine"], result["conventional"]
    for arm in (engine, matched):
        require(arm["attempted"] <= 34 and arm["refused"] + len(arm["proposals"]) == arm["attempted"],
                "law probe accounting differs")
        for proposal in arm["proposals"]:
            start_index = proposal["start"]
            stop = start_index + proposal["count"]
            require(recurrence(proposal["coefficients"], proposal["count"]) == values[start_index:stop],
                    "independent law verification failed")
    baselines = {}
    for mode in WORD_MODES:
        if mode == 0x11 and max(values, default=0) > 65535:
            continue
        encoded = word_codec(values, mode)
        baselines[f"word_{mode:02x}"] = qualified_description(encoded, values)["bytes"]
    if at_offsets:
        baselines.update({f"index_{k}": row["complete_index_bytes"] for k, row in index_baselines.items()})
    elif values and all(0 < v <= 65535 for v in values):
        prefix = list(itertools.accumulate(values))
        for name in ("delta_u16", "delta_uleb", "packed", "packed_stride8"):
            encoded = offset_bytes(prefix, name)
            require(delta(restore_offsets(encoded, len(values), name)) == values, "length reconstruction differs")
            baselines[f"length_{name}"] = len(encoded)
    best_base = min(baselines, key=lambda key: (baselines[key], key))

    def score_arm(proposals):
        whole = []
        groups = {}
        for proposal in proposals:
            start = proposal["start"]
            wire = plan_bytes(proposal)
            if proposal["scope"] == "whole":
                whole.append(wire)
            else:
                groups.setdefault(start, []).append(wire)
        grouped = bytearray([0x22])
        for start in range(0, len(values), 4):
            block = values[start:start + 4]
            options = [word_codec(block, 0x10), *groups.get(start, [])]
            grouped.extend(min(options, key=lambda wire: (len(wire), wire[0])))
        rows = [qualified_description(wire, values) for wire in [*whole, bytes(grouped)]] if values else []
        best = min(rows, key=lambda row: (row["bytes"], row["mode"])) if rows else None
        return {"descriptions": rows, "best_model_family": best,
                "beats_strongest_conventional": best is not None and best["bytes"] < baselines[best_base]}

    score_start = perf_counter_ns()
    engine_score = score_arm(engine["proposals"])
    conventional_score = score_arm(matched["proposals"])
    serialization_replay = perf_counter_ns() - score_start
    return {
        "words": len(values), "source_sha256": sha(word_bytes(values)),
        "engine_attempted": engine["attempted"], "engine_refused": engine["refused"],
        "conventional_attempted": matched["attempted"], "conventional_refused": matched["refused"],
        "proposals": engine["proposals"], "matched_proposals": matched["proposals"],
        "proposal_and_cost_parity": engine == matched and engine_score == conventional_score,
        "baseline_complete_bytes": baselines, "best_baseline": best_base, "engine": engine_score,
        "matched": conventional_score, "native_probe_invocation_ns": native_invocation,
        "engine_probe_ns": result["engine_ns"], "matched_probe_ns": result["conventional_ns"],
        "serialized_model_and_replay_ns": serialization_replay, "combined_peak_rss_bytes": peak,
    }


def score(commit, binary):
    digest = check_frozen(commit)
    prior = json.loads(BASELINE.read_text())
    require(prior["input_sha256"] == DEVELOPMENT_DIGEST and not prior["held_out_scored"]
            and not prior["failures"] and prior["source_rows"] == 4096, "mismatched published development receipt")
    cases = {}
    indices = {}
    failures = []
    for size in FRAME_SIZES:
        try:
            row = prior["sizes"][str(size)]
            lengths = row["frame_lengths"]
            require(len(lengths) == 4096 // size and all(type(v) is int and 0 < v <= 65535 for v in lengths)
                    and sum(lengths) == row["payload_bytes"] and row["exact"], "frame receipt invalid")
            offsets = list(itertools.accumulate(lengths[:-1]))
            rows = {}
            directory_bytes = row["archive_bytes"] - row["index_bytes"]
            for name in INDEX_NAMES:
                try:
                    wire, timing = timed_index(offsets, name)
                    tag_bytes = int(bool(wire) and name != "legacy")
                    result = {"complete_index_bytes": len(wire), "archive_projection_bytes": directory_bytes + len(wire),
                              "mode_tag_bytes": tag_bytes, "representation_bytes": len(wire) - tag_bytes,
                              "index_sha256": sha(wire), "timing": timing, "exact": True}
                    if name in ("packed", "packed_stride8"):
                        ends = (0, *offsets, sum(lengths))
                        probes = [seek_packed_archive(wire, len(offsets), i, sum(lengths), name == "packed_stride8")
                                  for i in range(len(lengths))]
                        require(all((a, b) == ends[i:i + 2] for i, (a, b, _) in enumerate(probes)),
                                "direct packed seek does not match frame coordinates")
                        result.update(max_fields_decoded_for_seek=max(row[2] for row in probes),
                                      retained_rebuilt_directory_bytes=4 * len(offsets),
                                      checkpoint_words_parsed_per_seek=max(0, (len(offsets) - 1) // 8)
                                      if name == "packed_stride8" else 0)
                        if offsets:
                            width = wire[3]
                            coded_bits = len(offsets) * width
                            payload_bytes = (coded_bits + 7) // 8
                            checkpoint_bytes = result["checkpoint_words_parsed_per_seek"] * 4
                            require(4 + payload_bytes + checkpoint_bytes == len(wire), "packed cost differs")
                            result.update(minimum=HALF.unpack_from(wire, 1)[0], width=width,
                                          minimum_bytes=2, width_bytes=1, packed_payload_bytes=payload_bytes,
                                          packed_data_bits=coded_bits, padding_bits=payload_bytes * 8 - coded_bits,
                                          checkpoint_bytes=checkpoint_bytes)
                    rows[name] = result
                except (ValueError, ArithmeticError, OSError) as error:
                    failures.append({"frame_samples": size, "method": name, "reason": str(error)})
            require(rows.get("legacy", {}).get("complete_index_bytes") == row["index_bytes"],
                    "legacy u32 offsets disagree")
            require(len(rows) == len(INDEX_NAMES), "one or more index arms unavailable")
            indices[str(size)] = {
                "frame_count": len(lengths), "indexed_entries": len(offsets), "offsets_sha256": sha(word_bytes(offsets)),
                "reported_preliminary_bytes": PROPOSED.get(size),
                "preliminary_reproduced": PROPOSED.get(size) == rows["packed"]["complete_index_bytes"] if size in PROPOSED else None,
                "index_methods": rows,
                "smallest_complete_index": min(rows, key=lambda key: (rows[key]["complete_index_bytes"], key)),
            }
            cases[f"lengths-{size}"] = discover(lengths, binary, False, {})
            cases[f"offsets-{size}"] = discover(offsets, binary, True, rows)
        except (ValueError, ArithmeticError, OSError, KeyError, subprocess.SubprocessError) as error:
            failures.append({"frame_samples": size, "stage": "metadata reconstruction or model probe",
                             "reason": str(error)})
    controls = {"control-affine": [71 + 13 * i for i in range(16)],
                "control-quadratic": [3 + 17 * i + 5 * i * (i - 1) // 2 for i in range(16)]}
    for key, words in controls.items():
        try:
            cases[key] = discover(words, binary, False, {})
        except (ValueError, ArithmeticError, OSError, KeyError, subprocess.SubprocessError) as error:
            failures.append({"control": key, "reason": str(error)})
    for key, result in cases.items():
        if not result["proposal_and_cost_parity"]:
            failures.append({"case": key, "reason": "Engine and matched conventional proposal or cost disagreement"})
    peak = TIMING.rss_bytes(resource.getrusage(resource.RUSAGE_SELF))
    if peak > CAP:
        failures.append({"stage": "resources", "reason": "harness RSS exceeded 64 MiB"})
    return {"protocol_sha256": digest, "evaluator_commit": commit, "baseline_commit": BASELINE_COMMIT,
            "input_sha256": DEVELOPMENT_DIGEST, "held_out_read": False, "zstd": "1.5.7",
            "engine_commit": ENGINE_REV, "engine_binary_sha256": TIMING.file_sha(binary),
            "receiver": platform.platform(), "python": platform.python_version(),
            "harness_peak_rss_bytes": peak, "index_trials": indices, "engine_cases": cases, "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--binary", type=Path, default=HERE / "engine_probe/target/release/compress006-engine-probe")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    result = score(args.frozen_commit, args.binary.resolve(strict=True))
    args.receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
