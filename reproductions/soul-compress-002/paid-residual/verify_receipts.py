#!/usr/bin/env python3
"""Check that the independent receivers agree on the frozen output bytes."""

import argparse
import json
from pathlib import Path


def expect(condition, description):
    if not condition:
        raise ValueError(description)


def compare_shared(a, b):
    for key in ("commit", "protocol_sha256", "source_zip_sha256", "trace_json_sha256"):
        expect(a[key] == b[key], f"shared receipt disagrees on {key}")
    for run in (a, b):
        expect(not run["held_data_scored"] and not run["failures"], "scope or execution failure")
        expect(not run["development_acquisition_positive"], "development verdict changed")
    expect(a["paired"] == b["paired"], "shared paired archives disagree")
    expect(a["results"].keys() == b["results"].keys(), "shared panel sets disagree")
    rows = 0
    for panel, left in a["results"].items():
        right = b["results"][panel]
        expect(left["input_sha256"] == right["input_sha256"], f"{panel} source mismatch")
        for row in (left, right):
            expect(row["attribution_parity"] and row["proposal_and_selection_parity"],
                   f"{panel} acquisition attribution mismatch")
        expect(left["methods"].keys() == right["methods"].keys(), f"{panel} method sets disagree")
        for arm, result in left["methods"].items():
            other = right["methods"][arm]
            context = f"{panel}/{arm}"
            for field in ("status", "native_sha256", "normalized_sha256", "native_bytes", "normalized_bytes",
                          "wire_bytes", "selected_modes", "fit_attempts", "frame_evaluations"):
                expect(result.get(field) == other.get(field), f"{context} receiver mismatch: {field}")
            if result["status"] == "refused":
                expect(context == "jittered_clock/tck", f"{context} unexpected refusal")
            else:
                expect(result["exact"] and other["exact"], f"{context} reconstruction failure")
                rows += 1
    return rows


def compare_sprintz(shared, native, replay):
    expect(native["qualified_native_receiver"] and native["controls_passed"] and native["panels_passed"],
           "Sprintz native qualification failed")
    expect(replay["controls_passed"] and replay["panels_passed"], "Sprintz corroborating replay failed")
    expect(native["build"]["commit"] == replay["build"]["commit"], "Sprintz source pins disagree")
    for namespace in ("controls", "panels", "paired"):
        expect(native[namespace].keys() == replay[namespace].keys(), f"Sprintz {namespace} sets disagree")
        for panel, arms in native[namespace].items():
            other_arms = replay[namespace][panel]
            expect(arms.keys() == other_arms.keys(), f"Sprintz {namespace}/{panel} arms disagree")
            for arm, result in arms.items():
                other = other_arms[arm]
                expect(result["exact"] and other["exact"], f"Sprintz {namespace}/{panel}/{arm} was not exact")
                for field in ("input_sha256", "archive_sha256", "normalized_bytes", "archive_bytes", "clock_id"):
                    expect(result.get(field) == other.get(field), f"Sprintz {namespace}/{panel}/{arm}: {field}")
                if namespace == "panels":
                    expect(result["input_sha256"] == shared["results"][panel]["input_sha256"],
                           f"Sprintz {panel}: source differs from shared trial")
    for clock, arms in native["paired"].items():
        expected = 7 if shared["paired"][clock]["selected_clock_method"] == "tck" else 2
        expect(all(result["clock_id"] == expected for result in arms.values()), f"{clock}: mixed clock encodings")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("local", "native", "sprintz", "sprintz_replay"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    local, native, specialized, replay = (
        json.loads(getattr(args, name).read_text())
        for name in ("local", "native", "sprintz", "sprintz_replay")
    )
    print(f"Verified {compare_shared(local, native)} exact shared rows and matched proposal traces.")
    compare_sprintz(native, specialized, replay)
    print("Verified both Sprintz modes across all synthetic, development and paired rows.")


if __name__ == "__main__":
    main()
