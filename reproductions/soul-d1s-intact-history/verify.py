"""Check the aggregate scope without loading a historical law or state."""
import json
from pathlib import Path

data=json.loads(Path(__file__).with_name('receipt.json').read_text())
source=data['original']
prepared=data['proposed_founder_family']
assert source['unchanged_worlds']==source['verified_archived_endpoints']==2*source['exposed_source_blocks']
assert 0<source['literal_compatibility_classes']<=source['decisive_transported_reads']
assert source['literal_opposite_classes']==0
assert 0<source['literal_different_transported_value_classes']<=source['literal_compatibility_classes']
assert 0<source['literal_same_outcome_different_pigment_cross_world_pairs']<=source['literal_same_outcome_cross_world_pairs']
assert 0<source['covariant_opposite_classes']<=source['covariant_compatibility_classes']
assert source['covariant_opposite_classes']==source['independently_replayed_representatives']
assert source['covariant_opposite_classes']<=source['covariant_opposite_cross_world_pairs']
assert source['covariant_opposite_same_world_pairs']==0
assert source['representatives_with_identical_complete_prior_control']==1
w=source['exact_witness']
assert w['differing_gate_inputs']==1
assert w['transported_middle_rightward_hops']==9 and w['standing_middle_horizontal_hops']==0
assert w['reference_rightward_hops']==[9,9]
assert w['both_reference_values_identical'] and w['both_reference_routes_identical']
assert w['same_control_output_at_routing_fork']
assert 0<w['routing_fork_update']<w['control_fields_equal_through_update']==w['first_different_control_update']-1
assert prepared['designed_seed_assignments']==prepared['nonhistorical_seed_pairs']+prepared['unaltered_seed_controls']
assert prepared['unaltered_seed_controls']==prepared['source_blocks']==source['exposed_source_blocks']
assert prepared['verified_64_update_endpoint_pairs']==prepared['qualifying_seed_pairs']
assert prepared['qualifying_by_tick']=={'36':prepared['qualifying_seed_pairs']}
assert sum(prepared['qualified_initialization_difference_counts'].values())==prepared['qualifying_seed_pairs']
assert 0<prepared['blocks_with_qualified']<=prepared['qualifying_seed_pairs']<=prepared['first_divergences']
assert prepared['first_divergences']<=prepared['nonhistorical_seed_pairs']
print('Aggregate scope reconciles for one original asymmetric witness and the separate founder family.')
