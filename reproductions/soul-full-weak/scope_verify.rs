//! Verify all eight Scope fields after learning only the target units.
mod machine;

use machine::{Channel, LAW_SCOPE};
use soul_runtime::{Scope, STEPS};

include!("coordinates.rs");
include!("inquiry_prefixes.rs");

fn known_prefix(bits: u32, depth: usize) -> bool {
    let calibrating = depth <= CALIBRATION_PREFIX.len()
        && CALIBRATION_PREFIX
            .iter()
            .take(depth)
            .fold(0_u32, |tag, &s| (tag << 1) | u32::from(s > 0))
            == bits;
    calibrating
        || INQUIRY_PREFIXES.iter().any(|path| {
            depth <= path.len()
                && path
                    .bytes()
                    .take(depth)
                    .fold(0_u32, |tag, s| (tag << 1) | u32::from(s == b'+'))
                    == bits
        })
}

fn check(native: Scope, learned: Channel, bits: u32, counts: &mut [usize; 3]) {
    let depth = native.readout().observations();
    if depth == STEPS {
        counts[2] += 1;
        return;
    }
    for choice in [false, true] {
        let symbol = if choice { 1 } else { -1 };
        let next_bits = (bits << 1) | u32::from(choice);
        let known = known_prefix(next_bits, depth + 1);
        let mut target = native;
        let mut state = learned;
        target.push(choice).unwrap();
        state.push(LAW_SCOPE, symbol).unwrap();
        let r = target.readout();
        assert_eq!(
            state.readout,
            [
                r.first(),
                r.second(),
                r.heat(),
                r.discarded(),
                r.supplied(),
                r.remaining(),
                r.observations() as i128,
                r.nonlinear() as i128
            ]
        );
        counts[usize::from(known)] += 1;
        check(target, state, next_bits, counts);
    }
}

fn main() {
    let mut counts = [0; 3];
    assert_eq!(LAW_SCOPE, SCOPE_IDENTIFIER);
    assert!(DRIVE > 0);
    check(Scope::default(), Channel::default(), 0, &mut counts);
    let [held, calibration, terminal] = counts;
    assert_eq!(held + calibration, (1 << (STEPS + 1)) - 2);
    assert!(calibration >= CALIBRATION_PREFIX.len());
    assert_eq!(terminal, 1 << STEPS);
    let [a, b] = [FIRST_AXIS[0], SECOND_AXIS[0]];
    assert_eq!(a, b);
    println!("{{\"heldScopePrefixes\":{held},\"usedAcquisitionPrefixes\":{calibration},\"terminalHistories\":{terminal},\"exactHeldReadoutValues\":{}}}",8*held);
}
