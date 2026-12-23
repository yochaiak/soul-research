use std::env;
use std::io::{self, Read, Write};
use zstd::bulk::{Compressor, Decompressor};
use zstd::zstd_safe::{self, CParameter};

const MAGIC: &[u8; 4] = b"DF31";
const ZSTD_MAGIC: &[u8; 4] = b"\x28\xb5\x2f\xfd";
const ZSTD_VERSION: u32 = 10507;
const MAX_SAMPLES: usize = 4096;
const GROUP_SAMPLES: usize = 64;
const SAMPLE_BYTES: usize = 4;
const HEADER_BYTES: usize = 13;
const FRAME_PREFIX_BYTES: usize = 2;
const MAX_INPUT_BYTES: usize = MAX_SAMPLES * SAMPLE_BYTES;

#[derive(Clone, Copy, Debug)]
struct Mode(u8);

impl Mode {
    fn new(flags: u8) -> io::Result<Self> {
        if flags <= 3 {
            Ok(Self(flags))
        } else {
            Err(invalid("DF31 mode must be 0 through 3"))
        }
    }

    fn frame_samples(self) -> usize {
        if self.0 & 2 == 0 {
            MAX_SAMPLES
        } else {
            GROUP_SAMPLES
        }
    }

    fn resets_here(self, index: usize) -> bool {
        self.0 & 1 != 0 && index.is_multiple_of(GROUP_SAMPLES)
    }
}

#[derive(Clone, Copy)]
enum Direction {
    Encode,
    Decode,
}

fn invalid(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, reason)
}

fn transform(bytes: &[u8], mode: Mode, direction: Direction) -> Vec<u8> {
    let mut output = Vec::with_capacity(bytes.len());
    let mut previous = 0u32;
    for (index, sample) in bytes.chunks_exact(SAMPLE_BYTES).enumerate() {
        if mode.resets_here(index) {
            previous = 0;
        }
        let word = u32::from_le_bytes(sample.try_into().unwrap());
        let encoded = match direction {
            Direction::Encode => {
                let delta = word.wrapping_sub(previous);
                previous = word;
                delta
            }
            Direction::Decode => {
                previous = word.wrapping_add(previous);
                previous
            }
        };
        output.extend_from_slice(&encoded.to_le_bytes());
    }
    output
}

fn make_residuals(raw: &[u8], mode: Mode) -> io::Result<Vec<u8>> {
    if raw.len() > MAX_INPUT_BYTES || !raw.len().is_multiple_of(SAMPLE_BYTES) {
        return Err(invalid(
            "expected at most 4096 complete little-endian i32 samples",
        ));
    }
    Ok(transform(raw, mode, Direction::Encode))
}

fn compressor() -> io::Result<Compressor<'static>> {
    let mut compressor = Compressor::new(3)?;
    compressor.set_parameter(CParameter::ContentSizeFlag(true))?;
    compressor.set_parameter(CParameter::ChecksumFlag(false))?;
    compressor.set_parameter(CParameter::DictIdFlag(false))?;
    Ok(compressor)
}

fn encode(raw: &[u8], mode: Mode) -> io::Result<Vec<u8>> {
    let residuals = make_residuals(raw, mode)?;
    let count = (raw.len() / SAMPLE_BYTES) as u32;
    let mut archive = Vec::with_capacity(HEADER_BYTES + raw.len());
    archive.extend_from_slice(MAGIC);
    archive.push(mode.0);
    archive.extend_from_slice(&count.to_le_bytes());
    archive.extend_from_slice(&crc32fast::hash(raw).to_le_bytes());

    let mut compressor = compressor()?;
    for chunk in residuals.chunks(mode.frame_samples() * SAMPLE_BYTES) {
        let frame = compressor.compress(chunk)?;
        let length = u16::try_from(frame.len()).map_err(|_| invalid("DF31 frame is too large"))?;
        archive.extend_from_slice(&length.to_le_bytes());
        archive.extend_from_slice(&frame);
    }
    Ok(archive)
}

fn take<'a>(input: &mut &'a [u8], bytes: usize) -> io::Result<&'a [u8]> {
    let Some((head, tail)) = input.split_at_checked(bytes) else {
        return Err(invalid("truncated DF31 archive"));
    };
    *input = tail;
    Ok(head)
}

