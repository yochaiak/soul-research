"""Resolve a positive unit ratio from ordinary projected contact receipts."""

from dataclasses import dataclass
from fractions import Fraction as Q
from math import isqrt

from soul import Line, Procedure
from projected import project


@dataclass(frozen=True)
class Span:
    low: Q
    high: Q | None

    def intersection(self, other):
        low = max(self.low, other.low)
        upper = [end for end in (self.high, other.high) if end is not None]
        high = min(upper) if upper else None
        return Span(low, high) if high is None or 0 < high >= low else None


def normalized(spans):
    """Unite overlapping intervals on the positive scale axis."""
    output = []
    for span in sorted(spans, key=lambda bound: bound.low):
        if output and (output[-1].high is None or output[-1].high >= span.low):
            last = output.pop()
            high = None if last.high is None or span.high is None else max(last.high, span.high)
            output.append(Span(last.low, high))
        else:
            output.append(span)
    return tuple(output)


def source_cells(procedure, bound):
    """Obtain learned affine forms on the certified source domain."""
    left, line = Q(-bound), procedure.base
    for knot, jump in procedure.hinges:
        assert left < knot < bound
        yield left, knot, line
        left = knot
        line = Line(line.slope+jump, line.offset-jump*knot)
    yield left, Q(bound), line


def left_constraint(left, slip):
    # left*ratio <= slip, with ratio > 0.
    if left < 0:
        return Span(max(Q(0), slip/left), None)
    if left == 0:
        return Span(Q(0), None) if slip >= 0 else None
    return Span(Q(0), slip/left) if slip > 0 else None


def matching_scales(cells, slip, transfer):
    x, y = Q(slip), Q(transfer)
    intervals = []
    for lo, hi, line in cells:
        start = left_constraint(lo, x)
        finish = left_constraint(-hi, -x)
        if start is None or finish is None:
            continue
        cell = start.intersection(finish)
        if cell is None:
            continue
        residual = y - line.slope*x
        if line.offset:
            ratio = residual/line.offset
            if ratio <= 0:
                continue
            cell = cell.intersection(Span(ratio,ratio))
            if cell is not None:
                intervals.append(cell)
        elif residual == 0:
            intervals.append(cell)
    return normalized(intervals)


def sign_preserving(cells):
    """Certify positive transfer for positive slip and the signed mirror."""
    for low, high, line in cells:
        for x in (low, high):
            y = line(x)
            if x < 0 and y >= 0 or x > 0 and y <= 0 or x == 0 and y:
                return False
        if low < 0 < high and line(0):
            return False
    return True


@dataclass(frozen=True)
class Calibration:
    drive: int
    orientation: int
    scale: Q
    history: tuple
    prefix: tuple[int, ...]


def calibrate(rows, first, second, procedure, source_bound):
    """Find scale by set intersection. Consume no observations after uniqueness."""
    cells = tuple(source_cells(procedure, source_bound))
    if not sign_preserving(cells) or not (first[0] == second[0] and first[0] > 0):
        raise ValueError('acquired source does not qualify')
    candidates = (Span(Q(0), None),)
    history, prefix = [], []
    magnitude = orientation = None
    previous = (0, 0)
    for command,a,b,index,push_a,push_b,supply in rows:
        if (command not in (-1,1) or index != len(prefix) or supply <= 0 or
                (a,b) != previous):
            raise ValueError('invalid target receipt')
        amplitude = isqrt(supply)
        if amplitude*amplitude != supply or (magnitude is not None and magnitude != amplitude):
            raise ValueError('drive amplitude not certified')
        if magnitude is None:
            magnitude = amplitude
            if not push_a:
                raise ValueError('target orientation not identifiable')
            orientation = command*(1 if push_a > 0 else -1)
        raw = Q(orientation*command*magnitude, first[0])
        signals = (raw,a,b,index)
        for slip,transfer in (
            (project(first,signals),push_a), (project(second,(*signals,push_a)),push_b),
        ):
            support = matching_scales(cells,slip,transfer)
            candidates = normalized(overlap for previous in candidates for interval in support
                                    if (overlap := previous.intersection(interval)) is not None)
            if not candidates:
                raise ValueError('no scale supports target receipts')
        prefix.append(command)
        previous = (a+push_a,b+push_b)
        history.append(tuple((str(s.low),str(s.high) if s.high is not None else None) for s in candidates))
        if len(candidates)==1 and candidates[0].low==candidates[0].high:
            return Calibration(magnitude, orientation, candidates[0].low, tuple(history), tuple(prefix))
    raise ValueError('target scale still ambiguous')


def transported_procedure(procedure, ratio, *, grid=4):
    """Compile the exact output against target quarter-grid input."""
    return Procedure(Line(grid*procedure.base.slope,ratio*procedure.base.offset),
                     tuple((ratio*knot/grid,grid*jump) for knot,jump in procedure.hinges))
