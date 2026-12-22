"""Exercise one SOUL learner on successive domains and released WEAK receipts."""

import csv
import json
from pathlib import Path
from time import perf_counter_ns

from soul import SoulLaw


def generated():
    histories = (
        (2, 13, (19, 38, 70), (2, -3, 5)),
        (2, 18, (10, 32, 51, 77, 111), (2, 1, -4, 3, -1)),
        (-1, 35, (8, 21, 39, 60, 83, 101, 119), (-1, 3, -4, 2, 1, 3, -5)),
    )
    soul = SoulLaw(0,128)
    evidence = []
    prior = None
    for i,(m,b,knots,deltas) in enumerate(histories):
        def measured(x):
            return m*x+b+sum(d*max(0,x-knot) for knot,d in zip(knots,deltas,strict=True))

        if i:
            # Recheck the first coordinate of the preceding evidence.
            # Its location is chosen before reading the changed source.
            x = min(soul.samples)
            soul.observe(x,measured(x))
            assert len(soul.samples)==1 and soul.operator is None
            assert soul.prior_knots==prior
        n = len(knots)+1
        started = perf_counter_ns()
        for _ in range(129):
            x = soul.inquire()
            assert x is not None
            soul.observe(x,measured(x))
            if soul.operator is not None and soul.pieces_required == n:
                break
        else:
            raise AssertionError('complete structure never recovered')
        discovery_ns = perf_counter_ns()-started
        found = tuple(soul.operator.hinges)
        assert found == tuple(zip(knots,deltas,strict=True))
        assert len(soul.samples)<129
        withheld = sum(1 for x in range(129) if soul.answer(x) is None)
        assert withheld==129-len(soul.samples)
        assert all(soul.answer(x,piece_limit=n)==measured(x) for x in range(129))
        prior = tuple(k for k,_ in found)
        evidence.append(dict(episode=i+1,generatedObservations=len(soul.samples),
                             inferredRegions=soul.pieces_required,recoveredKnots=list(knots),
                             exactHeldOutputs=withheld,uncertifiedOutputsWithheld=withheld,
                             localDiscoveryNanoseconds=discovery_ns))
    return evidence


def unobserved_kinks():
    soul = SoulLaw(0,64)
    for x in (0,8,16,24,32,40,48,56,64):
        soul.observe(x,x)
    assert soul.operator is not None and soul.pieces_required==1
    # A continuous local hinge combination can leave every observed
    # coordinate unchanged while adding three kink points in a gap.
    def amended(x):
        return x + max(0,x-18) - 2*max(0,x-20) + max(0,x-22)
    assert all(amended(x)==value for x,value in soul.samples.items())
    assert soul.answer(20) is None and amended(20)==22
    return dict(knownCoordinates=len(soul.samples),unverifiedCoordinate=20,untestedWithheld=True)


def weak(passive, held):
    magnitude = 1 << 37
    soul = SoulLaw(-magnitude,magnitude)
    with passive.open() as source:
        for pushes,(x,y) in enumerate(csv.reader(source),1):
            x,y = int(x),int(y)
            soul.observe(x,y)
            if soul.operator is not None and soul.pieces_required==7:
                break
        else:
            raise AssertionError('the shipped WEAK observation stream never supplied a shape certificate')
    verified = 0
    new_coordinates = set()
    new_receipts = 0
    absent = [str(x) for x in (0,1,magnitude) if soul.answer(x) is None]
    with held.open() as source:
        for row in csv.reader(source):
            x,y = map(int,row)
            result = soul.answer(x,piece_limit=7)
            assert result==y
            verified += 1
            if x not in soul.samples:
                new_coordinates.add(x)
                new_receipts += 1
    assert verified==8192 and new_receipts>0
    hinges = soul.operator.hinges
    # The fitted slopes are even under reflection when the reflected slope
    # increments cancel in pairs. A zero value at the origin then pins oddness.
    assert hinges == tuple((-k,-delta) for k,delta in reversed(hinges))
    assert soul.operator(0)==0
    return dict(passivePushes=pushes,observedCoordinates=len(soul.samples),inferredRegions=soul.pieces_required,
                discoveredKnotsQuarterUnits=[str(k) for k,_ in hinges], inferredOddSymmetry=True,
                verifiedNativeHeldFirstContactReceipts=verified,heldReceiptsAtUnseenCoordinates=new_receipts,
                distinctUnseenHeldCoordinates=len(new_coordinates),uncertifiedExampleCoordinates=absent)


if __name__ == '__main__':
    print(json.dumps(dict(generated=generated(),native=weak(Path('passive-native.csv'),Path('held-native.csv')),
                          unobservedKinks=unobserved_kinks()),indent=2))
