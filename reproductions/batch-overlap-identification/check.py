"""Recheck the batch rule against externally generated literal observation sets."""

import argparse
from pathlib import Path
import sys

from batch import checked_residual, conventional_mask, fixed_mask
from flow import feasible_anchor
from revision import RetainedMask


def expect_refusal(action, message):
    try:
        action()
    except ValueError:
        return
    raise AssertionError(message)


def check_revision():
    edges = ((0, 2), (0, 3), (1, 2), (1, 3), (4, 5))
    bounds = ((0, 2),) * 4 + ((0, 10),)
    anchor = (1, 1, 1, 1, 4)
    margins = (2, 2, -2, -2, 4, -4)
    run = RetainedMask(0, edges, bounds, margins, anchor)
    assert tuple(run.answer(0, index) for index in range(len(edges))) == (None,) * 4 + (4,)
    assert run.advance(1, ((4, 0, 10, 7),), {4: 3, 5: -3}) is False
    assert run.answer(1, 4) == 7
    expect_refusal(lambda: run.answer(0, 4), "accepted stale answer")
    expect_refusal(lambda: run.advance(2, ((4, 0, 10, 6),), {4: -1}), "accepted missing signed margin change")
    expect_refusal(lambda: run.advance(2, ((4, 0, 10, 6), (4, 0, 10, 6)), {4: -1, 5: 1}),
                   "accepted a repeated cell change")
    expect_refusal(lambda: run.advance(3, (), {}), "accepted a revision gap")
    assert run.answer(1, 4) == 7
    assert run.advance(2, ((3, 1, 1, 1),), {}) is True
    assert tuple(run.answer(2, index) for index in range(len(edges))) == (1, 1, 1, 1, 7)
    assert run.advance(3, ((3, 0, 2, 1),), {}) is True
    assert run.answer(3, 3) is None
    print("Revision reuse refreshes exact values, invalidates changed slack and refuses corrupt updates")


def check_panel(oracle, directed):
    families = observations = anchors = cells = exact = solved = 0
    for name, vertex_count, edges, bounds in oracle.held_families():
        families += 1
        for margins, worlds in oracle.literal_worlds(vertex_count, edges, bounds).items():
            observations += 1
            reference = oracle.literal_mask(worlds)
            computed = feasible_anchor(vertex_count, edges, bounds, margins)
            if computed not in worlds:
                raise AssertionError((name, margins, "computed witness is infeasible"))
            solved += 1
            for anchor in worlds:
                anchors += 1
                graph = checked_residual(vertex_count, edges, bounds, margins, anchor)
                if (fixed_mask(graph) != reference or conventional_mask(graph) != reference
                        or directed(vertex_count, edges, bounds, anchor) != reference):
                    raise AssertionError((name, margins, anchor, reference))
                cells += len(reference)
                exact += sum(reference)
    for name, n, edges, bounds, anchor, expected in oracle.explicit_controls():
        margins = oracle.literal_margins(n, edges, anchor)
        graph = checked_residual(n, edges, bounds, margins, anchor)
        if fixed_mask(graph) != tuple(not any(moves) for moves in expected):
            raise AssertionError(name)
    expect_refusal(lambda: feasible_anchor(4, ((0, 2), (1, 3)), ((0, 2),) * 2, (1, 0, 0, -1)),
                   "accepted balanced but infeasible components")
    print(f"{families} families, {observations} observable groups, {solved} solved witnesses, {anchors} verified anchors")
    print(f"{cells} exact cell classifications ({exact} fixed, {cells - exact} ambiguous)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle_dir", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    sys.path.append(str(args.oracle_dir.resolve()))
    import oracle_panel
    from dominator_baseline import strong_bridge_mask

    check_revision()
    check_panel(oracle_panel, strong_bridge_mask)
