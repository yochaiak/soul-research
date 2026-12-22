mod model;

use model::Model;
use serde::Serialize;
use std::env;
use std::fs::File;
use std::io::{self, Read, Write};
use std::time::Instant;
use zstd::bulk::{Compressor, Decompressor};

const MAGIC: &[u8; 4] = b"RPR1";
const ZSTD_VERSION: u32 = 10507;
const MAX_SAMPLES: usize = 4096;
const BLOCK_SAMPLES: usize = 64;
const SAMPLE_BYTES: usize = 4;
const FILE_HEADER_BYTES: usize = 12;
const BLOCK_HEADER_BYTES: usize = 3;
const MAX_INPUT_BYTES: usize = MAX_SAMPLES * SAMPLE_BYTES;
const MAX_ARCHIVE_BYTES: usize =
    FILE_HEADER_BYTES + (MAX_SAMPLES / BLOCK_SAMPLES) * (BLOCK_HEADER_BYTES + u16::MAX as usize);
const MISSING: i32 = i32::MIN;
const LITERAL: u8 = 0;
const DELTA: u8 = 1;
const DELTA2: u8 = 2;
const AFFINE: u8 = 3;
const QUADRATIC: u8 = 4;

#[derive(Clone, Copy, Debug)]
enum Arm {
    Literal,
    Delta,
    Delta2,
    Engine,
    Conventional,
    ForceQuadratic,
}

impl Arm {
    fn parse(arm: &str) -> Option<Self> {
        match arm {
            "literal" => Some(Self::Literal),
            "delta" => Some(Self::Delta),
            "delta2" => Some(Self::Delta2),
            "engine" => Some(Self::Engine),
            "conventional" => Some(Self::Conventional),
            "force-quadratic" => Some(Self::ForceQuadratic),
            _ => None,
        }
    }

    fn name(self) -> &'static str {
        match self {
            Self::Literal => "literal",
            Self::Delta => "delta",
            Self::Delta2 => "delta2",
            Self::Engine => "engine",
            Self::Conventional => "conventional",
            Self::ForceQuadratic => "force-quadratic",
        }
    }

    fn fixed_limit(self) -> u8 {
        match self {
            Self::Literal => LITERAL,
            Self::Delta => DELTA,
            _ => DELTA2,
        }
    }
}

#[derive(Debug, Serialize)]
struct FileTrace {
    arm: &'static str,
    zstandard_version: u32,
    input_bytes: usize,
    archive_bytes: usize,
    header_bytes: usize,
    blocks: Vec<BlockTrace>,
}

#[derive(Debug, Serialize)]
struct BlockTrace {
    index: usize,
    count: usize,
    selected_mode: u8,
    selected_anchor: Option<usize>,
    model_bytes: usize,
    residual_frame_bytes: usize,
    literal_payload_bytes: usize,
    payload_bytes: usize,
    header_bytes: usize,
    acquisition_ns: u128,
    selection_ns: u128,
    fit_attempts: usize,
    frame_evaluations: usize,
    proposals: Vec<ProposalTrace>,
}

#[derive(Debug, Serialize)]
struct ProposalTrace {
    mode: u8,
    anchor: Option<usize>,
    outcome: &'static str,
    coefficients: Option<Model>,
    payload_bytes: Option<usize>,
    model_bytes: usize,
    residual_frame_bytes: Option<usize>,
}

#[derive(Clone, Copy, Debug)]
struct Plan {
    mode: u8,
    anchor: Option<usize>,
    model: Option<Model>,
}

impl Plan {
    fn fixed(mode: u8) -> Self {
        Self {
            mode,
            anchor: None,
            model: None,
        }
    }

    fn trace(self, outcome: &'static str, payload_bytes: Option<usize>) -> ProposalTrace {
        let model_bytes = model_bytes(self.mode).unwrap();
        ProposalTrace {
            mode: self.mode,
            anchor: self.anchor,
            outcome,
            coefficients: self.model,
            payload_bytes,
            model_bytes,
            residual_frame_bytes: if self.mode == LITERAL {
                None
            } else {
                payload_bytes.map(|size| size - model_bytes)
            },
        }
    }

    fn predict(self, previous: &[i32], index: usize) -> i128 {
        match self.mode {
            DELTA | DELTA2 => {
                let last = if index > 0 {
                    i128::from(previous[index - 1])
                } else {
                    0
                };
                if self.mode == DELTA {
                    return last;
                }
                let older = if index > 1 {
                    i128::from(previous[index - 2])
                } else {
                    0
                };
                2 * last - older
            }
            AFFINE | QUADRATIC => self.model.unwrap().evaluate(index),
            _ => unreachable!("only encoded modes use a predictor"),
        }
    }
}

