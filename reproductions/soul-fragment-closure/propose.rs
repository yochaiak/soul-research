//! Generate ordinary WEAK channels from a recurring or fresh pulse vocabulary.
use soul_runtime::{Context, STEPS};

fn sample(state: &mut u64) -> u64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    *state
}

fn pulse(state: &mut u64) -> i8 {
    let index = (sample(state) % 32) as i8;
    if index < 16 {
        index - 16
    } else {
        index - 15
    }
}

fn emit(state: &mut Context, command: i8) {
    let before = *state.readout();
    state.push(command).unwrap();
    let after = state.readout();
    println!(
        "{command},{},{},{},{},{},{},{},{},{},{},{}",
        before.first(),
        before.second(),
        before.observations(),
        after.first() - before.first(),
        after.second() - before.second(),
        after.heat() - before.heat(),
        after.discarded() - before.discarded(),
        after.supplied() - before.supplied(),
        after.remaining(),
        after.observations() - before.observations(),
        after.nonlinear() - before.nonlinear(),
    );
}

fn main() {
    let mut args = std::env::args().skip(1);
    let mut vocabulary: u64 = args.next().unwrap().parse().unwrap();
    let mut sequence: u64 = args.next().unwrap().parse().unwrap();
    let channels: usize = args.next().unwrap().parse().unwrap();
    let words_only = args.next().as_deref() == Some("commands");
    let words: [[i8; 4]; 8] =
        std::array::from_fn(|_| std::array::from_fn(|_| pulse(&mut vocabulary)));
    for _ in 0..channels {
        let mut state = Context::default();
        for block in 0..STEPS / 4 {
            let index = sample(&mut sequence) as usize % words.len();
            for i in 0..4 {
                let command = if block % 2 == 0 {
                    pulse(&mut sequence)
                } else {
                    words[index][i]
                };
                if words_only {
                    println!("{command}");
                } else {
                    emit(&mut state, command);
                }
            }
        }
    }
}
