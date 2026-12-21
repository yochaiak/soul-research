"""Grade an aggregate-only document frequency case with exact integral flow."""

from collections import deque
import json
from pathlib import Path


def bounded_witness(rows, cols, caps, lower=None, upper=None):
    """Construct one feasible matrix using only margins and integral bounds."""
    first_col = len(rows)
    source = len(rows) + len(cols)
    sink = source + 1
    supply, demand = list(rows), list(cols)
    residual = [[0] * (sink + 1) for _ in range(sink + 1)]
    base = []
    for i in range(len(rows)):
        base.append([])
        for j, cap in enumerate(caps):
            lo = lower[2] if lower and (i, j) == lower[:2] else 0
            hi = upper[2] if upper and (i, j) == upper[:2] else cap
            if not 0 <= lo <= hi <= cap:
                return None
            supply[i] -= lo
            demand[j] -= lo
            base[i].append(lo)
            residual[i][first_col + j] = hi - lo
    if min((*supply, *demand)) < 0 or sum(supply) != sum(demand):
        return None
    for i, count in enumerate(supply):
        residual[source][i] = count
    for j, count in enumerate(demand):
        residual[first_col + j][sink] = count

    remaining = sum(supply)
    while remaining:
        previous = {source: source}
        queue = deque([source])
        while queue and sink not in previous:
            u = queue.popleft()
            for v, capacity in enumerate(residual[u]):
                if capacity and v not in previous:
                    previous[v] = u
                    queue.append(v)
        if sink not in previous:
            return None
        path = []
        v = sink
        while v != source:
            u = previous[v]
            path.append((u, v))
            v = u
        amount = min(residual[u][v] for u, v in path)
        for u, v in path:
            residual[u][v] -= amount
            residual[v][u] += amount
        remaining -= amount

    return [[value + residual[first_col + j][i] for j, value in enumerate(row)]
            for i, row in enumerate(base)]


def alternate_cycle(held, caps, target_row, target_col):
    """Find a concrete alternative preserving all disclosed totals."""
    for i in range(len(held)):
        if i == target_row:
            continue
        for j in range(len(caps)):
            if j == target_col:
                continue
            for step in (-1, 1):
                updates = ((target_row, target_col, step), (i, j, step),
                           (i, target_col, -step), (target_row, j, -step))
                if all(0 <= held[r][c] + delta <= caps[c] for r, c, delta in updates):
                    alternative = [row.copy() for row in held]
                    for r, c, delta in updates:
                        alternative[r][c] += delta
                    return alternative
    return None


def verify_binary_realization(matrix, rows, cols, histogram):
    """Construct and recount anonymous document masks for every degree bucket."""
    caps = histogram[1:]
    if [sum(row) for row in matrix] != rows:
        raise AssertionError('matrix violates phrase totals')
    if list(map(sum, zip(*matrix, strict=True))) != cols:
        raise AssertionError('matrix violates degree totals')
    for j, count in enumerate(caps):
        masks = [0] * count
        offset = 0
        for i, row in enumerate(matrix):
            size = row[j]
            if not 0 <= size <= count:
                raise AssertionError('matrix violates binary membership bounds')
            bit = 1 << i
            for k in range(offset, offset + size):
                position = k % count
                if masks[position] & bit:
                    raise AssertionError('a phrase occurs twice on the same document')
                masks[position] |= bit
            offset += size
        if any(mask.bit_count() != j + 1 for mask in masks):
            raise AssertionError('incorrect degree in constructed documents')
        for i, row in enumerate(matrix):
            if sum(bool(mask & (1 << i)) for mask in masks) != row[j]:
                raise AssertionError('constructed documents do not reproduce the matrix')


def check():
    fixture = json.loads(Path(__file__).with_name('aggregates.json').read_text(encoding='utf-8'))
    population = fixture['document_count']
    histogram = fixture['match_histogram']
    rows = fixture['phrase_totals']
    held = fixture['held_matrix']
    caps = histogram[1:]
    if (set(fixture) != {'document_count', 'match_histogram', 'phrase_totals', 'held_matrix'}
            or len(rows) != len(caps) or len(held) != len(rows)
            or any(len(row) != len(caps) for row in held)
            or not all(type(n) is int and n >= 0
                       for n in (population, *histogram, *rows, *(value for row in held for value in row)))
            or sum(histogram) != population):
        raise ValueError('invalid anonymized aggregate fixture')
    cols = [degree * count for degree, count in enumerate(caps, 1)]
    verify_binary_realization(held, rows, cols, histogram)

    synthetic = bounded_witness(rows, cols, caps)
    if synthetic is None:
        raise AssertionError('disclosed margins have no feasible witness')
    verify_binary_realization(synthetic, rows, cols, histogram)

    fixed, flexible = [], []
    for i, row in enumerate(synthetic):
        for j, value in enumerate(row):
            larger = bounded_witness(rows, cols, caps, lower=(i, j, value + 1))
            smaller = bounded_witness(rows, cols, caps, upper=(i, j, value - 1))
            if larger is not None and larger[i][j] <= value:
                raise AssertionError('attempt at larger cell did not change the cell')
            if smaller is not None and smaller[i][j] >= value:
                raise AssertionError('attempt at smaller cell did not change the cell')
            if larger is None and smaller is None:
                if value != held[i][j]:
                    raise AssertionError('fixed count disagrees with the held table')
                fixed.append((i, j))
                continue
            alternative = alternate_cycle(held, caps, i, j)
            if alternative is None or alternative[i][j] == held[i][j]:
                raise AssertionError('missing independent alternating-cycle witness')
            verify_binary_realization(alternative, rows, cols, histogram)
            flexible.append((i, j))

    saturated = [(i, j) for j, count in enumerate(caps)
                 if cols[j] == len(rows) * count for i in range(len(rows))]
    if (fixed != sorted(saturated) or len(fixed) != 4 or len(flexible) != 12
            or bounded_witness([rows[0] + 1, *rows[1:]], cols, caps) is not None):
        raise AssertionError('held control outcome changed')
    cells = len(rows) * len(caps)
    print(f'{population:,} documents and {cells} held phrase-by-degree cells')
    print(f'{len(fixed)}/{cells} fixed from margins and bounds')
    print(f'{len(flexible)}/{cells} flexible with explicit alternate binary memberships')
    print('0 additional exact cells beyond the saturated all-phrases bucket')


if __name__ == '__main__':
    check()
