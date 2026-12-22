use soul_runtime::Context;

fn pulse(state: &mut u64, bound: u64) -> i8 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    let choice = *state % (2 * bound);
    if choice < bound {
        (choice + 1) as i8
    } else {
        -((choice - bound + 1) as i8)
    }
}

fn observe(label: &str, mut seed: u64, bound: u64) {
    for _ in 0..96 {
        let mut context = Context::default();
        for _ in 0..16 {
            let input = pulse(&mut seed, bound);
            let drive = i128::from(input) * (Context::SCALE / 8);
            let prior = context.readout().first();
            context.push(input).expect("the generated pulse is in bounds");
            let readout = context.readout();
            assert!(readout.heat() >= 0);
            assert_eq!(readout.supplied(),
                       readout.remaining() + readout.heat() + readout.discarded());
            println!("{label} {drive} {prior} {}", readout.first() - prior);
        }
    }
}

fn main() {
    observe("source", 9719, 4);
    observe("narrow", 83137, 4);
    observe("wide", 54559, 16);
}