fn take_array<const N: usize>(input: &mut &[u8]) -> io::Result<[u8; N]> {
    Ok(take(input, N)?.try_into().unwrap())
}

fn validate_frame(frame: &[u8], expected: usize) -> io::Result<()> {
    if frame.len() > zstd_safe::compress_bound(expected)
        || !frame.starts_with(ZSTD_MAGIC)
        || frame.get(4).is_none_or(|descriptor| descriptor & 0x07 != 0)
    {
        return Err(invalid("unsupported DF31 residual frame"));
    }
    let frame_size = zstd_safe::find_frame_compressed_size(frame)
        .map_err(|_| invalid("malformed DF31 residual frame"))?;
    if frame_size != frame.len()
        || zstd_safe::get_frame_content_size(frame).ok().flatten() != Some(expected as u64)
    {
        return Err(invalid("DF31 frame boundary or content size differs"));
    }
    Ok(())
}

fn decode(mut archive: &[u8]) -> io::Result<Vec<u8>> {
    if take(&mut archive, MAGIC.len())? != MAGIC {
        return Err(invalid("unsupported DF31 archive"));
    }
    let mode = Mode::new(take_array::<1>(&mut archive)?[0])?;
    let count = u32::from_le_bytes(take_array(&mut archive)?) as usize;
    if count > MAX_SAMPLES {
        return Err(invalid("DF31 sample count exceeds the limit"));
    }
    let checksum = u32::from_le_bytes(take_array(&mut archive)?);
    let mut residuals = vec![0; count * SAMPLE_BYTES];
    let mut decompressor = Decompressor::new()?;
    for chunk in residuals.chunks_mut(mode.frame_samples() * SAMPLE_BYTES) {
        let size = u16::from_le_bytes(take_array(&mut archive)?) as usize;
        let frame = take(&mut archive, size)?;
        validate_frame(frame, chunk.len())?;
        if decompressor.decompress_to_buffer(frame, chunk)? != chunk.len() {
            return Err(invalid("DF31 residual length differs"));
        }
    }
    if !archive.is_empty() {
        return Err(invalid("trailing DF31 archive data"));
    }
    let raw = transform(&residuals, mode, Direction::Decode);
    if crc32fast::hash(&raw) != checksum {
        return Err(invalid("DF31 original-byte checksum differs"));
    }
    Ok(raw)
}

fn max_archive_bytes() -> usize {
    HEADER_BYTES
        + (MAX_SAMPLES / GROUP_SAMPLES
            * (FRAME_PREFIX_BYTES + zstd_safe::compress_bound(GROUP_SAMPLES * SAMPLE_BYTES)))
        .max(FRAME_PREFIX_BYTES + zstd_safe::compress_bound(MAX_INPUT_BYTES))
}

