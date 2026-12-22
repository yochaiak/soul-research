#!/usr/bin/env python3
"""Synthetic-only tests for the preregistered evaluation and failure handling."""

from copy import deepcopy
import unittest

import evaluate


def example(engine_bytes, fixed_bytes, comparator_bytes):
    return {
        "attribution_parity": True,
        "methods": {
            arm: {"status": "verified", "native_bytes": 16_000, "normalized_bytes": size}
            for arm, size in (
                {arm: 17_000 for arm in evaluate.SHARED + evaluate.BASELINES}
                | {"engine": engine_bytes, "conventional": engine_bytes, "delta2": fixed_bytes,
                   "delta_zstd": comparator_bytes}
            ).items()
        },
    } | {"source_bytes": evaluate.RAW_BYTES}


def panels(engine, fixed, comparator, acquired):
    rows = {panel: example(engine, fixed, comparator) for panel in evaluate.PANELS}
    for row in rows.values():
        row["methods"]["engine"]["selected_modes"] = {"3": acquired, "1": 64 - acquired}
    return rows


class DecisionTests(unittest.TestCase):
    def test_supported_dataset_keeps_three_verdicts_separate(self):
        result = evaluate.aggregate(panels(10_000, 11_000, 9_000, 1))
        self.assertTrue(result["complete_evaluation"])
        self.assertTrue(result["one_percent_storage_threshold_met"])
        self.assertTrue(result["paid_acquisition_improves_fixed_ablation"])
        self.assertFalse(result["engine_beats_strongest_established"])
        self.assertEqual(result["engine_specific_advantage"], 0.0)

    def test_a_fixed_tie_can_still_pass_absolute_storage(self):
        result = evaluate.aggregate(panels(12_000, 12_000, 7_000, 0))
        self.assertTrue(result["one_percent_storage_threshold_met"])
        self.assertFalse(result["paid_acquisition_improves_fixed_ablation"])

    def test_failed_panel_remains_in_denominator_and_prevents_scoring(self):
        rows = panels(10_000, 11_000, 9_000, 1)
        rows[evaluate.PANELS[0]] = {"status": "custody_failure"}
        result = evaluate.aggregate(rows)
        self.assertEqual(result["required_typed_source_bytes"], 65_536)
        self.assertEqual(result["one_percent_limit_bytes"], 64_880)
        self.assertFalse(result["complete_evaluation"])
        self.assertNotIn("strongest_established_arm", result)

    def test_unavailable_sprintz_arm_withholds_best_and_stage_pass(self):
        rows = panels(10_000, 11_000, 9_000, 1)
        rows[evaluate.PANELS[0]]["methods"]["sprintz_xff"] = {"status": "failed"}
        result = evaluate.aggregate(rows)
        self.assertFalse(result["complete_evaluation"])
        self.assertNotIn("one_percent_storage_threshold_met", result)

    def test_cohort_uses_a_single_fixed_comparator(self):
        rows = panels(9_000, 9_000, 11_000, 0)
        original = deepcopy(rows)
        for index, row in enumerate(rows.values()):
            row["methods"]["sprintz_delta"]["normalized_bytes"] = 3_000 if index < 2 else 15_000
            row["methods"]["delta_zstd"]["normalized_bytes"] = 16_000 if index < 2 else 2_000
        result = evaluate.aggregate(rows)
        self.assertEqual(result["strongest_established_bytes"], 36_000)
        self.assertFalse(result["engine_beats_strongest_established"])
        self.assertEqual(evaluate.aggregate(original)["strongest_established_bytes"], 44_000)


if __name__ == "__main__":
    unittest.main()
