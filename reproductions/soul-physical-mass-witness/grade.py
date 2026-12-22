"""Verify a frozen GULFMET.M.M-S2 reader transcript against held UME values."""

import argparse
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

ARTIFACTS = ("5 mg", "2 g", "50 g", "1 kg", "2 kg")
COMPARISON = "GULFMET.M.M-S2"
EPOCH = COMPARISON + "/SASO-NMCC/Table 3"
DECIMAL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)\Z")
CONTROLS = ("wrong_nominal", "stale_epoch", "missing", "wrong_k")


def exact(value):
    if not isinstance(value, str) or DECIMAL.fullmatch(value) is None:
        raise ValueError("Expected an exact printed decimal string")
    return Fraction(value)


def sign(value):
    return "at_or_above" if value >= 0 else "below"


def interval_side(center, expanded_uncertainty):
    if expanded_uncertainty <= 0:
        raise ValueError("Uncertainty must be positive")
    if center - expanded_uncertainty >= 0:
        return "at_or_above"
    if center + expanded_uncertainty < 0:
        return "below"
    return None


def decode(value):
    if value is None:
        return None
    if type(value) is bool:
        return "at_or_above" if value else "below"
    raise ValueError("Reader decision must be a boolean or null")


def read_pinned(path, expected_digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("Artifact differs from preregistered digest")
    return json.loads(data)


def grade(provider, reference, result, source_sha256):
    for artifact in provider, reference, result:
        if artifact["source_sha256"] != source_sha256:
            raise ValueError("Comparison source differs from pin")
        if artifact["comparison"] != COMPARISON:
            raise ValueError("Wrong comparison")
        if tuple(row["nominal"] for row in artifact["rows"]) != ARTIFACTS:
            raise ValueError("Frozen cohort order or membership changed")
    reference_counts = Counter()
    guard_counts = Counter()
    arm_counts = {"calibrated": Counter(), "point_sign": Counter()}
    for observed, held, sent in zip(provider["rows"], reference["rows"], result["rows"]):
        if observed["epoch"] != EPOCH or observed["unit"] != "mg" or observed["k"] != 2:
            raise ValueError("Unexpected participant epoch, unit or coverage factor")
        participant_deviation = exact(observed["deviation"])
        participant_u = exact(observed["expanded_uncertainty"])
        computed = {
            "calibrated": interval_side(participant_deviation, participant_u),
            "point_sign": sign(participant_deviation),
        }
        for arm, expected in computed.items():
            if decode(sent[arm]) != expected:
                raise ValueError("Reader outcome does not follow the frozen rule")
        if sent["no_read"] is not None or sent["hard_bound"] is not None:
            raise ValueError("A baseline incorrectly issued a decision")
        for label in CONTROLS:
            if sent["controls"][label] is not None:
                raise ValueError(f"Expected refusal for {label}")
            guard_counts[label] += 1
        ume_center = exact(held["reference_deviation"])
        ume_u = exact(held["reference_expanded_uncertainty"])
        ume_side = interval_side(ume_center, ume_u)
        before = sign(exact(held["before_deviation"]))
        after = sign(exact(held["after_deviation"]))
        if ume_side is None:
            reference_counts["interval_ambiguous"] += 1
        if before != after:
            reference_counts["endpoint_sign_disagreements"] += 1
        if ume_side is not None and (before != ume_side or after != ume_side):
            reference_counts["endpoint_sign_inconsistent_with_reference_interval"] += 1
        gradeable_ref = ume_side is not None and before == after == ume_side
        reference_counts["gradeable" if gradeable_ref else "unavailable"] += 1
        for arm, revealed in computed.items():
            counts = arm_counts[arm]
            counts[revealed if revealed is not None else "abstained"] += 1
            if revealed is not None:
                counts["decisions"] += 1
                if gradeable_ref:
                    counts["jointly_gradeable"] += 1
                    counts["agreements" if revealed == ume_side else "disagreements"] += 1
                else:
                    counts["decisions_without_gradeable_reference"] += 1
            elif gradeable_ref:
                counts["abstentions_with_gradeable_reference"] += 1
    arm_keys = (
        "decisions",
        "at_or_above",
        "below",
        "abstained",
        "jointly_gradeable",
        "agreements",
        "disagreements",
        "decisions_without_gradeable_reference",
        "abstentions_with_gradeable_reference",
    )
    ref_keys = (
        "interval_ambiguous",
        "endpoint_sign_disagreements",
        "endpoint_sign_inconsistent_with_reference_interval",
        "gradeable",
        "unavailable",
    )
    return {
        "source_sha256": source_sha256,
        "comparison": COMPARISON,
        "artifact_count": len(ARTIFACTS),
        "reference": {key: reference_counts[key] for key in ref_keys},
        "arms": {
            **{
                arm: {key: counts[key] for key in arm_keys}
                for arm, counts in arm_counts.items()
            },
            "no_read": {"decisions": 0, "abstained": len(ARTIFACTS)},
            "hard_bound": {"decisions": 0, "abstained": len(ARTIFACTS)},
        },
        "refusal_controls": dict(guard_counts),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", type=Path)
    parser.add_argument("provider_sha256")
    parser.add_argument("reference", type=Path)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("transcript_sha256")
    parser.add_argument("source_sha256")
    args = parser.parse_args()
    provider = read_pinned(args.provider, args.provider_sha256)
    reference = json.loads(args.reference.read_bytes())
    transcript = read_pinned(args.transcript, args.transcript_sha256)
    result = grade(provider, reference, transcript, args.source_sha256)
    result["transcript_sha256"] = args.transcript_sha256
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
