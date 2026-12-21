"""Exact checks of a two-conformation write/exchange material."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, product
import json

SIGNS = (-1, 1)
STATES = tuple(product(SIGNS, repeat=3))
RHO = F(1, 8)
RATE = F(1, 3)


def coin(sign, bias):
    return (1 + sign*bias)/2


def material_clock(x, y, w, coupled=True):
    return ((w, y), (y, x) if coupled else (x, y), (x, y))


def step_table(law, hazard, same_gate=False):
    updated = defaultdict(F)
    for (s, x, y), weight in law.items():
        for target in SIGNS:
            p = weight * (1-hazard if s == target else hazard)
            for w in SIGNS:
                moves = ((w,x),(x,y),(x,y)) if same_gate else material_clock(x,y,w)
                for u,v in moves:
                    updated[target,u,v] += p*coin(w,RHO*target)*RATE
    return dict(updated)


def stationary(hazard):
    k = 1-2*hazard
    a, b, d = 1-k*RATE, k*RATE, 1-2*k*RATE
    mx = RATE*RHO*d/(a*d-b*b)
    my = RATE*RHO*b/(a*d-b*b)
    correlation = RHO*k*my
    return {(s,x,y): (1+correlation*x*y+s*(mx*x+my*y))/8 for s,x,y in STATES}


def metrics(joint):
    correct = F(0)
    squared_posterior = F(0)
    for x,y in product(SIGNS, repeat=2):
        a, b = joint[-1,x,y], joint[1,x,y]
        correct += max(a,b)
        squared_posterior += (a-b)**2/(a+b)
    return [correct, squared_posterior]


def raw_conditional(s, x, y, a, b, k):
    return (1+s*RHO*(x*k**a+y*k**b)+x*y*RHO**2*k**(b-a))/4


def ordinary_raw_pair(hazard):
    return {(s,x,y): raw_conditional(s,x,y,0,1,1-2*hazard)/2 for s,x,y in STATES}


def same_gate_pair(hazard):
    k = 1-2*hazard
    u = RATE/(1-(1-RATE)*k)
    mx, my, corr = RHO*u, RHO*k*u**2, RHO**2*k*u
    return {(s,x,y): (1+corr*x*y+s*(mx*x+my*y))/8 for s,x,y in STATES}


def garble_check(hazard):
    k = 1-2*hazard
    for a,b in combinations(range(10),2):
        for s in SIGNS:
            probabilities = defaultdict(F)
            for x,y,relabel_common,relabel_old in product(SIGNS, repeat=4):
                weight = raw_conditional(s,x,y,0,1,k)
                weight *= coin(relabel_common,k**a)*coin(relabel_old,k**(b-a-1))
                probabilities[x*relabel_common,y*relabel_common*relabel_old] += weight
            assert sum(probabilities.values()) == 1
            for x,y in product(SIGNS, repeat=2):
                assert probabilities[x,y] == raw_conditional(s,x,y,a,b,k)
    return 2*45


def latent_emitted_law(target, k, ages):
    law = defaultdict(F)
    jumps = (ages[0], *(b-a for a,b in zip(ages,ages[1:])))
    for switches in product(SIGNS, repeat=len(ages)):
        bias = F(1)
        hidden = target
        states = []
        for flip,gap in zip(switches, jumps):
            bias *= coin(flip,k**gap)
            hidden *= flip
            states.append(hidden)
        for bits in product(SIGNS, repeat=len(ages)):
            weight = bias
            for bit,s in zip(bits,states):
                weight *= coin(bit,RHO*s)
            law[bits] += weight
    return law


def multiple_slot_checks():
    """Check complete output laws, rather than just pairwise moments."""
    checks = 0
    for k in (F(3,4),F(15,16)):
        for length in (3,4):
            for target in SIGNS:
                source = latent_emitted_law(target,k,tuple(range(length)))
                for ages in combinations(range(7),length):
                    gaps = (ages[0], *(b-a-1 for a,b in zip(ages,ages[1:])))
                    out = defaultdict(F)
                    for fresh,probability in source.items():
                        for switches in product(SIGNS,repeat=length):
                            weight = probability
                            shared = 1
                            result = []
                            for flip,gap,bit in zip(switches,gaps,fresh):
                                weight *= coin(flip,k**gap)
                                shared *= flip
                                result.append(bit*shared)
                            out[tuple(result)] += weight
                    assert out == latent_emitted_law(target,k,ages)
                    checks += 1
    return checks


def contact_sequence(hazard):
    prior_and_material = {state: F(1,8) for state in STATES}
    for _ in range(3):
        prior_and_material = step_table(prior_and_material,hazard)
    all_history_optimum = F(0)
    raw_majority = F(0)
    for path in product(SIGNS, repeat=3):
        masses = {-1:F(1,2), 1:F(1,2)}
        for w in path:
            masses = {s: (masses[s]*(1-hazard)+masses[-s]*hazard)*coin(w,RHO*s) for s in SIGNS}
        all_history_optimum += max(masses.values())
        raw_majority += masses[1 if sum(path)>0 else -1]
    assert all_history_optimum == raw_majority
    return metrics(prior_and_material)[0], raw_majority


def private_stimulus_probe(rounds=10):
    coupled = {state:F(1,8) for state in STATES}
    sham = dict(coupled)
    removed_bond = dict(coupled)
    first = True
    expected = (RATE,F(0))
    series = []
    for lag in range(rounds):
        variants = []
        for initialized, written, exchange in ((coupled,True,True),(sham,False,True),(removed_bond,True,False)):
            updated = defaultdict(F)
            for (target,x,y), weight in initialized.items():
                candidates = ((target,F(1)),) if first and written else ((-1,F(1,2)),(1,F(1,2)))
                for w,p in candidates:
                    for u,v in material_clock(x,y,w,exchange):
                        updated[target,u,v] += weight*p*RATE
            variants.append(dict(updated))
        coupled,sham,removed_bond = variants
        first = False
        signals = []
        unlabelled = []
        for law in variants:
            signals.append((sum(target*x*p for (target,x,_),p in law.items()),
                            sum(target*y*p for (target,_,y),p in law.items())))
            unlabelled.append({(x,y): law[-1,x,y]+law[1,x,y] for x,y in product(SIGNS,repeat=2)})
        assert unlabelled[0] == unlabelled[1]
        assert signals == [expected,(F(0),F(0)),(RATE*(1-RATE)**lag,F(0))]
        series.append(signals)
        a,b=expected
        expected=(RATE*(a+b),RATE*(a+2*b))
    return series


def stringify(data):
    if isinstance(data, F):
        return str(data)
    if isinstance(data, dict):
        return {key:stringify(value) for key,value in data.items()}
    if isinstance(data, (tuple,list)):
        return [stringify(x) for x in data]
    return data


def main():
    data = []
    for hazard in (F(0), F(1,256), F(1,32), F(1,8), F(1,2)):
        law = stationary(hazard)
        assert sum(law.values()) == 1 and min(law.values()) > 0
        assert step_table(law, hazard) == law
        likelihood = metrics(law)
        raw_pair = metrics(ordinary_raw_pair(hazard))
        gated_law = same_gate_pair(hazard)
        assert step_table(gated_law, hazard, same_gate=True) == gated_law
        gated_pair = metrics(gated_law)
        assert gated_pair[0] >= likelihood[0] and gated_pair[1] >= likelihood[1]
        assert raw_pair[0] == (1+RHO)/2
        assert raw_pair[0] >= likelihood[0] and raw_pair[1] >= likelihood[1]
        if hazard > 0:
            assert raw_pair[0] > likelihood[0]
        data.append({"hazard":hazard,"material (accuracy, squared posterior)":likelihood,
                     "ordinary raw pair (accuracy, squared posterior)":raw_pair,
                     "ordinary same gate (accuracy, squared posterior)":gated_pair,
                     "distinct age and target checks":garble_check(hazard)})
    short_material, short_optimum = contact_sequence(F(1,32))
    assert short_material < short_optimum == F(19253,32768)
    payload = {"stationarity":data,"three contacts at hazard 1/32":(short_material,short_optimum),
               "impulse (material, blocked stimulus, blocked bond)":private_stimulus_probe(),
               "larger register conditional law checks":multiple_slot_checks()}
    print(json.dumps(stringify(payload), indent=2))


if __name__ == '__main__':
    main()
