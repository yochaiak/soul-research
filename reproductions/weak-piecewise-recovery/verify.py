"""Independent rational verification and same-witness revision controls."""
from ast import literal_eval
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from statistics import median
import csv
import json
import sys

Q = 2**37
TRUE_KNOTS = (F(4 * Q, 3), F(12 * Q, 7), F(2 * Q))


def authority(x, scale=Q):
    if 3 * x <= 4 * scale:
        return F(3 * x, 4)
    if 7 * x <= 12 * scale:
        return 2 * scale - F(3 * x, 4)
    return min(x - scale, scale)


def line(p, q):
    slope = F(q[1] - p[1], q[0] - p[0])
    return slope, p[1] - slope * p[0]


def at(form, x):
    return form[0] * x + form[1]


def index(knots, x):
    return sum(knot < x for knot in knots)


def certify(anchors, interior):
    """Four-piece-cap certificate, using only eight anchors and three extra points."""
    forms = [line(*pair) for pair in anchors]
    knots = []
    for i, mid in enumerate(interior):
        lo, hi = anchors[i][1], anchors[i + 1][0]
        left, right = forms[i : i + 2]
        if not lo[0] < mid[0] < hi[0] or at(line(lo, hi), mid[0]) == mid[1]:
            return None
        if left[0] == right[0]:
            return None
        knot = (right[1] - left[1]) / (left[0] - right[0])
        if not lo[0] < knot < hi[0]:
            return None
        if at(left if mid[0] <= knot else right, mid[0]) != mid[1]:
            return None
        knots.append(knot)
    return forms, knots


def read(path):
    source = {}
    pieces = defaultdict(list)
    hold = {}
    panels = {}
    trials = defaultdict(list)
    compile_times = {}
    for row in csv.reader(path.open()):
        tag, key, *fields = row
        if tag == 'segment':
            values = list(map(int, fields[:5]))
            pieces[key].append((values, literal_eval(','.join(fields[5:]))))
        if tag == 'source':
            source[key] = list(map(int, fields))
        if tag == 'compile':
            compile_times[key] = int(fields[0])
        if tag == 'held':
            hold[key] = list(map(int, fields))
        if tag == 'panel':
            panels[key] = list(map(int, fields))
        if tag == 'paired':
            trials[key].append(list(map(int, fields[1:])))
    return source, pieces, hold, panels, trials, compile_times


def independently_grade(pieces):
    _, groups = zip(*pieces)
    anchors = [(g[1], g[2]) for g in groups]
    middle = [g[3] for g in groups[:-1]]
    forms, cuts = certify(anchors, middle)
    assert tuple(cuts) == TRUE_KNOTS
    expected_flags = [0, 1, 1, 1]
    for i, ((ordinal, four_m, offset, cut, bend), _) in enumerate(pieces):
        assert ordinal == i and forms[i] == (F(four_m, 4), offset)
        assert bend == expected_flags[i]
        assert cut == (int(cuts[i]) if i < 3 else 4 * Q)

    # The union partition endpoints establish equality on the entire grid.
    edges = sorted({0, 4 * Q, *(int(cut) // 4 * 4 + d for cut in cuts for d in (0, 4))})
    for x in edges:
        assert at(forms[index(cuts, x)], x) == authority(x)
        assert expected_flags[index(cuts, x)] == int(3 * x > 4 * Q)

    same_scope_revision_accepts = 0
    same_scope_revision_refuses = 0
    for n in range(96, 161):
        if n == 128:
            continue
        scale = n * (Q // 128)
        changed_anchors = [[(x, authority(x, scale)) for x, _ in pair] for pair in anchors]
        changed_middle = [(x, authority(x, scale)) for x, _ in middle]
        same_values = changed_anchors == list(map(list, anchors)) and changed_middle == middle
        assert not same_values
        changed = certify(changed_anchors, changed_middle)
        if changed is None:
            same_scope_revision_refuses += 1
            continue
        changed_forms, changed_cuts = changed
        assert changed_cuts == [F(4 * scale, 3), F(12 * scale, 7), F(2 * scale)]
        same_scope_revision_accepts += 1

    # Without the cap, an unseen continuous triangular bump preserves all
    # eleven selected observations while changing the interior. It remains
    # inside the physical 0 <= transfer <= slip hull.
    xs = sorted({x for pair in anchors for x, _ in pair} | {x for x, _ in middle})
    lo = xs[0]
    hi = xs[1]
    bump_mid = (lo + hi) // 8 * 4
    assert lo < bump_mid < hi < TRUE_KNOTS[0]
    bump_end = 2 * bump_mid - lo
    def shifted(x):
        bump = max(0, min(x - lo, bump_end - x)) / F(4)
        return authority(x) + bump
    assert all(shifted(x) == authority(x) for x in xs)
    assert 0 <= shifted(bump_mid) <= bump_mid
    assert shifted(bump_mid) != authority(bump_mid)
    return {
        'distinctMagnitudeObservations': len(xs),
        'sameFamilyRevisionsCertified': same_scope_revision_accepts,
        'sameFamilyRevisionsRequiringRefit': same_scope_revision_refuses,
        'extraKinkAliasDetectedByWitnesses': False,
        'aliasDifferenceAtUnseenQuarterGridPoint': int(shifted(bump_mid) - authority(bump_mid)),
    }


def main():
    source, pieces, hold, panels, trials, compiles = read(Path(sys.argv[1]))
    if len(sys.argv) > 2:
        released_source, released_pieces, released_hold, *_ = read(Path(sys.argv[2]))
        assert {k: v[:2] for k, v in source.items()} == {k: v[:2] for k, v in released_source.items()}
        assert pieces == released_pieces and hold == released_hold
    fitted = {k: independently_grade(v) for k, v in pieces.items()}
    for seed in fitted:
        pushes, distinct, acquire_ns, check_ns, signs_checked, coverage, prior_span, drift = source[seed]
        assert coverage == 2 * Q + 1 and drift > 0 and coverage > prior_span
        fitted[seed].update(
            passivePushes=pushes, sourceDistinctMagnitudes=distinct,
            fullSignedQuarterGrid=coverage, sampleIntervalSpan=prior_span,
            acquisitionNs=acquire_ns, verificationNs=check_ns, compilerNs=compiles[seed],
        )
    timings = {}
    for key, runs in trials.items():
        first = source[next(iter(source))]
        fixed_cost = first[2] + first[3] + compiles[next(iter(source))]
        cold_relative = [(row[0] - row[2] - fixed_cost) / row[0] for row in runs]
        warm_relative = [(row[0] - row[2]) / row[0] for row in runs]
        const_relative = [(row[0] - row[3]) / row[0] for row in runs]
        timings[key] = dict(
            panel=[*panels[key]], pairs=len(runs),
            medianNs=[median(arm) for arm in zip(*runs)],
            acquiredHingeColdSavings=median(cold_relative),
            acquiredHingeWarmSavings=median(warm_relative),
            conventionalHingeSavings=median(const_relative),
        )
    result = dict(
        certifiedModels=fitted, held=hold, panels=timings,
        releasedReplayCompared=len(sys.argv) > 2,
    )
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
