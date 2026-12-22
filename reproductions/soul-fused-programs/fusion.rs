//! Execute a terminal SOUL batch from learned guarded affine and quadratic forms.
mod machine;

use machine::{Channel, LAW_SCOPE};
use std::fs;
use std::hint::black_box;
use std::mem::{size_of, size_of_val};
use std::time::Instant;

#[derive(Clone, Copy)]
struct Affine {
    c: [i64; 3],
    shift: u32,
}

impl Affine {
    fn numerator(self, a: i128, b: i128) -> i128 {
        i128::from(self.c[0]) + i128::from(self.c[1]) * a + i128::from(self.c[2]) * b
    }

    fn integral(self, a: i128, b: i128) -> Option<i128> {
        let value = self.numerator(a, b);
        (value & ((1_i128 << self.shift) - 1) == 0).then_some(value >> self.shift)
    }
}

struct Quad {
    constant: i128,
    terms: [i64; 5],
    shift: u32,
}

impl Quad {
    fn integral(&self, a: i128, b: i128) -> Option<i128> {
        let [u, v, aa, ab, bb] = self.terms.map(i128::from);
        let value = self.constant + u * a + v * b + aa * a * a + ab * a * b + bb * b * b;
        (value & ((1_i128 << self.shift) - 1) == 0).then_some(value >> self.shift)
    }
}

struct Congruence {
    a0: i64,
    b0: i64,
    step: i64,
    a_bits: u32,
    b_bits: u32,
}

impl Congruence {
    fn allows(&self, a: i128, b: i128) -> bool {
        let difference = a - i128::from(self.a0);
        if difference & ((1_i128 << self.a_bits) - 1) != 0 {
            return false;
        }
        let y = b - i128::from(self.b0) - i128::from(self.step) * (difference >> self.a_bits);
        y & ((1_i128 << self.b_bits) - 1) == 0
    }
}

struct Recipe {
    key: u32,
    len: usize,
    first: Affine,
    second: Affine,
    heat: Quad,
    supply: i128,
    events: i128,
    residue: Congruence,
    cuts: &'static [(i64, i64, i64)],
}

include!("recipes.rs");
include!("audit_origins.rs");

impl Recipe {
    fn apply(&self, scope: u64, start: Channel) -> Option<Channel> {
        let [a, b, h, d, s, r, t, f] = start.readout;
        if scope != LAW_SCOPE
            || !(-1_i128 << 38..=1_i128 << 38).contains(&a)
            || !(-1_i128 << 38..=1_i128 << 38).contains(&b)
            || !(0..=16 - self.len as i128).contains(&t)
            || [h, d, s, r].iter().any(|v| !(0..=1_i128 << 81).contains(v))
            || !(0..=2 * t).contains(&f)
            || r != a * a + b * b
            || h + d + r != s
            || !self.residue.allows(a, b)
            || self
                .cuts
                .iter()
                .any(|&(u, v, c)| i128::from(u) * a + i128::from(v) * b > i128::from(c))
        {
            return None;
        }
        // Compilation checked the maximum numerator of every form on the
        // signed resident envelope. The active guards prove all intermediate
        // contacts stay on their witnessed branches and on the quarter grid.
        let next_a = self.first.integral(a, b)?;
        let next_b = self.second.integral(a, b)?;
        let heat = self.heat.integral(a, b)?;
        if !(-1_i128 << 38..=1_i128 << 38).contains(&next_a)
            || !(-1_i128 << 38..=1_i128 << 38).contains(&next_b)
            || !(0..=self.supply + r).contains(&heat)
        {
            return None;
        }
        let remaining = next_a * next_a + next_b * next_b;
        let discarded = self.supply + r - heat - remaining;
        if discarded < 0 {
            return None;
        }
        Some(Channel {
            readout: [
                next_a,
                next_b,
                h + heat,
                d + discarded,
                s + self.supply,
                remaining,
                t + self.len as i128,
                f + self.events,
            ],
        })
    }
}

fn admitted(state: Channel, pulses: &[i64]) -> Option<(Channel, usize)> {
    let mut keys = [0_u32; 6];
    let mut n = 0;
    let mut last = 1_u32;
    for &p in pulses.iter().take(keys.len()) {
        if p == 0 || !(-16..=16).contains(&p) {
            break;
        }
        last = last * 33 + (p + 16) as u32;
        keys[n] = last;
        n += 1;
    }
    for &key in keys[..n].iter().skip(1).rev() {
        let index = RECIPES.partition_point(|recipe| recipe.key < key);
        for (i, recipe) in RECIPES[index..]
            .iter()
            .enumerate()
            .take_while(|(_, recipe)| recipe.key == key)
        {
            if let Some(next) = recipe.apply(LAW_SCOPE, state) {
                return Some((next, index + i));
            }
        }
    }
    None
}

