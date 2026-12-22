//! Record ordinary WEAK inputs and accessible pre-push state.
use soul_runtime::{Context, STEPS};

fn emit(context: &mut Context, pulse: i8) {
    let before = context.readout();
    let first = before.first();
    let second = before.second();
    let history = before.observations();
    context.push(pulse).expect("valid WEAK command");
    let after = context.readout();
    println!(
        "{pulse},{first},{second},{history},{},{}",
        after.first() - first,
        after.second() - second
    );
}

fn main() {
    let initial: u64 = std::env::args().nth(1).unwrap().parse().unwrap();
    let count: usize = std::env::args().nth(2).unwrap().parse().unwrap();
    let forks = std::env::args().nth(3).is_some_and(|arg| arg == "fork");
    let mut state = initial;
    for _ in 0..count {
        let mut context = Context::default();
        for _ in 0..STEPS {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            let index = (state % 32) as i8;
            let pulse = if index < 16 { index - 16 } else { index - 15 };
            if forks {
                let saved = context;
                for candidate in (-16..=16).filter(|&candidate| candidate != 0) {
                    emit(&mut context, candidate);
                    // Each alternative starts from the same actual prefix.
                    context = saved;
                }
                context.push(pulse).expect("valid continuation");
            } else {
                emit(&mut context, pulse);
            }
        }
    }
}
