"""Independent rational checks for the two-contact observation model."""
from collections import defaultdict
from fractions import Fraction as Q
from itertools import product

S = (-1, 1)
POINTS = tuple(product(S, repeat=2))


def draw(rho, s, a):
    return (1 + rho*s*a) / 2


def payoff(s):
    return 2 if s < 0 else -3


def joint(h, r0, r1, ready):
    offered, seen, timed, rewards, misses, direct = (defaultdict(Q) for _ in range(6))
    for (s, t), (a, b) in product(POINTS, repeat=2):
        p = (1-h if s == t else h) * draw(r0,s,a) * draw(r1,t,b) / 2
        present = p*ready(s,t,a,b)
        missed = p-present
        offered[s,t,a,b] = p
        seen[a,b] += present
        seen[a,None] += missed
        timed[s,t] += present
        rewards[a,b] += present*payoff(t)
        misses[a] += missed*payoff(s)
        direct[a] += p*payoff(s)
    return offered, seen, timed, rewards, misses, direct


def value(seen, timely, missed, stop, charge=Q(0)):
    return sum(max(0,stop[a],sum(max(0,timely[a,b]) for b in S)+max(0,missed[a])
                   - charge*(seen[a,None]+sum(seen[a,b] for b in S))) for a in S)


def inverse_channel(r, zero, one):
    # Direct two-by-two solve, retaining scale rather than normalizing the masses.
    p = (1+r)/2
    return ((p*zero-(1-p)*one)/r,(p*one-(1-p)*zero)/r)


def check_estimands():
    count=timely_only=0
    for h,r0,r1,f in product((Q(0),Q(1,8),Q(1,2),Q(1)),
                              (Q(0),Q(1,8),Q(1)),
                              (Q(-1),Q(1,8),Q(1)),
                              (lambda s,t: Q(s==t),lambda s,t: Q(1,2)+s*Q(1,4),
                               lambda s,t: Q(1,2)+t*Q(1,4),lambda s,t: Q(1,2)+s*t*Q(1,4))):
        p,o,w,timely,miss,stop = joint(h,r0,r1,lambda s,t,a,b:f(s,t))
        row={a:inverse_channel(r1,o[a,-1],o[a,1]) for a in S}
        for a,b in POINTS:
            assert timely[a,b]==sum(z*draw(r1,t,b)*payoff(t) for t,z in zip(S,row[a]))
        if r0:
            for index,t in enumerate(S):
                assert inverse_channel(r0,row[-1][index],row[1][index])==tuple(w[s,t] for s in S)
            first={a:sum(n for (s,t,raw,b),n in p.items() if raw==a) for a in S}
            for table,truth in (({a:o[a,None] for a in S},miss),(first,stop)):
                hidden=inverse_channel(r0,table[-1],table[1])
                for a in S:
                    assert truth[a]==sum(z*draw(r0,s,a)*payoff(s) for s,z in zip(S,hidden))
        else:
            timely_only+=1
        count+=1
    return count,timely_only


def check_boundary():
    h=r=Q(1,8)
    baseline=joint(h,r,r,lambda *_:Q(1,2))
    offered=baseline[0]
    raw={key:sum(offered[s,t,key[0],key[1]] for s,t in POINTS) for key in POINTS}
    posterior={t:sum(offered[s,t,-1,-1] for s in S)/raw[-1,-1] for t in S}
    assert posterior=={-1:Q(315,518),1:Q(203,518)}
    needed={-1:Q(11,40),1:Q(9,40)}
    altered=joint(h,r,r,lambda s,t,a,b:needed[t]/posterior[t] if a==b==-1 else Q(1,2))
    assert baseline[1]==altered[1]
    assert value(baseline[1],*baseline[3:],Q(1,128))==Q(5,4096)
    assert value(altered[1],*altered[3:],Q(1,128))==0
    assert all(v<0 for rewards in altered[3:] for v in rewards.values())

    # Arbitrary raw-only schedule, reconstructed from full known unconditional law.
    rates={(-1,-1):Q(1,3),(-1,1):Q(2,5),(1,-1):Q(7,8),(1,1):Q(0)}
    trial=joint(h,r,r,lambda s,t,a,b:rates[a,b])
    seen=trial[1]
    inferred={key:seen[key]/raw[key] for key in POINTS}
    assert inferred==rates
    for a,b in POINTS:
        assert trial[3][a,b]==sum(offered[s,t,a,b]*inferred[a,b]*payoff(t) for s,t in POINTS)
    for a in S:
        assert trial[4][a]==sum(offered[s,t,a,b]*(1-inferred[a,b])*payoff(s)
                                for (s,t),b in product(POINTS,S))


def ceiling(x):
    return -(-x.numerator//x.denominator)


def check_information():
    q=Q(1,2); r=Q(1,8)
    pinsker=[]; hellinger=[]
    for contrast in (lambda s,t:s*t,lambda s,t:t):
        a=joint(Q(1,2),r,r,lambda s,t,*_:q*(1+Q(contrast(s,t),2)))[1]
        b=joint(Q(1,2),r,r,lambda s,t,*_:q*(1-Q(contrast(s,t),2)))[1]
        assert all(a[first,None]==b[first,None] for first in S)
        z=abs(a[-1,-1]-b[-1,-1])/(q/2)
        assert all({a[k],b[k]}=={q*(1+z)/4,q*(1-z)/4} for k in POINTS)
        # Four timely ratios split evenly between (1+z)/(1-z) and its inverse.
        upper_kl=2*q*z*z*(1+z*z/(3*(1-z*z)))
        pinsker.append(ceiling(1/(2*upper_kl)))
        # Affinity is 1-q+q*sqrt(1-z^2). Two rational AM bounds give a tight lower bound.
        upper=1-z*z/2
        upper=(upper+(1-z*z)/upper)/2
        assert upper*upper>=1-z*z
        affinity=1-q+q*(1-z*z)/upper
        v=1-affinity
        log_inverse_upper=v+v*v/(2*(1-v))
        t=Q(1,7) # log(4/3) = 2 atanh(t).
        log_ratio_lower=2*sum(t**i/i for i in (1,3,5))
        hellinger.append(ceiling(log_ratio_lower/(2*log_inverse_upper)))
    return pinsker,hellinger


if __name__=='__main__':
    n,zero=check_estimands()
    check_boundary()
    p,a=check_information()
    assert p==[8192,128] and a==[9427,148]
    print(f'{n} partitioned direct-inversion cases matched. Timely-payoff checks include {zero} cases with zero first-channel correlation.')
    print('Matched raw-sensitive deadline laws reproduce 5/4096 versus zero. Raw-only selection is invertible given the unconditional pair law.')
    print(f'Two-law discrimination, Pinsker necessary counts: {p}. Affinity/TV necessary counts: {a}.')
