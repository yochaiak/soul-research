#!/usr/bin/env python3
"""Reconcile published COMPRESS-002 receipts without opening source data."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECEIPTS = HERE.parent / "soul-compress-002" / "held-out" / "receipts"
ARMS = ("engine", "conventional")
FIXED = "delta2"
COMPARATORS = ("sprintz_delta", "delta_zstd")
ACQUIRED_MODES = {"3", "4"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(role):
    original = (RECEIPTS / role / "evaluation.json").read_bytes()
    evidence = json.loads(original)
    require(not evidence["failures"] and len(evidence["panels"]) == 4,
            "historical evaluation is incomplete")
    counts = Counter()
    windows = {}
    for name, panel in evidence["panels"].items():
        methods = panel["methods"]
        engine, conventional = (methods[arm] for arm in ARMS)
        for key in ("fit_attempts", "acquired_proposal_outcomes", "selected_modes",
                    "proposal_sha256", "normalized_bytes", "normalized_sha256"):
            require(engine[key] == conventional[key], f"{name} matched arms disagree on {key}")
        outcomes = engine["acquired_proposal_outcomes"]
        require(sum(outcomes.values()) == engine["fit_attempts"], f"{name} unresolved attempts")
        selected = sum(engine["selected_modes"].get(mode, 0) for mode in ACQUIRED_MODES)
        require(engine["normalized_bytes"] == methods[FIXED]["normalized_bytes"],
                f"{name} lost parity with fixed ablation")
        counts.update(outcomes)
        windows[name] = {
            "attempts_per_arm": engine["fit_attempts"],
            "acquisition_outcomes_per_arm": outcomes,
            "acquired_selections": selected,
            "fixed_mode_selections": engine["selected_modes"],
            "normalized_bytes": {arm: methods[arm]["normalized_bytes"]
                                 for arm in (*ARMS, FIXED, *COMPARATORS)},
        }
    cohort = evidence["cohort"]
    totals = {arm: part["normalized_bytes"] for arm, part in cohort["totals"].items()}
    require(sum(counts.values()) == 2048 and counts["inconsistent-anchor"] == 2047
            and counts["eligible"] == 1 and sum(p["acquired_selections"] for p in windows.values()) == 0
            and cohort["acquired_blocks_selected"] == 0, "historical gate totals differ")
    for arm in (*ARMS, FIXED, *COMPARATORS):
        require(sum(record["normalized_bytes"][arm] for record in windows.values()) == totals[arm],
                f"{arm} panel and cohort totals disagree")
    return sha256(original).hexdigest(), {
        "windows": windows,
        "attempts_per_arm": sum(counts.values()),
        "acquisition_outcomes_per_arm": dict(counts),
        "acquired_selections": 0,
        "matched_conventional_minus_engine_bytes": totals["conventional"] - totals["engine"],
        "fixed_acquisition_off_minus_engine_bytes": totals[FIXED] - totals["engine"],
        "engine_bytes_above_sprintz_delta": totals["engine"] - totals["sprintz_delta"],
        "engine_bytes_above_delta_zstd": totals["engine"] - totals["delta_zstd"],
    }


def main():
    primary_hash, primary = audit("primary")
    replay_hash, replay = audit("replay")
    require(primary == replay, "the two published receivers disagree")
    print(json.dumps({
        "input_kind": "published evaluation receipts only",
        "published_receipt_sha256": {"primary": primary_hash, "replay": replay_hash},
        **primary,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
