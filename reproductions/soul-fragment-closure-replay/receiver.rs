//! Independent deterministic grade of the frozen PR 46 closure.
use super::*;
use soul_runtime::{Context, Error, STEPS};
use std::cell::Cell;

include!("itineraries.rs");

thread_local! {
    static CANDIDATE_ATTEMPTS: Cell<usize> = const { Cell::new(0) };
}

pub(super) fn count_candidate() {
    CANDIDATE_ATTEMPTS.set(CANDIDATE_ATTEMPTS.get() + 1);
}

type Shape = (usize, usize);
type Word = [i64; STEPS];

fn readout(context: &Context) -> Channel {
    let state = context.readout();
    Channel {
        readout: [
            state.first(),
            state.second(),
            state.heat(),
            state.discarded(),
            state.supplied(),
            state.remaining(),
            state.observations() as i128,
            state.nonlinear() as i128,
        ],
    }
}

fn region(slip: i128) -> usize {
    let q = Context::SCALE;
    assert!(slip % 4 == 0 && slip.abs() <= 4 * q);
    [
        slip >= -2 * q,
        7 * slip >= -12 * q,
        3 * slip >= -4 * q,
        3 * slip >= 4 * q,
        7 * slip >= 12 * q,
        slip >= 2 * q,
    ]
    .into_iter()
    .filter(|condition| *condition)
    .count()
}

fn native(word: &Word) -> ([Channel; STEPS + 1], [Shape; STEPS]) {
    let mut context = Context::default();
    let mut states = [readout(&context); STEPS + 1];
    let mut shape = [(0, 0); STEPS];
    for (step, &pulse) in word.iter().enumerate() {
        context.push(i8::try_from(pulse).unwrap()).unwrap();
        let before = states[step].readout;
        let after = readout(&context);
        let drive = i128::from(pulse) * (Context::SCALE / 8);
        let first_transfer = after.readout[0] - before[0];
        shape[step] = (region(drive - before[0]), region(drive - first_transfer - before[1]));
        states[step + 1] = after;
    }
    (states, shape)
}

fn words(path: &str) -> Vec<Word> {
    let commands: Vec<i64> = fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|line| line.parse().unwrap())
        .collect();
    let chunks = commands.chunks_exact(STEPS);
    assert!(chunks.remainder().is_empty());
    chunks.map(|chunk| chunk.try_into().unwrap()).collect()
}

#[derive(Default)]
struct Checks {
    exact_admissions: usize,
    dispatch_uses: usize,
    replay: Receipt,
    replay_candidate_attempts: usize,
    coverage: u64,
}

