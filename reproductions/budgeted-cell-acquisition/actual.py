"""Construct ambiguity witnesses for every under-budget audit of public corpus aggregates."""

import argparse
from collections import deque
from itertools import combinations
import json
from pathlib import Path

from learn import forest_complement


def find_cycle(unobserved, row_count, col_count):
    """An even cycle in the undisclosed bipartite support, or an empty forest."""
    neighbors = [[] for _ in range(row_count + col_count)]
    for edge in unobserved:
        row, col = divmod(edge, col_count)
        dest = row_count + col
        known = {row: None}
        queue = deque((row,))
        while queue and dest not in known:
            current = queue.popleft()
            for nxt, seen_edge in neighbors[current]:
                if nxt not in known:
                    known[nxt] = current, seen_edge
                    queue.append(nxt)
        if dest in known:
            loop = [edge]
            here = dest
            while here != row:
                here, seen_edge = known[here]
                loop.append(seen_edge)
            return tuple(loop)
        neighbors[row].append((dest, edge))
        neighbors[dest].append((row, edge))
    return ()


def row_col_margins(grid, rows, cols):
    return (tuple(sum(grid[r * cols:(r + 1) * cols]) for r in range(rows)),
            tuple(sum(grid[r * cols + c] for r in range(rows)) for c in range(cols)))


def verify(path):
    receipt = json.loads(path.read_text(encoding='utf-8'))
    row_count = len(receipt['held_matrix'])
    column_histogram = receipt['match_histogram'][1:-1]
    col_count = len(column_histogram)
    full = tuple(cell for row in receipt['held_matrix'] for cell in row[:-1])
    limits = tuple(column_histogram) * row_count
    fixed_total = receipt['match_histogram'][-1]
    if any(r[-1] != fixed_total for r in receipt['held_matrix']):
        raise ValueError('the held saturated column does not match its public histogram')
    if any(not 0 < value < upper for value, upper in zip(full, limits, strict=True)):
        raise ValueError('the integral interior proof needs strict slack on every ambiguous cell')
    must_match = (tuple(total - fixed_total for total in receipt['phrase_totals']),
                  tuple(degree * count for degree, count in enumerate(column_histogram, start=1)))
    assert row_col_margins(full, row_count, col_count) == must_match

    eligible = tuple(range(len(full)))
    minimal = forest_complement(row_count, col_count, (1,) * len(eligible), eligible)
    assert not find_cycle((e for e in eligible if e not in minimal), row_count, col_count)
    counterexamples = 0
    for size in range(len(minimal)):
        for agreed in combinations(eligible, size):
            cycle = find_cycle((e for e in eligible if e not in agreed), row_count, col_count)
            if not cycle or len(cycle) % 2:
                raise AssertionError('a smaller audit unexpectedly lacks a compatible cycle')
            alternate = list(full)
            for i, edge in enumerate(cycle):
                alternate[edge] += 1 if i % 2 == 0 else -1
            if any(alternate[i] != full[i] for i in agreed) or alternate == list(full):
                raise AssertionError('cycle changes the observed audit transcript')
            assert all(0 <= value <= upper for value, upper in zip(alternate, limits, strict=True))
            assert row_col_margins(alternate, row_count, col_count) == must_match
            counterexamples += 1
    return {'documents': receipt['document_count'], 'interior_cells': len(full),
            'minimum_exact_cell_counts': len(minimal), 'smaller_audits_with_an_alternate': counterexamples}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('aggregate_path', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.aggregate_path), indent=2))
