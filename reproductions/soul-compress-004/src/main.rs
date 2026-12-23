use std::env;
use std::ffi::OsStr;
use std::fs::{self, File};
use std::io::{self, Cursor, Read, Seek, SeekFrom, Write};
use std::path::Path;

use zstd::bulk::{Compressor, Decompressor};
use zstd::zstd_safe::{self, CParameter};

const MAGIC: &[u8; 4] = b"DFA4";
const ZSTD_MAGIC: &[u8; 4] = b"\x28\xb5\x2f\xfd";
const ZSTD_VERSION: u32 = 10507;
const MAX_SAMPLES: usize = 4096;
const SAMPLE_BYTES: usize = 4;
const HEADER_BYTES: usize = 13;
const FRAME_LOGS: [u8; 4] = [6, 8, 10, 12];

fn invalid(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, reason)
}

fn frame_samples(log: u8) -> io::Result<usize> {
    if FRAME_LOGS.contains(&log) {
        Ok(1 << log)
    } else {
        Err(invalid("unsupported DFA4 frame size"))
    }
}

fn frame_log(size: usize) -> io::Result<u8> {
    FRAME_LOGS
        .into_iter()
        .find(|&log| 1usize << log == size)
        .ok_or_else(|| invalid("DFA4 frame size must be 64, 256, 1024 or 4096"))
}

fn max_archive_bytes() -> usize {
    FRAME_LOGS
        .into_iter()
        .map(|log| {
            let size = 1 << log;
            let frames = MAX_SAMPLES / size;
            HEADER_BYTES
                + SAMPLE_BYTES * (3 * frames - 2)
                + frames * zstd_safe::compress_bound(size * SAMPLE_BYTES)
        })
        .max()
        .unwrap()
}

fn compressor() -> io::Result<Compressor<'static>> {
    let mut compressor = Compressor::new(3)?;
    compressor.set_parameter(CParameter::ContentSizeFlag(true))?;
    compressor.set_parameter(CParameter::ChecksumFlag(false))?;
    compressor.set_parameter(CParameter::DictIdFlag(false))?;
    Ok(compressor)
}

fn encode(raw: &[u8], log: u8) -> io::Result<Vec<u8>> {
    let samples_per_frame = frame_samples(log)?;
    if !raw.len().is_multiple_of(SAMPLE_BYTES) || raw.len() > MAX_SAMPLES * SAMPLE_BYTES {
        return Err(invalid(
            "expected at most 4096 complete little-endian i32 samples",
        ));
    }

    let sample_count = raw.len() / SAMPLE_BYTES;
    let frame_count = sample_count.div_ceil(samples_per_frame);
    let extra_frames = frame_count.saturating_sub(1);
    let mut offsets = Vec::with_capacity(extra_frames);
    let mut predecessors = Vec::with_capacity(extra_frames);
    let mut checksums = Vec::with_capacity(frame_count);
    let mut compressor = compressor()?;
    let mut payload = Vec::with_capacity(raw.len());
    let mut previous = 0u32;
    for (index, original) in raw.chunks(samples_per_frame * SAMPLE_BYTES).enumerate() {
        if index != 0 {
            let offset =
                u32::try_from(payload.len()).map_err(|_| invalid("DFA4 offset exceeds u32"))?;
            offsets.push(offset);
            predecessors.push(previous);
        }
        checksums.push(crc32fast::hash(original));
        let residuals: Vec<u8> = original
            .chunks_exact(SAMPLE_BYTES)
            .flat_map(|sample| {
                let word = u32::from_le_bytes(sample.try_into().unwrap());
                let delta = word.wrapping_sub(previous);
                previous = word;
                delta.to_le_bytes()
            })
            .collect();
        payload.extend(compressor.compress(&residuals)?);
    }

    let mut archive = Vec::with_capacity(
        HEADER_BYTES + SAMPLE_BYTES * (2 * extra_frames + frame_count) + payload.len(),
    );
    archive.extend_from_slice(MAGIC);
    archive.push(log);
    archive.extend_from_slice(&(sample_count as u32).to_le_bytes());
    archive.extend_from_slice(&crc32fast::hash(raw).to_le_bytes());
    for word in offsets.into_iter().chain(predecessors).chain(checksums) {
        archive.extend_from_slice(&word.to_le_bytes());
    }
    archive.extend_from_slice(&payload);
    Ok(archive)
}

