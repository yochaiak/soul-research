//! An exact, bounded continuation index over the already acquired itineraries.
use super::*;

const CLASSES: usize = 49;

const fn build_index() -> ([u64; CLASSES], u64) {
    let mut masks = [0; CLASSES];
    let mut four = 0;
    let mut index = 0;
    while index < ITINERARIES.len() {
        let word = ITINERARIES[index];
        assert!(word.len() == 4 || word.len() == 6);
        let (a, b) = word[1];
        masks[7 * a + b] |= 1 << index;
        if word.len() == 4 {
            four |= 1 << index;
        }
        index += 1;
    }
    (masks, four)
}

const INDEX: ([u64; CLASSES], u64) = build_index();

#[derive(Default)]
struct IndexWork {
    scope_misses: usize,
    command_lookups: usize,
    first_push_classes: usize,
    second_push_classes: usize,
    exact_projection_failures: usize,
    suffix_mask_rejects: usize,
    span_mask_rejects: usize,
    extra_region_comparisons: usize,
    entry_checks: usize,
    lookaheads_without_candidate_savings: usize,
}

#[derive(Clone, Copy)]
struct Prefix {
    first_transfer: i128,
    second_slip: i128,
    second_region: usize,
    class: usize,
}

fn contact_region(x: i128) -> usize {
    DISPATCH_CUTS.partition_point(|&cut| {
        count_region();
        i128::from(cut) <= x
    })
}

fn line(region: usize, slip: i128) -> (i128, u32) {
    let (slope, offset, bits) = PREFIX_LINES[region];
    (i128::from(slope) * slip + i128::from(offset), bits)
}

fn prefix(a: i128, b: i128, pulse: i64) -> Option<Prefix> {
    let pulse = i128::from(pulse);
    let x = i128::from(FIRST_PROJECTION[0]) * pulse + i128::from(FIRST_PROJECTION[1]) * a;
    if x & 3 != 0 {
        return None;
    }
    let first = contact_region(x);
    let (numerator, bits) = line(first, x);
    let first_transfer = numerator >> bits;
    let [w_p, w_a, w_b, w_u] = SECOND_PROJECTION.map(i128::from);
    let second_slip = w_p * pulse + w_a * a + w_b * b + w_u * first_transfer;
    let second_region = contact_region(second_slip);
    Some(Prefix {
        first_transfer,
        second_slip,
        second_region,
        class: first * PREFIX_LINES.len() + second_region,
    })
}

fn queued_class(a: i128, b: i128, next: i64, lead: Prefix) -> Option<usize> {
    let (numerator, bits) = line(lead.second_region, lead.second_slip);
    if lead.second_slip & 3 != 0 || numerator & ((1 << bits) - 1) != 0 {
        return None;
    }
    let context = prefix(a + lead.first_transfer, b + (numerator >> bits), next)?;
    if context.second_slip & 3 != 0 {
        return None;
    }
    Some(context.class)
}

fn bounded_dispatch(state: Channel, pulses: &[i64], work: &mut IndexWork) -> Option<(Channel, usize)> {
    let [a, b, _, _, _, _, elapsed, _] = state.readout;
    if !(0..=12).contains(&elapsed) || pulses.len() < 4 {
        work.scope_misses += 1;
        return None;
    }
    let [p, q, ..] = pulses else { return None };
    let mut candidates = FIRST_PAIR_MASKS[32 * alphabet_index(*p)? + alphabet_index(*q)?];
    work.command_lookups += 1;
    if elapsed > 10 || pulses.len() < 6 {
        work.span_mask_rejects += (candidates & !INDEX.1).count_ones() as usize;
        candidates &= INDEX.1;
    }
    if candidates == 0
        || !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&a)
        || !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&b)
    {
        return None;
    }

    work.first_push_classes += 1;
    let lead = prefix(a, b, *p)?;
    candidates &= PREFIX_CLASS_MASKS[lead.class];
    work.entry_checks += 1;
    if candidates.count_ones() >= 2 {
        work.second_push_classes += 1;
        let region_before = REGION_TESTS.get();
        if let Some(class) = queued_class(a, b, *q, lead) {
            work.suffix_mask_rejects += (candidates & !INDEX.0[class]).count_ones() as usize;
            candidates &= INDEX.0[class];
        } else {
            work.exact_projection_failures += 1;
        }
        work.extra_region_comparisons += REGION_TESTS.get() - region_before;
    }
    while candidates != 0 {
        count_candidate();
        let recipe = &RECIPES[candidates.trailing_zeros() as usize];
        if let Some(next) = recipe.apply(LAW_SCOPE, state, pulses) {
            return Some((next, recipe.length));
        }
        candidates &= candidates - 1;
    }
    None
}

