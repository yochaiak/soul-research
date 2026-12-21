"""Exact readiness bounds when selection can see the hidden and raw signs."""
from fractions import Fraction as F
from itertools import product

SIGN = (-1, 1)
PAIR = tuple(product(SIGN, repeat=2))


def reward(sign):
    return 2 if sign < 0 else -3


def mass(h, rho):
    return {(a,b): {(s,t): (h if s!=t else 1-h)*(1+rho*s*a)*(1+rho*t*b)/8
                     for s,t in PAIR} for a,b in PAIR}


def interval(total, negative, positive):
    assert 0 <= total <= negative + positive
    return max(F(0), total-positive), min(total,negative)


def sign_interval(total, caps, index):
    return interval(total, sum(cap for st,cap in caps.items() if st[index] == -1),
                    sum(cap for st,cap in caps.items() if st[index] == 1))


def vertices(total, caps):
    for free in PAIR:
        ends = tuple(st for st in PAIR if st!=free)
        for choice in product((0,1), repeat=3):
            point = {st: flag*caps[st] for st,flag in zip(ends,choice)}
            point[free] = total-sum(point.values())
            if 0<=point[free]<=caps[free]:
                yield point


def cheapest(total, caps, unit_cost):
    remaining=total
    score=F(0)
    for st in sorted(caps,key=unit_cost.__getitem__):
        taken=min(remaining,caps[st])
        score += unit_cost[st]*taken
        remaining -= taken
    assert remaining==0
    return score


def row_value(a, caps, ready, policy, price, compare_vertices=False):
    missed, timely_minus, timely_plus = policy
    decisions={-1:timely_minus,1:timely_plus}
    result=F(0)
    for b in SIGN:
        cell=caps[a,b]
        unit={st:decisions[b]*reward(st[1])-missed*reward(st[0]) for st in PAIR}
        adverse=cheapest(ready[a,b],cell,unit)
        if compare_vertices:
            assert adverse==min(sum(unit[st]*p[st] for st in PAIR)
                                for p in vertices(ready[a,b],cell))
        result += adverse+sum(p*(missed*reward(st[0])-price) for st,p in cell.items())
    return result


def best_row(a,caps,ready,price,choices):
    immediate=max(F(0),sum(m*reward(st[0]) for b in SIGN for st,m in caps[a,b].items()))
    return max(immediate,*(row_value(a,caps,ready,plan,price,True)
                           for plan in product(choices,repeat=3)))


def known_completion_value(caps, allocation, price):
    value = F(0)
    for a in SIGN:
        paid = F(0)
        missed = F(0)
        immediate = F(0)
        for b in SIGN:
            cell = caps[a, b]
            ready = allocation[a, b]
            assert all(0 <= ready[st] <= cell[st] for st in PAIR)
            timely = sum(ready[st] * reward(st[1]) for st in PAIR)
            missed += sum((cell[st] - ready[st]) * reward(st[0]) for st in PAIR)
            immediate += sum(cell[st] * reward(st[0]) for st in PAIR)
            paid += max(F(0), timely) - price * sum(cell.values())
        value += max(F(0), immediate, paid + max(F(0), missed))
    return value


def verify_mixture_corner_property():
    count=0
    for h,r,rate,price in product((F(0),F(1,8),F(1,2),F(1)),
                                  (F(0),F(1,8),F(1)), (F(0),F(1,3),F(1)),
                                  (F(0),F(1,128))):
        caps=mass(h,r)
        ready={ab:sum(cell.values())*rate for ab,cell in caps.items()}
        for a in SIGN:
            assert best_row(a,caps,ready,price,(0,1)) == best_row(
                a,caps,ready,price,tuple(F(j,4) for j in range(5)))
            count+=1
    return count


def verify_witness():
    caps=mass(F(1,8),F(1,8))
    ready={ab:sum(cell.values())/2 for ab,cell in caps.items()}
    price=F(1,128)
    assert sum(best_row(a,caps,ready,price,(0,1)) for a in SIGN)==0
    # In this cell, worst timely and worst missed terms cannot be added independently.
    cell=caps[-1,-1]; total=ready[-1,-1]
    latest_low,_=sign_interval(total,cell,1)
    _,first_high=sign_interval(total,cell,0)
    exact=cheapest(total,cell,{st:reward(st[1])-reward(st[0]) for st in PAIR})
    assert 5*(latest_low-first_high)==-F(2030,4096)
    assert exact==-F(315,4096)

    offer_minus=sum(n for b in SIGN for n in caps[-1,b].values())
    label_mass=sum(p for st,p in cell.items() if st[1]==-1)/2
    threshold=(3*total+price*offer_minus)/5
    assert total==F(259,2048) and offer_minus==F(1,2)
    assert label_mass==F(315,4096) and threshold==F(314,4096)
    assert (label_mass-threshold)/total==F(1,518)
    assert 5*(label_mass-threshold)==F(5,4096)

    # Two different law completions produce identical observations.
    baseline = {ab: {st: p / 2 for st, p in cell.items()} for ab, cell in caps.items()}
    adverse = baseline.copy()
    selected_posterior = {-1: F(11, 20), 1: F(9, 20)}
    adverse[-1, -1] = {st: p * (total * selected_posterior[st[1]])
                       / sum(m for hidden, m in cell.items() if hidden[1] == st[1])
                       for st, p in cell.items()}
    assert all(sum(adverse[ab].values()) == ready[ab] for ab in PAIR)
    assert known_completion_value(caps, baseline, price) == F(5, 4096)
    assert known_completion_value(caps, adverse, F(0)) == 0

    # Knowing timely latest-state masses still does not identify missed first-state value.
    first_negative=sum(n for b in SIGN for st,n in caps[-1,b].items() if st[0]==-1)
    ready_first_lo=ready_first_hi=F(0)
    for b in SIGN:
        for t in SIGN:
            group=caps[-1,b]
            target=(group[-1,t]+group[1,t])/2
            a,z=interval(target,group[-1,t],group[1,t])
            ready_first_lo+=a
            ready_first_hi+=z
    missed_mass=offer_minus-sum(ready[-1,b] for b in SIGN)
    assert (5*(first_negative-ready_first_hi)-3*missed_mass,
            5*(first_negative-ready_first_lo)-3*missed_mass)==(F(-13,64),F(7,64))


if __name__=='__main__':
    combos=verify_mixture_corner_property()
    verify_witness()
    print(f'{combos} first-sign cases agree on deterministic and rational-grid robust policy optima.')
    print('C80 without labels gives zero robust value; one exact targeted timely aggregate certifies 5/4096.')
    print('Trusted timely latest-state counts still leave missed payoff after raw first - in [-13/64,7/64].')
    print('The separate timely and missed minima can disagree with the exact joint adverse fill.')
