//! Grade the frozen binding on hidden motion and observable frames after acquisition.
use soul_runtime::STEPS;

mod adapter;
mod operator;
use adapter::{Binding, NativeAdapter};
use operator::{Cell, Program};
include!("tables.rs");
include!("frozen.rs");

#[derive(Clone, Copy, Default)]
struct Motion {
    history: [[i64; 2]; STEPS + 1],
    depth: usize,
}

fn dot<const N: usize>(axis: [i64; N], values: [i64; N]) -> Option<i64> {
    let mut z = 0i128;
    for (coefficient, feature) in axis.into_iter().zip(values) {
        z = z.checked_add(i128::from(coefficient) * i128::from(feature))?;
    }
    i64::try_from(z).ok()
}

impl Motion {
    fn step(mut self, label: i64) -> Option<Self> {
        let symbol = LEARNED_LABELS.iter().position(|n| *n == label)?;
        if self.depth >= STEPS {
            return None;
        }
        let command = if symbol == 0 { -1 } else { 1 };
        let depth = self.depth;
        let [a, b] = self.history[depth];
        let x = dot(FIRST_AXIS, [command, a, b, depth as i64])?;
        let t = PROGRAMS[0].evaluate(SCOPE_IDENTIFIER, x).ok()?;
        let y = dot(SECOND_AXIS, [command, a, b, depth as i64, t])?;
        let u = PROGRAMS[0].evaluate(SCOPE_IDENTIFIER, y).ok()?;
        self.depth += 1;
        self.history[self.depth] = [a.checked_add(t)?, b.checked_add(u)?];
        Some(self)
    }

    fn visible(&self) -> [i64; 2] {
        std::array::from_fn(|i| {
            self.history[self.depth.saturating_sub(LEARNED_LAGS[i])][LEARNED_AXES[i]]
                + LEARNED_OFFSETS[i]
        })
    }
}

#[derive(Default)]
struct Grade {
    prefixes: usize,
    observed_during_acquisition: usize,
    terminal: usize,
    gauge: usize,
}

fn walk(
    binding: Binding,
    native: NativeAdapter,
    reflected: NativeAdapter,
    motion: Motion,
    is_calibration: bool,
    grade: &mut Grade,
) {
    if motion.depth == STEPS {
        grade.terminal += 1;
        return;
    }
    for (i, label) in binding.labels.into_iter().enumerate() {
        let mut current = native;
        let mut mirror = reflected;
        let supplied = current.accept(binding, label);
        let mirror_supplied = mirror.accept(binding, binding.labels[1 - i]);
        let expected = current.physical();
        let next = motion.step(label).expect("qualified acquired binding");
        let actual = next.history[next.depth];
        assert_eq!(actual, expected);
        assert_eq!(next.visible(), current.visible(binding));
        assert_eq!(supplied, i128::from(DRIVE) * i128::from(DRIVE));

        // With sensor sign unbound, simultaneous inversion of both sensor signs
        // and command polarity gives the same observable data.
        assert_eq!(mirror.physical(), [-expected[0], -expected[1]]);
        assert_eq!(mirror_supplied, supplied);
        let rest_readings = NativeAdapter::default().visible(binding);
        let opposite = mirror.visible(binding);
        assert_eq!(
            current.visible(binding),
            std::array::from_fn(|k| 2 * rest_readings[k] - opposite[k])
        );
        grade.gauge += 1;

        grade.prefixes += 1;
        let used = is_calibration && CALIBRATION_PREFIX.get(motion.depth).copied() == Some(label);
        grade.observed_during_acquisition += usize::from(used);
        walk(binding, current, mirror, next, used, grade);
    }
}

fn main() {
    let seed = std::env::args().nth(1).unwrap().parse().unwrap();
    let binding = Binding::generated(seed);
    let zero = NativeAdapter::default();
    assert_eq!(zero.visible(binding), Motion::default().visible());
    assert_eq!(binding.labels, LEARNED_LABELS);
    assert!(Motion::default().step(i64::MAX).is_none());
    assert!(Motion {
        depth: STEPS,
        ..Motion::default()
    }
    .step(LEARNED_LABELS[0])
    .is_none());
    let mut grade = Grade::default();
    walk(binding, zero, zero, Motion::default(), true, &mut grade);
    assert_eq!(grade.terminal, 1usize << STEPS);
    assert_eq!(grade.prefixes, 2 * grade.terminal - 2);
    assert_eq!(grade.observed_during_acquisition, CALIBRATION_PREFIX.len());
    assert_eq!(grade.gauge, grade.prefixes);
    let held = grade.prefixes - grade.observed_during_acquisition;
    println!(
        "{{\"heldPrefixes\":{held},\"heldTrueStates\":{held},\"heldObservableFrames\":{held},\"heldTrueContactOutputs\":{},\"heldObservableValues\":{},\"terminalHistories\":{},\"gaugeWitnessPrefixes\":{},\"invalidCommandRefused\":true,\"fullHorizonRefused\":true}}",
        2*held,2*held,grade.terminal,grade.gauge
    );
}
