"""Check the public aggregate denominators only."""
import json
from pathlib import Path

receipt = json.loads(Path(__file__).with_name('receipt.json').read_bytes())
scope = receipt['scope']
search = receipt['search']
host_records = scope['host_records']
types = scope['distinct_exposed_packet_types']
assert types == 2 and 2 * scope['exposed_sightings'] == host_records
assert 0 < scope['source_blocks'] <= scope['exposed_sightings']
assert scope['host_frames'] > search['host_site_frame_native_copy_offers'] >= host_records
assert search['proposed_route_alignment_types'] == 8 * types * search['host_site_frame_native_copy_offers']
assert 0 < search['qualified_splits'] == search['control_splits'] < search['matched_first_copies']
assert search['matched_first_copies'] <= search['unpinned_placements'] <= search['proposed_route_alignment_types']
geometries = list(receipt['host_geometries'].values())
assert sum(x['host_records'] for x in geometries) == host_records
assert sum(x['qualified_splits'] for x in geometries) == search['qualified_splits']
assert sum(x['matched_first_copies'] for x in geometries) == search['matched_first_copies']
assert receipt['shared_witness_hosts'] == host_records
n = receipt['independently_replayed_first_witnesses']
assert n == host_records * types == receipt['selected_merge_sham_restoration_checks']
assert receipt['selected_first_difference_by_tick'] == {'6': n}
assert n == receipt['selected_through_final_tick'] == receipt['selected_common_host_guard']
assert 0 < receipt['selected_shared_reference_flows_through_first_native_copy'] <= n
assert receipt['packet_types_reverse_gate_predicate_order']
print(f'Aggregate evidence reconciles for {host_records} exposed hosts and {n} separately replayed first witnesses.')
