//! Execute one acquired contact procedure through both learned projections.
mod operator;

use operator::{Cell, Program, Refusal};
use std::fs;
use std::hint::black_box;
use std::mem::size_of;
use std::time::Instant;

include!("tables.rs");
include!("axes.rs");

fn project<const N: usize>(axis: [i64; N], context: [i64; N]) -> Result<i64, Refusal> {
    let value = axis
        .into_iter()
        .zip(context)
        .try_fold(0_i128, |value, (a, x)| {
            value
                .checked_add(i128::from(a) * i128::from(x))
                .ok_or(Refusal::Overflow)
        })?;
    i64::try_from(value).map_err(|_| Refusal::Overflow)
}

#[inline(never)]
fn apply(scope: u64, context: [i64; 4]) -> Result<(i64, i64), Refusal> {
    let [pulse, first, second, history] = context;
    let resident_bound = 1_u64 << 38;
    if pulse == 0
        || pulse.unsigned_abs() > 16
        || !(0..16).contains(&history)
        || first.unsigned_abs() > resident_bound
        || second.unsigned_abs() > resident_bound
    {
        return Err(Refusal::Domain);
    }
    let contact = &PROGRAMS[0];
    let a = contact.evaluate(scope, project(FIRST_AXIS, context)?)?;
    let b = contact.evaluate(
        scope,
        project(SECOND_AXIS, [pulse, first, second, history, a])?,
    )?;
    Ok((a, b))
}

fn read(path: &str) -> Vec<[i64; 6]> {
    fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|line| {
            let fields = line
                .split(',')
                .map(|x| x.parse().unwrap())
                .collect::<Vec<_>>();
            fields.try_into().unwrap()
        })
        .collect()
}

fn main() {
    let held = read("holdout.csv");
    let forks = read("legal-forks.csv");
    assert_eq!((held.len(), forks.len()), (8192, 24576));
    let mut memory = (0, 0);
    for &[pulse, first, second, history, a, b] in &held {
        if history == 0 {
            memory = (0, 0);
        }
        assert_eq!(memory, (first, second));
        let result = apply(1, [pulse, memory.0, memory.1, history]).unwrap();
        assert_eq!(result, (a, b));
        memory.0 += result.0;
        memory.1 += result.1;
    }
    for &[pulse, first, second, history, a, b] in &forks {
        assert_eq!(apply(1, [pulse, first, second, history]), Ok((a, b)));
    }
    assert_eq!(apply(0, [1, 0, 0, 0]), Err(Refusal::Scope));
    assert_eq!(apply(1, [0, 0, 0, 0]), Err(Refusal::Domain));
    assert_eq!(apply(1, [1, 1, 0, 0]), Err(Refusal::Grid));
    assert_eq!(apply(1, [16, -(1_i64 << 40), 0, 0]), Err(Refusal::Domain));
    let mut samples = [0.; 9];
    let calls_per_sample = 128 * held.len();
    for measurement in &mut samples {
        let start = Instant::now();
        for _ in 0..128 {
            for &[p, a, b, t, _, _] in &held {
                let _ = black_box(apply(black_box(1), black_box([p, a, b, t])));
            }
        }
        *measurement = start.elapsed().as_nanos() as f64 / calls_per_sample as f64;
    }
    samples.sort_by(f64::total_cmp);
    let size = size_of::<Program>()
        + PROGRAMS[0].cells.len() * size_of::<Cell>()
        + size_of_val(&FIRST_AXIS)
        + size_of_val(&SECOND_AXIS);
    println!("{{\"verifiedPushes\":{},\"verifiedForkedPushes\":{},\"verifiedContactOutputs\":{},\"scopeChecks\":4,\"cells\":{},\"operatorAndCoordinatesBytes\":{},\"timedPushesPerSample\":{},\"medianNanosecondsPerPush\":{:.2}}}",
             held.len(),forks.len(),2*(held.len()+forks.len()),PROGRAMS[0].cells.len(),size,
             calls_per_sample,samples[4]);
}