fn fresh_grade(path: &str) {
    let words = words(path);
    assert_eq!(words.len(), 384);
    let mut checks = Checks::default();
    CANDIDATE_ATTEMPTS.set(0);
    for word in &words {
        let (states, shape) = native(word);
        let mut at = 0;
        let mut committed = Channel::default();
        for step in 0..STEPS {
            let mut should_dispatch = None;
            for (index, (recipe, &itinerary)) in RECIPES.iter().zip(ITINERARIES).enumerate() {
                let expected = shape[step..].starts_with(itinerary);
                let actual = recipe.apply(LAW_SCOPE, states[step], &word[step..]);
                assert_eq!(
                    actual.is_some(), expected,
                    "admission in {path} for {word:?}, step {step}, recipe {index}"
                );
                if let Some(next) = actual {
                    assert_eq!(next.readout, states[step + recipe.length].readout);
                    should_dispatch.get_or_insert((next.readout, recipe.length));
                    checks.exact_admissions += 1;
                    checks.coverage |= 1 << index;
                }
            }
            let before = CANDIDATE_ATTEMPTS.get();
            let selected = admitted(states[step], &word[step..]);
            assert_eq!(selected.map(|(next, n)| (next.readout, n)), should_dispatch);
            checks.dispatch_uses += usize::from(selected.is_some());
            if step == at {
                // Every prior committed endpoint was checked against native.
                assert_eq!(committed.readout, states[at].readout);
                let n = if let Some((next, n)) = selected {
                    committed = next;
                    account(&mut checks.replay, &word[at..at + n]);
                    n
                } else {
                    committed.push(LAW_SCOPE, word[at]).unwrap();
                    1
                };
                checks.replay_candidate_attempts += CANDIDATE_ATTEMPTS.get() - before;
                at += n;
                assert_eq!(committed.readout, states[at].readout);
                checks.replay.exact_readout_values += 8;
            }
        }
        assert_eq!(at, STEPS);
    }
    let pushes = words.len() * STEPS;
    let trials = pushes * RECIPES.len();
    let replay = checks.replay;
    let fallback = pushes - replay.total_pushes_fused;
    println!(
        "RECEIPT {{\"fresh\":\"{path}\",\"channels\":{},\"nativePushes\":{pushes},\"reachableStarts\":{pushes},\"certificateChecks\":{trials},\"eligibleCertificates\":{},\"declinedCertificates\":{},\"recipesCovered\":{},\"certificateExactFields\":{},\"dispatchAdmits\":{},\"dispatchDeclines\":{},\"dispatchExactFields\":{},\"dispatchCandidateChecks\":{},\"fusedCalls\":{},\"fusedCallsByLength\":{:?},\"fusedPushes\":{},\"fusedCallsWithWordAbsentFromExposure\":{},\"fallbackCalls\":{fallback},\"committedBlocks\":{},\"committedExactFields\":{},\"committedDispatchCandidateChecks\":{}}}",
        words.len(),
        checks.exact_admissions,
        trials - checks.exact_admissions,
        checks.coverage.count_ones(),
        8 * checks.exact_admissions,
        checks.dispatch_uses,
        pushes - checks.dispatch_uses,
        8 * checks.dispatch_uses,
        CANDIDATE_ATTEMPTS.get(),
        replay.uses,
        replay.uses_by_length,
        replay.total_pushes_fused,
        replay.novel_words,
        fallback + replay.uses,
        replay.exact_readout_values,
        checks.replay_candidate_attempts,
    );
}

fn historical_grade(path: &str) {
    let rows = source_rows(path);
    CANDIDATE_ATTEMPTS.set(0);
    let (receipt, words) = replay(&rows);
    let fallback = rows.len() - receipt.total_pushes_fused;
    println!(
        "RECEIPT {{\"historical\":\"{path}\",\"channels\":{},\"nativePushes\":{},\"fusedCalls\":{},\"fusedCallsByLength\":{:?},\"fusedPushes\":{},\"fusedCallsWithWordAbsentFromExposure\":{},\"fallbackCalls\":{fallback},\"committedBlocks\":{},\"committedExactFields\":{},\"committedDispatchCandidateChecks\":{}}}",
        words.len(),
        rows.len(),
        receipt.uses,
        receipt.uses_by_length,
        receipt.total_pushes_fused,
        receipt.novel_words,
        fallback + receipt.uses,
        receipt.exact_readout_values,
        CANDIDATE_ATTEMPTS.get(),
    );
}