fn model_bytes(mode: u8) -> Option<usize> {
    match mode {
        LITERAL..=DELTA2 => Some(0),
        AFFINE => Some(16),
        QUADRATIC => Some(24),
        _ => None,
    }
}

fn invalid(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, reason)
}

fn samples(bytes: &[u8]) -> io::Result<Vec<i32>> {
    let chunks = bytes.chunks_exact(SAMPLE_BYTES);
    if chunks.len() > MAX_SAMPLES || !chunks.remainder().is_empty() {
        return Err(invalid(
            "expected at most 4096 complete little-endian i32 samples",
        ));
    }
    Ok(chunks
        .map(|bytes| i32::from_le_bytes(bytes.try_into().unwrap()))
        .collect())
}

fn fitted_plans(block: &[i32], arm: Arm, proposals: &mut Vec<ProposalTrace>) -> (Vec<Plan>, usize) {
    let Some(fit) = (match arm {
        Arm::Engine | Arm::ForceQuadratic => Some(model::engine as fn(_, _, _) -> _),
        Arm::Conventional => Some(model::conventional as fn(_, _, _) -> _),
        _ => None,
    }) else {
        return (Vec::new(), 0);
    };

    let mut plans: Vec<Plan> = Vec::new();
    let mut attempts = 0;
    for offset in [0, 4, 8, 12] {
        let Some(anchor) = block.get(offset..offset + 4) else {
            break;
        };
        let anchor: &[i32; 4] = anchor.try_into().unwrap();
        for mode in [AFFINE, QUADRATIC] {
            let mut plan = Plan {
                mode,
                anchor: Some(offset),
                model: None,
            };
            if anchor.contains(&MISSING) {
                proposals.push(plan.trace("missing-anchor", None));
                continue;
            }

            attempts += 1;
            match fit(anchor, offset, mode == QUADRATIC) {
                Ok(model) => {
                    plan.model = Some(model);
                    if plans
                        .iter()
                        .any(|prior| prior.mode == mode && prior.model == plan.model)
                    {
                        proposals.push(plan.trace("duplicate-model", None));
                    } else {
                        plans.push(plan);
                    }
                }
                Err(reason) => proposals.push(plan.trace(reason, None)),
            }
        }
    }
    (plans, attempts)
}

fn payload(block: &[i32], plan: Plan, compressor: &mut Compressor<'_>) -> io::Result<Vec<u8>> {
    if plan.mode == LITERAL {
        return Ok(block.iter().flat_map(|value| value.to_le_bytes()).collect());
    }

    let mut packed = Vec::new();
    if let Some(model) = plan.model {
        packed.extend_from_slice(&model.initial.to_le_bytes());
        packed.extend_from_slice(&model.first.to_le_bytes());
        if plan.mode == QUADRATIC {
            packed.extend_from_slice(&model.second.to_le_bytes());
        }
    }
    let residuals: Vec<u8> = block
        .iter()
        .enumerate()
        .flat_map(|(index, sample)| {
            let estimate = plan.predict(block, index);
            // Conversion to u32 reduces the exact i128 estimate modulo 2^32.
            (*sample as u32).wrapping_sub(estimate as u32).to_le_bytes()
        })
        .collect();
    packed.extend_from_slice(&compressor.compress(&residuals)?);
    Ok(packed)
}

