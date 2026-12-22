//! Replay all eight public WEAK states with code generated from observations.
mod machine;

use machine::operator::Refusal;
use machine::{effect, Channel, LAW_SCOPE};
use std::fs;
use std::hint::black_box;
use std::time::Instant;

fn fixture(path: &str) -> Vec<[i128; 12]> {
    fs::read_to_string(path)
        .unwrap()
        .lines()
        .map(|line| {
            let mut values = line.split(',').map(|s| s.parse().unwrap());
            let row = std::array::from_fn(|_| values.next().unwrap());
            assert!(values.next().is_none());
            row
        })
        .collect()
}

fn main() {
    let held = fixture("held.csv");
    let forks = fixture("forks.csv");
    assert_eq!((held.len(), forks.len()), (8192, 24576));
    for train in held.chunks_exact(16) {
        let mut state = Channel::default();
        let mut expected = [0; 8];
        for row in train {
            assert_eq!(
                [state.readout[0], state.readout[1], state.readout[6]],
                row[1..4]
            );
            state.push(LAW_SCOPE, row[0] as i64).unwrap();
            for i in 0..8 {
                expected[i] = if i == 5 {
                    row[i + 4]
                } else {
                    expected[i] + row[i + 4]
                };
            }
            assert_eq!(state.readout, expected);
        }
        assert!(matches!(state.push(LAW_SCOPE, 1), Err(Refusal::Domain)));
        assert_eq!(state.readout, expected);
    }
    for row in &forks {
        let context = [row[0], row[1], row[2], row[3]].map(|v| i64::try_from(v).unwrap());
        assert_eq!(effect(LAW_SCOPE, context).unwrap(), row[4..]);
    }
    let mut out_of_scope = Channel::default();
    assert!(matches!(out_of_scope.push(0, 1), Err(Refusal::Scope)));
    assert!(matches!(
        out_of_scope.push(LAW_SCOPE, 0),
        Err(Refusal::Domain)
    ));
    assert_eq!(out_of_scope.readout, [0; 8]);
    assert!(matches!(
        effect(LAW_SCOPE, [1, 1, 0, 0]),
        Err(Refusal::Grid)
    ));

    let mut samples = std::array::from_fn::<_, 9, _>(|_| {
        let start = Instant::now();
        for _ in 0..64 {
            for train in held.chunks_exact(16) {
                let mut state = Channel::default();
                for row in train {
                    state
                        .push(black_box(LAW_SCOPE), black_box(row[0] as i64))
                        .unwrap();
                }
                black_box(state);
            }
        }
        start.elapsed().as_nanos() as f64 / (64 * held.len()) as f64
    });
    samples.sort_by(f64::total_cmp);
    println!("{{\"exactPrefixes\":{},\"exactForkedPushes\":{},\"readoutValues\":{},\"warmNanosecondsPerFullPush\":{:.2},\"sampleCalls\":{},\"samples\":9}}",
             held.len(),forks.len(),8*(held.len()+forks.len()),samples[4],64*held.len());
}
