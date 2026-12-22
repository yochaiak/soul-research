#!/usr/bin/env python3
"""Independent exact receiver and discovery witness for format-blind COMPRESS-015."""

import argparse
from collections import Counter
from functools import cache
from hashlib import sha1, sha256
import importlib.util
import json
from pathlib import Path
import re
import resource
import struct
import subprocess
import sys
from time import perf_counter_ns, time_ns
import zlib


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PREVIOUS = HERE.parent / "soul-compress-014/independent.py"
MAX_SOURCE = 1 << 20
MAX_ARCHIVE = 2 << 20
IDENTITY = (0, 0, 0)
BANDS = ((1, 32), (33, 512), (513, 4096))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(blob):
    return sha256(blob).hexdigest()


@cache
def previous():
    """Load the already independent native decoders by exact repository path."""
    spec = importlib.util.spec_from_file_location("compress015_verified_native_receiver", PREVIOUS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def deinterleave(data, stride):
    return b"".join(data[column::stride] for column in range(stride))


def interleave(data, stride):
    result = bytearray(len(data))
    rows, tail = divmod(len(data), stride)
    begin = 0
    for column in range(stride):
        end = begin + rows + (column < tail)
        result[column::stride] = data[begin:end]
        begin = end
    return bytes(result)


def differ(data, stride):
    shifted = data[stride:]
    return data[:stride] + bytes((a - b) % 256 for a, b in zip(shifted, data))


def sum_back(data, stride):
    result = bytearray(data)
    for i in range(stride, len(result)):
        result[i] = (result[i] + result[i - stride]) % 256
    return bytes(result)


def check_layout(layout):
    op, first, second = layout
    require((op == 0 and first == second == 0)
            or (op == 1 and 1 <= first <= 4096 and second == 0)
            or (op in (2, 3) and 2 <= first <= 4096 and second == 0)
            or (op == 4 and 1 <= first <= 32 < second <= 4096), "unrecognized or noncanonical layout fields")


def forward(data, layout):
    check_layout(layout)
    op, first, second = layout
    if op == 0:
        return data
    if op == 1:
        return differ(data, first)
    if op == 2:
        return deinterleave(data, first)
    if op == 3:
        return differ(deinterleave(data, first), 1)
    return differ(differ(data, first), second)


def inverse(data, layout):
    check_layout(layout)
    op, first, second = layout
    if op == 0:
        return data
    if op == 1:
        return sum_back(data, first)
    if op == 2:
        return interleave(data, first)
    if op == 3:
        return interleave(sum_back(data, 1), first)
    return sum_back(sum_back(data, second), first)


@cache
def log_q8(count):
    return (count ** 256).bit_length() - 1


def entropy(samples):
    counts = Counter(samples)
    n = sum(counts.values())
    return n * log_q8(n) - sum(count * log_q8(count) for count in counts.values())


def scan(prefix):
    top_lag = min(4096, len(prefix) // 4)
    sample_count = min(512, len(prefix) - top_lag) if top_lag else 0
    ends = [top_lag + i * (len(prefix) - top_lag) // sample_count for i in range(sample_count)]
    weights = []
    for lag in range(1, top_lag + 1):
        residuals = [(int(prefix[i]) - int(prefix[i - lag])) % 256 for i in ends]
        weights.append((entropy(residuals), sum(min(x, 256 - x) for x in residuals), lag))
    ranked = [sorted(t for t in weights if lower <= t[2] <= upper)[:4] for lower, upper in BANDS]
    lags = [[(lag, s, a) for s, a, lag in band] for band in ranked]
    candidates = {IDENTITY}
    for lag, _, _ in (witness for band in lags for witness in band):
        candidates.add((1, lag, 0))
        if lag > 1:
            candidates.update(((2, lag, 0), (3, lag, 0)))
    for a, _, _ in lags[0][:2]:
        for band in lags[1:]:
            for b, _, _ in band[:2]:
                candidates.add((4, a, b))
    return sorted(candidates), lags, top_lag, sample_count


def modal_points(sample):
    cut = len(sample) // 2
    observed = [Counter() for _ in range(256)]
    for index in range(1, cut):
        observed[sample[index - 1]][sample[index]] += 1
    eligible = []
    for x, counters in enumerate(observed):
        if counters:
            y = min(counters, key=lambda key: (-counters[key], key))
            support = counters[y]
            if support >= 3 and 2 * support >= sum(counters.values()):
                eligible.append((-support, x, y, sum(counters.values())))
    eligible.sort()
    return eligible, cut


def residual_score(values, formula):
    if formula is None:
        return entropy((values[i] - values[i - 1]) % 256 for i in range(1, len(values)))
    a, b, c, d = formula
    require(d > 0, "released denominator must be positive")
    residues = []
    for i in range(1, len(values)):
        x = int(values[i - 1])
        forecast = (a * x * x + b * x + c) // d
        forecast = 0 if forecast < 0 else 255 if forecast > 255 else forecast
        residues.append((int(values[i]) - forecast) % 256)
    return entropy(residues)


def candidate_proof(sample):
    eligible, cut = modal_points(sample)
    admitted = [[x, y] for _, x, y, _ in eligible[:4]]
    formula, refusal = (previous().fit_lagrange(admitted)
                        if len(admitted) == 4 else (None, "insufficient-modal-support"))
    fallback = residual_score(sample[cut:], None)
    predicted = residual_score(sample[cut:], formula) if formula else None
    return {
        "points": admitted, "formula": formula, "refusal": refusal,
        "adjacent_q8": fallback, "formula_q8": predicted,
        "score_q8": min(fallback, predicted) if predicted is not None else fallback,
        "order0_q8": entropy(sample[cut:]),
        "eligible_support": eligible,
    }


HEADER = struct.Struct("<4sBBHHII")
TRANSFORMATION_BYTES = 5
CODECS = dict(enumerate(("raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11", "xz_6", "xz_9e",
                       "lzma_9e", "bzip2_9", "xz_delta16_6", "xz_delta3_6", "pnm_png_9")))
CODEC_VERSIONS = {"zstd": "1.5.7", "brotli": "1.1.0", "xz": "5.8.4", "bzip2": "1.0.8", "ffmpeg": "8.1.1"}
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
ENGINE_SIZE = 473568
PREFIX = 16_384
RSS_BOUND = 128 << 20
ERRORS = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError,
          struct.error, zlib.error, subprocess.SubprocessError)


def parse_archive(blob):
    require(HEADER.size < len(blob) <= MAX_ARCHIVE, "FLR1 archive extent outside bounds")
    magic, codec_id, op, first, second, size, checksum = HEADER.unpack_from(blob)
    require(magic == b"FLR1" and codec_id in CODECS and 0 < size <= MAX_SOURCE,
            "invalid FLR1 framing or source extent")
    layout = (op, first, second)
    check_layout(layout)
    codec = CODECS[codec_id]
    require(codec != "pnm_png_9" or layout == IDENTITY, "PNM PNG requires the identity view")
    payload = blob[HEADER.size:]
    transformed = previous().decompress(codec, payload, size)
    restored = inverse(transformed, layout)
    require(len(restored) == size and zlib.crc32(restored) == checksum,
            "independent exact FLR1 extent or CRC differs")
    result = {
        "codec_id": codec_id, "codec": codec, "layout": list(layout),
        "header_bytes": HEADER.size, "transformation_bytes": TRANSFORMATION_BYTES,
        "metadata_bytes": HEADER.size - TRANSFORMATION_BYTES,
        "source_crc32": checksum, "source_bytes": size, "payload_bytes": len(payload),
        "complete_bytes": len(blob), "archive_sha256": digest(blob),
        "source_sha256": digest(restored), "transformed_sha256": digest(transformed),
    }
    if codec == "pnm_png_9":
        prefix_size = int.from_bytes(payload[:2], "little")
        result["native_payload_ledger"] = {
            "pnm_header_extent_bytes": 2, "pnm_header_bytes": prefix_size,
            "native_png_bytes": len(payload) - 2 - prefix_size,
        }
    return restored, result


def exact_zstd_payload(data):
    return subprocess.check_output(
        ("zstd", "-3", "-T1", "-M1MiB", "--check", "-q", "-c", f"--stream-size={len(data)}"),
        input=data, timeout=30,
    )


def prefix_trial_cost(prefix, layout):
    return HEADER.size + len(exact_zstd_payload(forward(prefix, layout)))


def read_extent(path, maximum):
    require(path.is_file() and not path.is_symlink(), f"source not a regular staged file: {path.name}")
    length = path.stat().st_size
    require(0 < length <= maximum, f"staged extent outside frozen cap: {path.name}")
    data = path.read_bytes()
    require(len(data) == length, f"staged extent changed during read: {path.name}")
    return data


def audit_identity(path, spec, measured, *, chronology=True):
    raw = read_extent(path, MAX_SOURCE)
    require(2 * PREFIX <= len(raw) and measured["bytes"] == len(raw) and measured["sha256"] == digest(raw)
            and (not chronology or 0 < measured["staged_ns"]),
            f"source identity or acquisition chronology differs: {path.name}")
    if "bytes" in spec:
        require(spec["bytes"] == len(raw), f"registered exact source extent differs: {path.name}")
    if "sha256" in spec:
        require(spec["sha256"] == measured["sha256"], f"registered SHA256 differs: {path.name}")
    if "git_blob" in spec:
        git_object = b"blob " + str(len(raw)).encode("ascii") + b"\x00" + raw
        require(sha1(git_object, usedforsecurity=False).hexdigest() == spec["git_blob"],
                f"registered Git object differs: {path.name}")
    return raw


def audit_archive(path, measured, original, layout, codec):
    encoded = read_extent(path, MAX_ARCHIVE)
    restored, proof = parse_archive(encoded)
    require(restored == original and proof["layout"] == list(layout) and proof["codec"] == codec,
            f"whole original bytes, registered codec or locked layout differ: {path.name}")
    for key in ("codec_id", "codec", "layout", "complete_bytes", "header_bytes", "payload_bytes",
                "archive_sha256", "source_sha256", "transformation_bytes", "metadata_bytes"):
        require(proof[key] == measured[key], f"paid {key} differs: {path.name}")
    for direction in ("encode", "decode"):
        total = measured[f"{direction}_ns"]
        child = measured[f"{direction}_child_ns"]
        rss = measured[f"{direction}_child_rss_bytes"]
        require(0 < total <= 90 * 10**9 and 0 <= child <= total, f"{direction} work bound differs: {path.name}")
        require((child == rss == 0) if codec == "raw" else (0 < child and 0 < rss <= 1024**3),
                f"{direction} child evidence differs: {path.name}")
    if codec == "zstd_3":
        expected = exact_zstd_payload(forward(original, layout))
        require(encoded[HEADER.size:] == expected, f"independent exact Zstd archive differs: {path.name}")
    return proof


def geometry_witness(prefix, observed):
    layouts, bands, lags, samples = scan(prefix)
    proof = {"layouts": [list(t) for t in layouts],
             "bands": [[list(trial) for trial in band] for band in bands],
             "compared_lags": lags, "pair_count": samples}
    require(observed == proof, "opaque geometry contenders or lag-search witness differs")
    return layouts


def rank_witness(prefix, layouts, observed):
    detailed, ordinary_symbols = [], []
    attempted = 0
    for layout in layouts:
        sample = forward(prefix, layout)
        data = candidate_proof(sample)
        support = [{"x": x, "y": y, "modal_count": -frequency, "observations": total}
                   for frequency, x, y, total in data["eligible_support"][:4]]
        attempted += len(support) == 4
        formula_won = data["formula_q8"] is not None and data["formula_q8"] < data["adjacent_q8"]
        detailed.append({"layout": list(layout), "eligible_modes": len(data["eligible_support"]), "support": support,
                         "law": data["formula"], "refusal": data["refusal"], "law_score_q8": data["formula_q8"],
                         "fallback_score_q8": data["adjacent_q8"], "best_score_q8": data["score_q8"],
                         "predictor": "law" if formula_won else "repeat_previous"})
        ordinary_symbols.append({"layout": list(layout), "best_score_q8": data["order0_q8"]})

    def ranked(records):
        return [item["layout"] for item in sorted(records, key=lambda item: (item["best_score_q8"], item["layout"]))]

    matched = ranked(detailed)
    order_zero = ranked(ordinary_symbols)
    size = len(prefix)
    expected = {"candidate_count": len(layouts), "sample_bytes": size, "train_bytes": size // 2,
                "score_bytes": size - size // 2, "eligible_pilots": attempted}
    require(all(observed[key] == value for key, value in expected.items())
            and 0 <= observed["preflight_ns"] <= 90 * 10**9 and 0 <= observed["preparation_ns"] <= 90 * 10**9,
            "nomination scope or preparation work differs")
    for side in ("engine", "direct"):
        arm = observed[side]
        require(arm["candidates"] == detailed and arm["ranked"] == matched
                and 0 <= arm["fit_ns"] <= 90 * 10**9 and 0 <= arm["proxy_ns"] <= 90 * 10**9,
                f"{side} modal, residual, rank or resource evidence differs")
        actual_engine = side == "engine"
        require(arm["engine_revision"] == (ENGINE_REVISION if actual_engine else None)
                and arm["engine_binary_sha256"] == (ENGINE_SHA256 if actual_engine else None),
                f"{side} reported wrong Engine identity")
        batches = arm["engine_batches"]
        require(len(batches) == (1 if actual_engine and attempted else 0)
                and sum(row["fits"] for row in batches) == (attempted if actual_engine else 0)
                and all(0 < row["fits"] <= 64 and 0 < row["wall_ns"] <= 10 * 10**9
                        and 0 < row["peak_rss_bytes"] <= 1024**3 for row in batches),
                f"{side} released Engine fit count or resource bound differs")
    require(observed["order0"]["candidates"] == ordinary_symbols and observed["order0"]["ranked"] == order_zero
            and 0 <= observed["order0"]["proxy_ns"] <= 90 * 10**9, "independent marginal-entropy rank differs")
    return {"engine": matched, "direct": matched, "order0": order_zero}


FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "sources.json", "run.py", "geometry.py", "nomination.py", "independent.py",
    "../soul-compress-014/whole_codecs.py", "../soul-compress-014/layout_wire.py",
    "../soul-compress-014/independent.py", "../soul-compress-013/external_codecs.py",
    "../soul-compress-013/external_engine.py", "../soul-compress-013/external-engine/Cargo.toml",
    "../soul-compress-013/external-engine/Cargo.lock", "../soul-compress-013/external-engine/src/main.rs",
)


def check_freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "full frozen Git commit required")
    commit_text = subprocess.check_output(("git", "show", "-s", "--format=%B", revision), cwd=ROOT, text=True)
    require("Signed-off-by: " in commit_text, "frozen commit requires DCO sign-off")
    for item in FROZEN:
        here = (HERE / item).resolve()
        repo_path = here.relative_to(ROOT)
        freeze = subprocess.check_output(("git", "show", f"{revision}:{repo_path}"), cwd=ROOT)
        require(freeze == here.read_bytes(), f"frozen dependency differs: {item}")
    protocol = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"], "protocol digest differs")
    return protocol, digest((HERE / "sources.json").read_bytes())


def check_engine(measured):
    expected = {"revision": ENGINE_REVISION, "sha256": ENGINE_SHA256, "encoder_binary_bytes": ENGINE_SIZE}
    require(measured == expected, "released Engine receiver identity differs")
    binary = HERE.parent / "soul-compress-013/external-engine/target/release/compress013-engine"
    actual = read_extent(binary, ENGINE_SIZE)
    require(len(actual) == ENGINE_SIZE and digest(actual) == ENGINE_SHA256, "independent Engine bridge differs")


def layout_key(layout):
    return "-".join(str(value) for value in layout)


def trial_proof(prefix, expected_layout, receipt):
    transformed = forward(prefix, expected_layout)
    payload = exact_zstd_payload(transformed)
    encoded = HEADER.pack(b"FLR1", 1, *expected_layout, len(prefix), zlib.crc32(prefix)) + payload
    restored, proof = parse_archive(encoded)
    require(restored == prefix and receipt["layout"] == proof["layout"] and receipt["complete_bytes"] == len(encoded)
            and receipt["archive_sha256"] == digest(encoded) and receipt["transformed_sha256"] == digest(transformed),
            f"opaque development trial differs: {layout_key(expected_layout)}")
    require(0 < receipt["encode_ns"] <= 30 * 10**9 and 0 < receipt["peak_rss_bytes"] <= 1024**3,
            f"opaque discovery trial exceeded bound: {layout_key(expected_layout)}")
    return proof


def choices_proof(layouts, ranks, trials):
    sets = {side: list(ranks[side][:8]) for side in ("engine", "direct", "order0")}
    sets["exact_prefix"] = [list(layout) for layout in layouts]
    sets["engine_off"] = [list(IDENTITY)]
    results = {}
    for side, considered in sets.items():
        winner = min(considered, key=lambda layout: (trials[layout_key(layout)]["complete_bytes"], layout))
        results[side] = {"layout": winner, "considered": considered,
                         "paid_prefix_bytes": trials[layout_key(winner)]["complete_bytes"]}
    return results


def pnm_shape_from_archive(path):
    encoded = read_extent(path, MAX_ARCHIVE)
    magic, codec_id, op, first, second, size, _ = HEADER.unpack_from(encoded)
    require(magic == b"FLR1" and codec_id == 11 and (op, first, second) == IDENTITY,
            "positive known-geometry proof requires exact PNM control")
    header_at = HEADER.size + 2
    count = int.from_bytes(encoded[HEADER.size:header_at], "little")
    header = encoded[header_at:header_at + count]
    columns, rows, channels = previous().pnm_geometry(header)
    require(0 < count < size and count + columns * rows * channels == size,
            "known PNM geometry or exact file extent differs")
    return {"width": columns, "height": rows, "channels": channels,
            "raster_offset": count, "row_bytes": columns * channels}


def verify_discovery(plan, primary, directory, lock):
    require(set(plan) == set(primary["members"]) == set(lock["members"]), "discovery sample membership differs")
    source_dir = directory / "sources"
    require({path.name for path in source_dir.iterdir()} == {f"{name}.source" for name in plan},
            "whole source files differ from the research register")
    require(not (directory / "archives").exists(), "whole-file encoding emerged before independent prefix lock approval")
    check_engine(primary["engine"])
    outputs = {}
    for name, spec in plan.items():
        member = primary["members"][name]
        original = audit_identity(source_dir / f"{name}.source", spec, member["input"])
        prefix = original[:PREFIX]
        require(len(original) > len(prefix) == PREFIX and 0 < member["wall_ns"] <= 90 * 10**9
                and member["input"]["staged_ns"] <= lock["locked_unix_ns"]
                and member["prefix_sha256"] == digest(prefix), f"opaque prefix extent or chronology differs: {name}")
        layouts = geometry_witness(prefix, member["probe"])
        ranks = rank_witness(prefix, layouts, member["nomination"])
        require(set(member["trials"]) == {layout_key(layout) for layout in layouts},
                f"exact contender trial membership differs: {name}")
        trials = {layout_key(layout): trial_proof(prefix, layout, member["trials"][layout_key(layout)])
                  for layout in layouts}
        choices = choices_proof(layouts, ranks, trials)
        require(member["choices"] == choices, f"prefix-sized paid score winner differs: {name}")
        locked = {"source_sha256": digest(original), "prefix_sha256": digest(prefix),
                  "layouts": {side: row["layout"] for side, row in choices.items()}}
        require(lock["members"][name] == locked, f"prospective layout commitment differs: {name}")
        outputs[name] = {"prefix_sha256": digest(prefix), "source_sha256": digest(original),
                         "suffix_bytes": len(original) - PREFIX, "choices": choices,
                         "geometry_bands": member["probe"]["bands"], "audited_trials": len(trials)}
    require(len({m["source_sha256"] for m in outputs.values()}) == len(outputs), "study includes duplicate source bytes")
    return outputs


def evaluate_member(directory, name, spec, row, locked):
    archive_dir = directory / "archives" / name
    original = audit_identity(directory / "sources" / f"{name}.source", spec, row["input"], chronology=False)
    require(digest(original) == locked["source_sha256"] and digest(original[:PREFIX]) == locked["prefix_sha256"]
            and 0 < row["peak_rss_bytes"] <= RSS_BOUND,
            f"whole source or precommitted prefix changed: {name}")
    native = {codec: (IDENTITY, codec) for codec in CODECS.values() if spec["pnm"] or codec != "pnm_png_9"}
    expected = {**native, **{side: (layout, "zstd_3") for side, layout in locked["layouts"].items()},
                "fixed_lane3_delta": ((3, 3, 0), "zstd_3")}
    shape = None
    if spec["pnm"]:
        shape = pnm_shape_from_archive(archive_dir / "pnm_png_9.flr1")
        expected["known_row_delta"] = ((1, shape["row_bytes"], 0), "zstd_3")
    require(shape == row["raster_assessment"], f"downstream raster assessment differs: {name}")
    require(set(row["arms"]) == set(expected)
            and {file.name for file in archive_dir.iterdir()} == {f"{arm}.flr1" for arm in expected},
            f"unexpected whole-file archive scope: {name}")
    archives = {arm: audit_archive(archive_dir / f"{arm}.flr1", row["arms"][arm], original, layout, codec)
                for arm, (layout, codec) in expected.items()}
    costs = {arm: evidence["complete_bytes"] for arm, evidence in archives.items()}
    strongest_native = min(native, key=lambda arm: (costs[arm], arm))
    fixed = tuple(arm for arm in ("fixed_lane3_delta", "known_row_delta") if arm in costs)
    strongest_ordinary = min((*native, *fixed), key=lambda arm: (costs[arm], arm))
    comparisons = {
        "complete_bytes": costs, "strongest_ordinary": strongest_ordinary, "strongest_native": strongest_native,
        "engine_minus_matched_direct": costs["engine"] - costs["direct"],
        "engine_minus_order0": costs["engine"] - costs["order0"],
        "engine_minus_disabled": costs["engine"] - costs["engine_off"],
        "engine_minus_exact_prefix": costs["engine"] - costs["exact_prefix"],
        "engine_minus_strongest_ordinary": costs["engine"] - costs[strongest_ordinary],
        "engine_minus_fixed_lane3": costs["engine"] - costs["fixed_lane3_delta"],
    }
    if shape is not None:
        comparisons["engine_minus_known_row"] = costs["engine"] - costs["known_row_delta"]
    return {"input": row["input"], "known_raster_geometry": shape, "archives": archives,
            "comparisons": comparisons}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", required=True, choices=("discover", "evaluate"))
    cli.add_argument("--frozen-commit", required=True)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--primary", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    cli.add_argument("--lock-sha")
    cli.add_argument("--discover-audit", type=Path)
    args = cli.parse_args()
    if args.receipt.exists():
        cli.error("independent receipt output must be a new file")
    started = perf_counter_ns()
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "members": {}, "failures": []}
    try:
        protocol, registry = check_freeze(args.frozen_commit)
        identity = {"frozen_commit": args.frozen_commit, "protocol_sha256": protocol, "registry_sha256": registry}
        plan = json.loads((HERE / "sources.json").read_bytes())
        raw = args.primary.read_bytes()
        primary = json.loads(raw)
        lock_raw = (args.scratch / "selection-lock.json").read_bytes()
        lock = json.loads(lock_raw)
        locked_sha = digest(lock_raw)
        result.update(identity, primary_receipt_sha256=digest(raw), lock_sha256=locked_sha,
                      primary_failures=primary["failures"])
        require(all(primary[key] == lock[key] == value for key, value in identity.items())
                and primary["phase"] == args.phase and primary["python"] == "3.11.13"
                and primary["codec_versions"] == CODEC_VERSIONS
                and 0 < primary["peak_rss_bytes"] <= RSS_BOUND, "frozen receiver, protocol or resource identity differs")
        if args.phase == "discover":
            require(not result["primary_failures"] and lock["discover_receipt_sha256"] == digest(raw),
                    "selection lock does not bind this completed discovery")
            result["members"] = verify_discovery(plan, primary, args.scratch, lock)
        else:
            require(args.lock_sha == locked_sha == primary["lock_sha256"] and args.discover_audit is not None,
                    "whole evaluation requires independent approval of unchanged selection lock")
            approved_raw = args.discover_audit.read_bytes()
            approved = json.loads(approved_raw)
            require(all(approved[key] == value for key, value in identity.items()) and approved["phase"] == "discover"
                    and approved["lock_sha256"] == locked_sha and not approved["failures"] and not approved["primary_failures"]
                    and approved["primary_receipt_sha256"] == lock["discover_receipt_sha256"]
                    and set(approved["members"]) == set(lock["members"]) == set(plan)
                    and 0 < lock["locked_unix_ns"] <= approved["completed_unix_ns"] <= primary["evaluation_started_unix_ns"],
                    "independent discovery prerequisite, source set or chronology differs")
            result["discover_audit_sha256"] = digest(approved_raw)
            require(set(primary["members"]) <= set(plan), "unregistered whole evaluation source")
            for name, spec in plan.items():
                try:
                    result["members"][name] = evaluate_member(
                        args.scratch, name, spec, primary["members"][name], lock["members"][name],
                    )
                except ERRORS as error:
                    result["failures"].append({"member": name, "reason": str(error)})
    except ERRORS as error:
        result["failures"].append({"stage": args.phase, "reason": str(error)})
    result["exact_archives"] = sum(len(m.get("archives", {})) for m in result["members"].values())
    result["exact_prefix_trials"] = sum(m.get("audited_trials", 0) for m in result["members"].values())
    result["wall_ns"] = perf_counter_ns() - started
    result["completed_unix_ns"] = time_ns()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    if not result["failures"] and args.phase == "evaluate" and result["exact_archives"] != 89:
        result["failures"].append({"stage": args.phase, "reason": "expected 89 independently checked whole archives"})
    args.receipt.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with args.receipt.open("x") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(f"{result['exact_prefix_trials']} independently re-encoded prefix trials, "
          f"{result['exact_archives']} exact whole archives, {len(result['failures'])} audit failures")
    return bool(result["failures"] or result.get("primary_failures"))


if __name__ == "__main__":
    sys.exit(main())
