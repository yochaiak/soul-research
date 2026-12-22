"""Acquire a shared two-contact procedure and grade it on the published WEAK law."""

import csv
from fractions import Fraction
import json
from pathlib import Path

from projected import acquire, project

SCALE = 1 << 37
DOMAIN = 4 * SCALE


def rows(path):
    with Path(path).open() as file:
        yield from (tuple(map(int,row)) for row in csv.reader(file))


def learn(source):
    """Admit raw features, then make one newly acquired output available as an input."""
    first_observations = []
    raw = []
    for row in source:
        raw.append(row)
        first_observations.append((row[:4],row[4]))
        count = len(raw)
        if count % 64:
            continue
        first = acquire(first_observations)
        if first:
            break
        if count == 1536:
            raise AssertionError('first contact scope exhausted')
    else:
        raise AssertionError('first contact observation stream exhausted')

    from itertools import chain

    stage_one_count = len(raw)
    first_axis, contact, first_support, first_distinct = first
    second_observations = []
    for i,row in enumerate(chain(raw,source),1):
        context = row[:4]
        activation = contact(project(first_axis,context))
        assert activation.denominator==1 and activation==row[4], 'first fit requires revision'
        second_observations.append((context+(int(activation),),row[5]))
        if i < stage_one_count or i % 128:
            continue
        second = acquire(second_observations,prior=contact)
        if second:
            second_axis, reused, second_support, second_distinct = second
            assert reused is contact
            return first_axis, second_axis, contact, dict(
                firstObservedPushes=stage_one_count, sharedObservedPushes=i,
                firstDistinctCoordinates=first_distinct, secondDistinctCoordinates=second_distinct,
                firstDirectionWitnessGroups=first_support, secondDirectionWitnessGroups=second_support)
        if i == 8192:
            break
    raise AssertionError('subsequent contact scope exhausted')


def documented_contact(x):
    """Independent integer endpoints from the published physical contact formula."""
    assert abs(x)<=DOMAIN and x%4==0
    a = abs(x)
    if 7*a<=12*SCALE:
        z = 3*(a//4)
        if 3*a>4*SCALE:
            z = 2*SCALE-z
    else:
        z = min(a-SCALE,SCALE)
    return -z if x<0 else z


def grade_domain(first,second,contact):
    # These projections are checked only after acquisition. The public source
    # defines drive=pulse*(SCALE/8), first slip=drive-first, and carrier=drive-u.
    unit = SCALE//8
    assert first == (unit,-1,0,0)
    assert second == (unit,0,-1,0,-1)
    native_knots = (Fraction(4*SCALE,3),Fraction(12*SCALE,7),2*SCALE)
    endpoints = {-DOMAIN,DOMAIN}
    for knot in (*native_knots,*(-x for x in native_knots),*(k for k,_ in contact.hinges)):
        center = (knot//4)*4
        endpoints.update(x for x in range(center-4,center+9,4) if abs(x)<=DOMAIN)
    assert all(contact(x)==documented_contact(x) for x in endpoints)
    return dict(integerEndpoints=len(endpoints),signedQuarterGridPoints=2*SCALE+1)


def apply(first_axis,second_axis,contact,context):
    pulse,first,second,history = context
    if (any(type(value) is not int for value in context) or not 0<abs(pulse)<=16 or
            max(abs(first),abs(second))>2*SCALE or not 0<=history<16):
        raise ValueError('outside the legal Context input envelope')

    def verified(x):
        if abs(x)>DOMAIN or x%4:
            raise ValueError('outside certified signed quarter grid')
        return contact(x)

    x = project(first_axis,context)
    a = verified(x)
    if a.denominator!=1:
        raise ValueError('nonintegral intermediate')
    y = project(second_axis,context+(int(a),))
    b = verified(y)
    if b.denominator!=1:
        raise ValueError('nonintegral result')
    return int(a),int(b),x,y


def grade(first_axis,second_axis,contact,preliminary):
    first_set = {project(first_axis,row[:4]) for row in preliminary}
    second_set = {project(second_axis,row[:5]) for row in preliminary}
    witnessed = set()
    reopened = 0
    current_first = current_second = 0
    native = 0
    for pulse,first,second,t,a,b in rows('holdout.csv'):
        if t==0:
            current_first = current_second = 0
            reopened += 1
        assert (current_first,current_second)==(first,second)
        expected_a,expected_b,x,y = apply(first_axis,second_axis,contact,(pulse,current_first,current_second,t))
        assert (expected_a,expected_b)==(a,b)
        current_first += expected_a
        current_second += expected_b
        if x not in first_set and y not in second_set:
            witnessed.add((x,y))
        native += 1
    assert reopened==512 and native==8192
    forks = 0
    for pulse,first,second,t,a,b in rows('legal-forks.csv'):
        out = apply(first_axis,second_axis,contact,(pulse,first,second,t))
        assert out[:2]==(a,b)
        forks += 1
    assert forks == 48*16*32
    refused = 0
    for invalid in ((0,0,0,0),(17,0,0,0),(1,1,0,0),(1,0,0,16),(1,0,2*SCALE+1,0)):
        try:
            apply(first_axis,second_axis,contact,invalid)
        except ValueError:
            refused += 1
    assert refused==5
    return dict(replayedWholeChannels=reopened,verifiedPushes=native,
                heldDistinctPairsAbsentFromBothAcquisitionProjections=len(witnessed),
                legalForkedPushes=forks,verifiedContactOutputs=2*(native+forks),
                outsideScopeRefusals=refused)


if __name__ == '__main__':
    first,second,contact,acquisition = learn(rows('discovery.csv'))
    domain = grade_domain(first,second,contact)
    from itertools import islice

    checked = grade(first,second,contact,list(islice(rows('discovery.csv'),acquisition['sharedObservedPushes'])))
    print(json.dumps(dict(firstCoordinate=first,secondCoordinate=second,
                          oneAcquiredProcedureReused=True,regions=1+len(contact.hinges),
                          acquiredKnots=[str(k) for k,_ in contact.hinges],
                          acquisition=acquisition,domain=domain,verified=checked),indent=2))
