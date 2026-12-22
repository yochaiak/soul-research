"""Read native observation samples and independently verify the learned full ledger."""

from fractions import Fraction
from itertools import islice
import json

from ledger import FIELDS, Polynomial, fit, integral_squares, squared
from verify_chain import SCALE, grade_domain, learn, rows


def collect(path='discovery.csv'):
    return rows(path)


def position(native, learned):
    assert native[4:]==learned, (native,learned)
    return learned


def learn_all(path='discovery.csv'):
    first,second,contact,acquisition = learn((row[:6] for row in collect(path)))
    motion_rows = list(islice(collect(path),acquisition['sharedObservedPushes']))
    # Begin with observations already retained by the motion learner. Feature
    # order and degrees are fixed. Coefficients and event flags are unknown.
    for n in (64,128,256,512,len(motion_rows)):
        law,ranks = fit(first,second,contact,motion_rows[:n])
        if law is not None:
            for row in motion_rows[n:]:
                position(row,law.push(row[:4]))
            return law,dict(ledgerObservedPushes=n,**acquisition,**ranks)
    raise AssertionError('current observation scope did not identify all fields')


def grade_domain_and_ledger(law):
    domain = grade_domain(law.first,law.second,law.contact)
    # Independent algebra taken from the published Context implementation.
    # This code qualifies the acquired program after it has been frozen.
    unit = SCALE//8
    heat = Polynomial((((1,3),2),((2,4),2),((3,3),-2),((4,4),-2)))
    full_energy = {}
    for square in (squared((unit,-1,0,1,0)),squared((unit,0,-1,-1,1))):
        for powers,c in square.terms:
            full_energy[powers] = full_energy.get(powers,0) + c
    remaining = Polynomial(tuple((powers,value) for powers,value in sorted(full_energy.items()) if value))
    expected = (heat,squared((unit,0,0,-1,-1)),squared((unit,0,0,0,0)),remaining,Polynomial((((),1),)))
    assert law.polynomials==expected
    from collections import Counter

    energy_terms = Counter()
    for weight,poly in zip(law.energy_invariant,law.polynomials[:4],strict=True):
        for powers,coefficient in poly.terms:
            energy_terms[powers] += weight*coefficient
    # Pre-push residents expressed in the certified learned coordinates.
    for resident in (squared((unit,-1,0,0,0)),squared((unit,0,-1,-1,0))):
        for powers,coefficient in resident.terms:
            energy_terms[powers] -= law.energy_invariant[3]*coefficient
    assert energy_terms and not any(energy_terms.values())
    for i,flag in enumerate(law.event_flags):
        left = -4*SCALE if i==0 else law.cuts[i-1]
        right = 4*SCALE if i==len(law.cuts) else law.cuts[i]
        for x in (left,right,(left+right)/2):
            boundary = abs(x)*3==4*SCALE
            if boundary:
                # A rational nonlinear switch falls between admitted integer quarter-grid points.
                assert Fraction(x).denominator!=1
            else:
                assert flag==int(3*abs(x)>4*SCALE)
    return domain


def verify(law):
    state = (0,0,0,0,0,0,0,0)
    authoritative = state
    count = 0
    for row in collect('held.csv'):
        if row[3]==0:
            state = authoritative = (0,0,0,0,0,0,0,0)
        assert state[:2]==row[1:3] and state[6]==row[3]
        learned = law.push((row[0],state[0],state[1],state[6]))
        position(row,learned)
        state = accumulated(state,learned)
        authoritative = accumulated(authoritative,row[4:])
        assert state==authoritative
        assert sum(a*b for a,b in zip(law.energy_invariant,state[2:6],strict=True))==0
        count += 1
    forks = 0
    for row in collect('forks.csv'):
        position(row,law.push(row[:4]))
        forks += 1
    assert (count,forks)==(8192,24576)
    return dict(exactHeldPrefixes=count,exactForkedPushes=forks,exactReadoutValues=8*(count+forks))


def accumulated(state,effect):
    a,b,h,d,s,r,n,f = effect
    old_a,old_b,old_h,old_d,old_s,_,old_n,old_f = state
    return old_a+a,old_b+b,old_h+h,old_d+d,old_s+s,r,old_n+n,old_f+f


if __name__ == '__main__':
    law,acquisition = learn_all()
    print(json.dumps(dict(acquisition=acquisition, domain=grade_domain_and_ledger(law),
                          polynomials=dict(zip(FIELDS,(poly.terms for poly in law.polynomials),strict=True)),
                          discoveredSquareForms=dict(zip(FIELDS,(integral_squares(poly) for poly in law.polynomials),strict=True)),
                          acquiredEventFlags=list(law.event_flags),
                          acquiredEnergyInvariant=law.energy_invariant,verified=verify(law)),indent=2))