#[derive(Default)]
struct AuditCounts {
    horizon_excluded: usize,
    command_excluded: usize,
    first_push_excluded: usize,
    later_push_excluded: usize,
    eligible: usize,
    admitted_starts: usize,
    incumbent_failed_horizon: usize,
    incumbent_failed_later: usize,
}

type WorkCounts = [usize; 6];

fn read_dispatch(which: impl FnOnce() -> Option<(Channel, usize)>) -> (Option<([i128; 8], usize)>, WorkCounts) {
    let counters = [
        &CANDIDATE_ATTEMPTS, &INTERVAL_ATTEMPTS, &INTEGRAL_ATTEMPTS,
        &INTERVAL_MULTIPLICATIONS, &INTERVAL_ADDITIONS, &REGION_TESTS,
    ];
    for counter in counters { counter.set(0); }
    let result = which().map(|(out, width)| (out.readout, width));
    (result, counters.map(|counter| counter.get()))
}

fn one_panel(path: &str) {
    let words = words(path);
    let mut counts = AuditCounts::default();
    let mut all = IndexWork::default();
    let mut committed = IndexWork::default();
    let mut total_calls = WorkCounts::default();
    let mut original_total_calls = WorkCounts::default();
    let mut committed_calls = WorkCounts::default();
    let mut original_committed_calls = WorkCounts::default();
    let mut committed_dispatches = 0;
    let mut fused = 0;
    let mut fused_pushes = 0;
    let mut fallback_checks = 0;
    let mut refusals = false;
    for word in &words {
        let (states, shape) = native(word);
        let mut offset = 0;
        let mut committed_state = Channel::default();
        for at in 0..STEPS {
            let lead = shape[at].0 * PREFIX_LINES.len() + shape[at].1;
            let mut old_candidates = 0;
            let command_mask = if at + 1 < STEPS {
                FIRST_PAIR_MASKS[32 * alphabet_index(word[at]).unwrap() + alphabet_index(word[at + 1]).unwrap()]
            } else {
                0
            };
            let old_initial = command_mask & PREFIX_CLASS_MASKS[lead];
            let mut expected = None;
            let mut previous_eligible = false;
            let mut failed_horizon = 0;
            let mut failed_later = 0;
            for (i, &route) in ITINERARIES.iter().enumerate() {
                let command_match = command_mask & (1 << i) != 0;
                let horizon_match = STEPS - at >= route.len();
                let first_match = route[0] == shape[at];
                let matches = horizon_match && shape[at..].starts_with(route);
                if !horizon_match {
                    counts.horizon_excluded += 1;
                } else if !command_match {
                    counts.command_excluded += 1;
                } else if !first_match {
                    counts.first_push_excluded += 1;
                } else if !matches {
                    counts.later_push_excluded += 1;
                } else {
                    counts.eligible += 1;
                }
                if matches {
                    assert!(command_match && first_match && old_initial & (1 << i) != 0);
                    expected.get_or_insert((states[at + route.len()].readout, route.len()));
                }
                if !previous_eligible && old_initial & (1 << i) != 0 {
                    old_candidates += 1;
                    if !horizon_match {
                        failed_horizon += 1;
                    } else if !matches {
                        failed_later += 1;
                    }
                }
                previous_eligible |= matches;
            }
            let (original, old) = read_dispatch(|| admitted(states[at], &word[at..]));
            let looked_before = all.second_push_classes;
            let (new, checked) = read_dispatch(|| bounded_dispatch(states[at], &word[at..], &mut all));
            assert_eq!(original, expected);
            assert_eq!(new, expected);
            assert_eq!(old[0], old_candidates);
            assert_eq!(old_candidates, failed_horizon + failed_later + usize::from(expected.is_some()));
            counts.incumbent_failed_horizon += failed_horizon;
            counts.incumbent_failed_later += failed_later;
            assert!(checked[..5].iter().zip(old).all(|(new, old)| *new <= old));
            if all.second_push_classes > looked_before && checked[0] == old[0] {
                all.lookaheads_without_candidate_savings += 1;
            }
            for i in 0..old.len() {
                total_calls[i] += checked[i];
                original_total_calls[i] += old[i];
            }
            counts.admitted_starts += usize::from(new.is_some());
            if at == offset {
                assert_eq!(states[at].readout, committed_state.readout);
                let looked_before = committed.second_push_classes;
                let (dispatch, replay) = read_dispatch(|| bounded_dispatch(committed_state, &word[at..], &mut committed));
                assert_eq!(dispatch, new);
                assert_eq!(replay, checked);
                if committed.second_push_classes > looked_before && replay[0] == old[0] {
                    committed.lookaheads_without_candidate_savings += 1;
                }
                for i in 0..old.len() {
                    committed_calls[i] += replay[i];
                    original_committed_calls[i] += old[i];
                }
                committed_dispatches += 1;
                if let Some((readout, width)) = dispatch {
                    committed_state = Channel { readout };
                    offset += width;
                    fused += 1;
                    fused_pushes += width;
                } else {
                    committed_state.push(LAW_SCOPE, word[at]).unwrap();
                    offset += 1;
                    fallback_checks += 1;
                }
                assert_eq!(committed_state.readout, states[offset].readout);
            }
            if expected.is_some() && !refusals {
                let word = &word[at..];
                let clean = states[at];
                let mut probes = Vec::new();
                for (field, delta) in [(0, RESIDENT_LIMIT * 3), (2, -1_i128 << 84), (4, 1), (5, 1), (6, 16), (7, 33)] {
                    let mut damaged = clean;
                    damaged.readout[field] += delta;
                    probes.push((damaged, word.to_vec()));
                }
                for first in [0, -17, 17] {
                    let mut commands = word.to_vec();
                    commands[0] = first;
                    probes.push((clean, commands));
                }
                probes.push((clean, word[..3].to_vec()));
                for (state, commands) in probes {
                    assert!(admitted(state, &commands).is_none());
                    assert!(bounded_dispatch(state, &commands, &mut IndexWork::default()).is_none());
                }
                refusals = true;
            }
        }
        assert_eq!(offset, STEPS);
    }
    assert!(refusals);
    assert_eq!(counts.horizon_excluded + counts.command_excluded + counts.first_push_excluded + counts.later_push_excluded + counts.eligible, words.len() * STEPS * RECIPES.len());
    assert_eq!(original_total_calls[0], counts.incumbent_failed_horizon + counts.incumbent_failed_later + counts.admitted_starts);
    assert_eq!(committed_dispatches, fused + fallback_checks);
    println!(
        "PILOT {{\"panel\":\"{path}\",\"channels\":{},\"nativePushes\":{},\"opportunityPartition\":{{\"horizonExcluded\":{},\"commandExcluded\":{},\"firstPushExcluded\":{},\"laterPushExcluded\":{},\"eligible\":{}}},\"eligibleStarts\":{},\"additionalEligibleAtSameStart\":{},\"eligibleStartsSkippedByOverlap\":{},\"incumbentAttemptFailures\":{{\"horizon\":{},\"laterItinerary\":{}}},\"allStartsOld\":{:?},\"allStartsNew\":{:?},\"committedOld\":{:?},\"committedNew\":{:?},\"allStartsExtraClassifications\":{},\"committedExtraClassifications\":{},\"allStartsNewFirstClassifications\":{},\"committedNewFirstClassifications\":{},\"allStartsNewPairLookups\":{},\"committedNewPairLookups\":{},\"horizonSkippedDispatches\":{},\"secondMaskCandidateRemovals\":{},\"spanMaskCandidateRemovals\":{},\"uncertifiedLookaheads\":{},\"fusedCalls\":{fused},\"fusedPushes\":{fused_pushes},\"fallbackPushes\":{fallback_checks},\"terminalNativeExactFields\":{},\"committedNativeExactFields\":{},\"refusalControlsPerVersion\":10}}",
        words.len(), words.len() * STEPS, counts.horizon_excluded, counts.command_excluded,
        counts.first_push_excluded, counts.later_push_excluded, counts.eligible,
        counts.admitted_starts, counts.eligible - counts.admitted_starts, counts.admitted_starts - fused,
        counts.incumbent_failed_horizon, counts.incumbent_failed_later,
        original_total_calls, total_calls,
        original_committed_calls, committed_calls, all.second_push_classes, committed.second_push_classes,
        all.first_push_classes, committed.first_push_classes, all.command_lookups,
        committed.command_lookups, all.scope_misses, all.suffix_mask_rejects,
        all.span_mask_rejects, all.exact_projection_failures, counts.admitted_starts * 8,
        committed_dispatches * 8,
    );
    println!(
        "INDEXWORK {{\"panel\":\"{path}\",\"fullScanRegionComparisonsInExtraClassifications\":{},\"committedRegionComparisonsInExtraClassifications\":{},\"fullScanLookaheadEntryChecks\":{},\"committedLookaheadEntryChecks\":{},\"fullScanLookaheadsWithoutCandidateSavings\":{},\"committedLookaheadsWithoutCandidateSavings\":{}}}",
        all.extra_region_comparisons, committed.extra_region_comparisons, all.entry_checks,
        committed.entry_checks, all.lookaheads_without_candidate_savings,
        committed.lookaheads_without_candidate_savings,
    );
}

#[test]
fn pilot() {
    assert!(PREFIX_LINES.iter().all(|&(_, offset, bits)| bits <= 2 && offset % (1 << bits) == 0));
    one_panel("fresh-recurring53.txt");
    one_panel("fresh-changing53.txt");
    println!("PILOT {{\"secondClassIndexBytes\":{},\"indexedRecipes\":{}}}", size_of_val(&INDEX), RECIPES.len());
}
