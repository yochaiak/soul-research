"""Small synthetic controls for predictive state, replay, and candidate ranks."""

from collections import Counter
from itertools import combinations
import unittest

import predictive
import wire


PLANTED = (0, 0, 1, 0, 0, 1, 0, 0, 2)
INCREMENTS = (40_121, 60_201, -80_345)


def phase_samples():
    previous_two = (0, 0)
    value = 0
    words = []
    for sign in (-1, -1, 0, -1, 1, 0, 0, 1, 1, -1):
        value += sign
        words.append(value)
        previous_two = (previous_two[1], sign)
    for _ in range(126):
        older, current = previous_two
        phase = 0 if current <= 0 else (1 if older <= 0 else 2)
        difference = INCREMENTS[phase]
        value += difference
        words.append(value)
        previous_two = (current, 1 if difference > 0 else -1)
    return tuple(words)


class PredictiveControls(unittest.TestCase):
    def test_canonical_grammar_and_right_congruence(self):
        partitions = predictive.partitions()
        self.assertEqual(partitions, tuple(sorted(set(partitions))))
        counts = Counter(max(q) + 1 for q in partitions)
        self.assertEqual([counts[k] for k in range(1, 7)], [1, 3, 22, 39, 42, 45])
        for q in partitions:
            for a, b in combinations(range(9), 2):
                if q[a] == q[b]:
                    self.assertEqual(q[3 * (a % 3):3 * (a % 3) + 3], q[3 * (b % 3):3 * (b % 3) + 3])
        for invalid, reason in (((0,) * 8 + (1,), "inconsistent causal"),
                                ((0,) * 8 + (2,), "noncanonical")):
            with self.assertRaisesRegex(ValueError, reason):
                predictive.fit_candidate((0,) * 8, invalid)

    def test_lower_median_and_rejected_support(self):
        prefix = (0, 0, 0, 0, 13, 26, 39, 52)
        self.assertEqual(predictive.fit(prefix, predictive.SINGLE).increments, (0,))
        refused = predictive.fit_candidate(prefix[:-1], predictive.SINGLE)
        self.assertEqual(refused, predictive.FitRefusal(predictive.SINGLE, (7,)))
        self.assertIsNone(predictive.fit(prefix, predictive.FULL_HISTORY))
        batch = predictive.fit_candidates(prefix)
        self.assertEqual(batch.candidate_count, 152)
        self.assertEqual(batch.pooled_observations, 1_216)
        self.assertEqual(len(batch.models), 1)
        self.assertEqual(len(batch.refusals), 151)
        self.assertTrue(all(sum(r.support) == len(prefix) and min(r.support) < 8 for r in batch.refusals))

    def test_approximate_state_program_causally_replays_suffix(self):
        samples = phase_samples()
        prefix, tail = samples[:99], samples[99:]
        model = predictive.fit(prefix, PLANTED)
        self.assertEqual(model.increments, INCREMENTS)
        self.assertEqual(model.transitions, (0, 0, 1, 0, 0, 2, 0, 0, 2))
        self.assertLess(prefix[-3], prefix[-2])
        self.assertLess(prefix[-2], prefix[-1])
        self.assertEqual(model.initial_state, 2)
        residual = predictive.residual_bytes(tail, model, previous=prefix[-1], state=model.initial_state)
        self.assertEqual(residual, b"\0" * len(tail))
        # The encoder's saturation and full-width residual use signed arithmetic.
        lo, hi = predictive.I32_MIN, predictive.I32_MAX
        extreme = predictive.Model(predictive.SINGLE, (0, 0, 0), (hi - lo,), (8,), 0)
        encoded = predictive.residual_bytes((lo, hi), extreme, previous=hi)
        value, end = wire.decode_integer(encoded)
        self.assertEqual((value, end), (lo - hi, 5))
        self.assertEqual(wire.decode_integer(encoded, end), (0, len(encoded)))
        for bad in (lo - 1, hi + 1, True):
            with self.assertRaisesRegex(ValueError, "outside signed i32"):
                predictive.residual_bytes((bad,), extreme)

    def test_separate_rankings_and_exact_paid_tie(self):
        samples = phase_samples()
        batches = predictive.fit_candidates(samples)
        order0, marginal_work = predictive.rank(samples, batches.models, method="order0", model_cost=wire.model_cost)
        conditional, serial_work = predictive.rank(samples, batches.models, method="conditional", model_cost=wire.model_cost)
        self.assertEqual(order0[0].model.partition, PLANTED)
        self.assertEqual(conditional[0].model.partition, predictive.SINGLE)
        self.assertEqual(marginal_work.candidate_count, serial_work.candidate_count)
        self.assertEqual(marginal_work.residual_samples, serial_work.residual_samples)
        self.assertEqual(marginal_work.residual_bytes, serial_work.residual_bytes)
        self.assertGreater(serial_work.context_count, marginal_work.context_count)
        for entry in (*order0, *conditional):
            self.assertEqual(entry.score_units - entry.residual_units,
                             8 * predictive.ENTROPY_SCALE * wire.model_cost(entry.model))
        paid = sorted((wire.training_cost(samples, m), len(m.increments), m.partition) for m in batches.models)
        self.assertEqual(paid[0][0], paid[1][0])
        self.assertEqual((paid[0][1], paid[0][2]), (1, predictive.SINGLE))
        self.assertEqual(len({PLANTED[i] for i in range(9)}), 3)
        matching = [q for q in predictive.partitions()
                    if all(q[a] != q[b] or PLANTED[a] == PLANTED[b] for a, b in combinations(range(9), 2))]
        self.assertEqual(min(matching, key=lambda q: (max(q), q)), PLANTED)


if __name__ == "__main__":
    unittest.main()
