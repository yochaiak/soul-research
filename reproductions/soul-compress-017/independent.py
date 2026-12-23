#!/usr/bin/env python3
"""Independent whole-file receiver and transfer/selection witness for COMPRESS-017."""

import argparse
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
PRIOR = HERE.parent / "soul-compress-016/independent.py"
HEADER = struct.Struct("<4sBBHHHII")
IDENTITY = (0, 0, 0, 0)
MAX_SOURCE = 1 << 20
MAX_ARCHIVE = 2 << 20
RSS_LIMIT = 128 << 20
PREFIX = 16_384
TRANSFORMATION_BYTES = 7
ENGINE_REVISION = "6f0b14dcd1c9d95f8560e614985d11563474fa37"
ENGINE_SHA256 = "1e7946c01d9163f3133977f1d8aefcc305872ca3174af4f72d7a33096148a882"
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
def grid():
    """Reuse the separately validated gridded receiver without importing primary code."""
    spec = importlib.util.spec_from_file_location("compress017_independent_grid", PRIOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prior():
    return grid().prior()


def check_layout(layout):
    op, first, second, third = layout
    if op <= 3:
        return grid().check_layout(layout)
    require(1 <= first <= 32 and third == 0 and
            ((op == 4 and second == 0) or (op == 5 and second in (8, 32, 64))),
            "unrecognized or noncanonical portable descriptor")


def portable_prediction(original, i, step, threshold):
    if threshold is None:
        return 0 if i < step else original[i - step]
    if i <= step:
        return 0
    difference = abs(original[i - 1] - original[i - step - 1])
    if min(difference, 256 - difference) <= threshold:
        return original[i - step]
    return 0


def forward(data, layout):
    check_layout(layout)
    op, step, threshold, _ = layout
    if op <= 3:
        return grid().forward(data, layout)
    cutoff = None if op == 4 else threshold
    return bytes((value - portable_prediction(data, i, step, cutoff)) % 256
                 for i, value in enumerate(data))


def inverse(data, layout):
    check_layout(layout)
    op, step, threshold, _ = layout
    if op <= 3:
        return grid().inverse(data, layout)
    cutoff = None if op == 4 else threshold
    reconstructed = bytearray()
    for i, residual in enumerate(data):
        reconstructed.append((residual + portable_prediction(reconstructed, i, step, cutoff)) % 256)
    return bytes(reconstructed)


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
    require(HEADER.size < len(blob) <= MAX_ARCHIVE, "PZR1 archive extent outside bound")
    magic, codec, op, origin, step, row, size, checksum = HEADER.unpack_from(blob)
    require(magic == b"PZR1" and codec in CODECS and 0 < size <= MAX_SOURCE, "invalid PZR1 header or extent")
    layout = (op, origin, step, row)
    check_layout(layout)
    require(codec != 11 or layout == IDENTITY, "exact PNM control must retain its identity layout")
    payload = blob[HEADER.size:]
    transformed = prior().previous().decompress(CODECS[codec], payload, size)
    original = inverse(transformed, layout)
    require(len(original) == size and zlib.crc32(original) == checksum,
            "independently reconstructed extent or PZR1 CRC disagrees")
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
    if op == 5:
        step, threshold = layout[1:3]
        gate_bytes = sum(min(error, 256 - error) <= threshold
                         for index in range(step + 1, len(original))
                         for error in (abs(original[index - 1] - original[index - step - 1]),))
        result["gate_witness"] = {"seed_bytes_in_native_payload": min(step + 1, len(original)),
                                   "lag_prediction_branch_bytes": gate_bytes,
                                   "zero_prediction_branch_bytes": max(0, len(original) - step - 1) - gate_bytes}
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


def key_for(layout):
    return "-".join(str(x) for x in layout)


def trial_proof(prefix, layout, primary):
    material = forward(prefix, layout)
    payload = prior().exact_zstd_payload(material)
    packet = HEADER.pack(b"PZR1", 1, *layout, len(prefix), zlib.crc32(prefix)) + payload
    decoded, proof = archive_data(packet)
    require(decoded == prefix and primary["layout"] == list(layout)
            and primary["complete_bytes"] == len(packet) and primary["archive_sha256"] == digest(packet)
            and primary["transformed_sha256"] == digest(material),
            f"exact paid prefix contender differs: {key_for(layout)}")
    require(0 < primary["encode_ns"] <= 30 * 10**9 and 0 < primary["peak_rss_bytes"] <= 1024**3,
            f"paid prefix contender resources outside limits: {key_for(layout)}")
    return proof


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


def portable_witness(prefix, measured):
    _, bands, compared, sample_count = prior().scan(prefix)
    candidates = {IDENTITY}
    for lag, _, _ in bands[0]:
        candidates.add((4, lag, 0, 0))
        candidates.update((5, lag, cutoff, 0) for cutoff in (8, 32, 64))
    layouts = sorted(candidates)
    expected = {"layouts": [list(rule) for rule in layouts],
                "bands": [[list(item) for item in band] for band in bands],
                "compared_lags": compared, "pair_count": sample_count}
    require(measured == expected, "independent portable step or gate candidate set differs")
    return layouts


def choose_layouts(layouts, ranks, prices, family):
    sets = {method: [list(IDENTITY), *[row for row in rank if tuple(row) != IDENTITY][:7]]
            for method, rank in ranks.items()}
    sets["exact"] = [list(row) for row in layouts]
    sets["identity"] = [list(IDENTITY)]
    if family == "portable":
        sets["short"] = [list(row) for row in layouts if row[0] == 4]
        sets["gate"] = [list(row) for row in layouts if row[0] == 5]
    choices = {}
    for method, rows in sets.items():
        winner = min(rows, key=lambda row: (prices[key_for(row)]["complete_bytes"], row))
        choices[method] = {"layout": winner, "considered": rows,
                           "paid_prefix_bytes": prices[key_for(winner)]["complete_bytes"]}
    return choices


def expected_arms(spec, donor, adapted):
    result = {codec: (IDENTITY, codec) for codec in CODECS.values()
              if codec != "pnm_png_9" or spec["pnm"]}
    methods = ("engine", "direct", "order0", "exact")
    for family in ("portable", "grid"):
        result.update((f"{family}_{method}", (donor[family][method], "zstd_3")) for method in methods)
    gate = donor["portable"]["gate"]
    result.update(zero_fit_short=(donor["portable"]["short"], "zstd_3"),
                  zero_fit_gate=(gate, "zstd_3"),
                  zero_fit_gate_off=((4, gate[1], 0, 0), "zstd_3"),
                  engine_off=(IDENTITY, "zstd_3"))
    result.update((f"adapt_{method}", (adapted["grid"][method], "zstd_3")) for method in methods)
    return result


def compare(archives):
    costs = {name: row["complete_bytes"] for name, row in archives.items()}
    native = [name for name in CODECS.values() if name in costs]
    strongest = min(native, key=lambda name: (costs[name], name))
    return {
        "complete_bytes": costs,
        "strongest_ordinary": strongest,
        "portable_engine_minus_direct": costs["portable_engine"] - costs["portable_direct"],
        "portable_engine_minus_grid_engine": costs["portable_engine"] - costs["grid_engine"],
        "portable_engine_minus_disabled": costs["portable_engine"] - costs["engine_off"],
        "portable_engine_minus_strongest": costs["portable_engine"] - costs[strongest],
        "portable_exact_minus_grid_exact": costs["portable_exact"] - costs["grid_exact"],
        "portable_exact_minus_adapt_exact": costs["portable_exact"] - costs["adapt_exact"],
        "grid_engine_minus_direct": costs["grid_engine"] - costs["grid_direct"],
        "adapt_engine_minus_direct": costs["adapt_engine"] - costs["adapt_direct"],
        "zero_fit_short_minus_disabled": costs["zero_fit_short"] - costs["engine_off"],
        "zero_fit_gate_minus_short": costs["zero_fit_gate"] - costs["zero_fit_short"],
        "zero_fit_gate_minus_same_step_ungated": costs["zero_fit_gate"] - costs["zero_fit_gate_off"],
    }


def proof_evaluation(directory, name, spec, row, donor_row, adapted_row, failures):
    archive_dir = directory / "archives" / name
    original = audit_identity(directory / "sources" / f"{name}.source", spec, row["input"])
    require(digest(original) == adapted_row["source_sha256"]
            and digest(original[:PREFIX]) == adapted_row["prefix_sha256"],
            f"whole original or prospective prefix commitment changed: {name}")
    require(row["donor"] == spec["donor"], f"preassigned donor differs: {name}")
    planned = expected_arms(spec, donor_row["layouts"], adapted_row["layouts"])
    produced = set(row["arms"])
    require(produced <= set(planned)
            and {child.name for child in archive_dir.iterdir()} == {f"{arm}.pzr1" for arm in produced},
            f"invalid whole-file output set: {name}")
    output = {}
    for arm, (layout, codec) in planned.items():
        try:
            require(arm in produced, f"missing predetermined archive: {arm}")
            output[arm] = audit_archive(archive_dir / f"{arm}.pzr1", row["arms"][arm], original, layout, codec)
        except ERRORS as error:
            failures.append({"member": name, "arm": arm, "reason": str(error)})
    observed = {"input": row["input"], "donor": spec["donor"], "archives": output}
    if set(planned) == set(output):
        observed["comparisons"] = compare(output)
    return observed


FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "sources.json", "run.py", "rules.py", "independent.py",
    "../soul-compress-016/run.py", "../soul-compress-016/axes.py", "../soul-compress-016/nominate.py",
    "../soul-compress-016/independent.py",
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
    grid().engine_identity(evidence["engine"])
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
            families = member["families"]
            require(set(families) == ({"portable", "grid"} if phase == "donor" else {"grid"}),
                    "selection family scope differs")
            choices = {}
            trials = 0
            for family, observation in families.items():
                probe = portable_witness if family == "portable" else grid().geometry_witness
                layouts = probe(prefix, observation["probe"])
                ranks = rank_witness(prefix, layouts, observation["nomination"])
                require(set(observation["trials"]) == {key_for(layout) for layout in layouts},
                        f"exact paid {family} trial set differs: {name}")
                prices = {key_for(layout): trial_proof(prefix, layout, observation["trials"][key_for(layout)])
                          for layout in layouts}
                choices[family] = choose_layouts(layouts, ranks, prices, family)
                require(choices[family] == observation["choices"],
                        f"identity-inclusive prefix prices or selected {family} winner differ: {name}")
                trials += len(prices)
            expected = {"source_sha256": source_digest, "prefix_sha256": digest(prefix),
                        "layouts": {family: {side: choice["layout"] for side, choice in winners.items()}
                                    for family, winners in choices.items()}}
            require(lock["members"][name] == expected, f"prospective {phase} layout lock differs: {name}")
            result[name] = {**expected, "choices": choices, "audited_trials": trials,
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
    if not result["failures"] and args.phase == "evaluate" and result["exact_archives"] != 136:
        result["failures"].append({"stage": args.phase, "reason": "expected 136 independently restored whole archives"})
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
