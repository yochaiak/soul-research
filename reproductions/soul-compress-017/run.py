#!/usr/bin/env python3
"""Compare portable causal rules and fixed grids locked before whole-file scoring."""

import argparse
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import platform
import signal
import struct
import subprocess
import sys
from time import perf_counter_ns, time_ns
import zlib

import rules

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "soul-compress-016"
sys.path.insert(0, str(PRIOR))
_prior_spec = importlib.util.spec_from_file_location("compress016_frozen_runner", PRIOR / "run.py")
prior = importlib.util.module_from_spec(_prior_spec)
_prior_spec.loader.exec_module(prior)
sys.path.pop(0)

codecs = prior.codecs
nominate = prior.nominate
require = prior.require
digest = prior.digest
json_bytes = prior.json_bytes
write_new = prior.write_new
rss = prior.rss
HEADER = struct.Struct("<4sBBHHHII")
NOMINATORS = ("engine", "direct", "order0")
SCORED = (*NOMINATORS, "exact")
FROZEN = ("PROTOCOL.md", "protocol.sha256", "sources.json", "rules.py", "run.py", "independent.py",
          "../soul-compress-016/run.py", "../soul-compress-016/axes.py", "../soul-compress-016/nominate.py",
          "../soul-compress-016/independent.py", "../soul-compress-015/geometry.py",
          "../soul-compress-015/nomination.py", "../soul-compress-015/independent.py",
          "../soul-compress-014/whole_codecs.py", "../soul-compress-014/layout_wire.py",
          "../soul-compress-014/independent.py", "../soul-compress-013/external_codecs.py",
          "../soul-compress-013/external_engine.py", "../soul-compress-013/external-engine/Cargo.toml",
          "../soul-compress-013/external-engine/Cargo.lock", "../soul-compress-013/external-engine/src/main.rs")
ERRORS = prior.ERRORS


def check_frozen(commit):
    require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "exact frozen revision required")
    for filename in FROZEN:
        path = (HERE / filename).resolve()
        git_name = path.relative_to(HERE.parent.parent)
        frozen = subprocess.check_output(("git", "show", f"{commit}:{git_name}"), cwd=HERE)
        require(frozen == path.read_bytes(), f"frozen dependency differs: {filename}")
    protocol = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [protocol, "PROTOCOL.md"], "protocol digest differs")
    return protocol


def pack(source, payload, method, layout):
    rules.validate(layout)
    require(0 < len(source) <= prior.SOURCE_CAP and 0 < len(payload) <= prior.ARCHIVE_CAP - HEADER.size,
            "PZR1 source or payload extent outside bound")
    require(method != "pnm_png_9" or layout == rules.IDENTITY, "PNG specialist requires identity")
    return HEADER.pack(b"PZR1", codecs.CODEC_IDS[method], *layout, len(source), zlib.crc32(source)) + payload


def restore(blob):
    require(HEADER.size < len(blob) <= prior.ARCHIVE_CAP, "invalid PZR1 extent")
    magic, code, op, p, q, r, count, crc = HEADER.unpack_from(blob)
    rule = rules.validate((op, p, q, r))
    require(magic == b"PZR1" and code in codecs.NAMES and 0 < count <= prior.SOURCE_CAP,
            "invalid PZR1 header")
    require(code != 11 or rule == rules.IDENTITY, "PNG specialist has a nonidentity rule")
    decoded = codecs.decode(codecs.NAMES[code], blob[HEADER.size:], expected_bytes=count)
    original = rules.inverse(decoded.data, rule)
    require(len(original) == count and zlib.crc32(original) == crc, "PZR1 original extent or CRC differs")
    return original, decoded


def select_family(prefix, family):
    """The fitting boundary takes the fixed byte prefix and a frozen method family only."""
    require(len(prefix) == prior.PREFIX, "fixed opaque prefix extent required")
    started = perf_counter_ns()
    probe = rules.portable_probe(prefix) if family == "portable" else rules.grid_probe(prefix)
    transformed = {layout: rules.forward(prefix, layout) for layout in probe.layouts}
    geometry_ns = perf_counter_ns() - started
    ranking = nominate.rank(transformed)
    priced_at = perf_counter_ns()
    trials = {}
    for layout, sample in transformed.items():
        priced = codecs.encode("zstd_3", sample)
        blob = pack(prefix, priced.data, "zstd_3", layout)
        trials[prior.layout_key(layout)] = {"layout": layout, "complete_bytes": len(blob), "archive_sha256": digest(blob),
                                           "transformed_sha256": digest(sample), "encode_ns": priced.elapsed_ns,
                                           "peak_rss_bytes": priced.peak_rss_bytes}

    def pick(options):
        chosen = min(options, key=lambda layout: (trials[prior.layout_key(layout)]["complete_bytes"], layout))
        return {"layout": chosen, "considered": options,
                "paid_prefix_bytes": trials[prior.layout_key(chosen)]["complete_bytes"]}

    options = {key: [rules.IDENTITY, *[x for x in ranking[key]["ranked"] if x != rules.IDENTITY][:7]]
               for key in NOMINATORS}
    choices = {name: pick(pool) for name, pool in options.items()}
    choices.update(exact=pick(probe.layouts), identity=pick((rules.IDENTITY,)))
    if family == "portable":
        choices.update(short=pick(tuple(x for x in probe.layouts if x[0] == 4)),
                       gate=pick(tuple(x for x in probe.layouts if x[0] == 5)))
    return {"probe": asdict(probe), "nomination": ranking, "geometry_ns": geometry_ns,
            "trials": trials, "trial_wall_ns": perf_counter_ns() - priced_at, "choices": choices,
            "wall_ns": perf_counter_ns() - started}