fn snapshot(path: &str) -> Vec<[i128; 12]> {
    fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|row| {
            let mut fields = row.split(',').map(|x| x.parse().unwrap());
            let values = std::array::from_fn(|_| fields.next().unwrap());
            assert!(fields.next().is_none());
            values
        })
        .collect()
}

fn sequence(state: &mut Channel, pulses: &[i64]) {
    let mut offset = 0;
    while offset < pulses.len() {
        if let Some((next, index)) = admitted(*state, &pulses[offset..]) {
            *state = next;
            offset += RECIPES[index].len;
        } else {
            state.push(LAW_SCOPE, pulses[offset]).unwrap();
            offset += 1;
        }
    }
}

#[derive(Default, Clone, Copy)]
struct Counts {
    macro_calls: usize,
    source_new_contexts: usize,
    macro_pushes: usize,
    verified_readouts: usize,
}

fn validate(rows: &[[i128; 12]]) -> (Counts, Vec<[i64; 16]>) {
    let mut counts = Counts::default();
    let mut replay = Vec::new();
    for history in rows.chunks_exact(16) {
        let pulses: [i64; 16] = std::array::from_fn(|t| history[t][0] as i64);
        replay.push(pulses);
        let mut state = Channel::default();
        let mut observed = [0; 8];
        let mut offset = 0;
        while offset < 16 {
            let recipe_length;
            assert_eq!(state.readout[..2], history[offset][1..3]);
            if let Some((next, index)) = admitted(state, &pulses[offset..]) {
                let origin = (state.readout[0] as i64, state.readout[1] as i64);
                recipe_length = RECIPES[index].len;
                counts.macro_calls += 1;
                counts.macro_pushes += recipe_length;
                counts.source_new_contexts += usize::from(!AUDIT_ORIGINS[index].contains(&origin));
                state = next;
            } else {
                recipe_length = 1;
                state.push(LAW_SCOPE, pulses[offset]).unwrap();
            }
            for row in &history[offset..offset + recipe_length] {
                for (i, value) in observed.iter_mut().enumerate() {
                    *value = if i == 5 { row[9] } else { *value + row[i + 4] };
                }
            }
            assert_eq!(state.readout, observed);
            counts.verified_readouts += 8;
            offset += recipe_length;
        }
    }
    (counts, replay)
}

fn main() {
    let (held, time_panel) = validate(&snapshot("held.csv"));
    let (novel, _) = validate(&snapshot("novel.csv"));
    let first = &RECIPES[0];
    assert!(first.apply(0, Channel::default()).is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [1, 0, 0, 0, 1, 1, 0, 0]
            }
        )
        .is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [0, 0, 0, 0, 0, 0, 15, 0]
            }
        )
        .is_none());
    assert!(first
        .apply(
            LAW_SCOPE,
            Channel {
                readout: [0, 0, 0, 0, 1, 0, 0, 0]
            }
        )
        .is_none());
    let mut times = [0_f64; 9];
    for time in &mut times {
        let now = Instant::now();
        for _ in 0..48 {
            for pulses in &time_panel {
                let mut state = Channel::default();
                sequence(&mut state, black_box(pulses));
                black_box(state);
            }
        }
        *time = now.elapsed().as_nanos() as f64 / (48 * time_panel.len()) as f64;
    }
    times.sort_by(f64::total_cmp);
    let cut_bytes: usize = RECIPES.iter().map(|recipe| size_of_val(recipe.cuts)).sum();
    let origin_bytes: usize = AUDIT_ORIGINS.iter().map(|rows| size_of_val(*rows)).sum();
    println!("{{\"compiledPrograms\":{},\"recipeAndScopeBytes\":{},\"cutSizeBytes\":{},\"auditOriginsBytes\":{},\"held\":{{\"macroCalls\":{},\"newStarts\":{},\"macroPushes\":{},\"verifiedReadoutValues\":{}}},\"novel\":{{\"macroCalls\":{},\"newStarts\":{},\"macroPushes\":{},\"verifiedReadoutValues\":{}}},\"guardsExercised\":4,\"timedChannelsPerSample\":{},\"warmNanosecondsPerCompleteChannel\":{:.2}}}",
        RECIPES.len(),size_of_val(RECIPES)+cut_bytes,size_of::<(i64,i64,i64)>(),origin_bytes,
        held.macro_calls,held.source_new_contexts,held.macro_pushes,held.verified_readouts,
        novel.macro_calls,novel.source_new_contexts,novel.macro_pushes,novel.verified_readouts,
        48*time_panel.len(),times[4]);
}
