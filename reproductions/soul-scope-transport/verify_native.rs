//! Exercise the frozen Scope projection and acquired compiled law on every legal prefix.
use soul_runtime::{Scope, STEPS};

mod operator;
use operator::{Cell, Program};
include!("tables.rs");
include!("coordinates.rs");

#[derive(Clone, Copy, Default)]
struct Motion {
    first: i64,
    second: i64,
    depth: usize,
}

#[derive(Debug, PartialEq, Eq)]
enum Refused {
    Scope,
    Grid,
    Precision,
}

fn project<const N: usize>(axis: [i64; N], values: [i64; N]) -> Result<i64, Refused> {
    let mut z = 0i128;
    for (coefficient, feature) in axis.into_iter().zip(values) {
        z = z
            .checked_add(i128::from(coefficient) * i128::from(feature))
            .ok_or(Refused::Precision)?;
    }
    i64::try_from(z).map_err(|_| Refused::Precision)
}

fn activation(raw: i64) -> Result<i64, Refused> {
    PROGRAMS[0]
        .evaluate(SCOPE_IDENTIFIER, raw)
        .map_err(|reason| {
            if reason == operator::Refusal::Grid {
                Refused::Grid
            } else {
                Refused::Precision
            }
        })
}

impl Motion {
    fn contact(self, input: i64) -> Result<Self, Refused> {
        if (input != 1 && input != -1)
            || self.depth >= STEPS
            || self.first.unsigned_abs() > DRIVE.unsigned_abs()
            || self.second.unsigned_abs() > DRIVE.unsigned_abs()
        {
            return Err(Refused::Scope);
        }
        let d = self.depth as i64;
        let x = project(FIRST_AXIS, [input, self.first, self.second, d])?;
        let da = activation(x)?;
        let y = project(SECOND_AXIS, [input, self.first, self.second, d, da])?;
        let db = activation(y)?;
        Ok(Self {
            first: self.first.checked_add(da).ok_or(Refused::Precision)?,
            second: self.second.checked_add(db).ok_or(Refused::Precision)?,
            depth: self.depth + 1,
        })
    }
}

#[derive(Default)]
struct Counts {
    all: usize,
    withheld_from_holdout: usize,
    sampled_leaves: usize,
    nonintegral_slips: usize,
}

fn verify(native: Scope, derived: Motion, calibration_prefix: bool, counts: &mut Counts) {
    if derived.depth == STEPS {
        counts.sampled_leaves += 1;
        return;
    }
    let index = derived.depth;
    for command in [false, true] {
        let input = if command { 1 } else { -1 };
        let seen_during_calibration =
            calibration_prefix && CALIBRATION_PREFIX.get(index).copied() == Some(input);
        let mut next_native = native;
        let energy_before = native.readout().supplied();
        next_native
            .push(command)
            .expect("legal native Scope prefix");
        let expected = next_native.readout();
        let x = project(
            FIRST_AXIS,
            [input, derived.first, derived.second, index as i64],
        )
        .unwrap();
        let da = expected.first() - i128::from(derived.first);
        let y = project(
            SECOND_AXIS,
            [
                input,
                derived.first,
                derived.second,
                index as i64,
                i64::try_from(da).unwrap(),
            ],
        )
        .unwrap();
        counts.nonintegral_slips += usize::from(x % 4 != 0) + usize::from(y % 4 != 0);
        let next = derived
            .contact(input)
            .expect("compiled Scope projection must qualify");
        assert_eq!(i128::from(next.first), expected.first());
        assert_eq!(i128::from(next.second), expected.second());
        assert_eq!(next.depth, expected.observations());
        let drive = i128::from(DRIVE);
        assert_eq!(expected.supplied() - energy_before, drive * drive);
        counts.all += 1;
        if seen_during_calibration {
            counts.withheld_from_holdout += 1;
        }
        verify(next_native, next, seen_during_calibration, counts);
    }
}

fn main() {
    let mut counts = Counts::default();
    verify(Scope::default(), Motion::default(), true, &mut counts);
    assert_eq!(counts.all, (1usize << (STEPS + 1)) - 2);
    assert_eq!(counts.withheld_from_holdout, CALIBRATION_PREFIX.len());
    assert_eq!(counts.nonintegral_slips, 0);
    assert!(matches!(Motion::default().contact(0), Err(Refused::Scope)));
    assert!(matches!(
        Motion {
            depth: STEPS,
            ..Motion::default()
        }
        .contact(1),
        Err(Refused::Scope)
    ));
    assert!(matches!(
        Motion {
            first: DRIVE + 1,
            ..Motion::default()
        }
        .contact(1),
        Err(Refused::Scope)
    ));
    assert!(matches!(
        Motion {
            first: 1,
            ..Motion::default()
        }
        .contact(1),
        Err(Refused::Grid)
    ));
    assert_eq!(
        PROGRAMS[0].evaluate(SCOPE_IDENTIFIER + 1, 0),
        Err(operator::Refusal::Scope)
    );
    let held = counts.all - counts.withheld_from_holdout;
    let bytes = std::mem::size_of::<Program>()
        + std::mem::size_of_val(PROGRAMS[0].cells)
        + std::mem::size_of_val(&FIRST_AXIS)
        + std::mem::size_of_val(&SECOND_AXIS);
    println!("{{\"allVerifiedNonemptyPrefixes\":{},\"heldPrefixesAfterExcludingCalibration\":{},\"heldContactOutputs\":{},\"terminalHistories\":{},\"everySlipOnQuarterLattice\":true,\"nonintegralSlipCount\":{},\"invalidInputsRefused\":5,\"operatorAndCoordinatesBytes\":{},\"cells\":{}}}",
             counts.all, held, 2*held, counts.sampled_leaves, counts.nonintegral_slips,
             bytes, PROGRAMS[0].cells.len());
}