fn read_words(reader: &mut impl Read, count: usize) -> io::Result<Vec<u32>> {
    let mut bytes = vec![0; count * SAMPLE_BYTES];
    reader.read_exact(&mut bytes)?;
    Ok(bytes
        .chunks_exact(SAMPLE_BYTES)
        .map(|word| u32::from_le_bytes(word.try_into().unwrap()))
        .collect())
}

struct Directory {
    sample_count: usize,
    samples_per_frame: usize,
    archive_crc: u32,
    payload_start: usize,
    offsets: Vec<usize>,
    predecessors: Vec<u32>,
    checksums: Vec<u32>,
}

impl Directory {
    fn read(reader: &mut impl Read, archive_len: usize) -> io::Result<Self> {
        if !(HEADER_BYTES..=max_archive_bytes()).contains(&archive_len) {
            return Err(invalid("DFA4 archive length exceeds bounds"));
        }
        let mut header = [0; HEADER_BYTES];
        reader.read_exact(&mut header)?;
        if &header[..4] != MAGIC {
            return Err(invalid("unsupported DFA4 header"));
        }
        let samples_per_frame = frame_samples(header[4])?;
        let sample_count = u32::from_le_bytes(header[5..9].try_into().unwrap()) as usize;
        if sample_count > MAX_SAMPLES {
            return Err(invalid("DFA4 sample count exceeds limit"));
        }
        let archive_crc = u32::from_le_bytes(header[9..13].try_into().unwrap());
        let frame_count = sample_count.div_ceil(samples_per_frame);
        let extra_frames = frame_count.saturating_sub(1);
        let payload_start = HEADER_BYTES + SAMPLE_BYTES * (2 * extra_frames + frame_count);
        if payload_start > archive_len {
            return Err(invalid("truncated DFA4 metadata"));
        }
        let payload_len = archive_len - payload_start;
        if frame_count == 0 && payload_len != 0 {
            return Err(invalid("unexpected payload in empty DFA4 archive"));
        }

        let mut offsets = Vec::with_capacity(frame_count + 1);
        offsets.push(0);
        offsets.extend(
            read_words(reader, extra_frames)?
                .into_iter()
                .map(|x| x as usize),
        );
        if frame_count > 0 {
            offsets.push(payload_len);
        }
        for (frame, span) in offsets.windows(2).enumerate() {
            let rows = samples_per_frame.min(sample_count - frame * samples_per_frame);
            if span[0] >= span[1]
                || span[1] - span[0] > zstd_safe::compress_bound(rows * SAMPLE_BYTES)
            {
                return Err(invalid("DFA4 frame offsets or sizes differ"));
            }
        }

        let mut predecessors = Vec::with_capacity(frame_count);
        if frame_count > 0 {
            predecessors.push(0);
        }
        predecessors.extend(read_words(reader, extra_frames)?);
        let checksums = read_words(reader, frame_count)?;
        Ok(Self {
            sample_count,
            samples_per_frame,
            archive_crc,
            payload_start,
            offsets,
            predecessors,
            checksums,
        })
    }

    fn frame_count(&self) -> usize {
        self.checksums.len()
    }

    fn rows_in_frame(&self, frame: usize) -> usize {
        self.samples_per_frame
            .min(self.sample_count - frame * self.samples_per_frame)
    }

    fn payload_len(&self, frame: usize) -> usize {
        self.offsets[frame + 1] - self.offsets[frame]
    }

    fn frame(
        &self,
        reader: &mut (impl Read + Seek),
        decoder: &mut Decompressor<'_>,
        index: usize,
    ) -> io::Result<Vec<u8>> {
        reader.seek(SeekFrom::Start(
            (self.payload_start + self.offsets[index]) as u64,
        ))?;
        let mut frame = vec![0; self.payload_len(index)];
        reader.read_exact(&mut frame)?;
        let expected = self.rows_in_frame(index) * SAMPLE_BYTES;
        if !frame.starts_with(ZSTD_MAGIC)
            || frame.get(4).is_none_or(|flags| flags & 0x07 != 0)
            || zstd_safe::get_frame_content_size(&frame).ok().flatten() != Some(expected as u64)
            || zstd_safe::find_frame_compressed_size(&frame).ok() != Some(frame.len())
        {
            return Err(invalid("unsupported DFA4 residual frame or content size"));
        }
        let mut decoded = decoder.decompress(&frame, expected)?;
        if decoded.len() != expected {
            return Err(invalid("DFA4 decoded frame length differs"));
        }
        let mut previous = self.predecessors[index];
        for delta in decoded.chunks_exact_mut(SAMPLE_BYTES) {
            previous = previous.wrapping_add(u32::from_le_bytes(delta.try_into().unwrap()));
            delta.copy_from_slice(&previous.to_le_bytes());
        }
        if crc32fast::hash(&decoded) != self.checksums[index] {
            return Err(invalid("DFA4 frame checksum differs"));
        }
        Ok(decoded)
    }
}

