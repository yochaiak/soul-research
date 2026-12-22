"""Derive legal probes for flag boundaries newly reachable after unit transport."""

from bisect import bisect_right
from subprocess import check_output

from projected import project
from transport import transported_procedure


def motion(state, symbol, axes, procedure):
    a,b,index = state
    raw = (symbol,a,b,index)
    x = project(axes[0],raw)
    u = procedure(x//4)
    assert x%4==0 and u.denominator==1
    y = project(axes[1],raw+(int(u),))
    v = procedure(y//4)
    assert y%4==0 and v.denominator==1
    return (a+int(u),b+int(v),index+1),(x,y)


def select_probes(axes, procedure, unknown):
    """Search target prefixes with the frozen acquired motion, without target reads."""
    calls = 0
    domain = {(0,0,0): ''}
    proposals = {}
    for _ in range(16):
        future = {}
        for state,prefix in domain.items():
            for symbol,letter in ((-1,'-'),(1,'+')):
                next_state,coordinates = motion(state,symbol,axes,procedure)
                calls += 1
                path = prefix+letter
                on_boundary = set(coordinates).intersection(unknown)
                if len(on_boundary)==1:
                    proposals.setdefault(next(iter(on_boundary)),(path,coordinates))
                if len(proposals)==len(unknown):
                    return proposals,calls
                future.setdefault(next_state,path)
        domain = future
    return proposals,calls


def resolve_flags(target, source, calibration, axes):
    cuts = tuple(calibration.scale*k for k in source.cuts)
    unknown = {k for old,k,left,right in zip(source.cuts,cuts,source.event_flags,source.event_flags[1:])
               if left!=right and (old/4).denominator!=1 and (k/4).denominator==1}
    if not unknown:
        return {},[],0
    law = transported_procedure(source.contact,calibration.scale)
    probes,planning_calls = select_probes(axes,law,unknown)
    if set(probes)!=unknown:
        raise ValueError('a newly reachable event boundary has no qualified inquiry')
    labels, evidence = {}, []
    for coordinate,(path,inputs) in sorted(probes.items()):
        events = list(map(int,check_output([target,path],text=True).splitlines()))
        assert len(events)==len(path)
        known = sum(source.event_flags[bisect_right(cuts,x)] for x in inputs if x!=coordinate)
        observed, remainder = divmod(events[-1]-known,inputs.count(coordinate))
        if remainder or observed not in (0,1):
            raise ValueError('current event receipts do not support an exact boundary bit')
        labels[coordinate] = observed
        evidence.append(dict(coordinate=int(coordinate),selectedPrefix=path,
                             readoutPushes=len(events),rawLedgerEventIncrement=events[-1],boundaryFlag=observed))
    return labels,evidence,planning_calls
