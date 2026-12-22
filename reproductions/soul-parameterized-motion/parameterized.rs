//! Execute acquired trajectories with the actual input commands still free.
mod machine;
use machine::{Channel, LAW_SCOPE};
use std::fs;
use std::hint::black_box;
use std::mem::size_of_val;
use std::time::Instant;

const RESIDENT_LIMIT: i128 = 1_i128 << 38;

struct Congruence {
    a0: i64,
    b0: i64,
    step: i64,
    a_bits: u32,
    b_bits: u32,
}

impl Congruence {
    fn allows(&self, a: i128, b: i128) -> bool {
        let second_held = a - i128::from(self.a0);
        second_held & ((1_i128 << self.a_bits) - 1) == 0
            && (b - i128::from(self.b0) - i128::from(self.step) * (second_held >> self.a_bits))
                & ((1_i128 << self.b_bits) - 1)
                == 0
    }
}

type Fused = fn(&[i128; 8]) -> Option<(i128, i128, i128)>;

struct Recipe {
    class: usize,
    length: usize,
    events: i128,
    residue: Congruence,
    evaluate: Fused,
}

include!("programs.rs");
include!("audit_words.rs");

impl Recipe {
    fn apply(&self, scope: u64, start: Channel, pulses: &[i64]) -> Option<Channel> {
        let [a, b, h, d, s, r, t, f] = start.readout;
        if scope != LAW_SCOPE
            || pulses.len() < self.length
            || !(0..=16 - self.length as i128).contains(&t)
            || !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&a)
            || !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&b)
            || [h, d, s, r].iter().any(|v| !(0..=1_i128 << 81).contains(v))
            || !(0..=2 * t).contains(&f)
            || r != a * a + b * b
            || h + d + r != s
            || !self.residue.allows(a, b)
        {
            return None;
        }
        let mut inputs = [0_i128; 8];
        inputs[0] = a;
        inputs[1] = b;
        let mut supply_units = 0_i128;
        for (slot, &pulse) in inputs[2..].iter_mut().zip(&pulses[..self.length]) {
            if pulse == 0 || !(-16..=16).contains(&pulse) {
                return None;
            }
            let p = i128::from(pulse);
            *slot = p;
            supply_units += p * p;
        }
        let (a1, b1, heat) = (self.evaluate)(&inputs)?;
        let supply = SUPPLY_COEFFICIENT * supply_units;
        if !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&a1)
            || !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(&b1)
            || !(0..=supply + r).contains(&heat)
        {
            return None;
        }
        let remaining = a1 * a1 + b1 * b1;
        let discarded = supply + r - heat - remaining;
        if discarded < 0 {
            return None;
        }
        Some(Channel {
            readout: [
                a1,
                b1,
                h + heat,
                d + discarded,
                s + supply,
                remaining,
                t + self.length as i128,
                f + self.events,
            ],
        })
    }
}

fn admitted(state: Channel, pulses: &[i64]) -> Option<(Channel, usize)> {
    let pulse = i128::from(*pulses.first()?);
    if pulses.len() < 2
        || pulse == 0
        || !(-16..=16).contains(&pulse)
        || state.readout[..2]
            .iter()
            .any(|position| !(-RESIDENT_LIMIT..=RESIDENT_LIMIT).contains(position))
    {
        return None;
    }
    let [a, b, _, _, _, _, _, _] = state.readout;
    let x = i128::from(FIRST_PROJECTION[0]) * pulse + i128::from(FIRST_PROJECTION[1]) * a;
    if x & 3 != 0 {
        return None;
    }
    let first = DISPATCH_CUTS.partition_point(|&cut| i128::from(cut) <= x);
    let (slope, offset, bits) = PREFIX_LINES[first];
    let u = (i128::from(slope) * x + i128::from(offset)) >> bits;
    let [w_p, w_a, w_b, w_u] = SECOND_PROJECTION.map(i128::from);
    let y = w_p * pulse + w_a * a + w_b * b + w_u * u;
    let second = DISPATCH_CUTS.partition_point(|&cut| i128::from(cut) <= y);
    let class = first * PREFIX_LINES.len() + second;
    let start = RECIPES.partition_point(|r| r.class < class);
    for recipe in RECIPES[start..].iter().take_while(|r| r.class == class) {
        if let Some(value) = recipe.apply(LAW_SCOPE, state, pulses) {
            return Some((value, recipe.length));
        }
    }
    None
}

fn word_key(word: &[i64]) -> u32 {
    word.iter()
        .fold(1, |code, &pulse| code * 33 + (pulse + 16) as u32)
}

fn source_rows(path: &str) -> Vec<[i128; 12]> {
    fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|row| {
            let mut values = row.split(',').map(|s| s.parse().unwrap());
            let fields = std::array::from_fn(|_| values.next().unwrap());
            assert!(values.next().is_none());
            fields
        })
        .collect()
}

