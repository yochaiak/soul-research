use soul_runtime::{affine, polynomial};
use std::env;
use std::io::{self, Read, Write};

const MAX_SAMPLES: usize = 4096;
const BLOCK_SAMPLES: usize = 64;
const HEADER: usize = 8;
const MAX_ARCHIVE: usize = HEADER + MAX_SAMPLES * 4 + MAX_SAMPLES / BLOCK_SAMPLES;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Differences {
    initial: i64,
    first: i64,
    second: i64,
}

impl Differences {
    fn from_samples(initial: i64, next: i64, third: Option<i64>) -> Self {
        let first = next - initial;
        let second = third.map_or(0, |third| third - next - first);
        Self {
            initial,
            first,
            second,
        }
    }

    fn at(self, index: usize) -> Option<i32> {
        let i = index as i128;
        let value = i128::from(self.initial)
            + i128::from(self.first) * i
            + i128::from(self.second) * i * (i - 1) / 2;
        value.try_into().ok()
    }

    fn matches(self, block: &[i32]) -> bool {
        block
            .iter()
            .enumerate()
            .all(|(i, &y)| self.at(i) == Some(y))
    }
}

fn integral((value, denominator): (i128, i128)) -> Option<i64> {
    if denominator != 1 {
        return None;
    }
    i32::try_from(value).ok().map(i64::from)
}

fn learned_affine(block: &[i32]) -> Option<Differences> {
    let mut moments = affine::Moments::default();
    for (i, &sample) in block.iter().enumerate() {
        moments.push(i as i128, i128::from(sample)).ok()?;
    }
    let law = moments.infer().ok()?;
    let initial = integral(law.evaluate(0).ok()?)?;
    let next = integral(law.evaluate(1).ok()?)?;
    Some(Differences::from_samples(initial, next, None))
}

fn learned_quadratic(block: &[i32]) -> Option<Differences> {
    let mut learner = polynomial::Learner::default();
    for (i, &sample) in block.iter().enumerate() {
        learner.push(i as i128, i128::from(sample)).ok()?;
    }
    let law = learner.infer().ok()?;
    let initial = integral(law.evaluate(0).ok()?)?;
    let next = integral(law.evaluate(1).ok()?)?;
    let third = integral(law.evaluate(2).ok()?)?;
    Some(Differences::from_samples(initial, next, Some(third)))
}

fn fixed_difference_fit(block: &[i32], quadratic: bool) -> Option<Differences> {
    let third = quadratic.then(|| i64::from(block[2]));
    let model = Differences::from_samples(i64::from(block[0]), i64::from(block[1]), third);
    model.matches(block).then_some(model)
}

fn select(block: &[i32], engine: bool) -> Option<(u8, Differences)> {
    let literal_bytes = block.len() * 4;
    if literal_bytes > 16 {
        let affine = if engine {
            learned_affine(block)
        } else {
            fixed_difference_fit(block, false)
        };
        if let Some(law) = affine {
            return Some((1, law));
        }
    }
    if literal_bytes > 24 {
        let quadratic = if engine {
            learned_quadratic(block)
        } else {
            fixed_difference_fit(block, true)
        };
        if let Some(law) = quadratic {
            return Some((2, law));
        }
    }
    None
}

fn encode(data: &[u8], engine: bool) -> io::Result<Vec<u8>> {
    let chunks = data.chunks_exact(4);
    if !chunks.remainder().is_empty() || chunks.len() > MAX_SAMPLES {
        return Err(invalid());
    }
    let samples: Vec<_> = chunks
        .map(|x| i32::from_le_bytes(x.try_into().unwrap()))
        .collect();
    let mut archive = b"SCL1".to_vec();
    archive.extend_from_slice(&(samples.len() as u32).to_le_bytes());
    for block in samples.chunks(BLOCK_SAMPLES) {
        if let Some((mode, law)) = select(block, engine) {
            archive.push(mode);
            archive.extend_from_slice(&law.initial.to_le_bytes());
            archive.extend_from_slice(&law.first.to_le_bytes());
            if mode == 2 {
                archive.extend_from_slice(&law.second.to_le_bytes());
            }
        } else {
            archive.push(0);
            for sample in block {
                archive.extend_from_slice(&sample.to_le_bytes());
            }
        }
    }
    Ok(archive)
}

fn take<const N: usize>(data: &mut &[u8]) -> io::Result<[u8; N]> {
    let chunk = data.get(..N).ok_or_else(invalid)?;
    *data = &data[N..];
    chunk.try_into().map_err(|_| invalid())
}

fn invalid() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "invalid COMPRESS-002 frame or input",
    )
}

fn decode(mut archive: &[u8]) -> io::Result<Vec<u8>> {
    if &take::<4>(&mut archive)? != b"SCL1" {
        return Err(invalid());
    }
    let length = u32::from_le_bytes(take(&mut archive)?) as usize;
    if length > MAX_SAMPLES {
        return Err(invalid());
    }
    let mut output = Vec::with_capacity(length * 4);
    for start in (0..length).step_by(BLOCK_SAMPLES) {
        let count = (length - start).min(BLOCK_SAMPLES);
        match take::<1>(&mut archive)?[0] {
            0 => {
                let bytes = count * 4;
                output.extend_from_slice(archive.get(..bytes).ok_or_else(invalid)?);
                archive = &archive[bytes..];
            }
            mode @ (1 | 2) => {
                let initial = i64::from_le_bytes(take(&mut archive)?);
                let first = i64::from_le_bytes(take(&mut archive)?);
                let second = if mode == 2 {
                    i64::from_le_bytes(take(&mut archive)?)
                } else {
                    0
                };
                let law = Differences {
                    initial,
                    first,
                    second,
                };
                for i in 0..count {
                    output.extend_from_slice(&law.at(i).ok_or_else(invalid)?.to_le_bytes());
                }
            }
            _ => return Err(invalid()),
        }
    }
    if !archive.is_empty() {
        return Err(invalid());
    }
    Ok(output)
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin()
        .take((MAX_ARCHIVE + 1) as u64)
        .read_to_end(&mut input)?;
    if input.len() > MAX_ARCHIVE {
        return Err(invalid());
    }
    let output = match env::args().nth(1).as_deref() {
        Some("engine") => encode(&input, true)?,
        Some("conventional") => encode(&input, false)?,
        Some("decode") => decode(&input)?,
        _ => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "use engine, conventional or decode",
            ))
        }
    };
    io::stdout().write_all(&output)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_classifiers_use_identical_exact_programs() {
        for (mode, data) in [
            (1, (0..64).map(|i| 5 - 3 * i).collect::<Vec<i32>>()),
            (2, (0..64).map(|i| i * (i + 1) / 2).collect()),
            (0, (0..64).map(|i| i * i * i).collect()),
        ] {
            let bytes: Vec<_> = data.iter().flat_map(|x| x.to_le_bytes()).collect();
            let engine = encode(&bytes, true).unwrap();
            let conventional = encode(&bytes, false).unwrap();
            assert_eq!(engine[HEADER], mode);
            assert_eq!(conventional, engine);
            assert_eq!(decode(&engine).unwrap(), bytes);
            assert!(decode(&engine[..engine.len() - 1]).is_err());
            let mut extra = engine.clone();
            extra.push(0);
            assert!(decode(&extra).is_err());
        }
    }
}
