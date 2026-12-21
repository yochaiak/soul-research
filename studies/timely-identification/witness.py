"""Independently enumerate a matched-observation readiness counterexample."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product

SIGNS = (-1, 1)
NOISE = F(1, 8)
HAZARD = F(1, 8)
ATTEMPT_COST = F(1, 128)


def emit(raw, hidden):
    return (1 + raw * hidden * NOISE) / 2


def reward(state):
    return 2 if state == -1 else -3


def experiment(selected):
    timely, missed, timely_value, missed_value = (defaultdict(F) for _ in range(4))
    timely_by_state = defaultdict(F)
    for s0, s1, w0, w1 in product(SIGNS, repeat=4):
        mass = F(1,2) * (1 - HAZARD if s0 == s1 else HAZARD) * emit(w0,s0) * emit(w1,s1)
        acceptance = F(1,2)
        if selected and (w0,w1) == (-1,-1):
            acceptance = (F(11,40)/F(315,518)) if s1 == -1 else (F(9,40)/F(203,518))
        assert 0 <= acceptance <= 1
        ready = mass * acceptance
        timed_out = mass - ready
        timely[w0,w1] += ready
        timely_by_state[w0,s1] += ready
        missed[w0] += timed_out
        timely_value[w0,w1] += ready * reward(s1)
        missed_value[w0] += timed_out * reward(s0)
    value = sum(max(0, sum(max(0,timely_value[w0,w1]) for w1 in SIGNS)
                    + max(0,missed_value[w0]) - ATTEMPT_COST / 2) for w0 in SIGNS)
    return (dict(timely),dict(missed)), (dict(timely_value),dict(missed_value)), value, dict(timely_by_state)


def main():
    observations, _, value, timely_law = experiment(False)
    second_observations, cells, after_selection, _ = experiment(True)
    assert observations == second_observations
    assert value == F(5,4096) and after_selection == 0
    assert all(v < 0 for kind in cells for v in kind.values())
    for w0 in SIGNS:
        row_mass = sum(observations[0][w0,w1] for w1 in SIGNS)
        negative = (observations[0][w0,-1] - (1 - NOISE)*row_mass/2) / NOISE
        assert negative == timely_law[w0,-1]
    print('Identical four timely pair masses and two missed-by-first-sign masses.')
    print(f'Independent deadline pays {value}; raw- and hidden-sensitive deadline pays {after_selection}.')
    print('Second-channel deconvolution recovered timely current-state mass in both first-sign groups of the independent model.')


if __name__ == '__main__':
    main()
