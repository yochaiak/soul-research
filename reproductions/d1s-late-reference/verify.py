"""Check declared aggregate relationships without historical states or rules."""
import json
from pathlib import Path

receipt = json.loads(Path(__file__).with_name('receipt.json').read_bytes())
pairs = receipt['exposed_recipient_pairs']
placements = receipt['eligible_placements_over_recipient_pairs']
ticks = receipt['ticks_per_trial']
cells = receipt['evolved_cells_per_tick']
routes = receipt['matched_label_results']
assert set(routes) == {'old_one', 'old_two', 'fresh'}
assert 2 * receipt['exposed_source_sightings'] == pairs
assert 0 < receipt['exposed_source_blocks_with_eligible_sightings'] <= receipt['exposed_source_sightings']
assert receipt['fully_materialized_covariance_check_pairs'] == pairs * len(routes)
assert receipt['initial_merged_equal_recipient_pairs'] == pairs
assert receipt['primary_positive_recipient_pairs'] == receipt['unperturbed_control_different_recipient_pairs'] == 0
assert receipt['ordinary_base_cell_rule_evaluations'] == pairs * 2 * ticks * cells
dense = receipt['independent_additional_dense_cell_rule_evaluations']
assert dense == placements * len(routes) * 2 * ticks * cells
assert 0 < receipt['ordinary_additional_frontier_cell_rule_evaluations'] < receipt[
    'ordinary_additional_cone_cell_rule_evaluations'] < dense
assert routes['old_one'] == routes['old_two']
for result in routes.values():
    for field, value in result.items():
        assert 0 <= value <= (placements * ticks * cells if field.endswith('_offers') else placements)
    assert result['control_difference'] == result['later_tick_work_difference'] == 0
    assert result['distinct_clause_offers'] == result['projected_difference_offers'] == 0
assert all(value == 0 for value in routes['fresh'].values())
assert routes['old_one']['predicate_difference_offers'] > routes['old_one']['first_tick_work_difference'] > 0
print(f'Aggregate denominators reconcile: {pairs} recipient pairs, '
      f'{placements * len(routes)} placement/label comparisons, {dense // 2:,} paired cell offers.')
