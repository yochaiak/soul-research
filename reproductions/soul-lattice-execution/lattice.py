"""Lower a certified rational piecewise-affine law onto an integer lattice."""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor, gcd, lcm


MIN = -(1 << 63)
MAX = (1 << 63) - 1
WORD = 1 << 64

EMPTY = 0
OVERFLOW = 1
SINGLE = 2


@dataclass(frozen=True)
class Cell:
    start: int
    first: int = 0
    value: int = 0
    step: int = 0
    period: int = 0
    reciprocal: int = EMPTY


@dataclass(frozen=True)
class Operator:
    low: int
    high: int
    input_shift: int
    scope: int
    cells: tuple[Cell, ...]


def safe_interval(slope, offset, low, high):
    """Clip to coordinates with a mathematical output in the i64 range."""
    if slope == 0:
        if MIN <= offset <= MAX:
            return low, high
        return None
    y_min, y_max = (MIN, MAX) if slope > 0 else (MAX, MIN)
    a = max(low, ceil((y_min - offset) / slope))
    b = min(high, floor((y_max - offset) / slope))
    return (a, b) if a <= b else None


def output_residue(slope, offset):
    """Integral outputs occupy one residue class, or the empty set."""
    denominator = lcm(slope.denominator, offset.denominator)
    a, b = int(slope * denominator), int(offset * denominator)
    shared = gcd(a, denominator)
    if b % shared:
        return None
    period = denominator // shared
    residue = 0 if period == 1 else (-b // shared) * pow(a // shared, -1, period) % period
    return period, residue


def integral_cell(slope, offset, low, high):
    residue = output_residue(slope, offset)
    if residue is None:
        return [Cell(low)]
    period, remainder = residue
    first = low + (remainder - low) % period
    if first > high:
        return [Cell(low)]
    value = slope * first + offset
    assert value.denominator == 1 and MIN <= value <= MAX
    singleton = Cell(low, first, int(value), reciprocal=SINGLE)
    second = first + period
    if second > high:
        return [singleton]
    step = slope * period
    assert step.denominator == 1
    if not MIN <= step <= MAX:
        # Three such outputs would exceed the whole output word.
        assert second + period > high and MIN <= value+step <= MAX
        return [singleton, Cell(second, second, int(value+step), reciprocal=SINGLE)]
    assert 0 < period < WORD
    reciprocal = 0 if not period & (period - 1) else WORD // period
    assert 0 <= reciprocal < WORD
    return [Cell(low, first, int(value), int(step), period, reciprocal)]


def lower_cell(slope, offset, low, high):
    interval = safe_interval(slope, offset, low, high)
    if interval is None:
        return [Cell(low, reciprocal=OVERFLOW)]
    first, last = interval
    cells = []
    if low < first:
        cells.append(Cell(low, reciprocal=OVERFLOW))
    cells.extend(integral_cell(slope, offset, first, last))
    if last < high:
        cells.append(Cell(last+1, reciprocal=OVERFLOW))
    return cells


def compile_operator(soul, *, piece_limit, input_shift, scope):
    """Scope is authorized by the caller's independently established law cap."""
    hinge = soul.operator
    if (
        hinge is None or type(piece_limit) is not int or piece_limit != soul.pieces_required
        or len(soul.samples) < 3 or type(scope) is not int or not 0 < scope < WORD
        or type(input_shift) is not int or not 0 <= input_shift < 64
        or not MIN <= soul.low << input_shift <= soul.high << input_shift <= MAX
    ):
        raise ValueError('model or input scope lacks the required certificate')
    slope, offset = Fraction(hinge.base.slope), Fraction(hinge.base.offset)
    boundaries = {soul.low, soul.high+1}
    for knot, _ in hinge.hinges:
        if soul.low < ceil(knot) <= soul.high:
            boundaries.add(ceil(knot))
    boundaries = sorted(boundaries)
    active = iter(hinge.hinges)
    upcoming = next(active, None)
    cells = []
    for start, stop in zip(boundaries, boundaries[1:]):
        while upcoming is not None and upcoming[0] <= start:
            knot, delta = upcoming
            slope += delta
            offset -= delta * knot
            upcoming = next(active, None)
        cells.extend(lower_cell(slope, offset, start, stop-1))
    assert cells[0].start == soul.low
    assert all(a.start < b.start for a,b in zip(cells, cells[1:]))
    return Operator(soul.low, soul.high, input_shift, scope, tuple(cells))
