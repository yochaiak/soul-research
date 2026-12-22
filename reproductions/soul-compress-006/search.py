#!/usr/bin/env python3
"""Bounded recursive description search on development DFA4 components."""

import argparse
from collections import Counter
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import platform
import resource
import statistics
import struct
import subprocess
import sys
from time import perf_counter_ns
import zlib

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "soul-compress-004"
VOLTAGE = HERE.parent / "soul-compress-003"
SIZES = (64, 256, 1024, 4096)
MAX_SOURCE = 16_384
MAX_LAYER = 8 * MAX_SOURCE
MAX_DEPTH = 3
BEAM = 4
CAP_SECONDS = 30
CAP_RSS = 64 * 1024 * 1024
MASK = (1 << 32) - 1
HEADER = struct.Struct("<4sIIB")
STEP = struct.Struct("<BI")
PACK = struct.Struct("<IB")
WORD = struct.Struct("<I")
MODES = {
    1: "zstd", 2: "zlib", 3: "byte_runs", 4: "word_byte_shuffle",
    5: "word_delta", 6: "zigzag", 7: "expanded_bitplanes", 8: "centered_word_pack",
    9: "fused_delta_zigzag_pack", 10: "repeated_phrase", 11: "exact_polynomial",
    12: "fused_bitplanes_zstd", 13: "fused_shuffle_zstd", 14: "monotone_delta_pack",
}
FORCED = ((7, 1), (7, 3, 1), (4, 9), (5, 6, 8))
FROZEN = (
    "SEARCH-PROTOCOL.md", "search-protocol.sha256", "search.py",
    "PROTOCOL.md", "protocol.sha256", "metadata.py",
    "engine_probe/Cargo.toml", "engine_probe/Cargo.lock", "engine_probe/src",
    "../soul-compress-004/verify.py", "../soul-compress-004/receipts/independent.json",
    "../soul-compress-003/run.py", "../soul-compress-003/verify.py",
    "../soul-compress-002/run.py", "../soul-compress-002/paid-residual/experiment.py",
    "../soul-compress-002/paid-residual/independent.py",
)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(VOLTAGE))
development = load("c006_development", VOLTAGE / "run.py")
sys.path.remove(str(VOLTAGE))
dfa = load("c006_dfa4", PRIOR / "verify.py")
backend = load("c006_zstd", HERE.parent / "soul-compress-002" / "paid-residual" / "independent.py")
sha = development.measurement.sha


def require(condition, message):
    if not condition:
        raise ValueError(message)


def words(data):
    return [item for (item,) in WORD.iter_unpack(data)]


def to_words(values):
    return b"".join(WORD.pack(value) for value in values)


def differences(values):
    previous = 0
    for value in values:
        yield (value - previous) & MASK
        previous = value


def totals(values):
    previous = 0
    for value in values:
        previous = (previous + value) & MASK
        yield previous


def zigzag(word):
    signed = word if word < 1 << 31 else word - (1 << 32)
    return (signed << 1) ^ (signed >> 31)


def unzigzag(word):
    return ((word >> 1) ^ -(word & 1)) & MASK


def pack(values):
    floor = min(values, default=0)
    width = (max(values, default=0) - floor).bit_length()
    output = bytearray(PACK.pack(floor, width))
    accumulator = available = 0
    for value in values:
        accumulator |= (value - floor) << available
        available += width
        while available >= 8:
            output.append(accumulator & 255)
            accumulator >>= 8
            available -= 8
    if available:
        output.append(accumulator)
    return bytes(output)


