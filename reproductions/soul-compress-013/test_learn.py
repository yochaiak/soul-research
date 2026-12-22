"""Toy-only controls for expression acquisition and paid prefix search."""

from random import Random
import unittest

import learn
import wire


SHARED = (learn.MUL64, 0, 1)
C_ROOT = (learn.ADD, 2, SHARED)
D_ROOT = (learn.SUB, SHARED, 3)


def toy():
    rng = Random(331)
    a_lag = b_lag = 0
    rows = []
    for _ in range(119):
        a, b = rng.randrange(-1000, 1001), rng.randrange(-1000, 1001)
        quotient = (a * b) // 64
        rows.append((a, b, a_lag + quotient, quotient - b_lag))
        a_lag, b_lag = a, b
    return tuple(rows)


class LearnControls(unittest.TestCase):
    def test_exact_grammar_and_commutative_orientation(self):
        leaf, first, second = (learn.grammar(depth) for depth in (0, 1, 2))
        self.assertEqual(leaf, (0, 1, 2, 3))
        self.assertEqual(len(set(first) - set(leaf)), 36)
        second_only = set(second) - set(first)
        self.assertEqual(len(second_only), 576)
        self.assertEqual(second, tuple(sorted(set(second), key=learn.expr_key)))
        for op, left, right in second_only:
            self.assertNotEqual(left in leaf, right in leaf)
            self.assertIn(left, first)
            self.assertIn(right, first)
            if op == learn.SUB:
                self.assertIn((op, right, left), second_only)
            else:
                self.assertLess(learn.expr_key(left), learn.expr_key(right))

    def test_signed_floor_and_i32_saturation(self):
        hi, lo = (1 << 31) - 1, -(1 << 31)
        self.assertEqual(learn.apply(learn.MUL64, -1, 1), -1)
        self.assertEqual(learn.apply(learn.MUL64, -65, 1), -2)
        self.assertEqual(learn.apply(learn.MUL64, lo, lo), hi)
        self.assertEqual(learn.apply(learn.MUL64, lo, hi), lo)
        self.assertEqual(learn.apply(learn.SUB, lo, 1), lo)
        self.assertEqual(learn.apply(learn.ADD, hi, 1), hi)
        for bad in ((), ((False, 0, 0, 0),), ((0, 0, 0, hi + 1),), ((0, 0, 0, 0),) * 513):
            with self.assertRaises(ValueError):
                learn.prepare(bad)

    def test_shared_and_unshared_graphs_pay_every_definition(self):
        shared = learn.compile_pair(C_ROOT, D_ROOT)
        separate = learn.compile_pair(C_ROOT, D_ROOT, share=False)
        self.assertEqual(shared, wire.Graph(((2, 0, 1), (0, 2, 4), (1, 4, 3)), 5, 6))
        self.assertEqual(separate, wire.Graph(((2, 0, 1), (0, 2, 4), (2, 0, 1), (1, 6, 3)), 5, 7))
        self.assertEqual((wire.model_cost(shared), wire.model_cost(separate, shared=False)), (12, 15))
        a_lag = b_lag = 0
        for a, b, c, d in toy():
            self.assertEqual(wire.predict_pair(shared, a, b, a_lag, b_lag), (c, d))
            self.assertEqual(wire.predict_pair(separate, a, b, a_lag, b_lag), (c, d))
            a_lag, b_lag = a, b

    def test_joint_projection_can_prefer_a_shared_partner(self):
        first, second = (learn.ADD, 0, 1), (learn.SUB, 0, 1)
        units = learn.BYTE_UNITS
        candidates = (
            learn.Candidate(first, 1, 1, (0, 3 * units), (10, 10)),
            learn.Candidate(second, 1, 2, (units, 0), (10, 10)),
        )
        prepared = learn.Prepared(((0, 0, 0, 0),), candidates, learn.PreparationWork(1, 2, 2, 0, 2, 4, 40))
        marginal = learn.rank(prepared, method="order0")
        joint = learn.rank(prepared, method="joint")
        separate = learn.rank(prepared, method="joint", share=False)
        self.assertEqual((marginal.c[0].root, marginal.d[0].root), (first, second))
        self.assertEqual(joint.c[0], learn.Nomination(second, 7 * units, second))
        self.assertEqual(joint.d[0], learn.Nomination(second, 7 * units, second))
        self.assertEqual((separate.c[0].root, separate.d[0].root), (first, second))
        self.assertEqual((marginal.pair_evaluations, joint.pair_evaluations), (0, 4))

    def test_matched_budgets_agree_with_exact_exhaustive_winner_on_toy(self):
        rows = toy()
        prepared = learn.prepare(rows)
        self.assertEqual(prepared.work.grammar_roots, 616)
        self.assertEqual(prepared.work.evaluated_roots, 616)
        self.assertEqual(prepared.work.rejected_roots, 0)
        self.assertEqual(prepared.work.node_applications, len(rows) * 612)
        self.assertEqual(prepared.work.residual_values, len(rows) * 2 * 616)
        for method in ("order0", "joint"):
            ranking = learn.rank(prepared, method=method)
            for budget in (16, 64):
                picked = learn.select(prepared, ranking=ranking, budget=budget)
                self.assertEqual((picked.c_root, picked.d_root), (C_ROOT, D_ROOT))
                self.assertEqual(picked.work.frame_encodes, 2 * budget)
                self.assertEqual(picked.work.pair_evaluations, budget ** 2)
                self.assertEqual(wire.training_cost(rows, picked.model), picked.total_bytes)
        shared = learn.select(prepared)
        separate = learn.select(prepared, share=False)
        flat = learn.select(prepared, max_depth=1)
        self.assertEqual((shared.c_root, shared.d_root), (C_ROOT, D_ROOT))
        self.assertEqual(shared.work.frame_encodes, 1232)
        self.assertEqual(shared.work.pair_evaluations, 379_456)
        self.assertEqual(shared.total_bytes + 3, separate.total_bytes)
        self.assertEqual(shared.residual_frame_bytes, separate.residual_frame_bytes)
        self.assertGreater(flat.total_bytes, shared.total_bytes)
        self.assertEqual(flat.work.frame_encodes, 80)

    def test_exact_tie_uses_fewest_nodes_then_canonical_root(self):
        prepared = learn.prepare(((0, 0, 0, 0),) * 9)
        picked = learn.select(prepared, max_depth=1)
        self.assertEqual((picked.c_root, picked.d_root, picked.node_count), (0, 0, 0))
        self.assertEqual(picked.model_bytes, 3)
        with self.assertRaisesRegex(ValueError, "requires a measured ranking"):
            learn.select(prepared, budget=16)


if __name__ == "__main__":
    unittest.main()
