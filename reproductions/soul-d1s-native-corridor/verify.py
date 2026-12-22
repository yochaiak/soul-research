"""Verify the arithmetic scope without access to historical states."""
import json
from pathlib import Path

r=json.loads(Path(__file__).with_name('receipt.json').read_text())
blocks=r['exposed_source_blocks']
moved=r['active_gate_offers_with_transported_pigment']
active=r['same_control_neighborhood_active_gate_offers']
assert r['verified_native_source_endpoints']==2*blocks
assert r['paired_site_update_offers']==r['paired_source_updates']*r['true_physical_sites']
assert 0<moved<active<r['paired_site_update_offers']
assert moved==r['active_gate_offers_with_multiple_hops']
directions=[r[f'active_gate_offers_{kind}'] for kind in ('rightward','leftward','returned_to_origin_column')]
assert 0<max(directions)<=moved<=sum(directions)
assert 0<r['active_gate_offers_with_naturally_distinct_controls']<active
assert r['natural_control_splits_with_transported_pigment']==r['native_matched_origin_reciprocal_splits']==0
assert 0<r['transported_gate_offers_with_locally_sensitive_moved_read']<=moved
assert set(r['moved_read_positions'])=={'left','middle','right'}
assert all(0<v['locally_sensitive']<v['all'] for v in r['moved_read_positions'].values())
assert blocks==r['earliest_native_corridors_independently_verified']
assert blocks==r['nine_rightward_hops_in_earliest_native_traces']
assert blocks==r['independently_executed_single_origin_checks']==r['nine_rightward_hops_in_origin_checks']
assert blocks==r['same_native_route_one_read_changed_actual_gate_split']
assert 0<r['single_origin_checks_with_all_earlier_control_fields_equal']<blocks
print(f'Aggregate scope reconciles for {blocks} exposed blocks, {moved:,} transported-gate offers and {blocks} origin checks.')
