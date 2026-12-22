"""Discover an extensible exact affine-hinge vocabulary from scalar experience."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

Q = Fraction


@dataclass(frozen=True)
class Line:
    slope: Q
    offset: Q

    @classmethod
    def through(cls, left, right):
        slope = (right[1] - left[1]) / (right[0] - left[0])
        return cls(slope, left[1] - slope * left[0])

    def __call__(self, x):
        return self.slope * x + self.offset


@dataclass(frozen=True)
class Procedure:
    base: Line
    hinges: tuple[tuple[Q, Q], ...]

    def __call__(self, x):
        return self.base(x) + sum(delta * max(0, x - knot) for knot, delta in self.hinges)


def forced_intervals(points):
    """Maximal disjoint open intervals that each require a change in slope."""
    lines = [Line.through(left, right) for left, right in pairwise(points)]
    brackets = []
    end = None
    for i, (left, right) in enumerate(pairwise(lines)):
        low, high = points[i][0], points[i+2][0]
        if left.slope != right.slope and (end is None or end <= low):
            brackets.append((low, high))
            end = high
    return brackets, lines


def compile_procedure(points, lines, needed):
    # Four anchors leave two middle anchors outside the neighboring kink
    # brackets. Those middle anchors fix the line when the cap is saturated.
    runs = []
    for i, line in enumerate(lines):
        if runs and runs[-1][0] == line:
            runs[-1] = line, runs[-1][1], i+1
        else:
            runs.append((line, i, i+1))
    cores = [run for run in runs if run[2]-run[1] >= 3]
    if len(cores) != needed:
        return None
    hinges = []
    for (left, _, end), (right, start, _) in pairwise(cores):
        # A noncollinear observation in this bracket forces one kink.
        # Consecutive brackets leave both middle anchors between them.
        chord = Line.through(points[end-1], points[start+1])
        if all(chord(x) == y for x,y in (points[end], points[start])):
            return None
        delta = right.slope - left.slope
        if not delta:
            return None
        knot = (left.offset - right.offset) / delta
        if not points[end][0] <= knot <= points[start][0]:
            return None
        hinges.append((knot, delta))
    procedure = Procedure(cores[0][0], tuple(hinges))
    return procedure if all(procedure(x) == y for x,y in points) else None


class SoulLaw:
    """Current-epoch evidence and the vocabulary it supports."""

    def __init__(self, low, high):
        if type(low) is not int or type(high) is not int or low >= high:
            raise ValueError('integer domain requires two ordered bounds')
        self.low, self.high = low, high
        self.samples = {}
        self.prior_knots = ()
        self.brackets = ()
        self.operator = None

    def observe(self, x, y):
        if type(x) is not int or not self.low <= x <= self.high:
            raise ValueError('observation outside domain')
        y = Q(y)
        if x in self.samples and self.samples[x] != y:
            # A different value at an observed point changes the scope.
            self.revise()
        self.samples[x] = y
        points = sorted((Q(x), y) for x,y in self.samples.items())
        self.brackets, lines = forced_intervals(points)
        self.operator = compile_procedure(points, lines, self.pieces_required)

    @property
    def pieces_required(self):
        return 1 + len(self.brackets)

    def revise(self):
        if self.operator:
            self.prior_knots = tuple(k for k,_ in self.operator.hinges)
        self.samples.clear()
        self.brackets = ()
        self.operator = None

    def inquire(self):
        """Find an unevaluated integer with scope or structural information."""
        scope = [self.low, self.high]
        for knot in self.prior_knots:
            below = knot.numerator // knot.denominator
            scope.extend((below-1, below, below+1, below+2))
        for x in scope:
            if self.low <= x <= self.high and x not in self.samples:
                return x
        gaps = [(b-a, a, b) for a,b in pairwise(sorted(self.samples)) if b-a > 1]
        if not gaps:
            return None
        # Explore the widest uncertain gap, breaking equal lengths in favor
        # of a span with an already observed slope change.
        _, a, b = max(gaps, key=lambda gap: (gap[0], any(
            lo < gap[2] and gap[1] < hi for lo,hi in self.brackets)))
        return (a+b)//2

    def answer(self, x, *, piece_limit=None):
        if type(x) is not int or not self.low <= x <= self.high:
            raise ValueError('query outside domain')
        if x in self.samples:
            return self.samples[x]
        # A law that is merely consistent with samples can hide arbitrary
        # additional hinges. Only an independently valid bound can authorize
        # an unsampled answer.
        if (self.operator is not None and len(self.samples) >= 3 and
                type(piece_limit) is int and piece_limit == self.pieces_required):
            return self.operator(x)
        return None
