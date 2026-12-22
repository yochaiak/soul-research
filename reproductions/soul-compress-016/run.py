#!/usr/bin/env python3
"""Run blind geometry acquisition, separately locked zero-fit transfer and exact replay."""

import argparse
from dataclasses import asdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import platform
import resource
import signal
import struct
import subprocess
import sys
from time import monotonic, perf_counter_ns, time_ns
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zlib

import axes
import nominate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "soul-compress-014"))
import whole_codecs as codecs
sys.path.pop(0)

HEADER = struct.Struct("<4sBBHHHII")
SOURCE_CAP = 1 << 20
ARCHIVE_CAP = 2 << 20
RSS_CAP = 128 << 20
PREFIX = 16_384
EXACT_BUDGET = 8
MEMBER_SECONDS = 90
NOMINATORS = ("engine", "direct", "order0")
CHOICES = (*NOMINATORS, "exact", "identity")
FROZEN = ("PROTOCOL.md", "protocol.sha256", "sources.json", "axes.py", "nominate.py", "run.py", "independent.py",
          "../soul-compress-015/geometry.py", "../soul-compress-015/nomination.py",
          "../soul-compress-015/independent.py", "../soul-compress-014/independent.py",
          "../soul-compress-014/whole_codecs.py", "../soul-compress-014/layout_wire.py",
          "../soul-compress-013/external_codecs.py", "../soul-compress-013/external_engine.py",
          "../soul-compress-013/external-engine/Cargo.toml", "../soul-compress-013/external-engine/Cargo.lock",
          "../soul-compress-013/external-engine/src/main.rs")
