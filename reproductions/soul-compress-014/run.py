#!/usr/bin/env python3
"""Freeze learned layouts on real development files, then score separate whole files."""

import argparse
import hashlib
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
from urllib.request import urlopen
import zlib

import layout_wire as wire
import nominate
import whole_codecs as codecs


HERE = Path(__file__).resolve().parent
FROZEN = (
    "PROTOCOL.md", "protocol.sha256", "sources.json", "run.py", "layout_wire.py",
    "whole_codecs.py", "nominate.py", "independent.py",
    "../soul-compress-013/external_codecs.py", "../soul-compress-013/external_engine.py",
    "../soul-compress-013/external-engine/Cargo.toml", "../soul-compress-013/external-engine/Cargo.lock",
    "../soul-compress-013/external-engine/src/main.rs",
)
NOMINATORS = ("engine", "direct", "order0")
CHOICES = (*NOMINATORS, "exhaustive", "engine_off")
LAYOUT_CODEC = "zstd_3"
K = 8
MAX_PARENT_RSS = 128 * 1024**2
MAX_SOURCE_WALL = 90
ERRORS = (OSError, ValueError, TypeError, ArithmeticError, KeyError, RuntimeError,
          struct.error, subprocess.SubprocessError)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def serialized(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


def write_new(path, data):
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    with path.open("xb") as output:
        output.write(data)


def rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def checked_freeze(revision):
    require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "exact frozen revision required")
    for item in FROZEN:
        path = (HERE / item).resolve().relative_to(HERE.parent.parent)
        content = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=HERE)
        require(content == (HERE / item).read_bytes(), f"frozen path differs: {item}")
    actual = digest((HERE / "PROTOCOL.md").read_bytes())
    require((HERE / "protocol.sha256").read_text().split() == [actual, "PROTOCOL.md"], "protocol digest differs")
    return actual


def source_plan():
    return json.loads((HERE / "sources.json").read_bytes())


def acquire(spec, destination):
    opened_at = time_ns()
    start = monotonic()
    expected = spec["bytes"]
    require(0 < expected <= wire.SOURCE_CAP, "registered complete input exceeds cap")
    data = bytearray()
    with urlopen(spec["url"], timeout=20) as response:
        require(urlparse(response.url).scheme == "https", "source did not remain HTTPS")
        while block := response.read(min(65_536, expected - len(data) + 1)):
            data.extend(block)
            require(len(data) <= expected and monotonic() - start <= 40, "source exceeded registered extent or budget")
    require(len(data) == expected, "source extent differs from registered complete file length")
    source = bytes(data)
    if "git_blob" in spec:
        check = hashlib.sha1(f"blob {expected}\0".encode("ascii"), usedforsecurity=False)
        check.update(source)
        require(check.hexdigest() == spec["git_blob"], "source Git blob differs")
    write_new(destination, source)
    return source, {"bytes": expected, "sha256": digest(source), "opened_unix_ns": opened_at,
                    "staged_unix_ns": time_ns()}


def layout_key(layout):
    return "-".join(map(str, layout))


def archive_and_verify(source, layout, method, target, transformed=None):
    start = perf_counter_ns()
    materialized = wire.forward(source, layout) if transformed is None else transformed
    encoded = codecs.encode(method, materialized)
    archive = wire.pack(source, encoded.data, codecs.CODEC_IDS[method], layout)
    encoded_at = perf_counter_ns()
    header = wire.unpack(archive)
    decoded = codecs.decode(method, header.payload, expected_bytes=header.source_bytes)
    restored = wire.inverse(decoded.data, header.layout)
    decoded_at = perf_counter_ns()
    require(restored == source and zlib.crc32(restored) == header.source_crc32, "restored whole file differs")
    write_new(target, archive)
    return {
        "complete_bytes": len(archive), "header_bytes": wire.HEADER.size, "payload_bytes": len(header.payload),
        "layout": layout, "codec": method, "codec_id": header.codec_id, "source_crc32": header.source_crc32,
        "archive_sha256": digest(archive), "source_sha256": digest(restored),
        "encode_ns": encoded_at - start, "decode_ns": decoded_at - encoded_at,
        "encode_child_ns": encoded.elapsed_ns, "decode_child_ns": decoded.elapsed_ns,
        "encode_child_rss_bytes": encoded.peak_rss_bytes, "decode_child_rss_bytes": decoded.peak_rss_bytes,
    }


def development_member(source, folder, engine_bin):
    started = perf_counter_ns()
    transformed = {layout: wire.forward(source, layout) for layout in wire.LAYOUTS}
    transform_ns = perf_counter_ns() - started
    ranking = nominate.rank(transformed, engine_bin=engine_bin)
    trials = {}
    for layout in wire.LAYOUTS:
        key = layout_key(layout)
        trials[key] = archive_and_verify(source, layout, LAYOUT_CODEC, folder / f"{key}.mlr1", transformed[layout])

    def choose(layouts):
        winner = min(layouts, key=lambda item: (trials[layout_key(item)]["complete_bytes"], item))
        return {"layout": winner, "trials": list(layouts),
                "development_bytes": trials[layout_key(winner)]["complete_bytes"]}

    choices = {name: choose(ranking[name]["ranked"][:K]) for name in NOMINATORS}
    choices.update(exhaustive=choose(wire.LAYOUTS), engine_off=choose((wire.IDENTITY,)))
    return {"transform_ns": transform_ns, "ranking": ranking, "trials": trials, "choices": choices,
            "elapsed_ns": perf_counter_ns() - started, "peak_rss_bytes": rss()}


