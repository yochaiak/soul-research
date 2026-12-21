"""Enumerate the state-dependent readiness witness using exact fractions."""
from fractions import Fraction as F
from itertools import product


def main():
    signs = (-1, 1)
    h, arrival, correlation, cost = F(1, 8), F(3, 4), F(1, 8), F(1, 256)
    joint = {}
    raw_completion = {raw: F(0) for raw in signs}
    state_completion = {state: F(0) for state in signs}
    ready_flips = F(0)
    for state, next_state in product(signs, repeat=2):
        flip = state != next_state
        if state == -1:
            ready = F(1) if flip else F(5, 7)
        else:
            ready = F(0) if flip else F(6, 7)
        chance = (h if flip else 1-h) * ready / 2
        state_completion[state] += 2*chance
        ready_flips += chance * flip
        for first, second in product(signs, repeat=2):
            mass = chance * (1+state*first*correlation) * (1+next_state*second*correlation) / 4
            raw_completion[first] += 2*mass
            reward = 2 if next_state == -1 else -3
            joint[first,second] = joint.get((first,second),F(0)) + mass*reward/arrival
    assert raw_completion == state_completion == {-1: arrival, 1: arrival}
    assert ready_flips/arrival == F(1,12)
    assert list(joint[key] for key in product(signs,repeat=2)) == [F(-87,1024),F(-249,1024),F(-217,1024),F(-1157,3072)]
    assert max(joint.values()) < 0
    restricted_net = (max(F(0),(15*arrival-78*h)/256) - cost)/2
    assert restricted_net == F(1,1024)
    print('Matched q=3/4 conditional on each first state and each first sign.')
    print('True timely hazard 1/12; every timely terminal reward contribution is negative.')
    print('Exact reversal-only lower bound at c=1/256 is 1/1024; state-dependent optimum is 0.')


if __name__ == '__main__':
    main()
