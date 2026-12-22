"""Verify the arithmetic of the aggregate publication receipt."""

import json
from pathlib import Path


def verify(receipt):
    c,r = receipt['census'],receipt['reception']
    panels=c['sightings_per_block']
    assert set(panels)=={'A','B'} and all(len(v)==8 for v in panels.values())
    counts=panels['A']+panels['B']
    assert len(counts)==c['source_blocks']==16
    assert sum(n>0 for n in counts)==c['blocks_with_sightings']==13
    assert sum(counts)==c['equal_inventory_sightings']==17
    assert c['source_world_ticks_in_window']==2*c['paired_source_ticks_in_window']==93324
    assert c['source_world_ticks_with_two_disjoint_matching_words']==0
    for key, distinct in [('tick',10),('position',3)]:
        histogram=c[f'sightings_by_{key}_multiplicity']
        assert sum(histogram.values())==c[f'distinct_{"absolute_ticks" if key=="tick" else "positions"}']==distinct
        assert sum(int(n)*groups for n,groups in histogram.items())==sum(counts)
    assert c['ordered_aligned_payload_pair_multiplicities']==[7,10]
    assert sum(c['ordered_aligned_payload_pair_multiplicities'])==sum(counts)
    assert c['distinct_aligned_slots_per_sighting']==[8]
    assert c['sightings_requiring_global_old_name_swap']==17
    pairs=sum(counts)*r['recipient_conditions_per_sighting']
    assert pairs==r['matched_recipient_pairs']==34
    assert r['separate_intact_and_control_donor_arms']==4*(2*pairs)==272
    for key in ('independently_replayed_intact_donor_arms','intact_donor_arms_completing',
                'merge_damage_donor_arms_completing','covariant_same_slot_sham_donor_matches',
                'exact_restoration_donor_matches'):
        assert r[key]==2*pairs
    for key in ('additional_covariant_alignment_recipient_matches',
                'pairs_with_identical_arrival_time_site_and_emitted_packet',
                'pairs_with_different_complete_receiving_state',
                'pairs_with_only_control_lane_identical_at_receive_stop',
                'pairs_with_identical_complete_sterile_state','pairs_with_identical_sterile_record'):
        assert r[key]==pairs
    assert r['pairs_with_functional_endpoint_difference']==0


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled.')
    path=Path(__file__).with_name('receipt.json')
    verify(json.loads(path.read_bytes()))
    print('Aggregate counts reconcile: 17 sightings, 13 source blocks, 34 paired recipients.')
