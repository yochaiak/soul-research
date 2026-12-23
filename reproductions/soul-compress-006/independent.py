#!/usr/bin/env python3
"""Reproduce the COMPRESS-006 centered index representation independently."""

import argparse
import hashlib
import importlib.util
import itertools
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "soul-compress-004" / "receipts" / "independent.json"
FRAME_SIZES = (64, 256, 1024, 4096)
CLAIMS = {64: 44, 256: 18, 1024: 7}
MODE = 3


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact frozen commit")
    digest = hashlib.sha256((HERE / "PROTOCOL.md").read_bytes()).hexdigest()
    ref = subprocess.check_output(["git", "show", f"{revision}:reproductions/soul-compress-006/PROTOCOL.md"],
                                  cwd=HERE)
    require(hashlib.sha256(ref).hexdigest() == digest, "protocol differs from frozen commit")
    return digest


def pack_index(lengths):
    require(bool(lengths) and all(0 < value <= 65_535 for value in lengths),
            "expected positive nonempty u16 lengths")
    lowest, highest = min(lengths), max(lengths)
    width = (highest - lowest).bit_length()
    packed = sum((value - lowest) << (slot * width) for slot, value in enumerate(lengths))
    return struct.pack("<BHB", MODE, lowest, width) + packed.to_bytes((len(lengths) * width + 7) // 8, "little")


def unzip_index(blob, count):
    require(count > 0 and len(blob) >= 4, "invalid index boundaries")
    tag, minimum, width = struct.unpack("<BHB", blob[:4])
    available = int.from_bytes(blob[4:], "little")
    require(tag == MODE and minimum > 0 and 0 <= width <= 16,
            "invalid index tag, minimum or width")
    require(len(blob[4:]) == (width * count + 7) // 8 and not available >> (width * count),
            "invalid index extent or padding")
    mask = (1 << width) - 1
    lengths = tuple(minimum + ((available >> (slot * width)) & mask) for slot in range(count))
    require(max(lengths) <= 65_535 and min(lengths) == minimum
            and (max(lengths) - minimum).bit_length() == width, "noncanonical index")
    return tuple(itertools.accumulate(lengths))


def uleb128(value):
    words = bytearray()
    while value >= 128:
        words.append((value % 128) | 128)
        value //= 128
    words.append(value)
    return bytes(words)


def read_uleb128(wire, count):
    values, current, magnitude = [], 0, 1
    for byte in wire:
        current += (byte % 128) * magnitude
        if byte < 128:
            values.append(current)
            current, magnitude = 0, 1
        else:
            magnitude *= 128
            require(magnitude <= 2**35, "ULEB128 exceeds u32 bounds")
    require(len(values) == count and magnitude == 1 and
            wire == b"".join(uleb128(value) for value in values),
            "bad count, extent or canonical ULEB128")
    return tuple(values)


def entropy():
    path = HERE.parent / "soul-compress-004" / "verify.py"
    spec = importlib.util.spec_from_file_location("compress006_parent_entropy_adapter", path)
    library = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(library)
    return library.ADAPTER


def check_one(frame_size, lengths, full_size, backend):
    require(len(lengths) == 4096 // frame_size and all(0 < n <= 65_535 for n in lengths),
            "frame count or range differs")
    delta = tuple(lengths[:-1])
    offsets = tuple(itertools.accumulate(delta))
    raw = struct.pack(f"<{len(offsets)}I", *offsets)
    if not delta:
        return {
            "source_u32_offset_bytes": 0, "indexed_frames": 1, "transmitted_offsets": 0,
            "complete_centered_bytes": 0, "complete_dfa4_replacement_bytes": full_size,
            "comparators_complete_table_bytes": dict.fromkeys(
                ("legacy", "tagged_u32", "u16_deltas", "uleb128_deltas", "centered",
                 "checkpointed", "zstd_u32", "absolute_u16"), 0),
            "exact": True,
        }
    table = pack_index(delta)
    result = unzip_index(table, len(delta))
    require(result == offsets and sum(lengths) - result[-1] == lengths[-1],
            "offset or inferred last-frame reconstruction failed")
    uleb = b"".join(uleb128(value) for value in delta)
    require(tuple(itertools.accumulate(read_uleb128(uleb, len(delta)))) == offsets,
            "canonical unsigned variable-byte offsets disagree")
    narrow = struct.pack(f"<{len(delta)}H", *delta)
    require(tuple(itertools.accumulate(struct.unpack(f"<{len(delta)}H", narrow))) == offsets,
            "u16 delta offsets disagree")
    u16_offsets = struct.pack(f"<{len(offsets)}H", *offsets)
    require(struct.unpack(f"<{len(offsets)}H", u16_offsets) == offsets, "absolute u16 offsets disagree")
    body = backend.BACKEND._deflate(raw)
    require(backend._inflate(body, len(raw)) == raw, "entropy offset inverse differs")
    checkpoint_indices = tuple(range(8, len(delta), 8))
    paid = struct.pack(f"<{len(checkpoint_indices)}I", *(offsets[i - 1] for i in checkpoint_indices))
    settled = dict(zip(checkpoint_indices, struct.unpack(f"<{len(checkpoint_indices)}I", paid), strict=True))
    settled[0] = 0
    all_offsets = (0, *offsets, sum(lengths))

    def position(endpoint):
        if endpoint == len(lengths):
            return sum(lengths), set()
        anchor = max(index for index in settled if index <= endpoint)
        selected = range(anchor, endpoint)
        return settled[anchor] + sum(delta[i] for i in selected), set(selected)

    max_checkpointed = 0
    for frame in range(len(lengths)):
        start, s = position(frame)
        end, e = position(frame + 1)
        require((start, end) == all_offsets[frame:frame + 2], "checkpointed frame seek differs")
        max_checkpointed = max(max_checkpointed, len(s | e))
    sizes = {
        "legacy": len(raw), "tagged_u32": 1 + len(raw), "u16_deltas": 1 + len(narrow),
        "uleb128_deltas": 1 + len(uleb), "centered": len(table), "checkpointed": len(table) + len(paid),
        "zstd_u32": 1 + len(body), "absolute_u16": 1 + len(u16_offsets),
    }
    width = table[3]
    return {
        "source_u32_offset_bytes": len(raw),
        "indexed_frames": len(lengths),
        "transmitted_offsets": len(offsets),
        "frozen_tag_bytes": 1,
        "minimum_parameter_bytes": 2,
        "width_parameter_bytes": 1,
        "width_bits_per_delta": width,
        "padding_bits": 8 * (len(table) - 4) - width * len(delta),
        "packed_delta_bytes": len(table) - 4,
        "complete_centered_bytes": len(table),
        "complete_dfa4_replacement_bytes": full_size - len(raw) + len(table),
        "reported_centered_bytes": CLAIMS[frame_size],
        "reported_size_reproduced": len(table) == CLAIMS[frame_size],
        "comparators_complete_table_bytes": sizes,
        "best_comparator_bytes": min(sizes.values()),
        "table_sha256": hashlib.sha256(table).hexdigest(),
        "restored_u32_offsets_sha256": hashlib.sha256(raw).hexdigest(),
        "max_prefix_deltas_for_single_cold_offset": len(delta),
        "max_checkpointed_deltas_for_frame_endpoints": max_checkpointed,
        "exact": True,
    }


RCL_HEADER = struct.Struct("<4sIIB")
RCL_STEP = struct.Struct("<BI")
RCL_LIMIT = 16_384
RCL_MAX_LAYER = RCL_LIMIT * 8
RCL_MODULUS = 2**32


def rcl_words(data):
    require(len(data) % 4 == 0, "unaligned RCL1 integer stream")
    return struct.unpack(f"<{len(data) // 4}I", data)


def rcl_word_bytes(words):
    values = tuple(words)
    return struct.pack(f"<{len(values)}I", *values)


def rcl_unpacked(data, expected):
    require(len(data) >= 5 and expected % 4 == 0, "truncated RCL1 packed words")
    bottom, width = struct.unpack_from("<IB", data)
    count = expected // 4
    bits = data[5:]
    require(width <= 32 and len(bits) == (width * count + 7) // 8, "RCL1 packed extent differs")
    packed = int.from_bytes(bits, "little")
    require(packed >> (width * count) == 0, "RCL1 packed padding is nonzero")
    mask = (1 << width) - 1
    return tuple(bottom + (packed >> (i * width) & mask) for i in range(count))


def rcl_undo_bits(data, rows):
    require(len(data) == rows * 8 and all(bit in (0, 1) for bit in data), "bad expanded bit planes")
    return bytes(sum(bit << power for power, bit in enumerate(column))
                 for column in zip(*(data[start * rows:(start + 1) * rows] for start in range(8)), strict=True))


def rcl_undo_shuffle(data, count):
    require(count % 4 == 0 and len(data) == count, "bad shuffled words")
    width = count // 4
    lanes = [data[start * width:(start + 1) * width] for start in range(4)]
    return bytes(value for row in zip(*lanes, strict=True) for value in row)


def rcl_inverse(code, data, count, backend):
    require(0 <= count <= RCL_MAX_LAYER, "RCL1 inverse byte cap exceeded")
    if code == 1:
        result = backend._inflate(data, count)
    elif code == 2:
        decompressor = zlib.decompressobj()
        result = decompressor.decompress(data, count + 1)
        require(decompressor.eof and not decompressor.unused_data and not decompressor.unconsumed_tail,
                "RCL1 zlib frame failed exactly-one-frame validation")
    elif code == 3:
        require(len(data) % 2 == 0, "partial byte run")
        pairs = tuple(struct.iter_unpack("<BB", data))
        require(all(run > 0 for run, _ in pairs) and sum(run for run, _ in pairs) == count,
                "bad byte run counts")
        result = b"".join(bytes([value]) * run for run, value in pairs)
    elif code == 4:
        result = rcl_undo_shuffle(data, count)
    elif code == 5:
        result = rcl_word_bytes(x % RCL_MODULUS for x in itertools.accumulate(rcl_words(data)))
    elif code == 6:
        result = rcl_word_bytes(((x // 2) if x % 2 == 0 else -(x // 2 + 1)) % RCL_MODULUS
                                for x in rcl_words(data))
    elif code == 7:
        result = rcl_undo_bits(data, count)
    elif code in (8, 9, 14):
        values = rcl_unpacked(data, count)
        if code == 9:
            signed = (x // 2 if x % 2 == 0 else -(x // 2 + 1) for x in values)
            values = (x % RCL_MODULUS for x in itertools.accumulate(signed))
        elif code == 14:
            require(all(x > 0 for x in values), "nonpositive packed index gap")
            values = itertools.accumulate(values)
        result = rcl_word_bytes(values)
    elif code == 10:
        require(len(data) >= 4, "truncated phrase")
        phrase = data[:4]
        cursor, result = 4, bytearray()
        while cursor < len(data):
            piece = data[cursor]
            cursor += 1
            if piece == 255:
                require(cursor < len(data) and data[cursor] in (0, 1), "bad phrase escape")
                result.extend(phrase if data[cursor] else b"\xff")
                cursor += 1
            else:
                result.append(piece)
            require(len(result) <= count, "phrase exceeds restored length")
        result = bytes(result)
    elif code == 11:
        require(count % 4 == 0 and data and (data[0], len(data)) in ((1, 17), (2, 25)),
                "invalid polynomial form")
        keys = tuple(x for (x,) in struct.iter_unpack("<q", data[1:]))
        base, delta = keys[:2]
        second = keys[2] if len(keys) == 3 else 0
        points = []
        for _ in range(count // 4):
            points.append(base)
            base += delta
            delta += second
        result = rcl_word_bytes(points)
    elif code == 12:
        require(count * 8 <= RCL_MAX_LAYER, "fused expanded bit planes exceed byte cap")
        result = rcl_undo_bits(backend._inflate(data, count * 8), count)
    elif code == 13:
        result = rcl_undo_shuffle(backend._inflate(data, count), count)
    else:
        raise ValueError(f"unknown RCL1 transform {code}")
    require(len(result) == count, "RCL1 inverse length differs")
    return result


def read_rcl1(wire, backend, meta):
    require(RCL_HEADER.size <= len(wire) <= RCL_MAX_LAYER + 28, "RCL1 archive length outside cap")
    magic, count, checksum, layers = RCL_HEADER.unpack_from(wire)
    require(magic == b"RCL1" and 0 <= layers <= 3 and count <= RCL_LIMIT, "invalid RCL1 header")
    edge = RCL_HEADER.size + layers * RCL_STEP.size
    require(edge <= len(wire) and len(wire) - edge <= RCL_MAX_LAYER, "invalid RCL1 header extent")
    steps = tuple(RCL_STEP.iter_unpack(wire[RCL_HEADER.size:edge]))
    require(not steps or steps[0][1] == count, "first layer differs from original length")
    require(len(wire) == meta["wire_bytes"] and hashlib.sha256(wire).hexdigest() == meta["archive_sha256"],
            "RCL1 native receipt archive identity differs")
    require(meta["outer_bytes"] == RCL_HEADER.size and meta["layer_descriptor_bytes"] == edge - RCL_HEADER.size
            and meta["payload_bytes"] == len(wire) - edge, "RCL1 accounting differs")
    require(steps == tuple((q["mode_id"], q["input_bytes"]) for q in meta["layers"]),
            "RCL1 layer instructions differ from receipt")
    decoded = wire[edge:]
    for code, expected in reversed(steps):
        decoded = rcl_inverse(code, decoded, expected, backend)
    require(len(decoded) == count and zlib.crc32(decoded) == checksum, "RCL1 reconstruction CRC differs")
    return decoded


def frozen_search(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "expected exact recursive freeze commit")
    wanted = subprocess.check_output(
        ["git", "show", f"{revision}:reproductions/soul-compress-006/SEARCH-PROTOCOL.md"], cwd=HERE,
    )
    local = (HERE / "SEARCH-PROTOCOL.md").read_bytes()
    require(local == wanted, "recursive protocol differs from freeze")
    return hashlib.sha256(wanted).hexdigest()


def expected_inputs(source, engine_receipt):
    from importlib.util import module_from_spec, spec_from_file_location

    def load(name, path):
        spec = spec_from_file_location(name, path)
        library = module_from_spec(spec)
        spec.loader.exec_module(library)
        return library

    previous = HERE.parent / "soul-compress-004"
    earlier = load("compress006_parent_dfa4", previous / "verify.py")
    extraction = load("compress006_independent_voltage", HERE.parent / "soul-compress-005" / "independent.py")
    registered = json.loads(PARENT.read_text())
    raw = extraction.derive_voltage(source)
    cases = {}
    for size in (64, 256, 1024, 4096):
        archive = earlier.encode(raw, size)
        require(hashlib.sha256(archive).hexdigest() == registered["sizes"][str(size)]["archive_sha256"],
                "recreated original DFA4 does not match frozen reference")
        layout = earlier._layout(io.BytesIO(archive))
        if len(layout.frame_lengths) > 1:
            cases[f"offsets-{size}"] = rcl_word_bytes(layout.frame_offsets[1:])
            cases[f"restart-words-{size}"] = rcl_word_bytes(layout.predecessors[1:])
        cases[f"frame-lengths-{size}"] = rcl_word_bytes(layout.frame_lengths)
        cases[f"compressed-frames-{size}"] = archive[layout.payload_base:]
        cases[f"complete-archive-{size}"] = archive
    cases["carried-residual-stream"] = earlier._residuals(raw)
    require(hashlib.sha256(cases["carried-residual-stream"]).hexdigest()
            == registered["sizes"]["64"]["residual_sha256"], "registered residual digest differs")
    engine = json.loads(engine_receipt.read_text())
    actual, controls = bytearray(), bytearray()

    for name, record in sorted(engine["engine_cases"].items()):
        label = name.encode("ascii")
        target = controls if name.startswith("control-") else actual
        for model in record["proposals"]:
            target.extend(bytes([len(label)]) + label)
            target.append(int(model["scope"] == "group"))
            target.extend(model["start"].to_bytes(2, "little"))
            target.extend(model["count"].to_bytes(2, "little"))
            target.append(model["degree"])
            target.extend(b"".join(coefficient.to_bytes(8, "little", signed=True)
                                   for coefficient in model["coefficients"]))
    if actual:
        cases["engine-proposal-parameters"] = bytes(actual)
    if controls:
        cases["synthetic-law-parameter-control"] = bytes(controls)
    cases["synthetic-repeated-phrase-control"] = bytes.fromhex("28b52ffd") * 32
    return cases

def audit_recursive(args):
    digest = frozen_search(args.frozen_commit)
    source = args.recursive_receipt.read_bytes()
    document = json.loads(source)
    require(document["frozen_commit"] == args.frozen_commit and document["protocol_sha256"] == digest
            and not document["held_data_scored"], "recursive candidate receipt pin or scope differs")
    require(re.fullmatch("[0-9a-f]{64}", document["input_sha256"]) is not None, "recursive input digest missing")
    backend = entropy()
    known = expected_inputs(args.source, args.engine_receipt)
    require(set(known) == set(document["cases"]), "producer and independent case sets differ")
    results = {}
    failures = []
    for name, observation in document["cases"].items():
        require(re.fullmatch(r"[a-z0-9-]+", name) is not None, "unexpected artifact name")
        outcomes = {}
        for label, key in (("flat", "best_single_layer"), ("winner", "selected")):
            try:
                wire = (args.artifacts / f"{name}.{label}.rcl").read_bytes()
                restored = read_rcl1(wire, backend, observation[key])
                require(restored == known[name] and len(restored) == observation["source_bytes"]
                        and hashlib.sha256(restored).hexdigest() == observation["source_sha256"],
                        "restored RCL1 differs from independently derived source bytes")
                outcomes[label] = {"exact": True, "complete_bytes": len(wire),
                                   "source_digest_match": True, "archive_digest_match": True}
            except (OSError, ValueError, struct.error, zlib.error) as error:
                failures.append({"case": name, "recipe": label, "reason": str(error)})
        if len(outcomes) == 2:
            difference = outcomes["flat"]["complete_bytes"] - outcomes["winner"]["complete_bytes"]
            require(difference == observation["recursive_saves_bytes"] and difference >= 0,
                    "invalid winning versus flat comparator delta")
            outcomes["recursive_gain_bytes"] = difference
        results[name] = outcomes
    previous = json.loads(args.receipt.read_text()) if args.receipt.exists() else {}
    previous["recursive_independent"] = {
        "frozen_commit": args.frozen_commit, "protocol_sha256": digest,
        "scored_receipt_sha256": hashlib.sha256(source).hexdigest(),
        "held_out_scored": False, "cases": results,
        "verified_recipes": sum(int("flat" in item) + int("winner" in item) for item in results.values()),
        "producer_failures": document["failures"], "failures": failures,
    }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(previous, indent=2) + "\n")
    print(f"{len(results)} recursive cases and {len(failures)} independent failures")
    if failures:
        sys.exit(1)


def synthetic():
    for delta in ((8,), (3, 3, 3), (100, 107, 102, 106), (1, 65_535)):
        actual = pack_index(delta)
        assert unzip_index(actual, len(delta)) == tuple(itertools.accumulate(delta))
    try:
        unzip_index(pack_index((10, 11))[:-1] + bytes([253]), 2)
    except ValueError:
        pass
    else:
        raise AssertionError("noncanonical padding passed")
    print("Independent centered-index synthetic inverse and padding checks passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--recursive-receipt", type=Path)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--engine-receipt", type=Path)
    args = parser.parse_args()
    if args.self_test:
        synthetic()
        return
    if not args.frozen_commit or not args.receipt:
        parser.error("scoring requires --frozen-commit and --receipt")
    if args.recursive_receipt or args.artifacts:
        if not all((args.recursive_receipt,args.artifacts,args.source,args.engine_receipt)):
            parser.error("recursive verification requires producer receipt, scratch artifacts, source and Engine receipt")
        audit_recursive(args)
        return
    digest = freeze(args.frozen_commit)
    source_bytes = PARENT.read_bytes()
    source = json.loads(source_bytes)
    backend = entropy()
    failures = []
    result = {}
    for size in FRAME_SIZES:
        try:
            frozen = source["sizes"][str(size)]
            result[str(size)] = check_one(size, frozen["frame_lengths"], frozen["archive_bytes"], backend)
        except (KeyError, TypeError, ValueError, struct.error) as error:
            failures.append({"frame_samples": size, "reason": str(error)})
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps({
        "frozen_commit": args.frozen_commit, "protocol_sha256": digest,
        "source_receipt_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "held_out_scored": False, "sizes": result, "failures": failures,
    }, indent=2) + "\n")
    for size, row in result.items():
        print(f"{size} samples: {row['source_u32_offset_bytes']} -> {row['complete_centered_bytes']} bytes")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