fn encode(bytes: &[u8], arm: Arm) -> io::Result<(Vec<u8>, FileTrace)> {
    let input = samples(bytes)?;
    let mut compressor = Compressor::new(3)?;
    // The default one-shot frame declares the content size. No dictionary or
    // frame checksum is used. The RPR1 header charges its own CRC over samples.
    let mut archive = Vec::with_capacity(FILE_HEADER_BYTES + input.len() * SAMPLE_BYTES);
    let mut blocks = Vec::with_capacity(input.len().div_ceil(BLOCK_SAMPLES));
    archive.extend_from_slice(MAGIC);
    archive.extend_from_slice(&(input.len() as u32).to_le_bytes());
    archive.extend_from_slice(&crc32fast::hash(bytes).to_le_bytes());

    for (index, block) in input.chunks(BLOCK_SAMPLES).enumerate() {
        let literal_size = block.len() * SAMPLE_BYTES;
        let mut proposals = Vec::new();
        let acquisition_start = Instant::now();
        let (fitted, fit_attempts) = fitted_plans(block, arm, &mut proposals);
        let acquisition_ns = acquisition_start.elapsed().as_nanos();

        let selection_start = Instant::now();
        let fixed = (LITERAL..=arm.fixed_limit()).map(Plan::fixed);
        let forced = matches!(arm, Arm::ForceQuadratic);
        let mut best: Option<(Plan, Vec<u8>)> = None;
        let mut frame_evaluations = 0;
        for plan in fixed.chain(fitted) {
            let candidate = payload(block, plan, &mut compressor)?;
            if plan.mode != LITERAL {
                frame_evaluations += 1;
            }
            let size = candidate.len();
            if size > literal_size && !(forced && plan.mode == QUADRATIC) {
                proposals.push(plan.trace("larger-than-literal", Some(size)));
                continue;
            }
            if forced && plan.mode != QUADRATIC {
                proposals.push(plan.trace("excluded-by-diagnostic", Some(size)));
                continue;
            }

            proposals.push(plan.trace("eligible", Some(size)));
            let key = (size, plan.mode, plan.anchor);
            if best
                .as_ref()
                .is_none_or(|(prior, bytes)| key < (bytes.len(), prior.mode, prior.anchor))
            {
                best = Some((plan, candidate));
            }
        }

        let (plan, selected) = best.ok_or_else(|| invalid("no admissible diagnostic quadratic"))?;
        let size = u16::try_from(selected.len()).map_err(|_| invalid("block payload too large"))?;
        archive.push(plan.mode);
        archive.extend_from_slice(&size.to_le_bytes());
        archive.extend_from_slice(&selected);
        let model_bytes = model_bytes(plan.mode).unwrap();
        blocks.push(BlockTrace {
            index,
            count: block.len(),
            selected_mode: plan.mode,
            selected_anchor: plan.anchor,
            model_bytes,
            residual_frame_bytes: if plan.mode == LITERAL {
                0
            } else {
                selected.len() - model_bytes
            },
            literal_payload_bytes: if plan.mode == LITERAL {
                selected.len()
            } else {
                0
            },
            payload_bytes: selected.len(),
            header_bytes: BLOCK_HEADER_BYTES,
            acquisition_ns,
            selection_ns: selection_start.elapsed().as_nanos(),
            fit_attempts,
            frame_evaluations,
            proposals,
        });
    }

    let trace = FileTrace {
        arm: arm.name(),
        zstandard_version: zstd::zstd_safe::version_number(),
        input_bytes: bytes.len(),
        archive_bytes: archive.len(),
        header_bytes: FILE_HEADER_BYTES,
        blocks,
    };
    Ok((archive, trace))
}

fn take<'a>(data: &mut &'a [u8], count: usize) -> io::Result<&'a [u8]> {
    let Some((prefix, rest)) = data.split_at_checked(count) else {
        return Err(invalid("truncated RPR1 archive"));
    };
    *data = rest;
    Ok(prefix)
}

fn take_array<const N: usize>(data: &mut &[u8]) -> io::Result<[u8; N]> {
    Ok(take(data, N)?.try_into().unwrap())
}

