"""Exact memory witnesses across a cut with late independent read timings."""

import json
from fractions import Fraction as Q
from itertools import combinations, product


BITS = (0, 1)
MICRO = tuple(product(BITS, repeat=3))
COUNTS = tuple(product(BITS, range(3)))
PAIRS = tuple(product(BITS, repeat=2))
ZERO = Q(0)


def material(p, coupled):
    """Enumerate the three local offers and two possible bath samples."""
    equilibrium = tuple(p**sum(state) * (1-p)**(3-sum(state)) for state in MICRO)
    rows = []
    for state in MICRO:
        _, a, b = state
        row = [ZERO] * len(MICRO)
        for coord in range(3):
            if coord:
                refresh = Q(1)
            else:
                refresh = Q(7 if coupled and a != b else 1, 8)
            row[MICRO.index(state)] += (1-refresh)/3
            for sample, mass in enumerate((1-p, p)):
                updated = state[:coord] + (sample,) + state[coord+1:]
                row[MICRO.index(updated)] += refresh*mass/3
        rows.append(tuple(row))
    return equilibrium, tuple(rows)


def count_register(p, coupled):
    """Derive count dynamics directly, without constructing microstates."""
    eq_masses = ((1-p)**2, 2*p*(1-p), p**2)
    equilibrium = tuple((p if m else 1-p)*eq_masses[n] for m, n in COUNTS)
    rows = []
    for m, n in COUNTS:
        flip = Q(7 if coupled and n == 1 else 1, 24)*((1-p) if m else p)
        up = (2-n)*p/3
        down = n*(1-p)/3
        probabilities = {(1-m, n): flip, (m, n+1): up, (m, n-1): down,
                         (m, n): 1-flip-up-down}
        rows.append(tuple(probabilities.get(state, ZERO) for state in COUNTS))
    return equilibrium, tuple(rows)


def check_kernels(raw, count):
    for eq, rows in (raw, count):
        assert sum(eq) == 1
        assert all(sum(row) == 1 and min(row) >= 0 for row in rows)
        for i, j in product(range(len(eq)), repeat=2):
            assert eq[i]*rows[i][j] == eq[j]*rows[j][i]
    for i, (m, a, b) in enumerate(MICRO):
        for j, (target, n) in enumerate(COUNTS):
            assert sum(q for q, (s, u, v) in zip(raw[1][i], MICRO, strict=True)
                       if (s, u+v) == (target, n)) == count[1][COUNTS.index((m, a+b))][j]


def forward(raw, observed):
    eq, rows = raw
    by_time = dict(observed)
    mass = eq
    for step in range(max(by_time)+1):
        bit = by_time.get(step)
        if bit is not None:
            mass = tuple(p if state[0] == bit else ZERO for p, state in zip(mass, MICRO, strict=True))
        if step < max(by_time):
            mass = tuple(sum(p*t for p, t in zip(mass, col, strict=True)) for col in zip(*rows))
    return sum(mass)


def backward(count, observed):
    eq, rows = count
    by_time = dict(observed)
    likelihood = [Q(1)] * len(COUNTS)
    for step in range(max(by_time), -1, -1):
        if step in by_time:
            for i, (m, _) in enumerate(COUNTS):
                if m != by_time[step]:
                    likelihood[i] = ZERO
        if step:
            likelihood = [sum(row[j]*value for j, value in enumerate(likelihood)) for row in rows]
    return sum(p*d for p, d in zip(eq, likelihood, strict=True))


def observations(times, word):
    return tuple(zip(times, word, strict=True))


def table(raw, count, prefixes, suffixes):
    rows = []
    for left in prefixes:
        row = []
        for right in suffixes:
            outcome = left+right
            value = forward(raw, outcome)
            assert value == backward(count, outcome)
            row.append(value)
        rows.append(tuple(row))
    return tuple(rows)


def row_elimination(matrix, invert=False):
    height, width = len(matrix), len(matrix[0])
    if invert:
        assert height == width
    rows = [list(row) + ([Q(i == j) for j in range(height)] if invert else [])
            for i, row in enumerate(matrix)]
    rank, determinant = 0, Q(1)
    for col in range(width):
        pivot = next((i for i in range(rank, height) if rows[i][col]), None)
        if pivot is None:
            if invert:
                return ZERO, None
            continue
        if pivot != rank:
            rows[rank], rows[pivot] = rows[pivot], rows[rank]
            determinant = -determinant
        lead = rows[rank][col]
        determinant *= lead
        rows[rank] = [value/lead for value in rows[rank]]
        for i, row in enumerate(rows):
            if i != rank and row[col]:
                scale = row[col]
                rows[i] = [value-scale*ref for value, ref in zip(row, rows[rank], strict=True)]
        rank += 1
        if rank == height:
            break
    return (determinant, tuple(tuple(row[width:]) for row in rows)) if invert else rank