def timed_out(_signum, _frame):
    raise TimeoutError("registered member exceeded 90-second complete processing bound")


def development(args, source_registry, result):
    args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not any(args.scratch.iterdir()), "development requires empty scratch directory")
    binary = nominate.verify_engine_binary(nominate.ENGINE_BINARY)
    result["engine"] = {"release": nominate.ENGINE_REVISION, "sha256": nominate.ENGINE_SHA256,
                        "encoder_binary_bytes": binary.stat().st_size}
    for profile, spec in source_registry["development"].items():
        signal.alarm(MAX_SOURCE_WALL)
        try:
            data, identity = acquire(spec, args.scratch / "development" / f"{profile}.source")
            output = development_member(data, args.scratch / "development_archives" / profile, binary)
            result["members"][profile] = {"input": identity, **output}
            require(rss() <= MAX_PARENT_RSS, "development Python receiver RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": profile, "type": type(error).__name__, "reason": str(error)})
        finally:
            signal.alarm(0)
    result["peak_rss_bytes"] = rss()
    receipt_bytes = serialized(result)
    write_new(args.receipt, receipt_bytes)
    if result["failures"]:
        return
    lock = {"frozen_commit": result["frozen_commit"], "protocol_sha256": result["protocol_sha256"],
            "registry_sha256": result["registry_sha256"], "development_receipt_sha256": digest(receipt_bytes),
            "locked_unix_ns": time_ns(), "profiles": {}}
    for profile, member in result["members"].items():
        lock["profiles"][profile] = {
            "input_sha256": member["input"]["sha256"],
            "layouts": {arm: value["layout"] for arm, value in member["choices"].items()},
        }
    snapshot = serialized(lock)
    write_new(args.scratch / "selection-lock.json", snapshot)
    print("Selection lock SHA-256", digest(snapshot))


def evaluation(args, source_registry, result):
    require(isinstance(args.lock_sha, str) and len(args.lock_sha) == 64, "published development selection digest required")
    snapshot = (args.scratch / "selection-lock.json").read_bytes()
    require(digest(snapshot) == args.lock_sha, "development selection snapshot differs")
    lock = json.loads(snapshot)
    for key in ("frozen_commit", "protocol_sha256", "registry_sha256"):
        require(lock[key] == result[key], f"development lock has different {key}")
    require(set(lock["profiles"]) == set(source_registry["development"]), "development profile set differs")
    require(not (args.scratch / "evaluation").exists() and not (args.scratch / "evaluation_archives").exists(),
            "evaluation output must begin pristine")
    result["lock_sha256"] = args.lock_sha
    result["evaluation_started_unix_ns"] = time_ns()
    require(result["evaluation_started_unix_ns"] >= lock["locked_unix_ns"], "evaluation precedes selection lock")
    for name, spec in source_registry["evaluation"].items():
        signal.alarm(MAX_SOURCE_WALL)
        try:
            data, identity = acquire(spec, args.scratch / "evaluation" / f"{name}.source")
            learned = lock["profiles"][spec["profile"]]["layouts"]
            require(set(learned) == set(CHOICES) and tuple(learned["engine_off"]) == wire.IDENTITY,
                    "missing matched layout intervention")
            methods = [(method, method, wire.IDENTITY) for method in codecs.CODEC_IDS
                       if method != "pnm_png_9" or spec["pnm"]]
            methods.extend((arm, LAYOUT_CODEC, wire.Layout(*learned[arm])) for arm in CHOICES)
            arms = {}
            for arm, method, layout in methods:
                try:
                    arms[arm] = archive_and_verify(data, layout, method,
                        args.scratch / "evaluation_archives" / name / f"{arm}.mlr1")
                except TimeoutError:
                    raise
                except ERRORS as error:
                    result["failures"].append({"member": name, "arm": arm, "type": type(error).__name__,
                                               "reason": str(error)})
            result["members"][name] = {"profile": spec["profile"], "input": identity, "arms": arms,
                                       "peak_rss_bytes": rss()}
            require(rss() <= MAX_PARENT_RSS, "evaluation Python receiver RSS exceeds 128 MiB")
        except ERRORS as error:
            result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
        finally:
            signal.alarm(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("development", "evaluation"))
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--lock-sha")
    args = parser.parse_args()
    if args.receipt.exists():
        parser.error("receipt output must be a new file")
    result = {"phase": args.phase, "frozen_commit": args.frozen_commit, "python": platform.python_version(),
              "receiver": platform.platform(), "members": {}, "failures": []}
    try:
        require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                "registered receiver is CPython 3.11.13")
        result["protocol_sha256"] = checked_freeze(args.frozen_commit)
        result["registry_sha256"] = digest((HERE / "sources.json").read_bytes())
        result["codec_versions"] = codecs.check_versions()
        signal.signal(signal.SIGALRM, timed_out)
        if args.phase == "development":
            development(args, source_plan(), result)
        else:
            evaluation(args, source_plan(), result)
    except ERRORS as error:
        result["failures"].append({"stage": "phase", "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = rss()
    if not args.receipt.exists():
        write_new(args.receipt, serialized(result))
    print(f"{len(result['members'])} {args.phase} members and {len(result['failures'])} failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
