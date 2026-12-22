//! Exact learned WEAK motion, ledger and invariant dispatch.
#[path = "operator.rs"]
pub mod operator;

use operator::{Cell, Program, Refusal};

include!("tables.rs");
include!("generated.rs");

fn project<const N: usize>(weights: [i64; N], values: [i64; N]) -> Result<i64, Refusal> {
    let sum = weights
        .into_iter()
        .zip(values)
        .try_fold(0_i128, |sum, (w, v)| {
            sum.checked_add(i128::from(w) * i128::from(v))
                .ok_or(Refusal::Overflow)
        })?;
    i64::try_from(sum).map_err(|_| Refusal::Overflow)
}

fn flag(coordinate: i64) -> i128 {
    let index = EVENT_SWITCHES.partition_point(|(at, _)| *at <= coordinate);
    if index == 0 {
        START_FLAG
    } else {
        EVENT_SWITCHES[index - 1].1
    }
}

#[inline(never)]
pub fn effect(scope: u64, context: [i64; 4]) -> Result<[i128; 8], Refusal> {
    let [pulse, first, second, t] = context;
    if pulse == 0
        || pulse.unsigned_abs() > COMMAND_LIMIT
        || !(0..16).contains(&t)
        || first.unsigned_abs() > RESIDENT_BOUND
        || second.unsigned_abs() > RESIDENT_BOUND
    {
        return Err(Refusal::Domain);
    }
    let program = &PROGRAMS[0];
    let x = project(FIRST_AXIS, context)?;
    let u = program.evaluate(scope, x)?;
    let y = project(SECOND_AXIS, [pulse, first, second, t, u])?;
    let v = program.evaluate(scope, y)?;
    let [h, d, s, r, n] = learned_ledger([
        i128::from(pulse) * FEATURE_GAIN,
        x.into(),
        y.into(),
        u.into(),
        v.into(),
    ]);
    Ok([u.into(), v.into(), h, d, s, r, n, flag(x) + flag(y)])
}

#[derive(Clone, Copy, Default)]
pub struct Channel {
    pub readout: [i128; 8],
}

impl Channel {
    pub fn push(&mut self, scope: u64, pulse: i64) -> Result<(), Refusal> {
        let [a, b, _, _, _, _, count, _] = self.readout;
        let [u, v, h, d, s, r, n, f] = effect(scope, [pulse, a as i64, b as i64, count as i64])?;
        // Resident values stay in the native carrier/resident hull. The code
        // generator proves the ledger's intermediate bounds through 16 pushes.
        let delta = [u, v, h, d, s, 0, n, f];
        let mut next = self.readout;
        for (value, change) in next.iter_mut().zip(delta) {
            *value += change;
        }
        next[5] = r;
        if ENERGY_INVARIANT
            .iter()
            .zip(&next[2..6])
            .map(|(w, v)| w * v)
            .sum::<i128>()
            != 0
        {
            return Err(Refusal::Scope);
        }
        self.readout = next;
        Ok(())
    }
}
