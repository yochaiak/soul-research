#!/usr/bin/env python3
"""Discover representations from anonymous byte prefixes, then encode whole files."""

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

import geometry
import nomination


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "soul-compress-014"))
import whole_codecs as codecs
sys.path.pop(0)

HEADER = struct.Struct("<4sBBHHII")
SOURCE_CAP = 1 << 20
ARCHIVE_CAP = 2 << 20
PARENT_CAP = 128 << 20
MEMBER_SECONDS = 90
NOMINATORS = ("engine", "direct", "order0")
CHOICES = (*NOMINATORS, "exact_prefix", "engine_off")
K = 8
FROZEN = ("PROTOCOL.md", "protocol.sha256", "sources.json", "geometry.py", "nomination.py", "run.py", "independent.py",
          "../soul-compress-014/whole_codecs.py", "../soul-compress-014/layout_wire.py",
          "../soul-compress-014/independent.py", "../soul-compress-013/external_codecs.py",
          "../soul-compress-013/external_engine.py", "../soul-compress-013/external-engine/Cargo.toml",
          "../soul-compress-013/external-engine/Cargo.lock", "../soul-compress-013/external-engine/src/main.rs")
ERRORS = (OSError, ValueError, TypeError, KeyError, ArithmeticError, RuntimeError, struct.error, subprocess.SubprocessError)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def write_new(path, contents):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(contents)


def rss():
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if sys.platform == "darwin" else size * 1024


def check_freeze(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "exact frozen commit required")
    for name in FROZEN:
        path = (HERE / name).resolve()
        relative = path.relative_to(HERE.parent.parent)
        require(subprocess.check_output(("git", "show", f"{revision}:{relative}"), cwd=HERE) == path.read_bytes(),
                f"frozen path differs: {name}")
    checksum = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [checksum, "PROTOCOL.md"], "protocol digest differs")
    return checksum


def source_plan():
    return json.loads((HERE / "sources.json").read_bytes())


def stage(spec, path):
    expected = spec["bytes"]
    require(2 * geometry.PREFIX_CAP <= expected <= SOURCE_CAP, "whole source extent is outside the cohort bounds")
    checksum = sha256()
    git_id = sha1(f"blob {expected}\0".encode(), usedforsecurity=False)
    received = 0
    request = Request(spec["url"], headers={"User-Agent": "SOUL-Research-Compression/1.0", "Accept": "*/*"})
    deadline = monotonic() + 45
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with urlopen(request, timeout=20) as network:
        require(network.status == 200 and urlparse(network.url).scheme == "https", "whole HTTPS response required")
        with path.open("xb") as output:
            while chunk := network.read(min(65536, expected - received + 1)):
                received += len(chunk)
                require(received <= expected and monotonic() <= deadline, "transport size or wall exceeded bound")
                checksum.update(chunk)
                git_id.update(chunk)
                output.write(chunk)
    require(received == expected and git_id.hexdigest() == spec.get("git_blob", git_id.hexdigest()),
            "registered complete source extent or Git identity differs")
    return {"bytes": received, "sha256": checksum.hexdigest(), "staged_ns": time_ns()}


def pack(original, payload, method, layout):
    geometry.validate(layout)
    require(0 < len(original) <= SOURCE_CAP and 0 < len(payload) <= ARCHIVE_CAP - HEADER.size,
            "source or FLR1 payload size exceeds bound")
    require(method != "pnm_png_9" or tuple(layout) == geometry.IDENTITY, "native image mode requires identity")
    return HEADER.pack(b"FLR1", codecs.CODEC_IDS[method], *layout, len(original), zlib.crc32(original)) + payload


def restore(blob):
    require(HEADER.size < len(blob) <= ARCHIVE_CAP, "invalid FLR1 archive extent")
    magic, codec, op, first, second, size, crc = HEADER.unpack_from(blob)
    layout = geometry.validate((op, first, second))
    require(magic == b"FLR1" and codec in codecs.NAMES and 0 < size <= SOURCE_CAP, "invalid FLR1 header")
    require(codec != 11 or layout == geometry.IDENTITY, "specialist does not accept a learned layout")
    decoded = codecs.decode(codecs.NAMES[codec], blob[HEADER.size:], expected_bytes=size)
    original = geometry.inverse(decoded.data, layout)
    require(len(original) == size and zlib.crc32(original) == crc, "FLR1 original extent or CRC differs")
    return original, decoded