#[derive(Default)]
struct Receipt {
    uses: usize,
    total_pushes_fused: usize,
    novel_words: usize,
    novel_pushes_fused: usize,
    exact_readout_values: usize,
    uses_by_length: [usize; 7],
}

fn account(counts: &mut Receipt, word: &[i64]) {
    counts.uses += 1;
    counts.uses_by_length[word.len()] += 1;
    counts.total_pushes_fused += word.len();
    if EXPOSURE_WORDS[word.len()]
        .binary_search(&word_key(word))
        .is_err()
    {
        counts.novel_words += 1;
        counts.novel_pushes_fused += word.len();
    }
}

fn replay(rows: &[[i128; 12]]) -> (Receipt, Vec<[i64; 16]>) {
    let mut stats = Receipt::default();
    let mut workload = Vec::new();
    for channel in rows.chunks_exact(16) {
        let word: [i64; 16] = std::array::from_fn(|i| channel[i][0] as i64);
        workload.push(word);
        let mut state = Channel::default();
        let mut expected = [0; 8];
        let mut step = 0;
        while step < 16 {
            assert_eq!(state.readout[..2], channel[step][1..3]);
            let used = if let Some((next, n)) = admitted(state, &word[step..]) {
                state = next;
                account(&mut stats, &word[step..step + n]);
                n
            } else {
                state.push(LAW_SCOPE, word[step]).unwrap();
                1
            };
            for row in &channel[step..step + used] {
                for (i, value) in expected.iter_mut().enumerate() {
                    *value = if i == 5 { row[9] } else { *value + row[i + 4] };
                }
            }
            assert_eq!(state.readout, expected);
            stats.exact_readout_values += 8;
            step += used;
        }
    }
    (stats, workload)
}

fn sequence(pulses: &[i64]) -> Channel {
    let mut state = Channel::default();
    let mut offset = 0;
    while offset < pulses.len() {
        if let Some((next, n)) = admitted(state, &pulses[offset..]) {
            state = next;
            offset += n;
        } else {
            state.push(LAW_SCOPE, pulses[offset]).unwrap();
            offset += 1;
        }
    }
    state
}

fn main() {
    let (report, workload) = replay(&source_rows("held.csv"));
    let (second_held, second_workload) = replay(&source_rows("held-second.csv"));
    assert!(report.novel_words > 0 && second_held.novel_words > 0);
    let first = &RECIPES[0];
    let valid = [1, 1, 1, 1, 1, 1];
    let zeros = [0, 0, 0, 0, 0, 0];
    assert!(first.apply(0, Channel::default(), &valid).is_none());
    assert!(first.apply(LAW_SCOPE, Channel::default(), &zeros).is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [1, 0, 0, 0, 1, 1, 0, 0]
            },
            &valid
        )
        .is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [0, 0, 0, 0, 0, 0, 15, 0]
            },
            &valid
        )
        .is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [0, 0, 0, 0, 1, 0, 0, 0]
            },
            &valid
        )
        .is_none());
    assert!(admitted(
        Channel {
            readout: [0, i128::MAX, 0, 0, 0, 0, 0, 0]
        },
        &valid
    )
    .is_none());
    let mut timing = [0_f64; 9];
    for time in &mut timing {
        let now = Instant::now();
        for _ in 0..32 {
            for word in &workload {
                black_box(sequence(black_box(word)));
            }
        }
        *time = now.elapsed().as_nanos() as f64 / (32 * workload.len()) as f64;
    }
    timing.sort_by(f64::total_cmp);
    let bytes = size_of_val(RECIPES) + size_of_val(PREFIX_LINES) + size_of_val(DISPATCH_CUTS);
    print!(
        "{{\"programs\":{},\"recipeAndDispatchDataBytes\":{},\"scopeRefusals\":6,",
        RECIPES.len(),
        bytes
    );
    print!("\"held\":{{\"channels\":{},\"templateUses\":{},\"fusedPushes\":{},\"usesWithWordsAbsentFromExposure\":{},\"fusedPushesInAbsentWords\":{},\"verifiedReadoutValues\":{}}},",
        workload.len(),report.uses,report.total_pushes_fused,report.novel_words,report.novel_pushes_fused,report.exact_readout_values);
    print!("\"secondHeld\":{{\"channels\":{},\"templateUses\":{},\"fusedPushes\":{},\"usesWithWordsAbsentFromExposure\":{},\"fusedPushesInAbsentWords\":{},\"verifiedReadoutValues\":{}}},",
        second_workload.len(),second_held.uses,second_held.total_pushes_fused,second_held.novel_words,second_held.novel_pushes_fused,second_held.exact_readout_values);
    print!(
        "\"heldUsesByLength\":{:?},\"secondHeldUsesByLength\":{:?},",
        report.uses_by_length, second_held.uses_by_length
    );
    println!(
        "\"warmNanosecondsPerCompleteChannel\":{:.2},\"timedChannelsPerRun\":{}}}",
        timing[4],
        32 * workload.len()
    );
}
