"""Verify aggregate consistency without access to the original rule or tapes."""
import json
from pathlib import Path

e=json.loads(Path(__file__).with_name('receipt.json').read_text())
r=e['established_pairs']
n=r['original_pairs']+r['proposed_pairs']
assert n==r['entire_lineage_survives_after_first']==r['both_physical_read_slots_retain_after_first']
assert n==r['both_lineages_survive_to_horizon']==r['at_first_opposite_outcomes']==r['at_first_sensitive_reads']
assert r['current_complete_control_rejoins']==r['before_first_opposite_outcomes']==r['after_first_opposite_outcomes']==0
assert r['before_first_sensitive_reads']==r['after_first_sensitive_reads']==r['repeated_read_pairs']>0
sequence=r['repeated_read_sequence']
assert [v['update'] for v in sequence]==[35,36,46]
assert [v['opposed_output'] for v in sequence]==[False,True,False]
assert [v['prior_complete_control_equal'] for v in sequence]==[True,True,False]
assert [(v['right_hops'],v['left_hops']) for v in sequence]==[(0,0),(9,0),(0,8)]
p=e['proposed_full_founder_timing_panel']
blocks=p['pinned_exposed_media']
seeds,rem=divmod(p['standard_seed_preparations'],blocks)
assert not rem and p['unordered_pairs']==blocks*seeds*(seeds-1)//2
assert 0<p['qualifying_pairs']==sum(p['first_read_updates'].values())<=p['pairs_with_first_control_split']<=p['unordered_pairs']
assert p['multiple_qualifying_gates_at_first_split']==0
assert 0<p['multi_time_origin_value_groups']<=p['fixed_origin_value_groups']
assert 0<p['multi_time_transit_target_groups']<=p['transit_target_groups']
assert 0<p['multi_time_literal_transit_and_gate_groups']<=p['literal_transit_and_gate_groups']
w=p['independent_example']
assert w['prior_control_matched_inside_each_pair'] and w['common_native_rightward_hops']==9
assert all(w['common_arrival_update']+wait+1==read<=e['horizon_updates']
           for wait,read in zip(w['continuous_final_slot_wait'],w['first_read_updates'],strict=True))
assert len(set(w['first_read_updates']))>1
print(f'Aggregate scope reconciles for {n} retention pairs and {p["unordered_pairs"]:,} timing pairs.')