def layout_key(layout):
    return "-".join(map(str, layout))


def select(prefix):
    """The entire learning interface accepts exactly one opaque byte prefix."""
    require(len(prefix) == geometry.PREFIX_CAP, "fixed opaque prefix extent required")
    began = perf_counter_ns()
    geometry_decision = geometry.probe(prefix)
    transformed = {layout: geometry.forward(prefix, layout) for layout in geometry_decision.layouts}
    geometry_ns = perf_counter_ns() - began
    rank = nomination.rank(transformed)
    phase = perf_counter_ns()
    trials = {}
    for layout, sample in transformed.items():
        measured = codecs.encode("zstd_3", sample)
        blob = pack(prefix, measured.data, "zstd_3", layout)
        trials[layout_key(layout)] = {"layout": layout, "complete_bytes": len(blob), "archive_sha256": digest(blob),
                                      "transformed_sha256": digest(sample), "encode_ns": measured.elapsed_ns,
                                      "peak_rss_bytes": measured.peak_rss_bytes}

    def pick(layouts):
        winner = min(layouts, key=lambda layout: (trials[layout_key(layout)]["complete_bytes"], layout))
        return {"layout": winner, "considered": layouts, "paid_prefix_bytes": trials[layout_key(winner)]["complete_bytes"]}

    selected = {kind: pick(rank[kind]["ranked"][:K]) for kind in NOMINATORS}
    selected.update(exact_prefix=pick(geometry_decision.layouts), engine_off=pick((geometry.IDENTITY,)))
    return {"prefix_sha256": digest(prefix), "probe": asdict(geometry_decision), "geometry_ns": geometry_ns,
            "nomination": rank, "trials": trials, "trial_wall_ns": perf_counter_ns() - phase, "choices": selected,
            "wall_ns": perf_counter_ns() - began}


def stop(_signum, _frame):
    raise TimeoutError("registered member exceeded 90 seconds")