def discover(args, plan, result):
    if args.phase == "donor":
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(args.scratch.iterdir()), "donor stage requires pristine scratch")
        group, subdir, families = plan["donors"], "donors", ("portable", "grid")
    else:
        donor, approved_at = prior.check_lock(args, result, "donor")
        require(set(plan["donors"]) == set(donor["members"]), "donors differ from registry")
        require(not (args.scratch / "sources").exists() and not (args.scratch / "archives").exists(),
                "unseen sources or archives appeared before approved donor selection")
        result["adapt_started_ns"] = time_ns()
        require(result["adapt_started_ns"] >= approved_at, "recipient staging preceded approved donor")
        group, subdir, families = plan["evaluation"], "sources", ("grid",)
    binary = nominate.verify_engine_binary(nominate.ENGINE_BINARY)
    result["engine"] = {"sha256": nominate.ENGINE_SHA256, "revision": nominate.ENGINE_REVISION,
                        "encoder_binary_bytes": binary.stat().st_size}
    for name, spec in group.items():
        signal.alarm(prior.MEMBER_SECONDS)
        try:
            path = args.scratch / subdir / f"{name}.source"
            original = prior.stage_file(spec, path)
            started = perf_counter_ns()
            with path.open("rb") as stream:
                prefix = stream.read(prior.PREFIX)
            proofs = {family: select_family(prefix, family) for family in families}
            require(rss() <= prior.RSS_CAP, "discovery process RSS exceeds 128 MiB")
            result["members"][name] = {"input": original, "prefix_sha256": digest(prefix),
                                       "families": proofs, "wall_ns": perf_counter_ns() - started}
        except ERRORS as exc:
            result["failures"].append({"member": name, "type": type(exc).__name__, "reason": str(exc)})
        finally:
            signal.alarm(0)


def write_lock(args, result, receipt):
    lock = {key: result[key] for key in ("frozen_commit", "protocol_sha256", "registry_sha256", "phase")}
    if args.phase == "adapt":
        lock.update(donor_lock_sha256=result["donor_lock_sha256"], donor_audit_sha256=result["donor_audit_sha256"])
    lock.update(primary_receipt_sha256=digest(receipt), locked_unix_ns=time_ns(), members={})
    for name, member in result["members"].items():
        layouts = {family: {arm: choice["layout"] for arm, choice in record["choices"].items()}
                   for family, record in member["families"].items()}
        lock["members"][name] = {"source_sha256": member["input"]["sha256"],
                                 "prefix_sha256": member["prefix_sha256"], "layouts": layouts}
    contents = json_bytes(lock)
    write_new(args.scratch / f"{args.phase}-lock.json", contents)
    print(f"{args.phase} lock SHA-256 {digest(contents)}")


def record_archive(source, method, layout, path):
    began = perf_counter_ns()
    encoder = codecs.encode(method, rules.forward(source, layout))
    blob = pack(source, encoder.data, method, layout)
    encoded_at = perf_counter_ns()
    original, decoder = restore(blob)
    decoded_at = perf_counter_ns()
    require(original == source, "whole-file restore differs")
    write_new(path, blob)
    return {"layout": layout, "codec": method, "codec_id": codecs.CODEC_IDS[method], "complete_bytes": len(blob),
            "header_bytes": HEADER.size, "transformation_bytes": 7, "metadata_bytes": HEADER.size - 7,
            "payload_bytes": len(encoder.data), "archive_sha256": digest(blob), "source_sha256": digest(original),
            "encode_ns": encoded_at - began, "decode_ns": decoded_at - encoded_at,
            "encode_child_ns": encoder.elapsed_ns, "decode_child_ns": decoder.elapsed_ns,
            "encode_child_rss_bytes": encoder.peak_rss_bytes, "decode_child_rss_bytes": decoder.peak_rss_bytes}


def gate_profile(source, layout):
    _, p, q, _ = layout
    active = sum(min(d, 256 - d) <= q for i in range(p + 1, len(source))
                 for d in ((source[i - 1] - source[i - 1 - p]) & 255,))
    return {"step": p, "threshold": q, "seed_bytes": p + 1,
            "eligible_bytes": len(source) - p - 1, "active_predictions": active}


