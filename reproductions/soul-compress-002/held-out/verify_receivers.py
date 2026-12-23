#!/usr/bin/env python3
"""Compare two independent held-out receiver receipts without reading fixtures."""

import argparse
import hashlib
import json
from pathlib import Path

from evaluate import PANELS, SHARED, BASELINES


def load(directory, filename):
    path = directory / filename
    return json.loads(path.read_text()) if path.exists() else {}


def adjudicate(primary_dir, replay_dir):
    left, right = [load(path, "evaluation.json") for path in (primary_dir, replay_dir)]
    left_custody, right_custody = [load(path, "custody.json") for path in (primary_dir, replay_dir)]
    issues = []
    eligible = 0
    exact_rows = 0

    def verify(condition, reason):
        if not condition:
            issues.append(reason)

    for label, score, custody, directory in (
        ("primary", left, left_custody, primary_dir), ("replay", right, right_custody, replay_dir),
    ):
        verify(score.get("receiver", {}).get("role") == custody.get("receiver", {}).get("role") == label,
               f"{label}: distinct receiver role missing")
        receipt_path = directory / "custody.json"
        verify(receipt_path.exists() and score.get("custody_receipt_sha256")
               == hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
               f"{label}: evaluation does not bind its custody receipt")
        verify(score.get("cohort", {}).get("complete_evaluation"), f"{label}: incomplete scoring")
        verify(not score.get("failures"), f"{label}: recorded scoring or custody failures")
        verify(set(custody.get("panels", {})) == set(PANELS), f"{label}: custody receipt does not cover four windows")
    for key in ("protocol_sha256", "reviewed_commit", "evaluator_commit", "review_sha256"):
        verify(left.get(key) is not None and left.get(key) == right.get(key), f"evaluation {key} differs or is missing")
        verify(left_custody.get(key) is not None and left_custody.get(key) == right_custody.get(key),
               f"custody {key} differs or is missing")
    verify(left_custody.get("pinned_source_zip_sha256") is not None
           and left_custody.get("pinned_source_zip_sha256") == right_custody.get("pinned_source_zip_sha256"),
           "source ZIP identity differs or is missing")
    verify(left.get("cohort") is not None and left.get("cohort") == right.get("cohort"),
           "aggregate totals or verdicts differ")
    for panel in PANELS:
        a = left_custody.get("panels", {}).get(panel, {})
        b = right_custody.get("panels", {}).get(panel, {})
        same_admission = (
            a.get("status") == b.get("status") == "ready"
            and all(a.get(key) is not None and a.get(key) == b.get(key)
                    for key in ("input_bytes", "input_sha256", "membership_sha256"))
        )
        verify(same_admission, f"{panel}: membership, digest or admission mismatch")
        eligible += int(same_admission)
        pa = left.get("panels", {}).get(panel, {})
        pb = right.get("panels", {}).get(panel, {})
        verify(pa.get("source_sha256") == a.get("input_sha256") and pb.get("source_sha256") == b.get("input_sha256"),
               f"{panel}: evaluated source does not match custody")
        verify(pa.get("attribution_parity") and pb.get("attribution_parity"),
               f"{panel}: Engine/conventional attribution mismatch")
        for arm in SHARED + BASELINES:
            ma = pa.get("methods", {}).get(arm, {})
            mb = pb.get("methods", {}).get(arm, {})
            same = (ma.get("status") == mb.get("status") == "verified"
                    and ma.get("exact") and mb.get("exact")
                    and all(ma.get(key) is not None and ma.get(key) == mb.get(key)
                            for key in ("native_bytes", "normalized_bytes", "normalized_sha256")))
            if arm in SHARED:
                same = (same and ma.get("independent_exact") and mb.get("independent_exact")
                        and ma.get("proposal_sha256") == mb.get("proposal_sha256")
                        and ma.get("selected_modes") == mb.get("selected_modes"))
            verify(same, f"{panel}/{arm}: exactness, byte accounting or replay disagreement")
            exact_rows += int(bool(same))
    return {
        "qualified": not issues,
        "eligible_matching_windows": eligible,
        "exact_matching_panel_arm_rows": exact_rows,
        "cohort": left.get("cohort") if not issues else None,
        "failures": issues,
        "receiver_failures": {"primary": left.get("failures", []), "replay": right.get("failures", [])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = adjudicate(args.primary, args.replay)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Matched {result['eligible_matching_windows']} windows and {result['exact_matching_panel_arm_rows']} panel-arm rows")
    if not result["qualified"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