def discover(args, registry, result):
    args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not any(args.scratch.iterdir()), "discovery scratch must begin empty")
    for name, spec in registry.items():
        signal.alarm(MEMBER_SECONDS)
        try:
            path = args.scratch / "sources" / f"{name}.source"
            input_identity = stage(spec, path)
            with path.open("rb") as file:
                prefix = file.read(geometry.PREFIX_CAP)
            result["members"][name] = {"input": input_identity, **select(prefix)}
            require(rss() <= PARENT_CAP, "discovery parent RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
        finally:
            signal.alarm(0)


def establish_lock(args, result, receipt):
    lock = {name: result[name] for name in ("frozen_commit", "protocol_sha256", "registry_sha256")}
    lock.update(discover_receipt_sha256=digest(receipt), locked_unix_ns=time_ns(), members={})
    for name, data in result["members"].items():
        lock["members"][name] = {"source_sha256": data["input"]["sha256"], "prefix_sha256": data["prefix_sha256"],
                                 "layouts": {arm: choice["layout"] for arm, choice in data["choices"].items()}}
    contents = json_bytes(lock)
    write_new(args.scratch / "selection-lock.json", contents)
    print("Selection lock SHA-256", digest(contents))


def archive(source, method, layout, path):
    began = perf_counter_ns()
    encoder = codecs.encode(method, geometry.forward(source, layout))
    blob = pack(source, encoder.data, method, layout)
    encoded_at = perf_counter_ns()
    restored, decoder = restore(blob)
    decoded_at = perf_counter_ns()
    require(restored == source, "whole-file byte equality fails")
    write_new(path, blob)
    return {"layout": layout, "codec": method, "codec_id": codecs.CODEC_IDS[method], "complete_bytes": len(blob),
            "header_bytes": HEADER.size, "transformation_bytes": 5, "metadata_bytes": HEADER.size - 5,
            "payload_bytes": len(encoder.data), "archive_sha256": digest(blob), "source_sha256": digest(restored),
            "encode_ns": encoded_at - began, "decode_ns": decoded_at - encoded_at,
            "encode_child_ns": encoder.elapsed_ns, "decode_child_ns": decoder.elapsed_ns,
            "encode_child_rss_bytes": encoder.peak_rss_bytes, "decode_child_rss_bytes": decoder.peak_rss_bytes}


def evaluate(args, registry, result):
    snapshot = (args.scratch / "selection-lock.json").read_bytes()
    require(args.lock_sha is not None and args.lock_sha == digest(snapshot), "published discovery lock digest required")
    lock = json.loads(snapshot)
    require(all(lock[key] == result[key] for key in ("frozen_commit", "protocol_sha256", "registry_sha256"))
            and set(lock["members"]) == set(registry), "discovery lock identities or cohort differ")
    require(not (args.scratch / "archives").exists(), "evaluation archives must not exist before scoring")
    result.update(lock_sha256=args.lock_sha, evaluation_started_unix_ns=time_ns())
    require(result["evaluation_started_unix_ns"] >= lock["locked_unix_ns"], "whole-file scoring predates layout lock")
    for name, spec in registry.items():
        signal.alarm(MEMBER_SECONDS)
        try:
            committed = lock["members"][name]
            path = args.scratch / "sources" / f"{name}.source"
            require(path.stat().st_size == spec["bytes"], "staged source extent differs")
            source = path.read_bytes()
            require(digest(source) == committed["source_sha256"] and
                    digest(source[:geometry.PREFIX_CAP]) == committed["prefix_sha256"], "whole input or prefix changed")
            layouts = committed["layouts"]
            require(set(layouts) == set(CHOICES) and tuple(layouts["engine_off"]) == geometry.IDENTITY,
                    "missing or changed locked choices")
            arms = [(codec, codec, geometry.IDENTITY) for codec in codecs.CODEC_IDS
                    if codec != "pnm_png_9" or spec["pnm"]]
            arms.extend((arm, "zstd_3", tuple(layouts[arm])) for arm in CHOICES)
            arms.append(("fixed_lane3_delta", "zstd_3", geometry.Layout(3, 3, 0)))
            item = {"input": {"bytes": len(source), "sha256": digest(source)}, "arms": {}, "raster_assessment": None}
            if spec["pnm"]:
                # Semantic parsing is confined to this downstream independent reference.
                try:
                    width, height, channels, offset = codecs._pnm_shape(source, len(source))
                    item["raster_assessment"] = {"width": width, "height": height, "channels": channels,
                                                 "raster_offset": offset, "row_bytes": width * channels}
                    arms.append(("known_row_delta", "zstd_3", geometry.Layout(1, width * channels, 0)))
                except ERRORS as error:
                    result["failures"].append({"member": name, "arm": "known_row_delta", "type": type(error).__name__,
                                               "reason": str(error)})
            for arm, method, layout in arms:
                try:
                    item["arms"][arm] = archive(source, method, layout, args.scratch / "archives" / name / f"{arm}.flr1")
                except TimeoutError:
                    raise
                except ERRORS as error:
                    result["failures"].append({"member": name, "arm": arm, "type": type(error).__name__,
                                               "reason": str(error)})
            item["peak_rss_bytes"] = rss()
            result["members"][name] = item
            require(rss() <= PARENT_CAP, "evaluation parent RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
        finally:
            signal.alarm(0)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--phase", required=True, choices=("discover", "evaluate"))
    cli.add_argument("--frozen-commit", required=True)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    cli.add_argument("--lock-sha")
    args = cli.parse_args()
    if args.receipt.exists():
        cli.error("receipt output must be a new file")
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "python": platform.python_version(),
              "receiver": platform.platform(), "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "registered receiver is CPython 3.11.13")
        result["protocol_sha256"] = check_freeze(args.frozen_commit)
        result["registry_sha256"] = digest((HERE / "sources.json").read_bytes())
        result["codec_versions"] = codecs.check_versions()
        signal.signal(signal.SIGALRM, stop)
        if args.phase == "discover":
            binary = nomination.verify_engine_binary(nomination.ENGINE_BINARY)
            result["engine"] = {"sha256": nomination.ENGINE_SHA256, "revision": nomination.ENGINE_REVISION,
                                "encoder_binary_bytes": binary.stat().st_size}
            discover(args, source_plan(), result)
        else:
            evaluate(args, source_plan(), result)
    except ERRORS as error:
        result["failures"].append({"stage": args.phase, "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = rss()
    receipt = json_bytes(result)
    write_new(args.receipt, receipt)
    if args.phase == "discover" and not result["failures"]:
        establish_lock(args, result, receipt)
    print(f"{len(result['members'])} {args.phase} sources, {len(result['failures'])} failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
