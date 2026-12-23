#!/usr/bin/env python3
"""Audit the exact two-member HTTP transport amendment to COMPRESS-014."""

import argparse
import json
from pathlib import Path
import re
import resource
import subprocess
import sys
from time import perf_counter_ns, time_ns

import independent as original


BASE = "33b87d281b4df202976bb66155a99c2f7d006b03"
LOCK = "a7a6d03477ad6510e2ffd342e01dc2bb6bc9e0942082d14c3fbb4e60b8ca3746"
PRIMARY = "b10c5faadd64dd83216807497357bbd95fe1aa10553a8512b4a863e70149056a"
AUDIT = "fee8091e2840f25af800d9f15889ff6e8427e789de497796a390d227114d7423"
DEVELOPMENT_AUDIT = "bb69f4850fa0307b28e3570c0dca818423244b5f9333455d7d52da20e12f23d2"
RETRY = ("sailboat-ppm", "boats-pgm")
AMEND_FILES = ("RESUME.md", "resume.sha256", "resume_raster.py", "verify_resume.py")


def check_amendment(commit):
    original.require(re.fullmatch("[0-9a-f]{40}", commit) is not None, "exact amendment commit required")
    message = subprocess.check_output(("git", "show", "-s", "--format=%B", commit), cwd=original.ROOT, text=True)
    original.require("Signed-off-by: " in message, "amendment is missing DCO sign-off")
    subprocess.run(("git", "merge-base", "--is-ancestor", BASE, commit), cwd=original.ROOT, check=True)
    for entry in (*original.FROZEN, *AMEND_FILES):
        local = (original.HERE / entry).resolve()
        name = local.relative_to(original.ROOT)
        frozen = subprocess.check_output(("git", "show", f"{commit}:{name}"), cwd=original.ROOT)
        original.require(frozen == local.read_bytes(), f"amended dependency differs: {entry}")
    checksum = original.digest((original.HERE / "RESUME.md").read_bytes())
    original.require((original.HERE / "resume.sha256").read_text().split() == [checksum, "RESUME.md"],
                     "transport amendment checksum differs")
    return checksum


def pinned_receipt(path, expected):
    content = path.read_bytes()
    original.require(original.digest(content) == expected, f"pinned receipt differs: {path.name}")
    return json.loads(content)


def review_original(args, identities, plan):
    before = pinned_receipt(args.original_primary, PRIMARY)
    audit = pinned_receipt(args.original_audit, AUDIT)
    development = pinned_receipt(args.development_audit, DEVELOPMENT_AUDIT)
    lock = pinned_receipt(args.original_scratch / "selection-lock.json", LOCK)
    original.require(all(candidate[key] == value for candidate in (before, audit, development, lock)
                         for key, value in identities.items()), "original phase identity differs")
    unaffected = set(plan["evaluation"]) - set(RETRY)
    original.require(audit["primary_receipt_sha256"] == PRIMARY and audit["exact_archives"] == 64
                     and development["phase"] == "development" and development["exact_archives"] == 96
                     and development["primary_receipt_sha256"] == lock["development_receipt_sha256"]
                     and not development["failures"] and not development["primary_failures"]
                     and before["lock_sha256"] == audit["lock_sha256"] == development["lock_sha256"] == LOCK
                     and set(audit["members"]) == set(before["members"]) == unaffected,
                     "original outcome does not establish four unaffected evaluated members and locked development")
    original.require(len(before["failures"]) == len(audit["failures"]) == len(RETRY)
                     and {item["member"] for item in before["failures"]} == {item["member"] for item in audit["failures"]}
                     == set(RETRY)
                     and all(item["type"] == "HTTPError" and item["reason"] == "HTTP Error 406: Not Acceptable"
                             for item in before["failures"]),
                     "original failed scope was not two pre-admission transport rejections")
    for member in RETRY:
        original.require(not (args.original_scratch / "evaluation" / f"{member}.source").exists()
                         and not (args.original_scratch / "evaluation_archives" / member).exists(),
                         "a raster source from the rejected transfer was staged or scored")
    return lock, development, audit


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--amendment-commit", required=True)
    for name in ("original-scratch", "scratch", "original-primary", "original-audit",
                 "development-audit", "primary", "receipt"):
        options.add_argument(f"--{name}", required=True, type=Path)
    args = options.parse_args()
    output = {"phase": "evaluation", "amendment_commit": args.amendment_commit,
              "members": {}, "failures": []}
    begin = perf_counter_ns()
    try:
        protocol, registry = original.check_freeze(BASE)
        amendment = check_amendment(args.amendment_commit)
        identifiers = {"frozen_commit": BASE, "protocol_sha256": protocol, "registry_sha256": registry}
        plan = json.loads((original.HERE / "sources.json").read_bytes())
        lock, development, before = review_original(args, identifiers, plan)
        raw = args.primary.read_bytes()
        measured = json.loads(raw)
        expected = {**identifiers, "phase": "evaluation", "amendment_commit": args.amendment_commit,
                    "amendment_sha256": amendment, "lock_sha256": LOCK, "original_primary_sha256": PRIMARY,
                    "original_audit_sha256": AUDIT, "python": "3.11.13", "codec_versions": original.CODEC_VERSIONS}
        original.require(all(measured[key] == value for key, value in expected.items())
                         and 0 < measured["peak_rss_bytes"] <= original.RSS_BOUND
                         and measured["evaluation_started_unix_ns"] >= before["completed_unix_ns"],
                         "amended receipt identities or retry chronology differ")
        output.update(expected, primary_receipt_sha256=original.digest(raw), primary_failures=measured["failures"],
                      development_audit_sha256=DEVELOPMENT_AUDIT)
        scope = {"evaluation": {name: plan["evaluation"][name] for name in RETRY}}
        output["members"] = original.verify_evaluation(scope, measured, args.scratch, lock, development,
                                                       output["failures"])
        unique = {row["input"]["sha256"] for row in before["members"].values()}
        for name, row in output["members"].items():
            digest = row["input"]["sha256"]
            original.require(digest not in unique, f"{name} duplicates another evaluation source")
            unique.add(digest)
    except original.ERRORS as error:
        output["failures"].append({"stage": "transport amendment", "reason": str(error)})
    output["exact_archives"] = sum(len(m["archives"]) for m in output["members"].values())
    output["wall_ns"] = perf_counter_ns() - begin
    output["completed_unix_ns"] = time_ns()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    output["peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    if not output["failures"] and output["exact_archives"] != 34:
        output["failures"].append({"stage": "transport amendment", "reason": "two complete raster arms expected"})
    args.receipt.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with args.receipt.open("x") as receipt:
        json.dump(output, receipt, sort_keys=True, indent=2)
        receipt.write("\n")
    print(f"{output['exact_archives']} independently verified retry archives, {len(output['failures'])} audit failures")
    return bool(output["failures"] or output.get("primary_failures"))


if __name__ == "__main__":
    sys.exit(main())