fn decode(bytes: &[u8]) -> io::Result<Vec<u8>> {
    let mut reader = Cursor::new(bytes);
    let directory = Directory::read(&mut reader, bytes.len())?;
    let mut decoder = Decompressor::new()?;
    let mut output = Vec::with_capacity(directory.sample_count * SAMPLE_BYTES);
    let mut previous = 0;
    for frame in 0..directory.frame_count() {
        if directory.predecessors[frame] != previous {
            return Err(invalid("DFA4 predecessor differs from previous frame"));
        }
        let decoded = directory.frame(&mut reader, &mut decoder, frame)?;
        previous = u32::from_le_bytes(decoded[decoded.len() - SAMPLE_BYTES..].try_into().unwrap());
        output.extend_from_slice(&decoded);
    }
    if crc32fast::hash(&output) != directory.archive_crc {
        return Err(invalid("DFA4 original-byte checksum differs"));
    }
    Ok(output)
}

#[derive(Debug, PartialEq, Eq)]
struct ChunkTrace {
    frames_read: Vec<usize>,
    decoded_rows: usize,
    payload_bytes_read: usize,
    header_bytes_read: usize,
    index_bytes_read: usize,
    restart_bytes_read: usize,
    frame_crc_bytes_read: usize,
    request_start: usize,
    request_rows: usize,
}

impl ChunkTrace {
    fn write(&self, mut output: impl Write) -> io::Result<()> {
        writeln!(
            output,
            concat!(
                "{{\"frames_read\":{:?},\"decoded_rows\":{},\"payload_bytes_read\":{},",
                "\"header_bytes_read\":{},\"index_bytes_read\":{},\"restart_bytes_read\":{},",
                "\"frame_crc_bytes_read\":{},\"request_start\":{},\"request_rows\":{}}}",
            ),
            self.frames_read,
            self.decoded_rows,
            self.payload_bytes_read,
            self.header_bytes_read,
            self.index_bytes_read,
            self.restart_bytes_read,
            self.frame_crc_bytes_read,
            self.request_start,
            self.request_rows,
        )
    }
}

fn chunk(
    reader: &mut (impl Read + Seek),
    archive_len: usize,
    start: usize,
    count: usize,
) -> io::Result<(Vec<u8>, ChunkTrace)> {
    let directory = Directory::read(reader, archive_len)?;
    let end = start
        .checked_add(count)
        .filter(|&end| count != 0 && end <= directory.sample_count)
        .ok_or_else(|| invalid("DFA4 chunk request outside archive"))?;
    let frame_size = directory.samples_per_frame;
    let frame_count = directory.frame_count();
    let extra = frame_count - 1;
    let mut trace = ChunkTrace {
        frames_read: Vec::new(),
        decoded_rows: 0,
        payload_bytes_read: 0,
        header_bytes_read: HEADER_BYTES,
        index_bytes_read: extra * SAMPLE_BYTES,
        restart_bytes_read: extra * SAMPLE_BYTES,
        frame_crc_bytes_read: frame_count * SAMPLE_BYTES,
        request_start: start,
        request_rows: count,
    };
    let mut output = Vec::with_capacity(count * SAMPLE_BYTES);
    let mut decoder = Decompressor::new()?;
    for frame in start / frame_size..=(end - 1) / frame_size {
        let decoded = directory.frame(reader, &mut decoder, frame)?;
        let frame_start = frame * frame_size;
        let first = start.saturating_sub(frame_start);
        let last = (end - frame_start).min(directory.rows_in_frame(frame));
        output.extend_from_slice(&decoded[first * SAMPLE_BYTES..last * SAMPLE_BYTES]);
        trace.frames_read.push(frame);
        trace.decoded_rows += decoded.len() / SAMPLE_BYTES;
        trace.payload_bytes_read += directory.payload_len(frame);
    }
    Ok((output, trace))
}

fn read_limited(limit: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take((limit + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err(invalid("DFA4 input exceeds limit"));
    }
    Ok(bytes)
}

fn number(text: &OsStr) -> io::Result<usize> {
    text.to_str()
        .and_then(|text| text.parse().ok())
        .ok_or_else(|| invalid("expected a nonnegative integer CLI argument"))
}

fn file_chunk(path: &Path, start: usize, count: usize) -> io::Result<(Vec<u8>, ChunkTrace)> {
    if !fs::metadata(path)?.is_file() {
        return Err(invalid("DFA4 chunk path must be a regular file"));
    }
    let mut file = File::open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(invalid("DFA4 chunk path must be a regular file"));
    }
    let len = usize::try_from(metadata.len()).map_err(|_| invalid("DFA4 archive is too large"))?;
    chunk(&mut file, len, start, count)
}