def unpack(payload, count):
    require(len(payload) >= PACK.size, "truncated packed word metadata")
    floor, width = PACK.unpack_from(payload)
    require(width <= 32, "invalid packed word width")
    bits = payload[PACK.size:]
    require(len(bits) == (count * width + 7) // 8, "packed word length differs")
    accumulator = available = cursor = 0
    limit = (1 << width) - 1
    result = []
    for _ in range(count):
        while available < width:
            accumulator |= bits[cursor] << available
            available += 8
            cursor += 1
        value = floor + (accumulator & limit)
        require(value <= MASK, "packed word exceeds u32")
        result.append(value)
        accumulator >>= width
        available -= width
    require(not accumulator, "nonzero packed word padding")
    return result


def run_bytes(data):
    result = bytearray()
    start = 0
    while start < len(data):
        end = start + 1
        while end < min(start + 255, len(data)) and data[end] == data[start]:
            end += 1
        result.extend((end - start, data[start]))
        start = end
    return bytes(result)


def phrase_encode(data):
    if len(data) < 12:
        return None
    counts = Counter(data[i:i + 4] for i in range(len(data) - 3))
    phrases = sorted(((-count, pattern) for pattern, count in counts.items() if count >= 3))[:4]
    archives = []
    for _, pattern in phrases:
        result = bytearray(pattern)
        index = 0
        while index < len(data):
            if data.startswith(pattern, index):
                result.extend((255, 1))
                index += 4
            else:
                value = data[index]
                result.append(value)
                if value == 255:
                    result.append(0)
                index += 1
        archives.append(bytes(result))
    return min(archives, key=lambda a: (len(a), a)) if archives else None


def phrase_decode(data, expected):
    require(len(data) >= 4, "missing phrase")
    phrase = data[:4]
    restored = bytearray()
    offset = 4
    while offset < len(data):
        current = data[offset]
        offset += 1
        if current != 255:
            restored.append(current)
        else:
            require(offset < len(data) and data[offset] in (0, 1), "invalid phrase tag")
            if data[offset] == 0:
                restored.append(255)
            else:
                restored.extend(phrase)
            offset += 1
        require(len(restored) <= expected, "phrase restoration exceeds declared bound")
    return bytes(restored)


def law_encode(values):
    if len(values) < 3:
        return None
    origin = values[0]
    step = values[1] - origin
    second = values[2] - values[1] - step
    if any(value != origin + i * step + i * (i - 1) // 2 * second
           for i, value in enumerate(values)):
        return None
    if second == 0:
        return struct.pack("<Bqq", 1, origin, step)
    return struct.pack("<Bqqq", 2, origin, step, second)


def transform(mode, data):
    if mode == 1:
        return backend._deflate(data) if data else None
    if mode == 2:
        return zlib.compress(data, 9)
    if mode == 3:
        return run_bytes(data)
    if mode == 7:
        if 8 * len(data) > MAX_LAYER:
            return None
        return bytes((value >> bit) & 1 for bit in range(8) for value in data)
    if mode == 12:
        expanded = transform(7, data)
        return backend._deflate(expanded) if expanded else None
    if len(data) > MAX_SOURCE:
        return None
    if mode == 10:
        return phrase_encode(data)
    if len(data) % 4:
        return None
    if mode in (4, 13):
        shuffled = b"".join(data[lane::4] for lane in range(4))
        if mode == 4:
            return shuffled
        return backend._deflate(shuffled) if shuffled else None
    sequence = words(data)
    if mode == 5:
        return to_words(differences(sequence))
    if mode == 6:
        return to_words(map(zigzag, sequence))
    if mode == 8:
        return pack(sequence)
    if mode == 9:
        return pack(list(map(zigzag, differences(sequence))))
    if mode == 11:
        return law_encode(sequence)
    if mode == 14:
        if sequence and sequence[0] and all(a < b for a, b in zip(sequence, sequence[1:])):
            return pack(list(differences(sequence)))
        return None
    raise ValueError("unknown transformation")


def inverse(mode, data, expected):
    require(expected <= MAX_LAYER, "layer restoration exceeds bound")
    if mode == 1:
        result = backend._inflate(data, expected)
    elif mode == 2:
        codec = zlib.decompressobj()
        result = codec.decompress(data, expected + 1)
        require(codec.eof and not codec.unused_data and not codec.unconsumed_tail, "bad zlib frame")
    elif mode == 3:
        require(len(data) % 2 == 0, "truncated byte run")
        result = bytearray()
        for count, value in struct.iter_unpack("<BB", data):
            require(count and len(result) + count <= expected, "invalid byte run length")
            result.extend(bytes([value]) * count)
        result = bytes(result)
    elif mode == 7:
        require(len(data) == 8 * expected and all(bit < 2 for bit in data), "invalid bit planes")
        result = bytes(sum(data[bit * expected + index] << bit for bit in range(8))
                       for index in range(expected))
    elif mode == 10:
        result = phrase_decode(data, expected)
    elif mode == 12:
        require(8 * expected <= MAX_LAYER, "expanded bit planes exceed layer bound")
        result = inverse(7, backend._inflate(data, 8 * expected), expected)
    elif mode == 13:
        result = inverse(4, backend._inflate(data, expected), expected)
    else:
        require(expected % 4 == 0, "unaligned word restoration")
        if mode == 4:
            count = expected // 4
            require(len(data) == expected, "shuffled length differs")
            result = bytes(data[lane * count + index] for index in range(count) for lane in range(4))
        elif mode == 5:
            result = to_words(totals(words(data)))
        elif mode == 6:
            result = to_words(map(unzigzag, words(data)))
        elif mode == 8:
            result = to_words(unpack(data, expected // 4))
        elif mode == 9:
            result = to_words(totals(map(unzigzag, unpack(data, expected // 4))))
        elif mode == 14:
            deltas = unpack(data, expected // 4)
            require(all(deltas) and sum(deltas) <= MASK, "invalid monotone offset deltas")
            result = to_words(totals(deltas))
        elif mode == 11:
            require(data and (data[0], len(data)) in ((1, 17), (2, 25)), "invalid polynomial parameters")
            origin, step = struct.unpack_from("<qq", data, 1)
            second = 0 if data[0] == 1 else struct.unpack_from("<q", data, 17)[0]
            result = to_words(origin + i * step + i * (i - 1) // 2 * second
                              for i in range(expected // 4))
        else:
            raise ValueError("unknown transformation")
    require(len(result) == expected, "restored intermediate length differs")
    return result


@dataclass(frozen=True)
class Candidate:
    steps: tuple
    payload: bytes

    @property
    def size(self):
        return HEADER.size + STEP.size * len(self.steps) + len(self.payload)

    @property
    def rank(self):
        return self.size, len(self.steps), self.steps

    def wire(self, raw):
        return (HEADER.pack(b"RCL1", len(raw), zlib.crc32(raw), len(self.steps))
                + b"".join(STEP.pack(mode, count) for mode, count in self.steps) + self.payload)


def decode(archive):
    require(HEADER.size <= len(archive) <= MAX_LAYER + HEADER.size + STEP.size * MAX_DEPTH,
            "invalid RCL1 archive length")
    magic, size, checksum, count = HEADER.unpack_from(archive)
    require(magic == b"RCL1" and size <= MAX_SOURCE and count <= MAX_DEPTH, "invalid RCL1 header")
    end = HEADER.size + count * STEP.size
    require(end <= len(archive), "truncated RCL1 layers")
    steps = tuple(STEP.iter_unpack(archive[HEADER.size:end]))
    require(not steps or steps[0][1] == size, "inconsistent original length")
    result = archive[end:]
    for mode, expected in reversed(steps):
        result = inverse(mode, result, expected)
    require(len(result) == size and zlib.crc32(result) == checksum, "RCL1 integrity check failed")
    return result


def search(raw):
    require(len(raw) <= MAX_SOURCE, "source exceeds frozen input bound")
    start = perf_counter_ns()
    original = Candidate((), raw)
    rows = [original]
    frontier = [original]
    failures = []
    counts = Counter()
    complete_by_depth = [original.size]

    def extend(state, mode):
        require(perf_counter_ns() - start <= CAP_SECONDS * 10**9, "search deadline exceeded")
        active = state.payload
        produced = transform(mode, active)
        counts["attempted"] += 1
        if produced is None or len(produced) > MAX_LAYER:
            counts["inapplicable_or_bounded"] += 1
            return None
        if inverse(mode, produced, len(active)) != active:
            failures.append({"modes": [op for op, _ in state.steps] + [mode], "reason": "inverse mismatch"})
            return None
        counts["verified_layers"] += 1
        if len(produced) > len(active):
            counts["expanded_layers"] += 1
        return Candidate(state.steps + ((mode, len(active)),), produced)

    for _ in range(MAX_DEPTH):
        options = []
        for state in frontier:
            for mode in MODES:
                candidate = extend(state, mode)
                if candidate is not None:
                    options.append(candidate)
        rows.extend(options)
        complete_by_depth.append(min((row.size for row in options), default=None))
        frontier = []
        seen = set()
        for candidate in sorted(options, key=lambda item: item.rank):
            digest = sha(candidate.payload)
            if digest not in seen:
                seen.add(digest)
                frontier.append(candidate)
            if len(frontier) == BEAM:
                break
    flat = min((c for c in rows if len(c.steps) <= 1), key=lambda c: c.rank)
    forced = []
    for path in FORCED:
        state = original
        for mode in path:
            state = extend(state, mode)
            if state is None:
                break
        forced.append((path, state))
    rows.extend(state for _, state in forced if state)
    winner = min(rows, key=lambda c: c.rank)
    return flat, winner, forced, {
        "depth_best_complete_bytes": complete_by_depth, "candidates": dict(counts),
        "search_ns": perf_counter_ns() - start, "failures": failures,
    }


def measured_recipe(candidate, raw):
    archive = candidate.wire(raw)
    require(decode(archive) == raw, "complete archive failed byte verification")
    encode_times = []
    decode_times = []
    for repetition in range(6):
        start = perf_counter_ns()
        output = raw
        for mode, _ in candidate.steps:
            output = transform(mode, output)
        require(Candidate(candidate.steps, output).wire(raw) == archive, "recipe bytes changed")
        encoded = perf_counter_ns()
        require(decode(archive) == raw, "recipe reconstruction changed")
        end = perf_counter_ns()
        require(end - start <= CAP_SECONDS * 10**9, "recipe repetition exceeded wall cap")
        if repetition:
            encode_times.append(encoded - start)
            decode_times.append(end - encoded)
    return {
        "wire_bytes": len(archive), "archive_sha256": sha(archive),
        "layers": [{"mode": MODES[mode], "input_bytes": length, "mode_id": mode,
                    "output_bytes": (candidate.steps[index + 1][1] if index + 1 < len(candidate.steps)
                                     else len(candidate.payload))}
                   for index, (mode, length) in enumerate(candidate.steps)],
        "payload_bytes": len(candidate.payload), "outer_bytes": HEADER.size,
        "layer_descriptor_bytes": STEP.size * len(candidate.steps), "exact": True,
        "archive_encode_ns": encode_times, "archive_restore_ns": decode_times,
        "median_encode_ns": statistics.median(encode_times),
        "median_restore_ns": statistics.median(decode_times),
    }, archive


def archive_cases(raw):
    cases = {}
    legacy = json.loads((PRIOR / "receipts" / "independent.json").read_text())
    for size in SIZES:
        original = dfa.encode(raw, size)
        observation = dfa.audit(original, raw, size)
        require(observation["archive_sha256"] == legacy["sizes"][str(size)]["archive_sha256"],
                f"DFA4 archive at {size} differs from COMPRESS-004")
        count = observation["frame_count"] - 1
        begin = 13
        end_index = begin + 4 * count
        end_restart = end_index + 4 * count
        payload = end_restart + 4 * observation["frame_count"]
        if count:
            cases[f"offsets-{size}"] = original[begin:end_index]
            cases[f"restart-words-{size}"] = original[end_index:end_restart]
        cases[f"frame-lengths-{size}"] = to_words(observation["frame_lengths"])
        cases[f"compressed-frames-{size}"] = original[payload:]
        cases[f"complete-archive-{size}"] = original
    cases["carried-residual-stream"] = to_words(differences(words(raw)))
    require(sha(cases["carried-residual-stream"]) == legacy["sizes"]["64"]["residual_sha256"],
            "carried residual digest differs")
    return cases


def law_outputs(engine):
    actual, controls = bytearray(), bytearray()
    for name, case in sorted(engine["engine_cases"].items()):
        for proposal in case["proposals"]:
            stream = controls if name.startswith("control-") else actual
            name_bytes = name.encode("ascii")
            coeffs = proposal["coefficients"]
            stream.extend(struct.pack("<B", len(name_bytes)) + name_bytes)
            stream.extend(struct.pack("<BHHB", int(proposal["scope"] == "group"), proposal["start"],
                                      proposal["count"], proposal["degree"]))
            stream.extend(struct.pack("<" + "q" * len(coeffs), *coeffs))
    return actual, controls


def assert_frozen(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "provide frozen commit")
    subprocess.run(["git", "diff", "--quiet", revision, "--", *FROZEN], cwd=HERE, check=True)
    protocol = development.measurement.file_sha(HERE / "SEARCH-PROTOCOL.md")
    require((HERE / "search-protocol.sha256").read_text().split() == [protocol, "SEARCH-PROTOCOL.md"],
            "recursive protocol digest disagrees")
    return protocol


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--engine-receipt", type=Path, required=True)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    result = {"frozen_commit": args.frozen_commit, "held_data_scored": False, "cases": {}, "failures": []}
    try:
        result["protocol_sha256"] = assert_frozen(args.frozen_commit)
        raw, missing = development.extract(args.source)
        cases = archive_cases(raw)
        engine = json.loads(args.engine_receipt.read_text())
        require(engine["evaluator_commit"] == args.frozen_commit and not engine["held_out_read"] and not engine["failures"],
                "unqualified or different frozen Engine probe")
        actual, controls = law_outputs(engine)
        result["law_parameters"] = {"actual_bytes": len(actual), "synthetic_control_bytes": len(controls),
                                    "probe_receipt_sha256": development.measurement.file_sha(args.engine_receipt)}
        if actual:
            cases["engine-proposal-parameters"] = bytes(actual)
        if controls:
            cases["synthetic-law-parameter-control"] = bytes(controls)
        cases["synthetic-repeated-phrase-control"] = b"\x28\xb5\x2f\xfd" * 32
        args.artifacts.mkdir(parents=True, exist_ok=True)
        result.update(source_sha256=development.SOURCE_SHA, input_sha256=sha(raw),
                      missing_voltage=missing, source_rows=development.SAMPLES, platform=platform.platform())
        for name, raw in cases.items():
            try:
                flat, winner, forced, trace = search(raw)
                selected, archive = measured_recipe(winner, raw)
                single, single_archive = measured_recipe(flat, raw)
                forced_rows = []
                for path, candidate in forced:
                    executed = None
                    if candidate is not None:
                        tested, _ = measured_recipe(candidate, raw)
                        executed = tested
                    forced_rows.append({"modes": [MODES[mode] for mode in path], "result": executed})
                for axis, packed in (("winner", archive), ("flat", single_archive)):
                    (args.artifacts / f"{name}.{axis}.rcl").write_bytes(packed)
                result["cases"][name] = {
                    "source_bytes": len(raw), "source_sha256": sha(raw), "selected": selected,
                    "best_single_layer": single, "recursive_saves_bytes": single["wire_bytes"] - selected["wire_bytes"],
                    "forced": forced_rows, **trace,
                }
                if trace["failures"]:
                    result["failures"].extend({"case": name, **row} for row in trace["failures"])
            except (ValueError, OSError, RuntimeError, struct.error, zlib.error) as error:
                result["failures"].append({"case": name, "reason": str(error)})
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["process_peak_rss_bytes"] = rss if sys.platform == "darwin" else rss * 1024
        if result["process_peak_rss_bytes"] > CAP_RSS:
            result["failures"].append({"stage": "resources", "reason": "process peak RSS exceeded 64 MiB"})
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        result["failures"].append({"stage": "preflight", "reason": str(error)})
    args.receipt.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{len(result['cases'])} cases, {len(result['failures'])} failures")
    if result["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