def certificate(matrix, prefix_choices, suffix_choices, keep_rows, keep_cols):
    block = tuple(tuple(matrix[i][j] for j in keep_cols) for i in keep_rows)
    determinant, inv = row_elimination(block, invert=True)
    assert determinant
    assert all(sum(x*y for x, y in zip(row, col, strict=True)) == Q(i == j)
               for i, row in enumerate(inv) for j, col in enumerate(zip(*block)))
    norm = max(sum(map(abs, row)) for row in inv)
    bound = 1/(2*prefix_choices*suffix_choices*norm)
    return {'rows': list(keep_rows), 'cols': list(keep_cols), 'determinant': str(determinant),
            'inverse_max_row_sum': str(norm), 'marked_tv_lower_bound': str(bound)}


def prefixes(crossed):
    if crossed:
        return tuple(observations((2-lag, 2), word) for lag, word in product((1, 2), PAIRS))
    return tuple(observations((0, 1, 2), word) for word in product(BITS, repeat=3))


def suffixes():
    return tuple(observations((2+gap, 3+gap), word) for gap, word in product((1, 2), PAIRS))


def check_external_mark_control(matrix):
    """Store only four pair labels if the observer passes the *old* lag back."""
    for l, k in product(range(2), repeat=2):
        joint = tuple(row[4*k:4*k+4] for row in matrix[4*l:4*l+4])
        prefix_mass = tuple(map(sum, joint))
        assert sum(prefix_mass) == 1 and min(prefix_mass) > 0
        assert prefix_mass == tuple(sum(row[:4]) for row in matrix[4*l:4*l+4])
        replacement = tuple(tuple(p/mass for p in row) for row, mass in zip(joint, prefix_mass, strict=True))
        assert all(sum(row) == 1 and min(row) >= 0 for row in replacement)
        assert all(prefix_mass[i]*replacement[i][j] == joint[i][j]
                   for i, j in product(range(4), repeat=2))
        assert row_elimination(joint) == 4
        assert row_elimination(matrix[4*l:4*l+4]) == 4
        assert row_elimination(tuple(row[4*k:4*k+4] for row in matrix)) == 4


def serialized(matrix):
    return [[str(value) for value in row] for row in matrix]


def run():
    raw = material(Q(3, 4), True)
    count = count_register(Q(3, 4), True)
    check_kernels(raw, count)
    crossed = table(raw, count, prefixes(True), suffixes())
    fixed = table(raw, count, prefixes(False), suffixes())
    check_external_mark_control(crossed)
    assert sum(sum(row[:4]) for row in fixed) == sum(sum(row[4:]) for row in fixed) == 1
    assert all(sum(row[:4]) == sum(row[4:]) for row in fixed)
    assert all(sum(row[j] for row in crossed[:4]) == sum(row[j] for row in crossed[4:]) for j in range(8))
    assert row_elimination(crossed) == row_elimination(fixed) == 6
    calibrations = {}
    for label, p, coupled in (('unbiased_coupled', Q(1, 2), True), ('biased_uncoupled', Q(3, 4), False)):
        rg = material(p, coupled)
        cg = count_register(p, coupled)
        check_kernels(rg, cg)
        calibrations[label] = [row_elimination(table(rg, cg, prefixes(arm), suffixes())) for arm in (True, False)]
    assert calibrations == {'unbiased_coupled': [4, 4], 'biased_uncoupled': [2, 2]}
    first_rows = (0, 1, 2, 3, 4, 5)
    first_cols = (0, 1, 2, 3, 4, 6)
    fixed_minor = next((rows, cols) for rows, cols in product(combinations(range(8), 6), repeat=2)
                       if row_elimination(tuple(tuple(fixed[i][j] for j in cols) for i in rows)) == 6)
    return {
        'cut_time': 2,
        'future_gap_mark': [1, 2],
        'row_words': 'lexicographic binary words per past timing choice',
        'column_words': 'lexicographic binary pairs per future gap',
        'four_read': {'prefix_times': [[1, 2], [0, 2]], 'suffix_times': [[3, 4], [4, 5]],
                      'conditional_joint': serialized(crossed), 'rank': 6,
                      'certificate': certificate(crossed, 2, 2, first_rows, first_cols),
                      'rank_with_either_timing_mark_fixed': 4,
                      'external_past_mark_four_pair_state_control_exact': True},
        'five_read': {'prefix_times': [[0, 1, 2]], 'suffix_times': [[3, 4], [4, 5]],
                      'conditional_joint': serialized(fixed), 'rank': 6,
                      'certificate': certificate(fixed, 1, 2, *fixed_minor)},
        'control_ranks_four_then_five': calibrations,
        'ordinary_six_state_exact': True,
        'merged_microstate_rows_match': True,
        'independent_forward_backward_probability_comparisons': 384,
    }


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled.')
    print(json.dumps(run(), indent=2, sort_keys=True))
