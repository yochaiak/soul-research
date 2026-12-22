//! A first-contact witness against an unrestricted degree-six fit.
use soul_runtime::Context;

fn first(pulse: i8) -> i128 {
    let mut native = Context::default();
    native.push(pulse).expect("legal context pulse");
    native.readout().first()
}

fn main() {
    let unit = Context::SCALE / 32;
    for pulse in 1..=7 {
        assert_eq!(first(pulse), 3 * i128::from(pulse) * unit);
        assert_eq!(first(-pulse), -first(pulse));
    }
    let actual = first(11);
    let extension = 33 * unit;
    assert_eq!(actual, 31 * unit);
    assert_eq!(first(-11), -actual);
    println!("{{\"axisFitObservations\":7,\"refutingObservation\":8,\"pulseInEighths\":11,\"actualInThirtySeconds\":{},\"extensionInThirtySeconds\":{},\"allSignsAgree\":true}}",
        actual / unit, extension / unit);
}
