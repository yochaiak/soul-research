#!/usr/bin/env python3
"""Independent whole-file receiver and transfer/selection witness for COMPRESS-016."""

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
PRIOR = HERE.parent / "soul-compress-015/independent.py"
HEADER = struct.Struct("<4sBBHHHII")
IDENTITY = (0, 0, 0, 0)
MAX_SOURCE = 1 << 20
MAX_ARCHIVE = 2 << 20
RSS_LIMIT = 128 << 20
PREFIX = 16_384
TRANSFORMATION_BYTES = 7
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
ENGINE_SIZE = 473568
CODECS = dict(enumerate(("raw", "zstd_3", "zstd_19", "brotli_5", "brotli_11", "xz_6", "xz_9e",
                        "lzma_9e", "bzip2_9", "xz_delta16_6", "xz_delta3_6", "pnm_png_9")))
CODEC_VERSIONS = {"zstd": "1.5.7", "brotli": "1.1.0", "xz": "5.8.4", "bzip2": "1.0.8", "ffmpeg": "8.1.1"}
ERRORS = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError,
          struct.error, zlib.error, subprocess.SubprocessError)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


@cache
def prior():
    """Existing independent native receivers and rational-fit proofs."""
    spec = importlib.util.spec_from_file_location("compress016_independent_prior", PRIOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_layout(layout):
    op, origin, step, row = layout
    require((op == 0 and (origin, step, row) == (0, 0, 0))
            or (op in (1, 2, 3) and 0 <= origin <= 4096 and 1 <= step <= 32 < row <= 4096),
            "unrecognized or noncanonical alignment descriptor")


def horizontal(data, step, row, undo):
    output = bytearray(data)
    for left in range(0, len(data), row):
        end = min(left + row, len(data))
        for i in range(left + step, end):
            if undo:
                output[i] = (output[i] + output[i - step]) % 256
            else:
                output[i] = (data[i] - data[i - step]) % 256
    return bytes(output)


def forward(data, layout):
    check_layout(layout)
    op, origin, step, row = layout
    if op == 0:
        return data
    rest = data[origin:]
    if op in (1, 3):
        rest = horizontal(rest, step, row, False)
    if op in (2, 3):
        rest = prior().differ(rest, row)
    return data[:origin] + rest


def inverse(data, layout):
    check_layout(layout)
    op, origin, step, row = layout
    if op == 0:
        return data
    rest = data[origin:]
    if op in (2, 3):
        rest = prior().sum_back(rest, row)
    if op in (1, 3):
        rest = horizontal(rest, step, row, True)
    return data[:origin] + rest


def read_extent(path, maximum):
    require(path.is_file() and not path.is_symlink(), f"not a regular staged file: {path.name}")
    size = path.stat().st_size
    require(0 < size <= maximum, f"staged extent outside bound: {path.name}")
    raw = path.read_bytes()
    require(len(raw) == size, f"staged extent changed during read: {path.name}")
    return raw


def audit_identity(path, spec, measured):
    data = read_extent(path, MAX_SOURCE)
    require(len(data) > PREFIX and measured["bytes"] == len(data) and measured["sha256"] == digest(data),
            f"staged source identity differs: {path.name}")
    if "bytes" in spec:
        require(spec["bytes"] == len(data), f"registry byte extent differs: {path.name}")
    if "sha256" in spec:
        require(spec["sha256"] == measured["sha256"], f"registry SHA256 differs: {path.name}")
    if "git_blob" in spec:
        original = f"blob {len(data)}\0".encode("ascii") + data
        require(sha1(original, usedforsecurity=False).hexdigest() == spec["git_blob"],
                f"registry Git object differs: {path.name}")
    return data


def archive_data(blob):
    require(HEADER.size < len(blob) <= MAX_ARCHIVE, "AXR1 archive extent outside bound")
    magic, codec, op, origin, step, row, size, checksum = HEADER.unpack_from(blob)
    require(magic == b"AXR1" and codec in CODECS and 0 < size <= MAX_SOURCE, "invalid AXR1 header or extent")
    layout = (op, origin, step, row)
    check_layout(layout)
    require(codec != 11 or layout == IDENTITY, "exact PNM control must retain its identity layout")
    payload = blob[HEADER.size:]
    transformed = prior().previous().decompress(CODECS[codec], payload, size)
    original = inverse(transformed, layout)
    require(len(original) == size and zlib.crc32(original) == checksum,
            "independently reconstructed extent or AXR1 CRC disagrees")
    result = {
        "layout": list(layout), "codec": CODECS[codec], "codec_id": codec,
        "header_bytes": HEADER.size, "transformation_bytes": TRANSFORMATION_BYTES,
        "metadata_bytes": HEADER.size - TRANSFORMATION_BYTES, "payload_bytes": len(payload),
        "complete_bytes": len(blob), "archive_sha256": digest(blob), "source_sha256": digest(original),
    }
    if codec == 11:
        extent = int.from_bytes(payload[:2], "little")
        result["native_payload_ledger"] = {"pnm_header_extent_bytes": 2, "pnm_header_bytes": extent,
                                           "native_png_bytes": len(payload) - 2 - extent}
    return original, result


def audit_archive(path, measured, original, layout, codec):
    blob = read_extent(path, MAX_ARCHIVE)
    reconstructed, proof = archive_data(blob)
    require(reconstructed == original and proof["layout"] == list(layout) and proof["codec"] == codec,
            f"original bytes, declared codec or locked layout changed: {path.name}")
    for key in ("layout", "codec", "codec_id", "archive_sha256", "source_sha256", "complete_bytes",
                "header_bytes", "transformation_bytes", "metadata_bytes", "payload_bytes"):
        require(measured[key] == proof[key], f"paid {key} differs: {path.name}")
    for direction in ("encode", "decode"):
        total = measured[f"{direction}_ns"]
        child = measured[f"{direction}_child_ns"]
        peak = measured[f"{direction}_child_rss_bytes"]
        require(0 < total <= 90 * 10**9 and 0 <= child <= total, f"{direction} wall evidence differs: {path.name}")
        require((child == peak == 0) if codec == "raw" else (child > 0 and 0 < peak <= 1024**3),
                f"{direction} child evidence differs: {path.name}")
    if codec == "zstd_3":
        expected_payload = prior().exact_zstd_payload(forward(original, layout))
        require(blob[HEADER.size:] == expected_payload, f"independent deterministic Zstd3 packet differs: {path.name}")
    return proof


def known_pnm(path):
    blob = read_extent(path, MAX_ARCHIVE)
    magic, codec, op, origin, step, row, size, _ = HEADER.unpack_from(blob)
    require(magic == b"AXR1" and codec == 11 and (op, origin, step, row) == IDENTITY,
            "known geometry must follow the exact PNM control")
    early = HEADER.size + 2
    header_bytes = int.from_bytes(blob[HEADER.size:early], "little")
    header = blob[early:early + header_bytes]
    width, height, channels = prior().previous().pnm_geometry(header)
    require(size == header_bytes + width * height * channels, "known raster extent differs")
    return {"width": width, "height": height, "step_bytes": channels, "bits_per_pixel": channels * 8,
            "raster_offset": header_bytes, "row_bytes": width * channels}


def key_for(layout):
    return "-".join(str(x) for x in layout)


def trial_proof(prefix, layout, primary):
    material = forward(prefix, layout)
    payload = prior().exact_zstd_payload(material)
    packet = HEADER.pack(b"AXR1", 1, *layout, len(prefix), zlib.crc32(prefix)) + payload
    decoded, proof = archive_data(packet)
    require(decoded == prefix and primary["layout"] == list(layout)
            and primary["complete_bytes"] == len(packet) and primary["archive_sha256"] == digest(packet)
            and primary["transformed_sha256"] == digest(material),
            f"exact paid prefix contender differs: {key_for(layout)}")
    require(0 < primary["encode_ns"] <= 30 * 10**9 and 0 < primary["peak_rss_bytes"] <= 1024**3,
            f"paid prefix contender resources outside limits: {key_for(layout)}")
    return proof


def entropy(counts):
    size = sum(counts.values())
    return size * prior().log_q8(size) - sum(n * prior().log_q8(n) for n in counts.values())


def rank_witness(prefix, layouts, measured):
    full_witness = []
    ordinary = []
    eligible = 0
    for layout in layouts:
        prediction = prior().candidate_proof(forward(prefix, layout))
        support = [{"x": x, "y": y, "modal_count": -frequency, "observations": count}
                   for frequency, x, y, count in prediction["eligible_support"][:4]]
        eligible += len(support) == 4
        improves = prediction["formula_q8"] is not None and prediction["formula_q8"] < prediction["adjacent_q8"]
        full_witness.append({
            "layout": list(layout), "eligible_modes": len(prediction["eligible_support"]),
            "support": support, "law": prediction["formula"], "refusal": prediction["refusal"],
            "law_score_q8": prediction["formula_q8"], "fallback_score_q8": prediction["adjacent_q8"],
            "best_score_q8": prediction["score_q8"], "predictor": "law" if improves else "repeat_previous",
        })
        ordinary.append({"layout": list(layout), "best_score_q8": prediction["order0_q8"]})

    def ranked(rows):
        return [record["layout"] for record in sorted(rows, key=lambda x: (x["best_score_q8"], x["layout"]))]

    matched = ranked(full_witness)
    marginal = ranked(ordinary)
    expected = {"candidate_count": len(layouts), "sample_bytes": len(prefix), "train_bytes": len(prefix) // 2,
                "score_bytes": len(prefix) - len(prefix) // 2, "eligible_pilots": eligible}
    require(all(measured[k] == v for k, v in expected.items()) and
            all(0 <= measured[k] <= 90 * 10**9 for k in ("preflight_ns", "preparation_ns")),
            "candidate count, sample extent or nomination scope differs")
    for side in ("engine", "direct"):
        arm = measured[side]
        executed = side == "engine"
        require(arm["candidates"] == full_witness and arm["ranked"] == matched,
                f"{side} support, fit or independent rank differs")
        require(all(0 <= arm[k] <= 90 * 10**9 for k in ("fit_ns", "proxy_ns"))
                and arm["engine_revision"] == (ENGINE_REVISION if executed else None)
                and arm["engine_binary_sha256"] == (ENGINE_SHA256 if executed else None),
                f"{side} released Engine identity or work evidence differs")
        batches = arm["engine_batches"]
        require(len(batches) == bool(eligible and executed)
                and sum(packet["fits"] for packet in batches) == (eligible if executed else 0)
                and all(0 < packet["wall_ns"] <= 10 * 10**9
                        and 0 < packet["peak_rss_bytes"] <= 1024**3 for packet in batches),
                f"{side} released Engine invocation, candidate count or bounds differ")
    require(measured["order0"]["candidates"] == ordinary and measured["order0"]["ranked"] == marginal
            and 0 <= measured["order0"]["proxy_ns"] <= 90 * 10**9,
            "order-zero ranking or timing differs")
    return {"engine": matched, "direct": matched, "order0": marginal}


def engine_identity(measured):
    expected = {"revision": ENGINE_REVISION, "sha256": ENGINE_SHA256, "encoder_binary_bytes": ENGINE_SIZE}
    require(measured == expected, "released Engine receiver identity differs")
    binary = HERE.parent / "soul-compress-013/external-engine/target/release/compress013-engine"
    tested = read_extent(binary, ENGINE_SIZE)
    require(len(tested) == ENGINE_SIZE and digest(tested) == ENGINE_SHA256,
            "independent Engine bridge size or fingerprint differs")


def geometry_witness(prefix, measured):
    _, bands, compared, sample_count = prior().scan(prefix)
    candidate_set = {IDENTITY}
    alignments = []
    for step, _, _ in bands[0][:2]:
        for row, _, _ in (*bands[1][:1], *bands[2][:4]):
            scores = []
            for origin in range(129):
                material = forward(prefix, (3, origin, step, row))
                histogram = Counter(material)
                scores.append([origin, entropy(histogram),
                               sum(n * min(v, 256 - v) for v, n in histogram.items())])
            chosen = min(scores, key=lambda x: (x[1], x[2], x[0]))[0]
            alignments.append([step, row, chosen, scores])
            candidate_set.update((operation, shift, step, row)
                                 for operation in (1, 2, 3) for shift in (0, chosen))
    layouts = sorted(candidate_set)
    witness = {"layouts": [list(layout) for layout in layouts],
               "bands": [[list(item) for item in band] for band in bands],
               "compared_lags": compared, "pair_count": sample_count, "alignments": alignments}
    require(witness == measured, "independent full origin search or geometry witness differs")
    return layouts


def choose_layouts(layouts, ranks, prices):
    sets = {method: [list(IDENTITY), *[row for row in rank if tuple(row) != IDENTITY][:7]]
            for method, rank in ranks.items()}
    sets["exact"] = [list(row) for row in layouts]
    sets["identity"] = [list(IDENTITY)]
    choices = {}
    for method, rows in sets.items():
        winner = min(rows, key=lambda row: (prices[key_for(row)]["complete_bytes"], row))
        choices[method] = {"layout": winner, "considered": rows,
                           "paid_prefix_bytes": prices[key_for(winner)]["complete_bytes"]}
    return choices


def known_bmp(original):
    require(len(original) >= 54 and original[:2] == b"BM", "registered BMP control needs a complete BMP header")
    origin, = struct.unpack_from("<I", original, 10)
    dib_size, width, height, planes, depth, encoding = struct.unpack_from("<IiiHHI", original, 14)
    require(dib_size >= 40 and 14 + dib_size <= origin
            and width > 0 and height != 0 and planes == 1 and depth in (8, 24, 32) and encoding == 0,
            "unsupported BMP geometry in post-lock assessor")
    row = 4 * ((width * depth + 31) // 32)
    require(origin + abs(height) * row <= len(original), "registered BMP pixel region exceeds source extent")
    return {"width": width, "height": abs(height), "step_bytes": depth // 8, "bits_per_pixel": depth,
            "raster_offset": origin, "row_bytes": row}


def proof_assessor(archive_dir, spec, original):
    if spec["type"] == "pnm":
        return known_pnm(archive_dir / "pnm_png_9.axr1")
    if spec["type"] == "bmp":
        return known_bmp(original)
    require(spec["type"] == "opaque", "unregistered source type")
    return None


def expected_arms(spec, transferred, adapted, geometry):
    native = {codec: (IDENTITY, codec) for codec in CODECS.values()
              if codec != "pnm_png_9" or spec["type"] == "pnm"}
    result = dict(native)
    result.update((f"transfer_{method}", (transferred[method], "zstd_3"))
                  for method in ("engine", "direct", "order0", "exact"))
    result["engine_off"] = (IDENTITY, "zstd_3")
    result.update((f"adapt_{method}", (adapted[method], "zstd_3"))
                  for method in ("engine", "direct", "order0", "exact"))
    op, origin, step, row = adapted["exact"]
    result["adapt_origin_zero"] = ((op, 0, step, row), "zstd_3")
    result["adapt_horizontal"] = ((1, origin, step, row) if op else IDENTITY, "zstd_3")
    result["adapt_vertical"] = ((2, origin, step, row) if op else IDENTITY, "zstd_3")
    if geometry is not None:
        aligned = (3, geometry["raster_offset"], geometry["step_bytes"], geometry["row_bytes"])
        unaligned = (3, 0, geometry["step_bytes"], geometry["row_bytes"])
        result["known_origin_both"] = (aligned, "zstd_3")
        result["known_zero_both"] = (unaligned, "zstd_3")
    return result


def compare(archives):
    costs = {name: row["complete_bytes"] for name, row in archives.items()}
    native = [name for name in CODECS.values() if name in costs]
    informed = [name for name in ("known_origin_both", "known_zero_both") if name in costs]
    strongest_native = min(native, key=lambda name: (costs[name], name))
    strongest = min((*native, *informed), key=lambda name: (costs[name], name))
    return {
        "complete_bytes": costs,
        "strongest_native": strongest_native,
        "strongest_ordinary": strongest,
        "transfer_engine_minus_direct": costs["transfer_engine"] - costs["transfer_direct"],
        "transfer_engine_minus_disabled": costs["transfer_engine"] - costs["engine_off"],
        "transfer_engine_minus_strongest": costs["transfer_engine"] - costs[strongest],
        "adapt_engine_minus_direct": costs["adapt_engine"] - costs["adapt_direct"],
        "adapt_engine_minus_disabled": costs["adapt_engine"] - costs["engine_off"],
        "adapt_engine_minus_strongest": costs["adapt_engine"] - costs[strongest],
        "adapt_minus_transfer_engine": costs["adapt_engine"] - costs["transfer_engine"],
        "adapt_exact_minus_origin_zero": costs["adapt_exact"] - costs["adapt_origin_zero"],
        "adapt_exact_minus_horizontal": costs["adapt_exact"] - costs["adapt_horizontal"],
        "adapt_exact_minus_vertical": costs["adapt_exact"] - costs["adapt_vertical"],
    }


def proof_evaluation(directory, name, spec, row, donor_row, adapted_row, failures):
    archive_dir = directory / "archives" / name
    original = audit_identity(directory / "sources" / f"{name}.source", spec, row["input"])
    require(digest(original) == adapted_row["source_sha256"]
            and digest(original[:PREFIX]) == adapted_row["prefix_sha256"],
            f"whole original or prospective prefix commitment changed: {name}")
    geometry = proof_assessor(archive_dir, spec, original)
    require(row["raster_assessment"] == geometry and row["donor"] == spec["donor"],
            f"downstream geometry or preassigned donor differs: {name}")
    planned = expected_arms(spec, donor_row["layouts"], adapted_row["layouts"], geometry)
    produced = set(row["arms"])
    require(produced <= set(planned)
            and {child.name for child in archive_dir.iterdir()} == {f"{arm}.axr1" for arm in produced},
            f"invalid whole-file output set: {name}")
    output = {}
    for arm, (layout, codec) in planned.items():
        try:
            require(arm in produced, f"missing predetermined archive: {arm}")
            output[arm] = audit_archive(archive_dir / f"{arm}.axr1", row["arms"][arm], original, layout, codec)
        except ERRORS as error:
            failures.append({"member": name, "arm": arm, "reason": str(error)})
    observed = {"input": row["input"], "donor": spec["donor"], "known_raster_geometry": geometry,
                "archives": output}
    if set(planned) == set(output):
        observed["comparisons"] = compare(output)
    return observed


FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "sources.json", "run.py", "axes.py", "nominate.py", "independent.py",
    "../soul-compress-015/geometry.py", "../soul-compress-015/nomination.py", "../soul-compress-015/independent.py",
    "../soul-compress-014/whole_codecs.py", "../soul-compress-014/layout_wire.py",
    "../soul-compress-014/independent.py", "../soul-compress-013/external_codecs.py",
    "../soul-compress-013/external_engine.py", "../soul-compress-013/external-engine/Cargo.toml",
    "../soul-compress-013/external-engine/Cargo.lock", "../soul-compress-013/external-engine/src/main.rs",
)


def check_freeze(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision) is not None, "full frozen Git commit required")
    commit = subprocess.check_output(("git", "show", "-s", "--format=%B", revision), cwd=ROOT, text=True)
    require("Signed-off-by: " in commit, "frozen commit must have DCO sign-off")
    for path in FROZEN:
        here = (HERE / path).resolve()
        repo_path = here.relative_to(ROOT)
        snapshot = subprocess.check_output(("git", "show", f"{revision}:{repo_path}"), cwd=ROOT)
        require(here.read_bytes() == snapshot, f"frozen dependency differs: {path}")
    protocol = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"], "protocol digest differs")
    return {"frozen_commit": revision, "protocol_sha256": protocol,
            "registry_sha256": digest((HERE / "sources.json").read_bytes())}


def check_identity(record, expected):
    require(all(record[key] == value for key, value in expected.items()), "frozen protocol, revision or registry differs")


def load_lock(directory, phase, identity):
    raw = (directory / f"{phase}-lock.json").read_bytes()
    result = json.loads(raw)
    check_identity(result, identity)
    require(result["phase"] == phase and 0 < result["locked_unix_ns"], f"invalid prospective {phase} lock")
    return result, digest(raw)


def approved_lock(directory, phase, identity, published_sha, audit):
    require(audit is not None and published_sha is not None, f"published {phase} lock and independent approval required")
    lock, sha = load_lock(directory, phase, identity)
    witness_bytes = audit.read_bytes()
    witness = json.loads(witness_bytes)
    check_identity(witness, identity)
    require(published_sha == sha == witness["lock_sha256"] and witness["phase"] == phase
            and witness["primary_receipt_sha256"] == lock["primary_receipt_sha256"]
            and not witness["failures"] and not witness["primary_failures"]
            and 0 < lock["locked_unix_ns"] <= witness["completed_unix_ns"]
            and set(witness["members"]) == set(lock["members"]) and 0 < witness["exact_prefix_trials"]
            and all(all(witness["members"][name][field] == row[field]
                        for field in ("source_sha256", "prefix_sha256", "layouts"))
                    for name, row in lock["members"].items()),
            f"independent {phase} prerequisite is inconsistent")
    return lock, witness, digest(witness_bytes)


def proof_selection(scope, evidence, directory, lock, phase, earliest_access, excluded, failures):
    require(set(scope) == set(evidence["members"]) == set(lock["members"]), f"frozen {phase} file membership differs")
    staged = directory / ("donors" if phase == "donor" else "sources")
    require({path.name for path in staged.iterdir()} == {f"{name}.source" for name in scope},
            f"actual staged {phase} source set differs")
    require(not (directory / "archives").exists(), "whole-file archives appeared before independent lock approval")
    if phase == "donor":
        require(not (directory / "sources").exists(), "recipient material appeared before donor approval")
    engine_identity(evidence["engine"])
    result = {}
    identities_seen = set(excluded)
    for name, spec in scope.items():
        try:
            member = evidence["members"][name]
            identity = member["input"]
            source = audit_identity(staged / f"{name}.source", spec, identity)
            prefix = source[:PREFIX]
            source_digest = digest(source)
            require(source_digest not in identities_seen
                    and earliest_access <= identity["opened_ns"] <= identity["staged_ns"] <= lock["locked_unix_ns"]
                    and member["prefix_sha256"] == digest(prefix), f"{name} custody chronology or duplicate source differs")
            identities_seen.add(source_digest)
            layouts = geometry_witness(prefix, member["probe"])
            ranks = rank_witness(prefix, layouts, member["nomination"])
            require(set(member["trials"]) == {key_for(layout) for layout in layouts},
                    f"exact paid trial set differs: {name}")
            prices = {key_for(layout): trial_proof(prefix, layout, member["trials"][key_for(layout)])
                      for layout in layouts}
            choices = choose_layouts(layouts, ranks, prices)
            require(choices == member["choices"], f"identity-inclusive prefix prices or selected winner differ: {name}")
            expected = {"source_sha256": source_digest, "prefix_sha256": digest(prefix),
                        "layouts": {side: choice["layout"] for side, choice in choices.items()}}
            require(lock["members"][name] == expected, f"prospective {phase} layout lock differs: {name}")
            result[name] = {**expected, "choices": choices, "audited_trials": len(prices),
                            "opened_ns": identity["opened_ns"], "staged_ns": identity["staged_ns"],
                            "suffix_bytes": len(source) - len(prefix)}
        except ERRORS as error:
            failures.append({"member": name, "reason": str(error)})
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", required=True, choices=("donor", "adapt", "evaluate"))
    cli.add_argument("--frozen-commit", required=True)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--primary", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    cli.add_argument("--donor-sha")
    cli.add_argument("--adapt-sha")
    cli.add_argument("--donor-audit", type=Path)
    cli.add_argument("--adapt-audit", type=Path)
    args = cli.parse_args()
    if args.receipt.exists():
        cli.error("independent receipt must be a new file")
    began = perf_counter_ns()
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "members": {}, "failures": []}
    try:
        identifiers = check_freeze(args.frozen_commit)
        manifest = json.loads((HERE / "sources.json").read_bytes())
        primary_raw = args.primary.read_bytes()
        evidence = json.loads(primary_raw)
        check_identity(evidence, identifiers)
        require(evidence["phase"] == args.phase and evidence["python"] == "3.11.13"
                and evidence["codec_versions"] == CODEC_VERSIONS
                and 0 < evidence["peak_rss_bytes"] <= RSS_LIMIT, "primary phase or frozen runtime differs")
        result.update(identifiers, primary_receipt_sha256=digest(primary_raw), primary_failures=evidence["failures"])
        if args.phase != "donor":
            donor, donor_audit, donor_audit_sha = approved_lock(args.scratch, "donor", identifiers,
                                                              args.donor_sha, args.donor_audit)
            require(set(donor["members"]) == set(manifest["donors"]), "donor pool differs in approved lock")
            result.update(donor_lock_sha256=args.donor_sha, donor_audit_sha256=donor_audit_sha)
            require(evidence["donor_lock_sha256"] == args.donor_sha and evidence["donor_audit_sha256"] == donor_audit_sha,
                    "primary donor dependencies differ from approved lock")
        if args.phase in ("donor", "adapt"):
            lock, lock_sha = load_lock(args.scratch, args.phase, identifiers)
            result["lock_sha256"] = lock_sha
            require(not evidence["failures"] and lock["primary_receipt_sha256"] == digest(primary_raw),
                    "selection phase primary failures or receipt is not locked")
            scope = manifest["donors" if args.phase == "donor" else "evaluation"]
            earliest = 1 if args.phase == "donor" else evidence["adapt_started_ns"]
            require(args.phase == "donor" or earliest >= donor_audit["completed_unix_ns"],
                    "recipient staging started before independent donor approval")
            excluded = () if args.phase == "donor" else (m["source_sha256"] for m in donor["members"].values())
            if args.phase == "adapt":
                require(lock["donor_lock_sha256"] == args.donor_sha and lock["donor_audit_sha256"] == donor_audit_sha,
                        "adaptation selection did not bind the independently approved donor")
            result["members"] = proof_selection(scope, evidence, args.scratch, lock, args.phase,
                                                earliest, excluded, result["failures"])
        else:
            adapt, adapt_audit, adapt_audit_sha = approved_lock(args.scratch, "adapt", identifiers,
                                                               args.adapt_sha, args.adapt_audit)
            result.update(adapt_lock_sha256=args.adapt_sha, adapt_audit_sha256=adapt_audit_sha)
            require(evidence["adapt_lock_sha256"] == args.adapt_sha and evidence["adapt_audit_sha256"] == adapt_audit_sha
                    and adapt["donor_lock_sha256"] == args.donor_sha and adapt["donor_audit_sha256"] == donor_audit_sha
                    and adapt_audit["donor_lock_sha256"] == args.donor_sha
                    and adapt_audit["donor_audit_sha256"] == donor_audit_sha
                    and donor_audit["completed_unix_ns"] <= adapt_audit["completed_unix_ns"]
                    <= evidence["evaluation_started_ns"],
                    "whole evaluation or adaptation did not bind both prospective independent approvals")
            require(set(evidence["members"]) <= set(manifest["evaluation"]) == set(adapt["members"]),
                    "whole evaluation contains unknown file or lock is incomplete")
            for name, spec in manifest["evaluation"].items():
                try:
                    result["members"][name] = proof_evaluation(
                        args.scratch, name, spec, evidence["members"][name],
                        donor["members"][spec["donor"]], adapt["members"][name], result["failures"])
                except ERRORS as error:
                    result["failures"].append({"member": name, "reason": str(error)})
    except ERRORS as error:
        result["failures"].append({"stage": args.phase, "reason": str(error)})
    result["exact_archives"] = sum(len(row.get("archives", {})) for row in result["members"].values())
    result["exact_prefix_trials"] = sum(row.get("audited_trials", 0) for row in result["members"].values())
    if not result["failures"] and args.phase == "evaluate" and result["exact_archives"] != 123:
        result["failures"].append({"stage": args.phase, "reason": "expected 123 independently restored whole archives"})
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    result["wall_ns"] = perf_counter_ns() - began
    result["completed_unix_ns"] = time_ns()
    args.receipt.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with args.receipt.open("x") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(f"{result['exact_prefix_trials']} independently priced prefixes, "
          f"{result['exact_archives']} independent exact whole archives, {len(result['failures'])} audit failures")
    return bool(result["failures"] or result.get("primary_failures"))


if __name__ == "__main__":
    sys.exit(main())
