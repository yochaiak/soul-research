"""Check the aggregate scope without permission to inspect archived states."""
import json
from pathlib import Path

receipt = json.loads(Path(__file__).with_name('receipt.json').read_bytes())
witnesses = receipt['witnesses']
types = receipt['distinct_exposed_packet_types']
assert types == len(witnesses) == 2
assert receipt['archived_source_block_count'] == receipt['eligible_clean_host_count'] == 1
assert receipt['ineligible_initial_host_count'] == 1
assert receipt['whole_packet_reciprocal_lane_exchanges'] == 1
assert receipt['new_pigments_in_witness'] == 0
assert receipt['paired_causal_arms_per_type'] == 5
assert receipt['whole_field_sham_covariance_passed']
assert receipt['whole_field_restoration_passed']
assert receipt['whole_field_merged_payload_equality_passed']
assert witnesses[0]['gate_predicate_by_donor'] == witnesses[1]['gate_predicate_by_donor'][::-1]
for w in witnesses:
    assert w['qualified_local_witness']
    assert w['common_control_gate_reached_on_tick'] == 1
    assert w['first_different_control_tick'] == 2
    assert w['differing_control_ticks'] == list(range(2, receipt['full_future_steps'] + 1))
    assert set(w['gate_predicate_by_donor']) == {True, False}
    assert w['selected_outcome_by_donor'] == [
        f'outcome_{str(bit).lower()}' for bit in w['gate_predicate_by_donor']]
    assert not w['unchanged_payload_control_split'] and not w['merged_payload_control_split']
print('Aggregate checks reconcile for two packet types, ten paired arms and one clean host.')