fn decode(mut archive: &[u8]) -> io::Result<Vec<u8>> {
    if take(&mut archive, MAGIC.len())? != MAGIC {
        return Err(invalid("unsupported RPR1 header"));
    }
    let count = u32::from_le_bytes(take_array(&mut archive)?) as usize;
    if count > MAX_SAMPLES {
        return Err(invalid("RPR1 sample count exceeds the limit"));
    }
    let checksum = u32::from_le_bytes(take_array(&mut archive)?);
    let mut output = Vec::with_capacity(count * SAMPLE_BYTES);
    let mut decompressor = Decompressor::new()?;

    for start in (0..count).step_by(BLOCK_SAMPLES) {
        let count = (count - start).min(BLOCK_SAMPLES);
        let mode = take_array::<1>(&mut archive)?[0];
        let size = u16::from_le_bytes(take_array(&mut archive)?) as usize;
        let mut payload = take(&mut archive, size)?;
        let expected = count * SAMPLE_BYTES;
        if mode == LITERAL {
            if size != expected {
                return Err(invalid("literal block has the wrong payload length"));
            }
            output.extend_from_slice(payload);
            continue;
        }
        let model = match mode {
            DELTA | DELTA2 => None,
            AFFINE | QUADRATIC => Some(Model {
                initial: i64::from_le_bytes(take_array(&mut payload)?),
                first: i64::from_le_bytes(take_array(&mut payload)?),
                second: if mode == QUADRATIC {
                    i64::from_le_bytes(take_array(&mut payload)?)
                } else {
                    0
                },
            }),
            _ => return Err(invalid("unsupported RPR1 block mode")),
        };

        let frame_size = zstd::zstd_safe::find_frame_compressed_size(payload)
            .map_err(|_| invalid("malformed Zstandard residual frame"))?;
        if frame_size != payload.len() {
            return Err(invalid("trailing Zstandard data"));
        }
        let mut residuals = [0; BLOCK_SAMPLES * SAMPLE_BYTES];
        if decompressor.decompress_to_buffer(payload, &mut residuals[..expected])? != expected {
            return Err(invalid(
                "Zstandard residual length does not match the block",
            ));
        }

        let plan = Plan {
            mode,
            anchor: None,
            model,
        };
        let mut restored = [0; BLOCK_SAMPLES];
        for (index, bytes) in residuals[..expected].chunks_exact(SAMPLE_BYTES).enumerate() {
            let residual = u32::from_le_bytes(bytes.try_into().unwrap());
            let estimate = plan.predict(&restored, index);
            let sample = residual.wrapping_add(estimate as u32) as i32;
            restored[index] = sample;
            output.extend_from_slice(&sample.to_le_bytes());
        }
    }
    if !archive.is_empty() {
        return Err(invalid("trailing RPR1 bytes"));
    }
    if crc32fast::hash(&output) != checksum {
        return Err(invalid("RPR1 checksum mismatch"));
    }
    Ok(output)
}

fn read_input(limit: usize) -> io::Result<Vec<u8>> {
    let mut input = Vec::new();
    io::stdin()
        .lock()
        .take((limit + 1) as u64)
        .read_to_end(&mut input)?;
    if input.len() > limit {
        return Err(invalid("input exceeds RPR1 limit"));
    }
    Ok(input)
}