fn read_limited(limit: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take((limit + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err(invalid("DF31 input exceeds limit"));
    }
    Ok(bytes)
}

fn main() -> io::Result<()> {
    if zstd_safe::version_number() != ZSTD_VERSION {
        return Err(invalid("DF31 requires the frozen Zstandard 1.5.7 release"));
    }
    let args: Vec<_> = env::args().skip(1).collect();
    let output = match args.as_slice() {
        [verb, flags] if verb == "encode" || verb == "residual" => {
            let mode = Mode::new(
                flags
                    .parse()
                    .map_err(|_| invalid("DF31 mode must be 0 through 3"))?,
            )?;
            let raw = read_limited(MAX_INPUT_BYTES)?;
            if verb == "encode" {
                encode(&raw, mode)?
            } else {
                make_residuals(&raw, mode)?
            }
        }
        [verb] if verb == "decode" => decode(&read_limited(max_archive_bytes())?)?,
        _ => {
            return Err(invalid(
                "usage: delta-framing encode MODE | decode | residual MODE",
            ))
        }
    };
    io::stdout().lock().write_all(&output)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn values(count: usize) -> Vec<u8> {
        (0..count)
            .flat_map(|index| (index as u32 * 3 + 12_000).to_le_bytes())
            .collect()
    }

    fn residual_words(raw: &[u8], mode: Mode) -> Vec<u32> {
        make_residuals(raw, mode)
            .unwrap()
            .chunks_exact(SAMPLE_BYTES)
            .map(|word| u32::from_le_bytes(word.try_into().unwrap()))
            .collect()
    }

    #[test]
    fn framing_is_orthogonal_to_predictor_resets() {
        let raw = values(130);
        let carry = residual_words(&raw, Mode(0));
        let reset = residual_words(&raw, Mode(1));
        assert_eq!(carry, residual_words(&raw, Mode(2)));
        assert_eq!(reset, residual_words(&raw, Mode(3)));
        let boundary_deltas: Vec<_> = carry
            .iter()
            .zip(&reset)
            .enumerate()
            .filter_map(|(i, (a, b))| (a != b).then_some((i, *a, *b)))
            .collect();
        assert_eq!(boundary_deltas, [(64, 3, 12_192), (128, 3, 12_384)]);
    }

    #[test]
    fn all_modes_restore_partial_blocks_and_wrapping_values() {
        let words = [0, u32::MAX, 0x7fff_ffff, 0x8000_0000, 1];
        for count in [0, 1, 63, 64, 65, 4096] {
            let raw: Vec<_> = words
                .iter()
                .cycle()
                .take(count)
                .flat_map(|&value| u32::to_le_bytes(value))
                .collect();
            for mode in (0..=3).map(Mode) {
                let archive = encode(&raw, mode).unwrap();
                assert!(archive.len() <= max_archive_bytes());
                assert_eq!(decode(&archive).unwrap(), raw);
                assert_eq!(encode(&raw, mode).unwrap(), archive);
                if raw.is_empty() {
                    assert_eq!(archive.len(), HEADER_BYTES);
                }
            }
        }
    }

    #[test]
    fn only_framing_changes_number_of_frames() {
        let raw = values(130);
        for (mode, expected_frames) in [(Mode(0), 1), (Mode(1), 1), (Mode(2), 3), (Mode(3), 3)] {
            let archive = encode(&raw, mode).unwrap();
            let mut wire = &archive[HEADER_BYTES..];
            for _ in 0..expected_frames {
                let size = u16::from_le_bytes(take_array(&mut wire).unwrap()) as usize;
                assert!(take(&mut wire, size).unwrap().starts_with(ZSTD_MAGIC));
            }
            assert!(wire.is_empty());
        }
    }

    #[test]
    fn rejects_corruption_and_wrong_boundaries() {
        let original = encode(&values(65), Mode(3)).unwrap();
        for length in [0, 12, original.len() - 1] {
            assert!(decode(&original[..length]).is_err());
        }
        let mut bad = original.clone();
        bad.push(0);
        assert!(decode(&bad).is_err());

        let mut bad = original.clone();
        bad[9] ^= 1;
        assert!(decode(&bad).is_err());

        let mut bad = original.clone();
        bad[4] = 4;
        assert!(decode(&bad).is_err());

        let mut bad = original.clone();
        bad[5..9].copy_from_slice(&4097u32.to_le_bytes());
        assert!(decode(&bad).is_err());

        let mut bad = original;
        bad[HEADER_BYTES..HEADER_BYTES + 2].fill(0);
        assert!(decode(&bad).is_err());
        assert!(encode(&[0, 0, 0], Mode(0)).is_err());
    }

    #[test]
    fn rejects_multiple_codecs_inside_one_frame_length() {
        let raw = values(128);
        let chunk = make_residuals(&raw, Mode(0)).unwrap();
        let mut compressor = compressor().unwrap();
        let first = compressor.compress(&chunk[..256]).unwrap();
        let second = compressor.compress(&chunk[256..]).unwrap();
        let mut archive = encode(&raw, Mode(0)).unwrap();
        archive.truncate(HEADER_BYTES);
        archive.extend_from_slice(
            &u16::try_from(first.len() + second.len())
                .unwrap()
                .to_le_bytes(),
        );
        archive.extend_from_slice(&first);
        archive.extend_from_slice(&second);
        assert!(decode(&archive).is_err());
    }
}
