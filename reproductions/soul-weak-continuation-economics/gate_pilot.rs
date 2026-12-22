use super::*;

const WIDTHS: usize = 49;
const MINIMUM: usize = 16;
const CLASS_ARITHMETIC_COST: usize = 9;
const TRAIN: [&str; 2] = ["fresh-recurring53.txt", "fresh-changing53.txt"];
const HELD: [&str; 2] = ["held-recurring55.txt", "held-changing55.txt"];

#[derive(Default, Clone, Copy)]
struct Bucket {
    trials: usize,
    removed_multiplications: usize,
    removed_additions: usize,
}

#[derive(Default)]
struct Totals {
    work: WorkCounts,
    lookaheads: usize,
    region_tests_in_lookaheads: usize,
    entry_checks: usize,
    gate_reads: usize,
    suffix_rejects: usize,
    uncertain_projections: usize,
}

impl Totals {
    fn record(&mut self, work: WorkCounts, index: &IndexWork, gated: bool) {
        for (total, operation) in self.work.iter_mut().zip(work) {
            *total += operation;
        }
        self.lookaheads += index.second_push_classes;
        self.region_tests_in_lookaheads += index.extra_region_comparisons;
        self.entry_checks += index.entry_checks;
        self.gate_reads += usize::from(gated && index.eligible_width >= 2);
        self.suffix_rejects += index.suffix_mask_rejects;
        self.uncertain_projections += index.exact_projection_failures;
    }

    fn json(&self) -> String {
        format!(
            "{{\"certificateWork\":{:?},\"classifications\":{},\"lookaheadRegionTests\":{},            \"entryChecks\":{},\"gateReads\":{},\"suffixMaskRemovals\":{},\"uncertified\":{}}}",
            self.work, self.lookaheads, self.region_tests_in_lookaheads, self.entry_checks,
            self.gate_reads, self.suffix_rejects, self.uncertain_projections
        )
    }
}

fn train() -> [bool; WIDTHS] {
    let mut totals = [Bucket::default(); WIDTHS];
    let mut ordinary = Totals::default();
    let mut counterfactual = Totals::default();
    let mut channels = 0;
    let mut starts = 0;
    let mut paired = 0;
    let skip = [false; WIDTHS];
    for path in TRAIN {
        let data = words(path);
        channels += data.len();
        for word in data {
            let (states, _) = native(&word);
            let mut at = 0;
            while at < STEPS {
                let mut indexed_work = IndexWork::default();
                let mut no_check_work = IndexWork::default();
                let (selected, as_indexed) =
                    read_dispatch(|| bounded_dispatch(states[at], &word[at..], &mut indexed_work));
                ordinary.record(as_indexed, &indexed_work, false);
                starts += 1;
                let width = indexed_work.eligible_width;
                if width >= 2 {
                    let (reference, without_check) = read_dispatch(|| gated_dispatch(
                        states[at], &word[at..], &mut no_check_work, &skip));
                    assert_eq!(reference, selected);
                    assert!(without_check[3] >= as_indexed[3] && without_check[4] >= as_indexed[4]);
                    let bucket = &mut totals[width];
                    bucket.trials += 1;
                    bucket.removed_multiplications += without_check[3] - as_indexed[3];
                    bucket.removed_additions += without_check[4] - as_indexed[4];
                    counterfactual.record(without_check, &no_check_work, true);
                    paired += 1;
                }
                at += selected.map_or(1, |(_, length)| length);
            }
        }
    }

    let policy = totals.map(|bucket| {
        let cost = CLASS_ARITHMETIC_COST * bucket.trials;
        bucket.trials >= MINIMUM
            && bucket.removed_multiplications > cost
            && bucket.removed_additions > cost
    });
    let bucket_rows: Vec<_> = totals.iter().map(|b| [
        b.trials, b.removed_multiplications, b.removed_additions,
    ]).collect();
    println!(
        "GATE {{\"stage\":\"train\",\"channels\":{channels},\"nativeAuthorityPushes\":{},        \"committedStarts\":{starts},\"trainingPairs\":{paired},\"bucketUpdates\":{paired},        \"bucketSumAdditions\":{},\"bucketDeltaSubtractions\":{},\"policyEntries\":{},        \"temporaryBucketBytes\":{},\"activePolicyBytes\":{},\"buckets\":{bucket_rows:?},        \"policy\":{policy:?},\"indexedObservationWork\":{},\"extraCounterfactualWork\":{}}}",
        channels * STEPS, paired * 3, paired * 2, WIDTHS, size_of_val(&totals),
        size_of_val(&policy), ordinary.json(), counterfactual.json()
    );
    policy
}

