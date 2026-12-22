#!/usr/bin/env python3
"""Verify the sealed reader result against the independent full-row oracle."""
import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path
import hashlib
import json

DEVELOPMENT = tuple(range(1, 257))
HELD = tuple(cycle for start in (641, 1281, 1921) for cycle in range(start, start + 64))
ARMS = ("fixed_full", "chronological_stop", "ranked_stop", "no_acquisition")
BLOCKS = tuple(range(12))


def expect(condition, problem):
    if not condition:
        raise ValueError(problem)


def load_members(rows, membership):
    expect(tuple(row["cycle"] for row in rows) == membership, "unregistered cycle in envelope")
    return {row["cycle"]: row for row in rows}


def registered_rule(peaks):
    cycle_peaks = sorted(max(row) for row in peaks)
    expect(cycle_peaks, "no calibration epoch is admitted")
    middle = (len(cycle_peaks) - 1) // 2
    threshold = cycle_peaks[middle]
    support = [sum(value >= threshold for value in column) for column in zip(*peaks)]
    ranks = sorted(BLOCKS, key=lambda column: (-support[column], column))
    return threshold, support, ranks


def stop_schedule(order, positives):
    for length, block in enumerate(order, 1):
        if block in positives:
            return list(order[:length])
    return list(order)


def verify(provider, reference, prediction):
    frozen_source = provider["source_sha256"]
    expect(reference["source_sha256"] == prediction["source_sha256"] == frozen_source,
           "source pin disagrees")
    calibration_rows = load_members(provider["calibration"], DEVELOPMENT)
    held_providers = load_members(provider["held"], HELD)
    held_refs = load_members(reference["held"], HELD)
    held_predictions = load_members(prediction["rows"], HELD)

    accepted_calibration = [tuple(map(Fraction, row["blocks"])) for row in calibration_rows.values()
                            if row["flag"] == 0]
    threshold, support, ranks = registered_rule(accepted_calibration)
    expect(prediction["admitted_calibration"] == len(accepted_calibration), "calibration count")
    expect(Fraction(prediction["threshold"]) == threshold, "threshold")
    expect(prediction["rank_support"] == support and prediction["rank"] == ranks, "block ranking")

    admitted = [cycle for cycle in HELD if held_refs[cycle]["flag"] == 0]
    controls = load_members(prediction["controls"], tuple(admitted))
    prior_cycle = dict(zip(admitted, admitted[-1:] + admitted[:-1]))

    counts = {arm: Counter(blocks=0, positive=0, negative=0, refused=0, incorrect=0) for arm in ARMS}
    stale = Counter(guarded_refusals=0, unguarded_positives=0, unguarded_false_positives=0,
                    noisy_refusals=0, valve_refusals=0)
    valve_labels = Counter((held_refs[cycle]["valve"] for cycle in admitted))
    peaks = {cycle: tuple(map(Fraction, held_providers[cycle]["blocks"])) for cycle in HELD}
    per_cohort = []

    for start in (641, 1281, 1921):
        cohort = range(start, start + 64)
        scored = [cycle for cycle in cohort if cycle in prior_cycle]
        per_cohort.append({
            "range": [start, start + 63],
            "admitted": len(scored),
            "digital_positives": sum(Fraction(held_refs[cycle]["peak"]) >= threshold for cycle in scored),
            "blocks": {
                arm: sum(len(held_predictions[cycle]["outcomes"][arm]["blocks"]) for cycle in scored)
                for arm in ARMS
            },
        })

    for cycle in HELD:
        raw_flag = held_refs[cycle]["flag"]
        decision = held_predictions[cycle]
        expect(held_providers[cycle]["flag"] == raw_flag == decision["flag"], "cycle stability mismatch")
        expect(set(decision["outcomes"]) == set(ARMS), "unknown or missing comparison arm")
        direct = Fraction(held_refs[cycle]["peak"]) >= threshold
        positive_blocks = {block for block, peak in enumerate(peaks[cycle]) if peak >= threshold}
        expect(bool(positive_blocks) == direct, "held block maxima contradict the full-row oracle")

        for arm in ARMS:
            result = decision["outcomes"][arm]
            if raw_flag or arm == "no_acquisition":
                wanted_reads = []
                wanted_decision = None
            elif arm == "fixed_full":
                wanted_reads = list(BLOCKS)
                wanted_decision = direct
            else:
                wanted_reads = stop_schedule(ranks if arm == "ranked_stop" else BLOCKS, positive_blocks)
                wanted_decision = direct
            expect(result["blocks"] == wanted_reads, f"wrong block transcript on {cycle} in {arm}")
            expect(result["decision"] is wanted_decision, f"wrong exact decision on {cycle} in {arm}")
            counts[arm]["blocks"] += len(result["blocks"])
            count_as = "refused" if wanted_decision is None else "positive" if direct else "negative"
            counts[arm][count_as] += 1

        if raw_flag:
            continue
        control = controls[cycle]
        foreign_cycle = prior_cycle[cycle]
        foreign_matches = [block for block, peak in enumerate(peaks[foreign_cycle]) if peak >= threshold]
        foreign_block = foreign_matches[0] if foreign_matches else 0
        foreign_claim = bool(foreign_matches)
        expected_guards = dict.fromkeys(("foreign", "wrong_channel", "missing", "changed_incarnation"))
        expect(control["foreign_cycle"] == foreign_cycle and control["foreign_block"] == foreign_block,
               "unexpected foreign cycle/block")
        expect(control["unguarded_positive"] is foreign_claim, "misgraded unguarded foreign read")
        expect(control["guarded"] == expected_guards, "foreign or malformed access did not abstain")
        weights = [1, 3] if 0 in positive_blocks else [3, 1]
        expect(control["shared_support_numerators_for_0_and_1"] == weights, "unexpected noise support")
        expect(control["noisy_decisions"] == [None, None], "noisy shared-support read authorized")
        expect(control["valve_decision"] is None, "valve comparison inferred from unqualified inputs")
        stale["guarded_refusals"] += len(expected_guards)
        stale["unguarded_positives"] += foreign_claim
        stale["unguarded_false_positives"] += foreign_claim and not direct
        stale["noisy_refusals"] += 2
        stale["valve_refusals"] += 1

    logical_samples = {arm: count["blocks"] * 500 for arm, count in counts.items()}
    threshold_wire = json.dumps(prediction["threshold"], separators=(",", ":")).encode("ascii")
    rank_wire = json.dumps(ranks, separators=(",", ":")).encode("ascii")
    return {
        "outcomes": counts,
        "held_cohorts": per_cohort,
        "held_members": len(HELD),
        "admitted_held": len(admitted),
        "source_sha256": frozen_source,
        "admitted_calibration": len(accepted_calibration),
        "calibration_members": len(DEVELOPMENT),
        "threshold_exact_fraction": str(threshold),
        "rank": ranks,
        "rank_support": support,
        "source_token_equivalents_if_summaries_uncached": logical_samples,
        "controls": stale,
        "valve_label_counts_admitted": dict(sorted(valve_labels.items())),
        "calibration_block_summaries_for_threshold": len(accepted_calibration) * 12,
        "additional_calibration_comparisons_for_ranking": len(accepted_calibration) * 12,
        "retained_model_json_value_bytes": {
            "threshold": len(threshold_wire),
            "rank": len(rank_wire),
        },
        "source_authorizations": "digitized PS1 target only under verified operational epoch",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("transcript_sha256")
    args = parser.parse_args()
    transcript = args.transcript.read_bytes()
    expect(hashlib.sha256(transcript).hexdigest() == args.transcript_sha256,
           "reader transcript changed after freezing")
    result = verify(json.loads(args.provider.read_bytes()), json.loads(args.reference.read_bytes()),
                    json.loads(transcript))
    result["transcript_sha256"] = args.transcript_sha256
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
