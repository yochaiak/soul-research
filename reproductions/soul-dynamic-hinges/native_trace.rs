//! Feed ordinary authored legal pulse traces from the published WEAK Context.
use soul_runtime::{Context, STEPS};

fn main() {
    let initial: u64 = std::env::args().nth(1).unwrap().parse().unwrap();
    let count: usize = std::env::args().nth(2).unwrap().parse().unwrap();
    let mut state = initial;
    for _ in 0..count {
        let mut context = Context::default();
        for _ in 0..STEPS {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            let index = (state % 32) as i8;
            let pulse = if index < 16 { index - 16 } else { index - 15 };
            let old_first = context.readout().first() as i64;
            let slip = (i64::from(pulse) * Context::SCALE as i64 / 8) - old_first;
            context.push(pulse).expect("valid WEAK command");
            let transfer = context.readout().first() as i64 - old_first;
            assert_eq!(slip % 4, 0);
            println!("{},{transfer}", slip / 4);
        }
    }
}