fn main() -> io::Result<()> {
    if zstd::zstd_safe::version_number() != ZSTD_VERSION {
        return Err(invalid("the frozen protocol requires Zstandard 1.5.7"));
    }
    let args: Vec<_> = env::args_os().skip(1).collect();
    let output = match args.as_slice() {
        [verb, arm, trace_path] if verb == "encode" => {
            let arm = arm
                .to_str()
                .and_then(Arm::parse)
                .ok_or_else(|| invalid("unknown encode arm"))?;
            let (archive, trace) = encode(&read_input(MAX_INPUT_BYTES)?, arm)?;
            let mut file = io::BufWriter::new(File::create(trace_path)?);
            serde_json::to_writer(&mut file, &trace)?;
            file.flush()?;
            archive
        }
        [verb] if verb == "decode" => decode(&read_input(MAX_ARCHIVE_BYTES)?)?,
        _ => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "usage: paid-residual encode ARM TRACE_PATH | paid-residual decode",
            ))
        }
    };
    io::stdout().lock().write_all(&output)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn typed(values: &[i32]) -> Vec<u8> {
        values
            .iter()
            .flat_map(|value| value.to_le_bytes())
            .collect()
    }

    fn noisy_quadratic() -> Vec<i32> {
        (0..MAX_SAMPLES)
            .map(|index| {
                let i = (index % BLOCK_SAMPLES) as i32;
                let jitter = if [17, 36, 55].contains(&i) { 3 } else { 0 };
                100_000 + 7 * i + 3 * i * (i - 1) / 2 + jitter
            })
            .collect()
    }

    fn compare_arms(bytes: &[u8]) {
        let (archive, engine) = encode(bytes, Arm::Engine).unwrap();
        let (matched, conventional) = encode(bytes, Arm::Conventional).unwrap();
        assert_eq!(archive, matched);
        assert_eq!(decode(&archive).unwrap(), bytes);
        for (engine, matched) in engine.blocks.iter().zip(&conventional.blocks) {
            assert_eq!(engine.selected_mode, matched.selected_mode);
            assert_eq!(engine.selected_anchor, matched.selected_anchor);
            assert_eq!(engine.fit_attempts, matched.fit_attempts);
            assert_eq!(engine.frame_evaluations, matched.frame_evaluations);
            assert!(engine.fit_attempts <= 8);
            assert!(engine.frame_evaluations <= 10);
            assert_eq!(
                serde_json::to_value(&engine.proposals).unwrap(),
                serde_json::to_value(&matched.proposals).unwrap()
            );
        }
    }

    #[test]
    fn exact_arms_agree_on_hypotheses_and_selected_payloads() {
        assert_eq!(zstd::zstd_safe::version_number(), ZSTD_VERSION);
        compare_arms(&typed(&noisy_quadratic()));
        let border = [i32::MIN, i32::MAX, 0, -1, i32::MIN + 1, i32::MAX - 1];
        let edge_values: Vec<_> = border.into_iter().cycle().take(70).collect();
        for len in [0, 3, 4, 16, 63, 64, 65, 70] {
            compare_arms(&typed(&edge_values[..len]));
        }
        let shifted_anchors: Vec<_> = (0..65)
            .map(|index| {
                if index < 4 {
                    (index + 100) * (index - 80) * (index + 30)
                } else if index < 8 {
                    700 - 17 * index
                } else if index < 12 {
                    (index - 20) * (index - 4)
                } else {
                    i32::MAX.wrapping_sub(index * 6193)
                }
            })
            .collect();
        compare_arms(&typed(&shifted_anchors));
    }

    #[test]
    fn forced_quadratic_recovers_three_paid_exceptions_per_block() {
        let bytes = typed(&noisy_quadratic());
        let (archive, trace) = encode(&bytes, Arm::ForceQuadratic).unwrap();
        assert_eq!(archive.len(), trace.archive_bytes);
        assert_eq!(decode(&archive).unwrap(), bytes);
        assert_eq!(trace.blocks.len(), 64);
        for block in &trace.blocks {
            assert_eq!(block.selected_mode, QUADRATIC);
            assert_eq!(block.selected_anchor, Some(0));
            assert_eq!(block.model_bytes, 24);
            assert!(block.residual_frame_bytes > 0);
            assert_eq!(block.fit_attempts, 8);
            assert_eq!(block.frame_evaluations, 3);
        }
    }

    fn one_block(mode: u8, clear: &[u8], payload: &[u8]) -> Vec<u8> {
        let mut archive = MAGIC.to_vec();
        archive.extend_from_slice(&((clear.len() / SAMPLE_BYTES) as u32).to_le_bytes());
        archive.extend_from_slice(&crc32fast::hash(clear).to_le_bytes());
        archive.push(mode);
        archive.extend_from_slice(&(payload.len() as u16).to_le_bytes());
        archive.extend_from_slice(payload);
        archive
    }

    #[test]
    fn decoder_rejects_bad_boundaries_and_checksums() {
        let input: Vec<_> = (0..65).collect();
        let (archive, _) = encode(&typed(&input), Arm::Delta2).unwrap();
        for size in 0..archive.len() {
            assert!(decode(&archive[..size]).is_err());
        }
        let mut corrupted = archive.clone();
        corrupted[8] ^= 1;
        assert!(decode(&corrupted).is_err());
        let mut extended = archive;
        extended.push(0);
        assert!(decode(&extended).is_err());
        assert!(decode(&one_block(LITERAL, &[0; 4], &[0; 5])).is_err());
        assert!(decode(&one_block(9, &[0; 4], &[0; 4])).is_err());
        assert!(decode(&one_block(QUADRATIC, &[0; 4], &[0; 23])).is_err());
        assert!(encode(&[0; 3], Arm::Literal).is_err());
        assert!(encode(&vec![0; MAX_INPUT_BYTES + SAMPLE_BYTES], Arm::Literal).is_err());
    }

    #[test]
    fn residual_requires_one_frame_and_exact_decoded_length() {
        let clear = [0; 16];
        let valid_frame = zstd::bulk::compress(&clear, 3).unwrap();
        assert_eq!(
            decode(&one_block(DELTA, &clear, &valid_frame)).unwrap(),
            clear
        );
        let short_frame = zstd::bulk::compress(&clear[..12], 3).unwrap();
        assert!(decode(&one_block(DELTA, &clear, &short_frame)).is_err());
        let oversized_frame = zstd::bulk::compress(&[0; 20], 3).unwrap();
        assert!(decode(&one_block(DELTA, &clear, &oversized_frame)).is_err());
        let concatenated = [short_frame, valid_frame].concat();
        assert!(decode(&one_block(DELTA, &clear, &concatenated)).is_err());
    }
}