fn main() -> io::Result<()> {
    if zstd_safe::version_number() != ZSTD_VERSION {
        return Err(invalid("DFA4 requires the frozen Zstandard 1.5.7 release"));
    }
    let arguments: Vec<_> = env::args_os().skip(1).collect();
    let output = match arguments.as_slice() {
        [verb, size] if verb == "encode" => encode(
            &read_limited(MAX_SAMPLES * SAMPLE_BYTES)?,
            frame_log(number(size)?)?,
        )?,
        [verb] if verb == "decode" => decode(&read_limited(max_archive_bytes())?)?,
        [verb, path, start, count, trace] if verb == "chunk" => {
            let (output, chunk_trace) =
                file_chunk(Path::new(path), number(start)?, number(count)?)?;
            chunk_trace.write(File::create(trace)?)?;
            output
        }
        _ => {
            return Err(invalid(
                "usage: indexed-delta-framing encode SIZE | decode | chunk PATH START COUNT TRACE_PATH",
            ));
        }
    };
    io::stdout().lock().write_all(&output)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ops::Range;

    fn values(count: usize) -> Vec<u8> {
        let pattern = [0, u32::MAX, 0x7fff_ffff, 0x8000_0000, 1];
        (0..count)
            .flat_map(|index| {
                pattern[index % pattern.len()]
                    .wrapping_add(index as u32)
                    .to_le_bytes()
            })
            .collect()
    }

    fn directory(bytes: &[u8]) -> Directory {
        Directory::read(&mut Cursor::new(bytes), bytes.len()).unwrap()
    }

    #[test]
    fn all_frame_sizes_round_trip_with_empty_and_partial_tails() {
        for count in [0, 1, 63, 64, 65, 1025, 4095, 4096] {
            let raw = values(count);
            for log in FRAME_LOGS {
                let archive = encode(&raw, log).unwrap();
                let layout = directory(&archive);
                let frames = count.div_ceil(1 << log);
                let extra = frames.saturating_sub(1);
                assert_eq!(layout.frame_count(), frames);
                assert_eq!(
                    layout.payload_start,
                    HEADER_BYTES + SAMPLE_BYTES * (2 * extra + frames)
                );
                assert_eq!(decode(&archive).unwrap(), raw);
                assert_eq!(encode(&raw, log).unwrap(), archive);
                if count == 0 {
                    assert_eq!(archive.len(), HEADER_BYTES);
                    assert!(chunk(&mut Cursor::new(&archive), archive.len(), 0, 1).is_err());
                } else {
                    let (tail, trace) =
                        chunk(&mut Cursor::new(&archive), archive.len(), count - 1, 1).unwrap();
                    assert_eq!(tail, raw[raw.len() - 4..]);
                    assert_eq!(trace.frames_read, [frames - 1]);
                }
            }
        }
    }

    #[test]
    fn boundary_predecessors_match_carried_modular_residuals() {
        let raw = values(130);
        let archive = encode(&raw, 6).unwrap();
        let layout = directory(&archive);
        let mut reader = Cursor::new(&archive);
        let start = layout.payload_start + layout.offsets[1];
        let end = layout.payload_start + layout.offsets[2];
        let payload = zstd::bulk::decompress(&archive[start..end], 256).unwrap();
        let prior = u32::from_le_bytes(raw[63 * 4..64 * 4].try_into().unwrap());
        let next = u32::from_le_bytes(raw[64 * 4..65 * 4].try_into().unwrap());
        assert_eq!(layout.predecessors[1], prior);
        assert_eq!(
            u32::from_le_bytes(payload[..4].try_into().unwrap()),
            next.wrapping_sub(prior)
        );
        assert_eq!(
            chunk(&mut reader, archive.len(), 64, 64).unwrap().0,
            raw[64 * 4..128 * 4]
        );
    }

    struct ReadLog<'a> {
        reader: Cursor<&'a [u8]>,
        reads: Vec<Range<usize>>,
    }

    impl Read for ReadLog<'_> {
        fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
            let start = self.reader.position() as usize;
            let len = self.reader.read(bytes)?;
            if len != 0 {
                self.reads.push(start..start + len);
            }
            Ok(len)
        }
    }

    impl Seek for ReadLog<'_> {
        fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
            self.reader.seek(position)
        }
    }

    #[test]
    fn cross_boundary_request_reads_only_overlapping_compressed_frames() {
        let raw = values(4096);
        for log in FRAME_LOGS {
            let archive = encode(&raw, log).unwrap();
            let layout = directory(&archive);
            let expected = match log {
                6 => vec![15, 16],
                8 => vec![3, 4],
                10 => vec![0, 1],
                12 => vec![0],
                _ => unreachable!(),
            };
            let size = 1 << log;
            let mut reader = ReadLog {
                reader: Cursor::new(&archive),
                reads: Vec::new(),
            };
            let (restored, trace) = chunk(&mut reader, archive.len(), 1023, 64).unwrap();
            assert_eq!(restored, raw[1023 * 4..1087 * 4]);
            assert_eq!(trace.frames_read, expected);
            assert_eq!(trace.decoded_rows, expected.len() * size);
            assert_eq!(
                trace.payload_bytes_read,
                expected.iter().map(|&f| layout.payload_len(f)).sum()
            );
            let observed_payload: Vec<_> = reader
                .reads
                .iter()
                .filter(|span| span.start >= layout.payload_start)
                .cloned()
                .collect();
            let expected_payload: Vec<_> = expected
                .iter()
                .map(|&frame| {
                    (layout.payload_start + layout.offsets[frame])
                        ..(layout.payload_start + layout.offsets[frame + 1])
                })
                .collect();
            assert_eq!(observed_payload, expected_payload);
            let observed_metadata: usize = reader
                .reads
                .iter()
                .filter(|span| span.end <= layout.payload_start)
                .map(Range::len)
                .sum();
            assert_eq!(observed_metadata, layout.payload_start);
            assert_eq!(
                observed_metadata,
                trace.header_bytes_read
                    + trace.index_bytes_read
                    + trace.restart_bytes_read
                    + trace.frame_crc_bytes_read,
            );
        }
    }

    #[test]
    fn skipped_frame_corruption_does_not_prevent_direct_chunk_restore() {
        let raw = values(256);
        let mut archive = encode(&raw, 6).unwrap();
        let layout = directory(&archive);
        archive[layout.payload_start] ^= 1;
        assert!(decode(&archive).is_err());
        assert!(chunk(&mut Cursor::new(&archive), archive.len(), 0, 1).is_err());
        let (requested, trace) = chunk(&mut Cursor::new(&archive), archive.len(), 194, 16).unwrap();
        assert_eq!(requested, raw[194 * 4..210 * 4]);
        assert_eq!(trace.frames_read, [3]);
    }

    #[test]
    fn rejects_bad_metadata_and_touched_payload_integrity() {
        let original = encode(&values(130), 6).unwrap();
        let layout = directory(&original);
        for prefix in [0, 12, layout.payload_start - 1, original.len() - 1] {
            assert!(decode(&original[..prefix]).is_err(), "prefix {prefix}");
        }
        let mut invalid = original.clone();
        invalid[HEADER_BYTES..HEADER_BYTES + 4].fill(0);
        assert!(decode(&invalid).is_err());

        let mut invalid = original.clone();
        invalid[HEADER_BYTES + 2 * SAMPLE_BYTES] ^= 1;
        assert!(chunk(&mut Cursor::new(&invalid), invalid.len(), 64, 1).is_err());
        assert!(decode(&invalid).is_err());

        let mut invalid = original.clone();
        invalid[HEADER_BYTES + 5 * SAMPLE_BYTES] ^= 1;
        assert!(chunk(&mut Cursor::new(&invalid), invalid.len(), 64, 1).is_err());
        assert!(decode(&invalid).is_err());

        let mut invalid = original.clone();
        invalid[9] ^= 1;
        assert!(decode(&invalid).is_err());

        let mut invalid = original.clone();
        invalid.push(0);
        assert!(decode(&invalid).is_err());
        assert!(chunk(&mut Cursor::new(&original), original.len(), usize::MAX, 2).is_err());
        assert!(chunk(&mut Cursor::new(&original), original.len(), 0, 0).is_err());
        assert!(chunk(&mut Cursor::new(&original), original.len(), 129, 2).is_err());
        assert!(encode(&[0; 3], 6).is_err());
        assert!(encode(&[0; (MAX_SAMPLES + 1) * SAMPLE_BYTES], 6).is_err());
        assert!(encode(&[0; 4], 7).is_err());
    }
}
