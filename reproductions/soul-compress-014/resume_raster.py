#!/usr/bin/env python3
"""Retry only the two released whole-image transports with an explicit client name."""

import argparse
import json
from pathlib import Path
import platform
import signal
import subprocess
import sys
from time import monotonic, time_ns
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import layout_wire as wire
import run


HERE = Path(__file__).resolve().parent
ORIGINAL = "33b87d281b4df202976bb66155a99c2f7d006b03"
LOCK = "a7a6d03477ad6510e2ffd342e01dc2bb6bc9e0942082d14c3fbb4e60b8ca3746"
ORIGINAL_PRIMARY = "b10c5faadd64dd83216807497357bbd95fe1aa10553a8512b4a863e70149056a"
ORIGINAL_AUDIT = "fee8091e2840f25af800d9f15889ff6e8427e789de497796a390d227114d7423"
MEMBERS = ("sailboat-ppm", "boats-pgm")
UPDATED = ("RESUME.md", "resume.sha256", "resume_raster.py", "verify_resume.py")


def checked_amendment(revision):
    run.require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision),
                "exact signed amendment commit required")
    for item in UPDATED:
        path = (HERE / item).relative_to(HERE.parent.parent)
        content = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=HERE)
        run.require(content == (HERE / item).read_bytes(), f"amendment path differs: {item}")
    actual = run.digest((HERE / "RESUME.md").read_bytes())
    run.require((HERE / "resume.sha256").read_text().split() == [actual, "RESUME.md"], "amendment digest differs")
    return actual


def acquire_image(spec, path):
    opened_at = time_ns()
    start = monotonic()
    expected = spec["bytes"]
    run.require(spec["pnm"] and 0 < expected <= wire.SOURCE_CAP, "image outside frozen scope")
    request = Request(spec["url"], headers={"User-Agent": "SOUL-Research-Compression/1.0", "Accept": "*/*"})
    data = bytearray()
    with urlopen(request, timeout=20) as response:
        run.require(response.status == 200 and urlparse(response.url).scheme == "https",
                    "retry requires a complete HTTPS response")
        while block := response.read(min(65_536, expected - len(data) + 1)):
            data.extend(block)
            run.require(len(data) <= expected and monotonic() - start <= 40, "image transfer exceeded bound")
    run.require(len(data) == expected, "complete image extent differs from unchanged registry")
    source = bytes(data)
    run.write_new(path, source)
    return source, {"bytes": expected, "sha256": run.digest(source), "opened_unix_ns": opened_at,
                    "staged_unix_ns": time_ns()}


def evaluate_member(args, name, spec, original_lock):
    source, identity = acquire_image(spec, args.scratch / "evaluation" / f"{name}.source")
    locked = original_lock["profiles"][spec["profile"]]["layouts"]
    run.require(set(locked) == set(run.CHOICES) and tuple(locked["engine_off"]) == wire.IDENTITY,
                "unchanged locked profiles differ")
    methods = [(method, method, wire.IDENTITY) for method in run.codecs.CODEC_IDS]
    methods.extend((arm, run.LAYOUT_CODEC, wire.Layout(*locked[arm])) for arm in run.CHOICES)
    arms, failures = {}, []
    for arm, method, layout in methods:
        try:
            folder = args.scratch / "evaluation_archives" / name
            arms[arm] = run.archive_and_verify(source, layout, method, folder / f"{arm}.mlr1")
        except TimeoutError:
            raise
        except run.ERRORS as error:
            failures.append({"member": name, "arm": arm, "type": type(error).__name__, "reason": str(error)})
    return {"profile": spec["profile"], "input": identity, "arms": arms, "peak_rss_bytes": run.rss()}, failures


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--amendment-commit", required=True)
    cli.add_argument("--original-scratch", required=True, type=Path)
    cli.add_argument("--scratch", required=True, type=Path)
    cli.add_argument("--original-primary", required=True, type=Path)
    cli.add_argument("--original-audit", required=True, type=Path)
    cli.add_argument("--receipt", required=True, type=Path)
    args = cli.parse_args()
    if args.receipt.exists():
        cli.error("receipt output must be a new file")
    result = {"phase": "evaluation", "frozen_commit": ORIGINAL, "amendment_commit": args.amendment_commit,
              "python": platform.python_version(), "receiver": platform.platform(), "members": {}, "failures": []}
    try:
        run.require(platform.python_implementation() == "CPython" and sys.version_info[:3] == (3, 11, 13),
                    "registered receiver is CPython 3.11.13")
        result["protocol_sha256"] = run.checked_freeze(ORIGINAL)
        result["amendment_sha256"] = checked_amendment(args.amendment_commit)
        result["registry_sha256"] = run.digest((HERE / "sources.json").read_bytes())
        result["codec_versions"] = run.codecs.check_versions()
        snapshot = (args.original_scratch / "selection-lock.json").read_bytes()
        first_primary = args.original_primary.read_bytes()
        first_audit = args.original_audit.read_bytes()
        run.require(run.digest(snapshot) == LOCK and run.digest(first_primary) == ORIGINAL_PRIMARY
                    and run.digest(first_audit) == ORIGINAL_AUDIT, "original receipts or selection lock differ")
        primary = json.loads(first_primary)
        run.require(not set(MEMBERS).intersection(primary["members"]) and json.loads(first_audit)["exact_archives"] == 64,
                    "first pass scope differs")
        result.update(lock_sha256=LOCK, original_primary_sha256=ORIGINAL_PRIMARY, original_audit_sha256=ORIGINAL_AUDIT)
        args.scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        run.require(not any(args.scratch.iterdir()), "amendment requires empty scratch directory")
        selected = run.source_plan()["evaluation"]
        lock = json.loads(snapshot)
        signal.signal(signal.SIGALRM, run.timed_out)
        result["evaluation_started_unix_ns"] = time_ns()
        for name in MEMBERS:
            signal.alarm(run.MAX_SOURCE_WALL)
            try:
                member, failures = evaluate_member(args, name, selected[name], lock)
                result["members"][name] = member
                result["failures"].extend(failures)
                run.require(run.rss() <= run.MAX_PARENT_RSS, "amended Python receiver RSS exceeds 128 MiB")
            except run.ERRORS as error:
                result["failures"].append({"member": name, "type": type(error).__name__, "reason": str(error)})
            finally:
                signal.alarm(0)
    except run.ERRORS as error:
        result["failures"].append({"stage": "amendment", "type": type(error).__name__, "reason": str(error)})
    result["peak_rss_bytes"] = run.rss()
    run.write_new(args.receipt, run.serialized(result))
    print(f"{len(result['members'])} raster retry members and {len(result['failures'])} failures")
    return bool(result["failures"])


if __name__ == "__main__":
    sys.exit(main())
