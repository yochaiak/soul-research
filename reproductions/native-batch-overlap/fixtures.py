"""Emit bounded integer receipt fixtures from the published Python reference."""
import argparse
from pathlib import Path
import sys


def all_literal():
    from oracle_panel import held_families, literal_mask, literal_worlds
    for label, vertices, edges, bounds in held_families():
        for margins, anchors in literal_worlds(vertices, edges, bounds).items():
            expected = literal_mask(anchors)
            for anchor in anchors:
                yield label, edges, bounds, margins, anchor, expected


def measured():
    from batch import checked_residual, conventional_mask, fixed_mask
    from benchmark import random_support
    from dominator_baseline import strong_bridge_mask
    from flow import feasible_anchor, scalable_ledger
    for family, make in (("lanes", scalable_ledger), ("random", random_support)):
        for size in (32, 128, 512, 2048):
            for seed in (173, 659, 1933):
                vertices, edges, bounds, margins, actual = make(size, seed)
                anchor = feasible_anchor(vertices, edges, bounds, margins)
                graph = checked_residual(vertices, edges, bounds, margins, anchor)
                expected = strong_bridge_mask(vertices, edges, bounds, anchor)
                if expected != fixed_mask(graph) or (size <= 128 and expected != conventional_mask(graph)):
                    raise ValueError("independent reference masks disagree")
                if any(bit and a != b for bit, a, b in zip(expected, anchor, actual, strict=True)):
                    raise ValueError("a fixed value disagrees with the generated ledger")
                yield f"{family}-{size}-{seed}", edges, bounds, margins, anchor, expected


def emit(receipts):
    print(len(receipts))
    for label, edges, bounds, margins, anchor, expected in receipts:
        print(label, len(margins), len(edges))
        print(*margins)
        for (row, col), (lo, hi), value, bit in zip(edges, bounds, anchor, expected, strict=True):
            print(row, col, lo, hi, value, int(bit))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_dir", type=Path)
    parser.add_argument("mode", choices=("literal", "bench"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.reference_dir.resolve()))
    emit(tuple(all_literal() if args.mode == "literal" else measured()))
