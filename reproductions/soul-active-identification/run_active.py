"""Learn scale with exact active inquiries and grade the frozen native motion."""

import argparse
from fractions import Fraction as Q
from hashlib import file_digest
import json
from itertools import product
from math import ceil, floor
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent


def direct_signature(learner, source, ratio, word):
    """Check a proposed inquiry by pointwise evaluation of the acquired law."""
    from projected import project
    first,second,law,bound = source
    a,b = learner.state
    depth = len(learner.prefix)
    observed = []
    for index,symbol in enumerate(word,depth):
        command = Q(symbol*learner.gain*learner.orientation,first[0])
        state = command,a,b,index
        x = project(first,state)/ratio
        if abs(x)>bound:
            return None
        da = ratio*law(x)
        y = project(second,(*state,da))/ratio
        if abs(y)>bound:
            return None
        db = ratio*law(y)
        observed.extend((da,db))
        a += da
        b += db
    return tuple(observed)


def certify_inquiry(learner, source, word, evidence):
    from inquiries import is_point, representative, signature

    if learner.gain is None:
        return dict(kind='first measured input unit')
    if all(is_point(s) for s in learner.support):
        from collections import Counter
        hypotheses = [candidate.low for candidate in learner.support]
        proposed = Counter(direct_signature(learner,source,x,word) for x in hypotheses)
        assert None not in proposed
        assert len(proposed)==evidence['distinctSignatures']
        assert max(proposed.values())==evidence['worstRemaining']
        minimal = 0
        if max(proposed.values())==1:
            for k in range(1,len(word)):
                for previous in product((-1,1),repeat=k):
                    observed = {direct_signature(learner,source,x,previous) for x in hypotheses}
                    assert None in observed or len(observed)<len(hypotheses)
                    minimal += 1
        return dict(kind='finite exact partition',shorterWordsChecked=minimal)
    pieces = learner.describe(word)
    varying = next((piece for piece in pieces if not is_point(piece.scale) and
                    any(line.slope for line in piece.receipts)),None)
    if varying is not None:
        low,high = varying.scale.low,varying.scale.high
        ratios = (low+1,low+2) if high is None else (low+(high-low)/3,low+2*(high-low)/3)
        if high is not None:
            for bits in range(63):
                denominator = 1 << bits
                first = floor(low*denominator)+1
                last = ceil(high*denominator)-1
                if first < last:
                    ratios = Q(first,denominator),Q(last,denominator)
                    break
        outcomes = tuple(direct_signature(learner,source,r,word) for r in ratios)
        assert outcomes == tuple(signature(varying,r) for r in ratios)
    else:
        witnesses = {signature(p,representative(p.scale)):representative(p.scale) for p in pieces}
        outcomes = tuple(witnesses)[:2]
        ratios = tuple(witnesses[outcome] for outcome in outcomes)
        assert outcomes == tuple(direct_signature(learner,source,r,word) for r in ratios)
    assert len(outcomes)==2 and None not in outcomes and outcomes[0]!=outcomes[1]
    return dict(kind='continuum separation witness',witnessScales=list(map(str,ratios)))


def acquire_target(observer, source):
    from inquiries import ActiveScope, encoded

    learner = ActiveScope(source)
    receipts, decisions = [], []
    planning_ns = observation_ns = 0
    with subprocess.Popen([observer],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as device:
        while True:
            started = perf_counter_ns()
            route, evidence = learner.inquire()
            planning_ns += perf_counter_ns()-started
            if route is None:
                authorized = learner.calibration()
                break
            certificate = certify_inquiry(learner,source,route,evidence)
            support_before = encoded(learner.support)
            polled = route[0]
            start = perf_counter_ns()
            device.stdin.write(str(polled)+'\n')
            device.stdin.flush()
            row = tuple(map(int,device.stdout.readline().split(',')))
            observation_ns += perf_counter_ns()-start
            assert row[0]==polled
            learner.observe(row)
            receipts.append(row)
            decisions.append(dict(scaleBefore=support_before,plannedRoute=route,issued=polled,
                                  scaleAfter=encoded(learner.support),certificate=certificate,**evidence))
        device.stdin.close()
        assert device.wait(timeout=5)==0
    return authorized,receipts,decisions,planning_ns,observation_ns


def indistinguishable(source, drive):
    """A certified same-transcript pair across every legal future history."""
    from inquiries import ActiveScope
    from transport import Span

    unresolved = ActiveScope(source)
    unresolved.gain = drive
    unresolved.orientation = 1
    lower, upper, center = next((a,b,line) for a,b,line in unresolved.cells if a<0<b)
    # Within that cell, both contacts are convex transfers. Resident and carrier
    # stay in the drive hull, so any future raw slip is at most twice the gain.
    assert center.offset==0 and 0<=center.slope<=1
    first,second = unresolved.axes
    assert first==(first[0],-1,0,0) and second==(second[0],0,-1,0,-1)
    cutoff = max(Q(2*drive)/(-lower),Q(2*drive)/upper)
    left,right = cutoff+1,cutoff+2
    unresolved.support = Span(left,left),Span(right,right)
    ambiguous, evidence = unresolved.inquire()
    assert ambiguous is None
    try:
        unresolved.calibration()
    except ValueError as e:
        assert 'unresolved' in str(e)
    else:
        raise AssertionError('an observationally equivalent scale escaped refusal')
    return dict(scalePair=[str(left),str(right)],reachableSlipBound=2*drive,
                centralBranchCutoff=str(cutoff),equivalentAtAllLegalHorizons=True,
                outputWithheld=True,**evidence)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--research',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True)
    args = parser.parse_args()
    research = args.research.resolve(strict=True)
    sys.path[:0] = [str(research/name) for name in
                   ('soul-scope-transport','soul-lattice-execution',
                    'soul-composed-contacts','soul-dynamic-hinges')]
    from replay import binary, compile_chain, portable_source
    from verify_chain import DOMAIN, grade_domain, learn, rows

    with tempfile.TemporaryDirectory(dir=HERE,prefix='active-') as temp:
        work = Path(temp)
        native = portable_source(args.archive,work)
        source_oracle = binary(native,research/'soul-composed-contacts/trace.rs',work/'context')
        source_data = work/'context.csv'
        with source_data.open('w') as stream:
            subprocess.run([source_oracle,'290218785','512'],stdout=stream,check=True)
        first,second,procedure,acquisition = learn(rows(source_data))
        grade_domain(first,second,procedure)
        source = first,second,procedure,DOMAIN

        observer = binary(native,HERE/'scope_live.rs',work/'scope-live')
        calibrated,receipts,decisions,planning_ns,observation_ns = acquire_target(observer,source)
        blocked = indistinguishable(source,calibrated.drive)
        axes,bound = compile_chain(work,source,calibrated,receipts,research)
        verifier = binary(native,work/'verify_native.rs',work/'verify-native')
        verification = json.loads(subprocess.check_output([verifier],text=True))
        with args.archive.open('rb') as archive:
            digest = file_digest(archive,'sha256').hexdigest()
        print(json.dumps(dict(nativeSourceSha256=digest,source=acquisition,
            target=dict(commands=len(receipts),contactObservations=2*len(receipts),
                        scopeScaleRatio=str(calibrated.scale),drive=calibrated.drive,
                        orientation=calibrated.orientation,issued=calibrated.prefix,decisions=decisions,
                        targetAxes=axes,certifiedLatticeSlipBound=int(bound),
                        planningLocalNs=planning_ns,publisherReceiptLocalNs=observation_ns),
            impossibleIdentification=blocked,verified=verification),indent=2))


if __name__ == '__main__':
    main()