ERRORS = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError, struct.error, subprocess.SubprocessError)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def write_new(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def rss():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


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


def stage_file(spec, output):
    expected = spec["bytes"]
    require(PREFIX * 2 <= expected <= SOURCE_CAP, "recorded source extent outside frozen bounds")
    opened_ns, deadline = time_ns(), monotonic() + 45
    checksum = sha256()
    git_blob = sha1(f"blob {expected}\0".encode(), usedforsecurity=False)
    received = 0
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    request = Request(spec["url"], headers={"User-Agent": "SOUL-Research-Compression/1.0", "Accept": "*/*"})
    with urlopen(request, timeout=20) as response:
        require(response.status == 200 and urlparse(response.url).scheme == "https", "complete HTTPS response required")
        with output.open("xb") as staged:
            while data := response.read(min(65536, expected - received + 1)):
                received += len(data)
                require(received <= expected and monotonic() <= deadline, "transport extent or wall limit exceeded")
                checksum.update(data)
                git_blob.update(data)
                staged.write(data)
    require(received == expected and git_blob.hexdigest() == spec.get("git_blob", git_blob.hexdigest()),
            "whole source differs from frozen extent or Git identity")
    return {"bytes": received, "sha256": checksum.hexdigest(), "opened_ns": opened_ns, "staged_ns": time_ns()}


def archive_bytes(source, payload, method, layout):
    axes.validate(layout)
    require(0 < len(source) <= SOURCE_CAP and 0 < len(payload) <= ARCHIVE_CAP - HEADER.size,
            "AXR1 source or payload extent outside bound")
    require(method != "pnm_png_9" or layout == axes.IDENTITY, "PNG specialist requires identity layout")
    return HEADER.pack(b"AXR1", codecs.CODEC_IDS[method], *layout, len(source), zlib.crc32(source)) + payload


def restore(blob):
    require(HEADER.size < len(blob) <= ARCHIVE_CAP, "invalid AXR1 archive extent")
    magic, code, op, origin, step, row, count, crc = HEADER.unpack_from(blob)
    layout = axes.validate((op, origin, step, row))
    require(magic == b"AXR1" and code in codecs.NAMES and 0 < count <= SOURCE_CAP, "invalid AXR1 header")
    require(code != 11 or layout == axes.IDENTITY, "PNG specialist has nonidentity wire layout")
    decoder = codecs.decode(codecs.NAMES[code], blob[HEADER.size:], expected_bytes=count)
    original = axes.inverse(decoder.data, layout)
    require(len(original) == count and zlib.crc32(original) == crc, "AXR1 original extent or CRC differs")
    return original, decoder


def layout_key(layout):
    return "-".join(map(str, layout))


def select(prefix):
    """All discovery sees is a fixed opaque prefix, with no attached attributes."""
    require(len(prefix) == PREFIX, "exact opaque prefix size required")
    started = perf_counter_ns()
    probe = axes.probe(prefix)
    transformed = {layout: axes.forward(prefix, layout) for layout in probe.layouts}
    geometry_ns = perf_counter_ns() - started
    ranking = nominate.rank(transformed)
    trials_started = perf_counter_ns()
    trials = {}
    for layout, sample in transformed.items():
        measured = codecs.encode("zstd_3", sample)
        blob = archive_bytes(prefix, measured.data, "zstd_3", layout)
        trials[layout_key(layout)] = {"layout": layout, "complete_bytes": len(blob), "archive_sha256": digest(blob),
                                      "transformed_sha256": digest(sample), "encode_ns": measured.elapsed_ns,
                                      "peak_rss_bytes": measured.peak_rss_bytes}

    def pick(options):
        best = min(options, key=lambda layout: (trials[layout_key(layout)]["complete_bytes"], layout))
        return {"layout": best, "considered": options, "paid_prefix_bytes": trials[layout_key(best)]["complete_bytes"]}

    options = {kind: [axes.IDENTITY, *[x for x in ranking[kind]["ranked"] if x != axes.IDENTITY][:EXACT_BUDGET-1]]
               for kind in NOMINATORS}
    choices = {kind: pick(pool) for kind, pool in options.items()}
    choices.update(exact=pick(probe.layouts), identity=pick((axes.IDENTITY,)))
    return {"prefix_sha256": digest(prefix), "probe": asdict(probe), "nomination": ranking,
            "geometry_ns": geometry_ns, "trials": trials, "trial_wall_ns": perf_counter_ns() - trials_started,
            "choices": choices, "wall_ns": perf_counter_ns() - started}


def timeout(_signal, _frame):
    raise TimeoutError("registered member exceeded 90 seconds")


def check_lock(args, result, phase):
    expected_digest = getattr(args, f"{phase}_sha")
    audit_path = getattr(args, f"{phase}_audit")
    require(expected_digest and audit_path, f"published {phase} lock and independent approval required")
    raw = (args.scratch / f"{phase}-lock.json").read_bytes()
    require(digest(raw) == expected_digest, f"published {phase} lock differs")
    lock = json.loads(raw)
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    keys = ("frozen_commit", "protocol_sha256", "registry_sha256")
    require(all(result[key] == lock[key] == audit[key] for key in keys)
            and lock["phase"] == audit["phase"] == phase and audit["lock_sha256"] == expected_digest
            and audit["primary_receipt_sha256"] == lock["primary_receipt_sha256"]
            and not audit["failures"] and not audit["primary_failures"]
            and lock["locked_unix_ns"] <= audit["completed_unix_ns"] <= time_ns(), f"independent {phase} approval differs")
    result.update({f"{phase}_lock_sha256": expected_digest, f"{phase}_audit_sha256": digest(audit_raw)})
    return lock, audit["completed_unix_ns"]


def discover(args, registry, result):
    phase = args.phase
    if phase == "donor":
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(args.scratch.iterdir()), "donor stage requires pristine scratch")
        group, folder_name = registry["donors"], "donors"
    else:
        donor, approved_at = check_lock(args, result, "donor")
        require(set(registry["donors"]) == set(donor["members"]), "donors differ from registry")
        require(not (args.scratch / "sources").exists() and not (args.scratch / "archives").exists(),
                "unseen sources or whole files were staged before approved donor selection")
        group, folder_name = registry["evaluation"], "sources"
        result["adapt_started_ns"] = time_ns()
        require(result["adapt_started_ns"] >= approved_at, "recipient acquisition precedes independent donor approval")
    binary = nominate.verify_engine_binary(nominate.ENGINE_BINARY)
    result["engine"] = {"sha256": nominate.ENGINE_SHA256, "revision": nominate.ENGINE_REVISION,
                        "encoder_binary_bytes": binary.stat().st_size}
    for name, spec in group.items():
        signal.alarm(MEMBER_SECONDS)
        try:
            path = args.scratch / folder_name / f"{name}.source"
            source = stage_file(spec, path)
            with path.open("rb") as content:
                prefix = content.read(PREFIX)
            result["members"][name] = {"input": source, **select(prefix)}
            require(rss() <= RSS_CAP, "discovery process RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
        finally:
            signal.alarm(0)


def write_lock(args, result, receipt):
    keys = ("frozen_commit", "protocol_sha256", "registry_sha256", "phase")
    lock = {key: result[key] for key in keys}
    if args.phase == "adapt":
        lock.update(donor_lock_sha256=result["donor_lock_sha256"], donor_audit_sha256=result["donor_audit_sha256"])
    lock.update(primary_receipt_sha256=digest(receipt), locked_unix_ns=time_ns(), members={})
    for name, chosen in result["members"].items():
        lock["members"][name] = {"source_sha256": chosen["input"]["sha256"], "prefix_sha256": chosen["prefix_sha256"],
                                 "layouts": {kind: choice["layout"] for kind, choice in chosen["choices"].items()}}
    contents = json_bytes(lock)
    write_new(args.scratch / f"{args.phase}-lock.json", contents)
    print(f"{args.phase} lock SHA-256 {digest(contents)}")


def record_archive(source, method, layout, path):
    began = perf_counter_ns()
    encoded = codecs.encode(method, axes.forward(source, layout))
    blob = archive_bytes(source, encoded.data, method, layout)
    encoded_at = perf_counter_ns()
    reconstructed, decoded = restore(blob)
    decoded_at = perf_counter_ns()
    require(reconstructed == source, "whole-file restore differs")
    write_new(path, blob)
    return {"layout": layout, "codec": method, "codec_id": codecs.CODEC_IDS[method], "complete_bytes": len(blob),
            "header_bytes": HEADER.size, "transformation_bytes": 7, "metadata_bytes": HEADER.size - 7,
            "payload_bytes": len(encoded.data), "archive_sha256": digest(blob), "source_sha256": digest(reconstructed),
            "encode_ns": encoded_at - began, "decode_ns": decoded_at - encoded_at,
            "encode_child_ns": encoded.elapsed_ns, "decode_child_ns": decoded.elapsed_ns,
            "encode_child_rss_bytes": encoded.peak_rss_bytes, "decode_child_rss_bytes": decoded.peak_rss_bytes}


def raster_assess(source, kind):
    """Observe known geometry for labeled baselines only, after both locks."""
    if kind == "pnm":
        width, height, step, offset = codecs._pnm_shape(source, len(source))
        row = width * step
        depth = 8 * step
    elif kind == "bmp":
        require(len(source) > 54 and source[:2] == b"BM" and struct.unpack_from("<I", source, 14)[0] >= 40,
                "expected BMP with a BITMAPINFOHEADER")
        offset, = struct.unpack_from("<I", source, 10)
        width, signed_height, planes, depth, compression = struct.unpack_from("<iiHHI", source, 18)
        require(planes == 1 and depth in (8, 24, 32) and compression == 0, "expected uncompressed byte-aligned BMP")
        step, height = depth // 8, abs(signed_height)
        row = (width * depth + 31) // 32 * 4
    else:
        return None
    require(width > 0 and height > 0 and 0 < offset <= 4096 and offset + row * height <= len(source),
            "native raster geometry leaves the measured source")
    axes.validate((3, offset, step, row))
    return {"width": width, "height": height, "step_bytes": step, "bits_per_pixel": depth,
            "raster_offset": offset, "row_bytes": row}


def score_file(args, name, spec, source, donor_layouts, adapt_layouts, failures):
    planned = [(codec, codec, axes.IDENTITY) for codec in codecs.CODEC_IDS if codec != "pnm_png_9" or spec["type"] == "pnm"]
    planned.extend((f"transfer_{kind}", "zstd_3", tuple(donor_layouts[kind])) for kind in (*NOMINATORS, "exact"))
    planned.append(("engine_off", "zstd_3", axes.IDENTITY))
    planned.extend((f"adapt_{kind}", "zstd_3", tuple(adapt_layouts[kind])) for kind in (*NOMINATORS, "exact"))
    op, origin, step, row = adapt_layouts["exact"]
    for control, alternative in (("origin_zero", (op, 0, step, row)), ("horizontal", (1, origin, step, row)),
                                 ("vertical", (2, origin, step, row))):
        planned.append((f"adapt_{control}", "zstd_3", alternative if op else axes.IDENTITY))
    assessor = None
    try:
        assessor = raster_assess(source, spec["type"])
        if assessor:
            step, row, offset = (assessor[key] for key in ("step_bytes", "row_bytes", "raster_offset"))
            planned.extend((("known_origin_both", "zstd_3", (3, offset, step, row)),
                            ("known_zero_both", "zstd_3", (3, 0, step, row))))
    except ERRORS as error:
        failures.append({"member": name, "arm": "format_assessment", "type": type(error).__name__, "reason": str(error)})
    result = {"input": {"bytes": len(source), "sha256": digest(source)}, "donor": spec["donor"],
              "raster_assessment": assessor, "arms": {}}
    for arm, method, layout in planned:
        try:
            target = args.scratch / "archives" / name / f"{arm}.axr1"
            result["arms"][arm] = record_archive(source, method, layout, target)
        except TimeoutError:
            raise
        except ERRORS as error:
            failures.append({"member": name, "arm": arm, "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = rss()
    return result


def evaluate(args, registry, result):
    donor, _ = check_lock(args, result, "donor")
    adapt, approved_at = check_lock(args, result, "adapt")
    require(adapt["donor_lock_sha256"] == args.donor_sha and adapt["donor_audit_sha256"] == result["donor_audit_sha256"]
            and set(donor["members"]) == set(registry["donors"]) and set(adapt["members"]) == set(registry["evaluation"]),
            "selection lock lineage or cohort differs")
    require(not (args.scratch / "archives").exists(), "whole evaluation archive path is not pristine")
    result["evaluation_started_ns"] = time_ns()
    require(result["evaluation_started_ns"] >= approved_at, "evaluation predates independent adaptation approval")
    for name, spec in registry["evaluation"].items():
        signal.alarm(MEMBER_SECONDS)
        try:
            committed = adapt["members"][name]
            path = args.scratch / "sources" / f"{name}.source"
            require(path.stat().st_size == spec["bytes"], "recipient extent differs")
            source = path.read_bytes()
            require(digest(source) == committed["source_sha256"] and digest(source[:PREFIX]) == committed["prefix_sha256"],
                    "recipient changed after both frozen decisions")
            donor_layouts = donor["members"][spec["donor"]]["layouts"]
            adapt_layouts = committed["layouts"]
            require(set(donor_layouts) == set(adapt_layouts) == set(CHOICES), "missing locked experimental roles")
            result["members"][name] = score_file(args, name, spec, source, donor_layouts, adapt_layouts, result["failures"])
            require(rss() <= RSS_CAP, "evaluator RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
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
        signal.signal(signal.SIGALRM, timeout)
        if args.phase == "evaluate":
            evaluate(args, json.loads(raw_plan), result)
        else:
            discover(args, json.loads(raw_plan), result)
    except ERRORS as error:
        result["failures"].append({"stage": args.phase, "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = rss()
    receipt = json_bytes(result)
    write_new(args.receipt, receipt)
    if args.phase != "evaluate" and not result["failures"]:
        write_lock(args, result, receipt)
    print(f"{len(result['members'])} {args.phase} members, {len(result['failures'])} failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
