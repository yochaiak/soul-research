"""Identify an opaque sensor binding over the existing acquired contact law."""

from dataclasses import dataclass, replace
from fractions import Fraction as Q
from itertools import permutations, product
from math import isqrt

from inquiries import Piece, constant, extend, is_point
from transport import Span, normalized, source_cells


@dataclass(frozen=True)
class Role:
    sign: int
    axes: tuple[int,int]
    delays: tuple[int,int]


@dataclass(frozen=True)
class History:
    scale: Span
    role: Role
    motion: tuple
    transcript: tuple = ()


def merge(histories):
    families = {}
    for item in histories:
        if is_point(item.scale):
            # A boundary can acquire two affine expressions with one exact value.
            ratio = item.scale.low
            frames = tuple(tuple(constant(line(ratio)) for line in pair) for pair in item.motion)
            item = replace(item,motion=frames,
                           transcript=tuple(constant(line(ratio)) for line in item.transcript))
        key = item.role,item.motion,item.transcript
        families.setdefault(key,[]).append(item.scale)
    return tuple(History(span,role,motion,readings) for (role,motion,readings),spans in families.items()
                 for span in normalized(spans))


def support(items):
    parts = {}
    for item in items:
        parts.setdefault(item.role,[]).append(item.scale)
    return {role:normalized(spans) for role,spans in parts.items()}


def visible(item):
    frames = item.motion
    return tuple(frames[max(0,len(frames)-1-delay)][axis]
                 for axis,delay in zip(item.role.axes,item.role.delays,strict=True))


def fit(span, transcript, observed):
    """Exact inverse of an affine sensor transcript on one scale interval."""
    for line,y in zip(transcript,observed,strict=True):
        if not line.slope:
            if line.offset != y:
                return None
            continue
        candidate = Q(y-line.offset,line.slope)
        if candidate <= 0:
            return None
        span = span.intersection(Span(candidate,candidate))
        if span is None:
            return None
    return span


def posterior(items, observed):
    result = []
    for branch in items:
        span = fit(branch.scale,branch.transcript,observed)
        if span is not None:
            result.append(replace(branch,scale=span,transcript=()))
    return merge(result)


def sample_signatures(items):
    signatures = set()
    for item in items:
        span = item.scale
        for ratio in (span.low,span.high,span.low+1 if span.high is None else (span.low+span.high)/2):
            if ratio is not None and ratio>0 and (span.high is None or ratio<=span.high):
                signatures.add(tuple(line(ratio) for line in item.transcript))
    return signatures


def exact_size(items):
    pool = support(items)
    spans = [span for cells in pool.values() for span in cells]
    return len(pool),sum(not is_point(span) for span in spans),len(spans)


def partition(items):
    # Endpoint and interior transcripts are probes of a continuous partition.
    # With discrete support the same procedure visits every possible signature.
    return tuple(exact_size(posterior(items,readings)) for readings in sample_signatures(items))


class Navigator:
    def __init__(self, labels, idle, source, delay_bound, *, sensor_polarity_calibrated):
        if not sensor_polarity_calibrated:
            raise ValueError('unresolved global orientation gauge')
        if len(set(labels)) != 2 or not 0 <= delay_bound <= 2:
            raise ValueError('invalid target affordance')
        self.affordance = tuple(labels)
        self.offsets = tuple(idle)
        first,second,procedure,domain = source
        self.axes = first,second
        self.contact_cells = tuple(source_cells(procedure,domain))
        if not (first == (first[0],-1,0,0) and second == (first[0],0,-1,0,-1)):
            raise ValueError('learned projections do not certify a convex handoff')
        for lo,hi,line in self.contact_cells:
            for x in {lo,hi,min(hi,max(lo,0))}:
                if not min(x,0)<=line(x)<=max(x,0):
                    raise ValueError('learned response exceeds its input hull')
        self.domain = domain
        self.delay_bound = delay_bound
        self.gain = None
        self.history = ()
        self.depth = 0

    def next_frames(self, items, label, depth):
        direction = -1 if label == self.affordance[0] else 1
        entries = []
        for item in items:
            current = item.motion[-1]
            motion = Piece(item.scale,*current)
            for emitted in extend(self.contact_cells,self.axes,(motion,),direction*item.role.sign,
                                  self.gain,depth):
                track = (*item.motion,(emitted.first,emitted.second))[-(self.delay_bound+1):]
                case = History(emitted.scale,item.role,track,item.transcript)
                entries.append(replace(case,transcript=(*case.transcript,*visible(case))))
        return merge(entries)

    def observe(self, label, sensor0, sensor1, energy):
        if label not in self.affordance or energy<=0 or self.depth>=16:
            raise ValueError('invalid ordinary observation')
        gain = isqrt(energy)
        if gain*gain!=energy or (self.gain is not None and self.gain!=gain):
            raise ValueError('target input magnitude is unresolved')
        if self.gain is None:
            self.gain = gain
            # Convex transfer confines both residents and the carrier to [-gain,gain].
            # Rebase only on scales for which the acquired source covers that full raw envelope.
            floor = Q(2*gain,self.domain)
            self.history = tuple(History(Span(floor,None),Role(polarity,axis,lag),
                                         ((constant(0),constant(0)),))
                                 for polarity in (-1,1) for axis in permutations((0,1))
                                 for lag in product(range(self.delay_bound+1),repeat=2))
        advanced = self.next_frames(self.history,label,self.depth)
        observed = sensor0-self.offsets[0],sensor1-self.offsets[1]
        self.history = posterior(advanced,observed)
        self.depth += 1
        if not self.history:
            raise ValueError('ordinary telemetry is inconsistent with the scoped family')

    def binding(self):
        available = support(self.history)
        if len(available)!=1:
            return None
        role,span = next(iter(available.items()))
        if len(span)!=1 or not is_point(span[0]):
            return None
        return role,span[0].low

    def route(self, budget=3):
        if self.gain is None:
            return (self.affordance[0],),dict(wordsInspected=0,bootstrap='first advertised opaque label')
        start = exact_size(self.history)
        domain = support(self.history)
        words = 0
        for steps in range(1,min(16-self.depth,budget)+1):
            allowed = []
            for route in product(self.affordance,repeat=steps):
                pieces = self.history
                for at,symbol in enumerate(route,self.depth):
                    pieces = self.next_frames(pieces,symbol,at)
                words += 1
                if support(pieces) != domain:
                    continue
                sizes = partition(pieces)
                if min(sizes)<start:
                    small = min(sizes)
                    large = max(sizes)
                    allowed.append((small,large,len(sizes),route))
            if allowed:
                small,large,observations,chosen = min(allowed,key=lambda q:(q[0],q[1],-q[2]))
                return chosen,dict(wordsInspected=words,signatureWitnesses=observations,
                                   leastWitnessSupport=small,largestWitnessSupport=large,
                                   completeSignatureSet=start[1]==0)
        return None,dict(wordsInspected=words,reason='no informative witnessed signature')

    def status(self):
        return exact_size(self.history)

    def domains(self):
        return tuple(dict(commandSign=role.sign, axes=role.axes, lags=role.delays,
                          scaleSpans=tuple((str(s.low), str(s.high) if s.high is not None else None)
                                           for s in spans))
                     for role,spans in support(self.history).items())
