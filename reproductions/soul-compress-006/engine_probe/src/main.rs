use serde::Serialize;
use soul_runtime::{affine, polynomial};
use std::io::{self, Read};
use std::time::Instant;

const MAX_WORDS: usize = 64;
const BLOCK_WORDS: usize = 4;
const MAX_ATTEMPTS: usize = 34;

#[derive(Debug, PartialEq, Eq, Serialize)]
struct Proposal {
    scope: &'static str,
    start: usize,
    count: usize,
    degree: usize,
    coefficients: Vec<i64>,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize)]
struct Arm {
    attempted: usize,
    refused: usize,
    proposals: Vec<Proposal>,
}

fn integral(value: (i128, i128)) -> Option<i64> {
    if value.1 == 1 {
        i64::try_from(value.0).ok()
    } else {
        None
    }
}

fn differences(witness: &[i64]) -> Vec<i64> {
    let first = witness[1] - witness[0];
    let mut model = vec![witness[0], first];
    if witness.len() == 3 {
        model.push(witness[2] - witness[1] - first);
    }
    model
}

fn engine_fit(witness: &[u32]) -> Option<Vec<i64>> {
    let fitted = match witness {
        [first, second, support] => {
            let mut solver = affine::Moments::default();
            solver.push(0, i128::from(*first)).ok()?;
            solver.push(1, i128::from(*second)).ok()?;
            solver.push(2, i128::from(*support)).ok()?;
            let law = solver.infer().ok()?;
            vec![
                integral(law.evaluate(0).ok()?)?,
                integral(law.evaluate(1).ok()?)?,
            ]
        }
        [_, _, _, _] => {
            let mut solver = polynomial::Learner::default();
            for (index, value) in witness.iter().enumerate() {
                solver.push(index as i128, i128::from(*value)).ok()?;
            }
            let law = solver.infer().ok()?;
            vec![
                integral(law.evaluate(0).ok()?)?,
                integral(law.evaluate(1).ok()?)?,
                integral(law.evaluate(2).ok()?)?,
            ]
        }
        _ => return None,
    };
    Some(differences(&fitted))
}

fn conventional_fit(witness: &[u32]) -> Option<Vec<i64>> {
    let fitted: Vec<i64> = witness[..witness.len() - 1]
        .iter()
        .copied()
        .map(i64::from)
        .collect();
    Some(differences(&fitted))
}

fn matches_scope(coefficients: &[i64], values: &[u32]) -> bool {
    let origin = i128::from(coefficients[0]);
    let slope = i128::from(coefficients[1]);
    let curvature = i128::from(coefficients.get(2).copied().unwrap_or_default());
    values.iter().enumerate().all(|(index, &value)| {
        let i = index as i128;
        // Observed anchors are u32, so differences ≤ 2 * u32::MAX
        // and i ≤ 63 put this arithmetic comfortably inside i128.
        origin + i * slope + i * (i - 1) / 2 * curvature == i128::from(value)
    })
}

type Fit = fn(&[u32]) -> Option<Vec<i64>>;

fn probe_scope(arm: &mut Arm, scope: &'static str, start: usize, values: &[u32], fit: Fit) {
    for degree in 1..=2 {
        let witness_count = degree + 2;
        if values.len() < witness_count {
            continue;
        }
        arm.attempted += 1;
        let coefficients = fit(&values[..witness_count]);
        if let Some(coefficients) = coefficients.filter(|law| matches_scope(law, values)) {
            arm.proposals.push(Proposal {
                scope,
                start,
                count: values.len(),
                degree,
                coefficients,
            });
        } else {
            arm.refused += 1;
        }
    }
}

fn probe(values: &[u32], fit: Fit) -> Arm {
    let mut arm = Arm::default();
    probe_scope(&mut arm, "whole", 0, values, fit);
    for (block, words) in values.chunks_exact(BLOCK_WORDS).enumerate() {
        probe_scope(&mut arm, "group", block * BLOCK_WORDS, words, fit);
    }
    debug_assert!(arm.attempted <= MAX_ATTEMPTS);
    arm
}

#[derive(Serialize)]
struct Receipt {
    words: usize,
    engine: Arm,
    conventional: Arm,
    engine_ns: u128,
    conventional_ns: u128,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take((4 * MAX_WORDS + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 4 * MAX_WORDS || !bytes.len().is_multiple_of(4) {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid u32 word stream").into());
    }
    let words: Vec<u32> = bytes
        .chunks_exact(4)
        .map(|chunk| u32::from_le_bytes(chunk.try_into().unwrap()))
        .collect();
    let start = Instant::now();
    let engine = probe(&words, engine_fit);
    let engine_ns = start.elapsed().as_nanos();
    let start = Instant::now();
    let conventional = probe(&words, conventional_fit);
    let conventional_ns = start.elapsed().as_nanos();
    let result = Receipt {
        words: words.len(),
        engine,
        conventional,
        engine_ns,
        conventional_ns,
    };
    serde_json::to_writer(io::stdout().lock(), &result)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_affine_quadratic_and_rejection() {
        let fixtures = [
            (0..16).map(|i| 71 + 13 * i).collect::<Vec<u32>>(),
            (0u32..16)
                .map(|i| 3 + 17 * i + 5 * i * i.saturating_sub(1) / 2)
                .collect(),
            vec![u32::MAX, 0, 7, 42, 3, 1, 17],
            Vec::new(),
            vec![0, u32::MAX],
        ];
        for words in fixtures {
            assert_eq!(probe(&words, engine_fit), probe(&words, conventional_fit));
        }
    }

    #[test]
    fn cap_and_exact_four_sample_rejection() {
        let words: Vec<_> = (0..64).map(|i| 100 + i).collect();
        assert_eq!(probe(&words, engine_fit).attempted, MAX_ATTEMPTS);
        let result = probe(&[0, 1, 4, 9, 7, 9, 15, 28], engine_fit);
        assert_eq!(result.proposals.len(), 1);
        assert_eq!(result.proposals[0].coefficients, [0, 1, 2]);
        assert_eq!(result.refused, result.attempted - 1);
    }
}
