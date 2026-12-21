"""Paired exact comparison for shared singleton classification in receipt-only ledgers."""

import argparse
import json
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter_ns

from batch import checked_residual, conventional_mask, fixed_mask
from flow import feasible_anchor, scalable_ledger


def paired(arms, expected, repeats, seed):
    rng = Random(seed)
    observations = {name: [] for name in arms}
    orders = []
    for _ in range(repeats):
        order = list(arms)
        rng.shuffle(order)
        orders.append(order)
        for name in order:
            started = perf_counter_ns()
            actual = arms[name]()
            elapsed = perf_counter_ns() - started
            if actual != expected:
                raise AssertionError((name, 'changed exact result'))
            observations[name].append(elapsed)
    return orders, observations


def random_support(width, seed):
    """Held crossed support with unrelated vertices, pinned cells and cycles."""
    rng = Random(seed)
    vertex_count = 2 * width + 3
    labels = rng.sample(range(vertex_count), vertex_count)
    records = []
    margins = [0] * vertex_count
    for row in range(width):
        for col in rng.sample(range(width), rng.randint(1, min(8, width))):
            tail, head = labels[row], labels[width + col]
            value = rng.randrange(128, 512)
            records.append(((tail, head), (value - rng.randrange(9), value + rng.randrange(9)), value))
            margins[tail] += value
            margins[head] -= value
    rng.shuffle(records)
    edges, bounds, actual = zip(*records, strict=True)
    return vertex_count, edges, bounds, tuple(margins), actual


def run_case(blocks, seed, rounds, directed, include_search, family):
    source = scalable_ledger if family == 'lanes' else random_support
    vertex_count, edges, bounds, margins, actual = source(blocks, seed)
    solved = feasible_anchor(vertex_count, edges, bounds, margins)
    graph = checked_residual(vertex_count, edges, bounds, margins, solved)
    expected = fixed_mask(graph)
    different = [a != b for a, b in zip(solved, actual, strict=True)]
    if family == 'lanes' and (sum(expected) != 3 * blocks - 2 or len(expected) != 11 * blocks - 2):
        raise AssertionError('analytic lane classification disagrees with reconstructed witness')
    if any(fixed and diff for fixed, diff in zip(expected, different, strict=True)):
        raise AssertionError('held analytic and sealed exact outputs disagree')

    def reobserve():
        return feasible_anchor(vertex_count, edges, bounds, margins)

    def global_bridge():
        return fixed_mask(checked_residual(vertex_count, edges, bounds, margins, solved))

    def per_cell():
        return conventional_mask(checked_residual(vertex_count, edges, bounds, margins, solved))

    arms = {'scc_undirected_bridges': global_bridge,
            'scc_dominator_bridges': lambda: directed(vertex_count, edges, bounds, solved)}
    if include_search:
        arms['scc_weak_bridges_and_target_search'] = per_cell
    orders, times = paired(arms, expected, rounds, seed ^ blocks)
    _, acquisition = paired({'feasible_witness': reobserve}, solved, rounds, seed ^ blocks)

    def end_to_end(arm):
        anchor = reobserve()
        if arm == 'directed':
            return directed(vertex_count, edges, bounds, anchor)
        return fixed_mask(checked_residual(vertex_count, edges, bounds, margins, anchor))

    total_arms = {'scc_undirected_bridges': lambda: end_to_end('undirected'),
                  'scc_dominator_bridges': lambda: end_to_end('directed')}
    total_orders, total_times = paired(total_arms, expected, rounds, seed ^ blocks ^ 67)
    return {
        'blocks': blocks, 'vertices': vertex_count, 'cells': len(edges), 'fixed': sum(expected),
        'ambiguous': len(edges) - sum(expected), 'witness_differences_from_hidden_ledger': sum(different),
        'orders': orders, 'acquisition_ns': acquisition['feasible_witness'], 'classification_ns': times,
        'classification_median_ns': {name: median(values) for name, values in times.items()},
        'full_orders': total_orders, 'full_ns': total_times,
        'full_median_ns': {name: median(values) for name, values in total_times.items()},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('oracle_dir', type=Path, nargs="?", default=Path(__file__).resolve().parent)
    parser.add_argument('--blocks', type=int, nargs='+', default=(8, 32, 128, 512))
    parser.add_argument('--repeat', type=int, default=7)
    parser.add_argument('--seeds', type=int, nargs='+', default=(59841, 74297, 80101))
    parser.add_argument('--search-to', type=int, default=512)
    parser.add_argument('--family', choices=('lanes', 'random'), default='lanes')
    args = parser.parse_args()
    sys.path.append(str(args.oracle_dir.resolve()))
    from dominator_baseline import strong_bridge_mask

    if any(size < 1 for size in args.blocks) or args.repeat < 1:
        parser.error('positive block counts and repetitions required')
    result = {'platform': platform.platform(), 'python': sys.version.split()[0], 'seeds': args.seeds,
              'family': args.family,
              'panels': []}
    for seed in args.seeds:
        for blocks in args.blocks:
            sample = run_case(blocks, seed, args.repeat, strong_bridge_mask, blocks <= args.search_to, args.family)
            result['panels'].append({'seed': seed, **sample})
    print(json.dumps(result, indent=2, sort_keys=True))
