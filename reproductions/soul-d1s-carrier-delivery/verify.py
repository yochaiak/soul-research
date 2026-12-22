"""Check arithmetic scope of the aggregate without historical table access."""
import json
from pathlib import Path

receipt = json.loads(Path(__file__).with_name('receipt.json').read_bytes())
cuts = receipt['exposed_carrier_sightings']
paired = receipt['paired_source_updates']
boundary = receipt['single_donor_boundary_updates']
assert 0 < receipt['exposed_source_blocks'] <= cuts == receipt['sightings_with_downstream_words']
assert receipt['archived_donor_endpoints'] == 2*cuts
assert sum(boundary.values()) == 2*paired
assert set(boundary) == {'carrier_on_left_only','native_copy_only','joint_delivery','neither'}
assert boundary['joint_delivery'] == 0
assert boundary['carrier_on_left_only'] > 0 and boundary['native_copy_only'] > 0
assert 2*receipt['matched_downstream_founder_words'] <= receipt['downstream_founder_words']
assert receipt['material_ancestry_bearing_downstream_words'] == 0
assert 0 < receipt['native_matched_neighborhood_control_differences'] < receipt['paired_downstream_gate_site_offers']
assert receipt['donor_A_origin_downstream_A_reads'] == 0
assert receipt['donor_B_origin_downstream_A_reads'] == 0
assert receipt['carrier_origin_native_control_splits'] == 0
print(f'Aggregate counts reconcile for {cuts} exposed cuts and {2*paired:,} donor boundary updates.')