fn grade(path: &str, policy: &[bool; WIDTHS]) {
    let data = words(path);
    let mut original = Totals::default();
    let mut indexed = Totals::default();
    let mut learned = Totals::default();
    let mut committed = 0;
    let mut fallback = 0;
    let mut fused = 0;
    let mut fused_pushes = 0;
    let mut all_selected = 0;
    let mut refusal_controls = 0;
    for word in &data {
        let (states, shape) = native(word);
        let mut at = 0;
        let mut current = Channel::default();
        for step in 0..STEPS {
            let mut frozen_work = IndexWork::default();
            let mut learned_work = IndexWork::default();
            let (old, direct_counts) = read_dispatch(|| admitted(states[step], &word[step..]));
            let (exact, index_counts) = read_dispatch(|| bounded_dispatch(
                states[step], &word[step..], &mut frozen_work));
            let (gated, gate_counts) = read_dispatch(|| gated_dispatch(
                states[step], &word[step..], &mut learned_work, policy));
            let expected = ITINERARIES.iter().find(|route| shape[step..].starts_with(route))
                .map(|route| (states[step + route.len()].readout, route.len()));
            assert_eq!(old, expected);
            assert_eq!(exact, expected);
            assert_eq!(gated, expected);
            all_selected += usize::from(gated.is_some());

            if step == at {
                assert_eq!(current.readout, states[at].readout);
                original.record(direct_counts, &IndexWork::default(), false);
                indexed.record(index_counts, &frozen_work, false);
                learned.record(gate_counts, &learned_work, true);
                committed += 1;
                if let Some((readout, length)) = gated {
                    current = Channel { readout };
                    at += length;
                    fused += 1;
                    fused_pushes += length;
                } else {
                    current.push(LAW_SCOPE, word[step]).unwrap();
                    fallback += 1;
                    at += 1;
                }
                assert_eq!(current.readout, states[at].readout);
            }

            if refusal_controls == 0 && expected.is_some() {
                let suffix = &word[step..];
                let mut controls = Vec::new();
                for (field, offset) in [(0, RESIDENT_LIMIT * 3), (2, -1_i128 << 84),
                    (4, 1), (5, 1), (6, 16), (7, 33)] {
                    let mut damaged = states[step];
                    damaged.readout[field] += offset;
                    controls.push((damaged, suffix.to_vec()));
                }
                for pulse in [0, -17, 17] {
                    let mut commands = suffix.to_vec();
                    commands[0] = pulse;
                    controls.push((states[step], commands));
                }
                controls.push((states[step], suffix[..3].to_vec()));
                for (state, commands) in controls {
                    assert!(admitted(state, &commands).is_none());
                    assert!(bounded_dispatch(state, &commands, &mut IndexWork::default()).is_none());
                    assert!(gated_dispatch(state, &commands, &mut IndexWork::default(), policy).is_none());
                    refusal_controls += 1;
                }
            }
        }
        assert_eq!(at, STEPS);
    }
    assert_eq!(refusal_controls, 10);
    assert_eq!(fused_pushes + fallback, data.len() * STEPS);
    assert_eq!(fused + fallback, committed);
    println!(
        "GATE {{\"stage\":\"held\",\"panel\":\"{path}\",\"channels\":{},\"nativeAuthorityPushes\":{},        \"reachableStarts\":{},\"authorizedStarts\":{all_selected},\"selectedOutputFields\":{},        \"committedStarts\":{committed},\"committedOutputFields\":{},\"fallbackPushes\":{fallback},        \"fusedBlocks\":{fused},\"fusedPushes\":{fused_pushes},\"refusalsPerPath\":{refusal_controls},        \"original\":{},\"frozenIndex\":{},\"learnedGate\":{}}}",
        data.len(), data.len() * STEPS, data.len() * STEPS, all_selected * 8,
        committed * 8, original.json(), indexed.json(), learned.json()
    );
}

#[test]
fn study() {
    assert_eq!(RECIPES.len() + 1, WIDTHS);
    assert!(PREFIX_LINES.iter().all(|&(_, offset, bits)| bits <= 2 && offset % (1 << bits) == 0));
    let policy = train();
    for panel in HELD {
        grade(panel, &policy);
    }
}