fn refusals() {
    // Positive control first, so each single mutation can demonstrate refusal.
    let mut witness_channels = 0;
    let mut witness_checks = 0;
    let (recipe, witness, commands) = words("pilot-commands.txt")
        .iter()
        .find_map(|word| {
            witness_channels += 1;
            let (states, _) = native(word);
            for step in 0..STEPS {
                for recipe in RECIPES {
                    let suffix = &word[step..];
                    witness_checks += 1;
                    if recipe.apply(LAW_SCOPE, states[step], suffix).is_some() {
                        return Some((recipe, states[step], suffix.to_vec()));
                    }
                }
            }
            None
        })
        .unwrap();
    assert!(recipe.apply(LAW_SCOPE, witness, &commands).is_some());
    assert!(recipe.apply(0, witness, &commands).is_none());
    for invalid in [0, -17, 17] {
        let mut changed = commands.clone();
        changed[recipe.length - 1] = invalid;
        assert!(recipe.apply(LAW_SCOPE, witness, &changed).is_none());
        let mut native = Context::default();
        let before = native;
        assert_eq!(native.push(invalid as i8), Err(Error::InvalidPulse));
        assert_eq!(native, before);
    }
    assert!(recipe.apply(LAW_SCOPE, witness, &commands[..recipe.length - 1]).is_none());

    for (field, invalid) in [(0, RESIDENT_LIMIT + 1), (2, -1), (6, 17), (7, -1)] {
        let mut changed = witness;
        changed.readout[field] = invalid;
        assert!(recipe.apply(LAW_SCOPE, changed, &commands).is_none());
    }
    for field in [4, 5] {
        let mut changed = witness;
        changed.readout[field] += 1;
        assert!(recipe.apply(LAW_SCOPE, changed, &commands).is_none());
    }
    let mut off_grid = witness;
    off_grid.readout[0] += 1;
    off_grid.readout[5] = off_grid.readout[0].pow(2) + off_grid.readout[1].pow(2);
    off_grid.readout[4] = off_grid.readout[2] + off_grid.readout[3] + off_grid.readout[5];
    assert!(!recipe.residue.allows(off_grid.readout[0], off_grid.readout[1]));
    assert!(recipe.apply(LAW_SCOPE, off_grid, &commands).is_none());

    let mut full_native = Context::default();
    for _ in 0..STEPS {
        full_native.push(1).unwrap();
    }
    let before = full_native;
    assert_eq!(full_native.push(1), Err(Error::Full));
    assert_eq!(full_native, before);
    let full_channel = readout(&full_native);
    assert!(recipe.apply(LAW_SCOPE, full_channel, &commands).is_none());
    CANDIDATE_ATTEMPTS.set(0);
    assert!(admitted(full_channel, &commands).is_none());
    assert!(admitted(witness, &[0, 1]).is_none());
    assert!(admitted(witness, &[1]).is_none());
    println!(
        "RECEIPT {{\"verifiedRefusals\":{{\"recipe\":13,\"indexedDispatch\":3,\"nativeAtomic\":4,\"witnessSearchChannels\":{witness_channels},\"witnessCertificateChecks\":{witness_checks},\"positiveRecipeControls\":1,\"refusalDispatchCandidateChecks\":{},\"nativeAcceptedPushes\":{}}}}}",
        CANDIDATE_ATTEMPTS.get(),
        (witness_channels + 1) * STEPS,
    );
}

#[test]
fn independent_receiver() {
    assert_eq!(RECIPES.len(), ITINERARIES.len());
    for (recipe, itinerary) in RECIPES.iter().zip(ITINERARIES) {
        assert_eq!(recipe.length, itinerary.len());
    }
    let rows = source_rows("pilot-authority.csv");
    let (exact, recipes_covered) = audit_every_program(&rows);
    assert_eq!(recipes_covered, RECIPES.len());
    println!(
        "RECEIPT {{\"pilot\":{{\"channels\":{},\"nativePushes\":{},\"certificateChecks\":{},\"eligibleCertificates\":{exact},\"declinedCertificates\":{},\"recipesCovered\":{recipes_covered},\"exactFields\":{},\"recipeAndDispatchDataBytes\":{}}}}}",
        rows.len() / STEPS,
        rows.len(),
        rows.len() / STEPS * (STEPS - 1) * RECIPES.len(),
        rows.len() / STEPS * (STEPS - 1) * RECIPES.len() - exact,
        8 * exact,
        size_of_val(RECIPES) + size_of_val(PREFIX_LINES) + size_of_val(DISPATCH_CUTS)
            + size_of_val(&FIRST_PAIR_MASKS) + size_of_val(&PREFIX_CLASS_MASKS)
    );
    refusals();
    historical_grade("held.csv");
    historical_grade("held-second.csv");
    fresh_grade("fresh-uniform.txt");
    fresh_grade("fresh-recurring.txt");
}
