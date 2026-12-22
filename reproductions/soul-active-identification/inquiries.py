"""Use one acquired two-contact program to select an informative command."""

from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import product
from math import isqrt

from projected import project
from soul import Line
from transport import (
    Calibration, Span, left_constraint, matching_scales, normalized,
    sign_preserving, source_cells,
)


def add(a, b):
    return Line(a.slope+b.slope, a.offset+b.offset)


def combine(weights, signals):
    return Line(sum(w*x.slope for w,x in zip(weights,signals,strict=True)),
                sum(w*x.offset for w,x in zip(weights,signals,strict=True)))


def constant(x):
    return Line(Q(0), Q(x))


def intersect(spans, support):
    return normalized(overlap for a in spans for b in support
                      if (overlap := a.intersection(b)) is not None)


def transfer(cells, current, slip):
    """Partition a parameter interval by the actual learned contact cells."""
    for lo, hi, law in cells:
        # lo*ratio <= slip(ratio) <= hi*ratio.
        lower = left_constraint(lo-slip.slope, slip.offset)
        upper = left_constraint(slip.slope-hi, -slip.offset)
        if lower is None or upper is None:
            continue
        part = current.intersection(lower)
        if part is not None:
            part = part.intersection(upper)
        if part is not None:
            yield part, Line(law.slope*slip.slope+law.offset, law.slope*slip.offset)


@dataclass(frozen=True)
class Piece:
    scale: Span
    first: Line
    second: Line
    receipts: tuple[Line, ...] = ()


def extend(cells, axes, pieces, command, gain, depth):
    """Execute a hypothetical signed command with the acquired projections."""
    found = {}
    first,second = axes
    pulse = constant(Q(command*gain,first[0]))
    time = constant(depth)
    for branch in pieces:
        state = (pulse,branch.first,branch.second,time)
        first_slip = combine(first,state)
        for sub, a in transfer(cells,branch.scale,first_slip):
            second_slip = combine(second,(*state,a))
            for part, b in transfer(cells,sub,second_slip):
                entry = Piece(part,add(branch.first,a),add(branch.second,b),(*branch.receipts,a,b))
                found[entry] = None
    return tuple(found)


def is_point(span):
    return span.low==span.high


def signature(piece, ratio):
    return tuple(coefficient(ratio) for coefficient in piece.receipts)


def representative(span):
    if span.low > 0:
        return span.low
    return span.high/2 if span.high is not None else Q(1)


def separating(pieces, supported):
    """Exact finite posterior sizes, or evidentiary variation on a continuum."""
    if all(is_point(span) for span in supported):
        responses = {}
        for piece in pieces:
            ratio = piece.scale.low
            value = signature(piece,ratio)
            assert responses.setdefault(ratio,value)==value
        groups = {}
        for value in responses.values():
            groups[value] = groups.get(value,0)+1
        return len(groups)>1,max(groups.values()),len(groups)
    if any(not is_point(piece.scale) and any(l.slope for l in piece.receipts) for piece in pieces):
        return True,None,None
    distinct = {signature(piece,representative(piece.scale)) for piece in pieces}
    return len(distinct)>1,None,len(distinct)


class ActiveScope:
    """A single SOUL state with frozen source geometry and an exact scale support."""

    def __init__(self, source):
        first, second, procedure, bound = source
        if not (first[0]==second[0] and first[0]>0):
            raise ValueError('source command relation is unavailable')
        self.axes = first,second
        self.cells = tuple(source_cells(procedure,bound))
        if not sign_preserving(self.cells):
            raise ValueError('source transfer cannot orient the target alphabet')
        self.support = (Span(Q(0),None),)
        self.state = (0,0)
        self.gain = self.orientation = None
        self.prefix = []
        self.history = []

    def observe(self, row):
        symbol,a,b,depth,da,db,energy = row
        if (symbol not in (-1,1) or depth != len(self.prefix) or (a,b) != self.state
                or energy <= 0 or depth >= 16):
            raise ValueError('invalid native receipt')
        gain = isqrt(energy)
        if gain*gain != energy or (self.gain is not None and self.gain != gain):
            raise ValueError('the command magnitude has no exact binding')
        if self.gain is None:
            if not da:
                raise ValueError('the signed command orientation is unobserved')
            self.gain = gain
            self.orientation = symbol*(1 if da>0 else -1)
        first,second = self.axes
        command = Q(symbol*self.orientation*self.gain,first[0])
        vector = (command,a,b,depth)
        for slip,transfer in (
            (project(first,vector),da),
            (project(second,(*vector,da)),db),
        ):
            self.support = intersect(self.support,matching_scales(self.cells,slip,transfer))
        if not self.support:
            raise ValueError('no scaled procedure satisfies the observed motions')
        self.state = a+da,b+db
        self.prefix.append(symbol)
        self.history.append(encoded(self.support))

    def calibration(self):
        if len(self.support)!=1 or not is_point(self.support[0]):
            raise ValueError('unresolved target scale lacks execution authority')
        return Calibration(self.gain,self.orientation,self.support[0].low,
                           tuple(self.history),tuple(self.prefix))

    def describe(self, commands):
        raw_first, raw_second = self.state
        nodes = tuple(Piece(span,constant(raw_first),constant(raw_second)) for span in self.support)
        for depth,symbol in enumerate(commands,len(self.prefix)):
            nodes = extend(self.cells,self.axes,nodes,symbol,self.gain*self.orientation,depth)
            if normalized(piece.scale for piece in nodes) != self.support:
                return None
        return nodes

    def inquire(self, *, budget=4):
        """Return the next chosen prefix and its exact partition evidence."""
        if self.gain is None:
            return (-1,), dict(bootstrap='read gain and polarity from one ordinary command',
                                wordsInspected=0, safeWords=0)
        if len(self.support)==1 and is_point(self.support[0]):
            return None, dict(status='bound')
        finite = all(is_point(span) for span in self.support)
        evaluated = safe = 0
        best = None
        for depth in range(1,min(budget,16-len(self.prefix))+1):
            for word in product((-1,1),repeat=depth):
                evaluated += 1
                pieces = self.describe(word)
                if pieces is None:
                    continue
                safe += 1
                changed, worst, groups = separating(pieces,self.support)
                if not changed:
                    continue
                proof = dict(predictedPieces=len(pieces),worstRemaining=worst,distinctSignatures=groups)
                if not finite or worst==1:
                    return word,dict(proof,wordsInspected=evaluated,safeWords=safe)
                if best is None or worst<best[1]['worstRemaining']:
                    best = word,proof
        if best:
            return best[0],dict(best[1],wordsInspected=evaluated,safeWords=safe)
        return None,dict(status='unresolved within legal search',wordsInspected=evaluated,safeWords=safe)


def encoded(spans):
    return tuple((str(span.low),str(span.high) if span.high is not None else None) for span in spans)
