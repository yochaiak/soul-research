//! Ordinary WEAK pushes exporting only public readings.
use soul_runtime::{Context, STEPS};

fn emit(context: &mut Context, pulse: i8) {
    let before = *context.readout();
    context.push(pulse).expect("legal command within channel");
    let after = context.readout();
    println!(
        "{pulse},{},{},{},{},{},{},{},{},{},{},{}",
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
    let mut seed: u64 = args.next().unwrap().parse().unwrap();
    let channels: usize = args.next().unwrap().parse().unwrap();
    let fork = args.next().as_deref() == Some("fork");

    for _ in 0..channels {
        let mut context = Context::default();
        for _ in 0..STEPS {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            let index = (seed % 32) as i8;
            let pulse = if index < 16 { index - 16 } else { index - 15 };
            if fork {
                for candidate in (-16..=16).filter(|&candidate| candidate != 0) {
                    let mut sibling = context;
                    emit(&mut sibling, candidate);
                }
                context.push(pulse).expect("legal continuation");
            } else {
                emit(&mut context, pulse);
            }
        }
    }
}