def score_file(args, name, spec, source, donor, adapted, failures):
    portable, grid = donor["portable"], donor["grid"]
    matched = adapted["grid"]
    require(set(portable) == {*SCORED, "identity", "short", "gate"}
            and set(grid) == set(matched) == {*SCORED, "identity"}, "locked choice sets differ")
    require(all(tuple(group["identity"]) == rules.IDENTITY for group in (portable, grid, matched)),
            "Engine-off identity differs")
    gate = tuple(portable["gate"])
    require(gate[0] == 5 and portable["short"][0] == 4, "forced-rule controls differ")
    planned = [(codec, codec, rules.IDENTITY) for codec in codecs.CODEC_IDS
               if codec != "pnm_png_9" or spec["pnm"]]
    for tag, choices in (("portable", portable), ("grid", grid), ("adapt", matched)):
        planned.extend((f"{tag}_{arm}", "zstd_3", tuple(choices[arm])) for arm in SCORED)
    planned.extend((("zero_fit_short", "zstd_3", tuple(portable["short"])),
                    ("zero_fit_gate", "zstd_3", gate),
                    ("zero_fit_gate_off", "zstd_3", (4, gate[1], 0, 0)),
                    ("engine_off", "zstd_3", rules.IDENTITY)))
    item = {"input": {"bytes": len(source), "sha256": digest(source)}, "donor": spec["donor"],
            "arms": {}, "gate_diagnostics": {}}
    stats = {}
    for arm, method, layout in planned:
        try:
            target = args.scratch / "archives" / name / f"{arm}.pzr1"
            item["arms"][arm] = record_archive(source, method, layout, target)
            if layout[0] == 5:
                if layout not in stats:
                    stats[layout] = gate_profile(source, layout)
                item["gate_diagnostics"][arm] = stats[layout]
        except TimeoutError:
            raise
        except ERRORS as exc:
            failures.append({"member": name, "arm": arm, "type": type(exc).__name__, "reason": str(exc)})
    item["peak_rss_bytes"] = rss()
    return item


def evaluate(args, plan, result):
    donor, _ = prior.check_lock(args, result, "donor")
    adapt, adapted_at = prior.check_lock(args, result, "adapt")
    require(adapt["donor_lock_sha256"] == args.donor_sha and adapt["donor_audit_sha256"] == result["donor_audit_sha256"]
            and set(donor["members"]) == set(plan["donors"]) and set(adapt["members"]) == set(plan["evaluation"]),
            "approved selection lineage or exact cohort differs")
    require(not (args.scratch / "archives").exists(), "whole evaluation archives must start unopened")
    result["evaluation_started_ns"] = time_ns()
    require(result["evaluation_started_ns"] >= adapted_at, "evaluation predates approval of both locks")
    for name, spec in plan["evaluation"].items():
        signal.alarm(prior.MEMBER_SECONDS)
        try:
            committed = adapt["members"][name]
            path = args.scratch / "sources" / f"{name}.source"
            require(path.stat().st_size == spec["bytes"], "recipient extent differs")
            source = path.read_bytes()
            require(digest(source) == committed["source_sha256"] and
                    digest(source[:prior.PREFIX]) == committed["prefix_sha256"], "recipient changed after lock")
            result["members"][name] = score_file(args, name, spec, source,
                                                 donor["members"][spec["donor"]]["layouts"],
                                                 committed["layouts"], result["failures"])
            require(rss() <= prior.RSS_CAP, "evaluation process RSS exceeds 128 MiB")
        except ERRORS as exc:
            result["failures"].append({"member": name, "type": type(exc).__name__, "reason": str(exc)})
        finally:
            signal.alarm(0)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", required=True, choices=("donor", "adapt", "evaluate"))
    cli.add_argument("--frozen-commit", required=True)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    for phase in ("donor", "adapt"):
        cli.add_argument(f"--{phase}-sha")
        cli.add_argument(f"--{phase}-audit", type=Path)
    args = cli.parse_args()
    if args.receipt.exists():
        cli.error("receipt must be a new file")
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "python": platform.python_version(),
              "receiver": platform.platform(), "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "registered receiver is CPython 3.11.13")
        result["protocol_sha256"] = check_frozen(args.frozen_commit)
        raw_plan = (HERE / "sources.json").read_bytes()
        result["registry_sha256"] = digest(raw_plan)
        result["codec_versions"] = codecs.check_versions()
        signal.signal(signal.SIGALRM, prior.timeout)
        if args.phase == "evaluate":
            evaluate(args, json.loads(raw_plan), result)
        else:
            discover(args, json.loads(raw_plan), result)
    except ERRORS as exc:
        result["failures"].append({"stage": args.phase, "type": type(exc).__name__, "reason": str(exc)})
    result["peak_rss_bytes"] = rss()
    receipt = json_bytes(result)
    write_new(args.receipt, receipt)
    if args.phase != "evaluate" and not result["failures"]:
        write_lock(args, result, receipt)
    print(f"{len(result['members'])} {args.phase} members, {len(result['failures'])} failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
