mod directory;

use directory::{Directory, Frame, LookupWork, Mode, ReadAccounting};
use serde::Serialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::env;
use std::fs::{self, File, Metadata};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::{Duration, Instant};
use zstd::bulk::Decompressor;

const SAMPLES: usize = 4096;
const REQUEST_ROWS: usize = 64;
const CROSSING: usize = 1023;
const WORD_BYTES: usize = 4;
const WARMUP_AND_MEASURED: usize = 6;
const LIMIT: Duration = Duration::from_secs(30);
const RSS_LIMIT: u64 = 64 * 1024 * 1024;
const ZSTD_VERSION: u32 = 10507;
const MODES: [Mode; 3] = [Mode::Typed, Mode::Packed, Mode::Adaptive];
const LABELS: [&str; 3] = ["typed", "packed", "adaptive"];
const PAIRS: [(&str, usize, usize); 3] = [
    ("packed_vs_typed", 0, 1),
    ("adaptive_vs_typed", 0, 2),
    ("adaptive_vs_packed", 1, 2),
];

fn invalid(message: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message.into())
}

fn require(condition: bool, message: impl Into<String>) -> io::Result<()> {
    if condition {
        Ok(())
    } else {
        Err(invalid(message))
    }
}

fn elapsed(begin: Instant, end: Instant) -> u64 {
    end.duration_since(begin).as_nanos() as u64
}

fn sha(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Identity {
    dev: u64,
    ino: u64,
    size: u64,
    mtime: i64,
    mtime_ns: i64,
}

fn identity(metadata: &Metadata, bound: u64) -> io::Result<Identity> {
    require(
        metadata.is_file() && metadata.len() > 0 && metadata.len() <= bound,
        "invalid scratch regular-file extent",
    )?;
    Ok(Identity {
        dev: metadata.dev(),
        ino: metadata.ino(),
        size: metadata.len(),
        mtime: metadata.mtime(),
        mtime_ns: metadata.mtime_nsec(),
    })
}

fn open_checked(path: &Path, bound: u64) -> io::Result<(File, Identity)> {
    let found = identity(&fs::metadata(path)?, bound)?;
    let file = File::open(path)?;
    require(
        identity(&file.metadata()?, bound)? == found,
        "scratch descriptor identity differs",
    )?;
    Ok((file, found))
}

fn still_immutable(path: &Path, file: &File, before: Identity, bound: u64) -> io::Result<()> {
    require(
        identity(&file.metadata()?, bound)? == before
            && identity(&fs::metadata(path)?, bound)? == before,
        "immutable scratch archive identity changed",
    )
}

fn complete_bytes(path: &Path, maximum: u64) -> io::Result<Vec<u8>> {
    let (file, found) = open_checked(path, maximum)?;
    let mut bytes = Vec::with_capacity(found.size as usize);
    (&file).take(maximum + 1).read_to_end(&mut bytes)?;
    require(
        bytes.len() as u64 == found.size,
        "scratch file size changed while reading",
    )?;
    still_immutable(path, &file, found, maximum)?;
    Ok(bytes)
}

fn peak_rss() -> io::Result<u64> {
    let mut usage = std::mem::MaybeUninit::<libc::rusage>::uninit();
    // A successful getrusage initializes the supplied structure.
    let result = unsafe { libc::getrusage(libc::RUSAGE_SELF, usage.as_mut_ptr()) };
    if result != 0 {
        return Err(io::Error::last_os_error());
    }
    let bytes = unsafe { usage.assume_init() }.ru_maxrss;
    let bytes = u64::try_from(bytes).map_err(|_| invalid("negative peak resident memory"))?;
    #[cfg(target_os = "macos")]
    {
        Ok(bytes)
    }
    #[cfg(target_os = "linux")]
    {
        Ok(bytes * 1024)
    }
    #[cfg(not(any(target_os = "linux", target_os = "macos")))]
    {
        Err(invalid("unsupported host peak RSS units"))
    }
}

#[derive(Clone, Copy, Default, Serialize)]
struct Reads {
    header_bytes: usize,
    index_bytes: usize,
    restart_bytes: usize,
    checksum_bytes: usize,
    payload_bytes: usize,
    total_bytes: usize,
}

impl Reads {
    fn measured(metadata: &ReadAccounting, payload: usize) -> Self {
        Self {
            header_bytes: metadata.header_bytes,
            index_bytes: metadata.index_bytes,
            restart_bytes: metadata.restart_bytes,
            checksum_bytes: metadata.checksum_bytes,
            payload_bytes: payload,
            total_bytes: metadata.total_bytes() + payload,
        }
    }
}

struct Setup {
    file: File,
    identity: Identity,
    directory: Directory,
    metadata: ReadAccounting,
    open_ns: u64,
    validation_ns: u64,
    build_ns: u64,
}

impl Setup {
    fn elapsed_ns(&self) -> u64 {
        self.open_ns + self.validation_ns + self.build_ns
    }
}

fn setup(path: &Path, frame_size: usize, mode: Mode) -> io::Result<Setup> {
    let began = Instant::now();
    let (mut file, identity) = open_checked(path, directory::MAX_ARCHIVE_BYTES)?;
    let opened = Instant::now();
    let mut metadata = ReadAccounting::default();
    let validated = directory::validate(&mut file, identity.size, &mut metadata)?;
    let checked = Instant::now();
    let directory = validated.build(mode)?;
    require(
        directory.samples() == SAMPLES && directory.frame_size() == frame_size,
        "expected a registered 4096-row DFR8 partition",
    )?;
    let retained = Instant::now();
    Ok(Setup {
        file,
        identity,
        directory,
        metadata,
        open_ns: elapsed(began, opened),
        validation_ns: elapsed(opened, checked),
        build_ns: elapsed(checked, retained),
    })
}

#[derive(Default)]
struct PayloadRead {
    bytes: usize,
    spans: Vec<[u64; 2]>,
}

fn restore_frame(
    reader: &mut (impl Read + Seek),
    decoder: &mut Decompressor<'_>,
    directory: &Directory,
    index: usize,
    frame: &Frame,
    reads: &mut PayloadRead,
) -> io::Result<Vec<u8>> {
    let absolute = directory
        .payload_base()
        .checked_add(frame.offset)
        .ok_or_else(|| invalid("frame seek overflow"))?;
    let found = reader.seek(SeekFrom::Start(absolute))?;
    require(found == absolute, "absolute frame seek disagrees")?;
    let mut compressed = vec![0; frame.length];
    reader.read_exact(&mut compressed)?;
    reads.bytes += compressed.len();
    reads.spans.push([found, compressed.len() as u64]);
    let rows = directory
        .frame_size()
        .min(directory.samples() - index * directory.frame_size());
    let expected = rows * WORD_BYTES;
    require(
        compressed.len() >= 5
            && compressed[..4] == [0x28, 0xb5, 0x2f, 0xfd]
            && compressed[4] & 7 == 0
            && zstd_safe::get_frame_content_size(&compressed)
                .ok()
                .flatten()
                == Some(expected as u64)
            && zstd_safe::find_frame_compressed_size(&compressed).ok() == Some(compressed.len()),
        "invalid frozen Zstandard frame extent or flags",
    )?;
    let mut output = decoder.decompress(&compressed, expected)?;
    require(
        output.len() == expected,
        "incorrect decompressed frame size",
    )?;
    let mut predictor = frame.predecessor;
    for residual in output.chunks_exact_mut(WORD_BYTES) {
        let word = u32::from_le_bytes(residual.try_into().unwrap());
        predictor = predictor.wrapping_add(word);
        residual.copy_from_slice(&predictor.to_le_bytes());
    }
    require(
        crc32fast::hash(&output) == frame.checksum,
        "reconstructed frame CRC mismatch",
    )?;
    Ok(output)
}

struct Chunk {
    data: Vec<u8>,
    first: usize,
    last: usize,
    rows: usize,
    payload: PayloadRead,
}

fn restore_chunk(
    reader: &mut (impl Read + Seek),
    directory: &Directory,
    start: usize,
    rows: usize,
) -> io::Result<Chunk> {
    let end = start
        .checked_add(rows)
        .filter(|end| rows != 0 && *end <= directory.samples())
        .ok_or_else(|| invalid("chunk request outside archive"))?;
    let size = directory.frame_size();
    let first = start / size;
    let last = (end - 1) / size;
    let mut chunk = Chunk {
        data: Vec::with_capacity(rows * WORD_BYTES),
        first,
        last,
        rows: 0,
        payload: PayloadRead::default(),
    };
    let mut decoder = Decompressor::new()?;
    for index in first..=last {
        let frame = directory.frame(index)?;
        let decoded = restore_frame(
            reader,
            &mut decoder,
            directory,
            index,
            &frame,
            &mut chunk.payload,
        )?;
        let frame_base = index * size;
        let start_word = start.saturating_sub(frame_base);
        let end_word = (end - frame_base).min(decoded.len() / WORD_BYTES);
        chunk
            .data
            .extend_from_slice(&decoded[start_word * WORD_BYTES..end_word * WORD_BYTES]);
        chunk.rows += decoded.len() / WORD_BYTES;
    }
    Ok(chunk)
}

fn restore_full(
    reader: &mut (impl Read + Seek),
    directory: &Directory,
) -> io::Result<(Vec<u8>, PayloadRead, Vec<usize>)> {
    let mut data = Vec::with_capacity(directory.samples() * WORD_BYTES);
    let mut payload = PayloadRead::default();
    let mut lengths = Vec::with_capacity(directory.frame_count());
    let mut predictor = 0;
    let mut decoder = Decompressor::new()?;
    for index in 0..directory.frame_count() {
        let frame = directory.frame(index)?;
        lengths.push(frame.length);
        require(
            predictor == frame.predecessor,
            "full restoration restart mismatch",
        )?;
        let restored = restore_frame(reader, &mut decoder, directory, index, &frame, &mut payload)?;
        predictor = u32::from_le_bytes(restored[restored.len() - WORD_BYTES..].try_into().unwrap());
        data.extend_from_slice(&restored);
    }
    require(
        crc32fast::hash(&data) == directory.archive_crc(),
        "full restoration CRC mismatch",
    )?;
    Ok((data, payload, lengths))
}

#[derive(Serialize)]
struct RequestTrace {
    start: usize,
    rows: usize,
    first_frame: usize,
    last_frame: usize,
    decoded_rows: usize,
    sha256: String,
    payload_spans: Vec<[u64; 2]>,
    lookup: LookupWork,
    #[serde(flatten)]
    reads: Reads,
}

#[derive(Serialize)]
struct Timing {
    open_ns: u64,
    validation_ns: u64,
    build_ns: u64,
    setup_ns: u64,
    request_ns: Vec<u64>,
    workload_ns: u64,
    harness_ns: u64,
}

struct Trial {
    data: Value,
    timing: Timing,
}

fn trial(path: &Path, expected: &[u8], frame_size: usize, mode: Mode) -> io::Result<Trial> {
    let started = Instant::now();
    let mut ready = setup(path, frame_size, mode)?;
    let mut traces = Vec::with_capacity(65);
    let mut times = Vec::with_capacity(65);
    let mut payload = 0;
    let mut decoded_rows = 0;
    let mut lookups = LookupWork::default();
    for start in (0..SAMPLES).step_by(REQUEST_ROWS).chain([CROSSING]) {
        let began = Instant::now();
        let chunk = restore_chunk(&mut ready.file, &ready.directory, start, REQUEST_ROWS)?;
        times.push(elapsed(began, Instant::now()));
        let requested = &expected[start * WORD_BYTES..(start + REQUEST_ROWS) * WORD_BYTES];
        require(
            chunk.data == requested,
            format!("restored bytes differ at row {start}"),
        )?;
        let mut work = LookupWork::default();
        for index in chunk.first..=chunk.last {
            let frame_work = ready.directory.lookup_work(index)?;
            work += frame_work;
            lookups += frame_work;
        }
        payload += chunk.payload.bytes;
        decoded_rows += chunk.rows;
        traces.push(RequestTrace {
            start,
            rows: REQUEST_ROWS,
            first_frame: chunk.first,
            last_frame: chunk.last,
            decoded_rows: chunk.rows,
            sha256: sha(&chunk.data),
            payload_spans: chunk.payload.spans,
            lookup: work,
            reads: Reads::measured(&ReadAccounting::default(), chunk.payload.bytes),
        });
    }
    still_immutable(
        path,
        &ready.file,
        ready.identity,
        directory::MAX_ARCHIVE_BYTES,
    )?;
    let mut value = json!(Reads::measured(&ready.metadata, payload));
    value["decoded_rows"] = json!(decoded_rows);
    value["lookup"] = json!(lookups);
    let data = json!({
        "setup_reads": Reads::measured(&ready.metadata, 0),
        "retained": ready.directory.memory(),
        "selection": ready.directory.selection(),
        "requests": traces,
        "totals": value,
    });
    let timing = Timing {
        open_ns: ready.open_ns,
        validation_ns: ready.validation_ns,
        build_ns: ready.build_ns,
        setup_ns: ready.elapsed_ns(),
        workload_ns: ready.elapsed_ns() + times.iter().sum::<u64>(),
        request_ns: times,
        harness_ns: elapsed(started, Instant::now()),
    };
    Ok(Trial { data, timing })
}

fn full_trial(path: &Path, expected: &[u8], frame_size: usize, mode: Mode) -> io::Result<Value> {
    let mut ready = setup(path, frame_size, mode)?;
    let began = Instant::now();
    let (output, payload, lengths) = restore_full(&mut ready.file, &ready.directory)?;
    let restore_ns = elapsed(began, Instant::now());
    require(output == expected, "full archive bytes differ from source")?;
    let measured = Reads::measured(&ready.metadata, payload.bytes);
    require(
        measured.total_bytes as u64 == ready.identity.size,
        "full archive accounting differs",
    )?;
    still_immutable(
        path,
        &ready.file,
        ready.identity,
        directory::MAX_ARCHIVE_BYTES,
    )?;
    let mut value = json!(measured);
    value["sha256"] = json!(sha(&output));
    value["open_ns"] = json!(ready.open_ns);
    value["validation_ns"] = json!(ready.validation_ns);
    value["build_ns"] = json!(ready.build_ns);
    value["setup_ns"] = json!(ready.elapsed_ns());
    value["restore_ns"] = json!(restore_ns);
    value["total_ns"] = json!(ready.elapsed_ns() + restore_ns);
    value["payload_spans"] = json!(payload.spans);
    value["frame_lengths"] = json!(lengths);
    Ok(value)
}

#[derive(Serialize)]
struct Crossing {
    first_strict: Option<usize>,
    strict_for_suffix: Option<usize>,
    left_minus_right: i64,
}

fn crossover(left_setup: u64, right_setup: u64, left: &[u64], right: &[u64]) -> Crossing {
    let mut diff = left_setup as i64 - right_setup as i64;
    let mut first = None;
    let mut last_failure = 0;
    for (number, (left, right)) in left.iter().zip(right).enumerate() {
        diff += *left as i64 - *right as i64;
        let prefix = number + 1;
        if diff > 0 {
            if first.is_none() {
                first = Some(prefix);
            }
        } else {
            last_failure = prefix;
        }
    }
    Crossing {
        first_strict: first,
        strict_for_suffix: (last_failure < left.len()).then_some(last_failure + 1),
        left_minus_right: diff,
    }
}

fn without_lookup(record: &Value) -> Value {
    let mut record = record.clone();
    if let Some(fields) = record.as_object_mut() {
        fields.remove("lookup");
    }
    record
}

fn common_trace(record: &Value) -> Vec<Value> {
    record["requests"]
        .as_array()
        .unwrap()
        .iter()
        .map(without_lookup)
        .collect()
}

fn packed_component(
    total: usize,
    count: usize,
    width: usize,
    minimum_bytes: usize,
) -> io::Result<Value> {
    if total == 0 {
        return Ok(json!({"tag_bytes": 0, "minimum_bytes": 0, "width_bytes": 0,
                         "packed_bytes": 0, "bits_per_word": 0, "padding_bits": 0}));
    }
    let packed = total
        .checked_sub(minimum_bytes + 2)
        .ok_or_else(|| invalid("invalid paid packed section"))?;
    require(
        packed == (count * width).div_ceil(8),
        "packed extent differs from width",
    )?;
    Ok(
        json!({"tag_bytes": 1, "minimum_bytes": minimum_bytes, "width_bytes": 1,
              "packed_bytes": packed, "bits_per_word": width, "padding_bits": packed * 8 - count * width}),
    )
}

fn archive_accounting(contents: &[u8], restored: &Value) -> io::Result<Value> {
    let layout = restored["frame_lengths"].as_array().unwrap();
    let later = layout.len().saturating_sub(1);
    let header = restored["header_bytes"].as_u64().unwrap() as usize;
    let index = restored["index_bytes"].as_u64().unwrap() as usize;
    let restarts = restored["restart_bytes"].as_u64().unwrap() as usize;
    let restart_at = header + index;
    let offset_width = if index == 0 {
        0
    } else {
        contents[header + 3] as usize
    };
    let restart_width = if restarts == 0 {
        0
    } else {
        contents[restart_at + 5] as usize
    };
    let mut archive = json!({
        "archive_sha256": sha(contents),
        "fingerprint_read_bytes": contents.len(),
        "restored_sha256": restored["sha256"],
        "frame_lengths": restored["frame_lengths"],
        "serialized_checkpoint_bytes": 0,
        "serialized_selector_bytes": 0,
        "packed_component_accounting": {
            "offset": packed_component(index, later, offset_width, 2)?,
            "restart": packed_component(restarts, later, restart_width, 4)?,
        },
    });
    for name in [
        "header_bytes",
        "index_bytes",
        "restart_bytes",
        "checksum_bytes",
        "payload_bytes",
        "total_bytes",
    ] {
        archive[name] = restored[name].clone();
    }
    Ok(archive)
}

fn measured_run(path: &Path, expected: &[u8], frame_size: usize) -> io::Result<Value> {
    let began = Instant::now();
    let registered_identity = identity(&fs::metadata(path)?, directory::MAX_ARCHIVE_BYTES)?;
    let contents = complete_bytes(path, directory::MAX_ARCHIVE_BYTES)?;
    let mut full = BTreeMap::new();
    for (mode, name) in MODES.into_iter().zip(LABELS) {
        let result = full_trial(path, expected, frame_size, mode)
            .map_err(|error| invalid(format!("{name} full restore: {error}")))?;
        full.insert(name, result);
    }
    let archive = archive_accounting(&contents, &full["typed"])?;
    for result in full.values() {
        for name in [
            "header_bytes",
            "index_bytes",
            "restart_bytes",
            "checksum_bytes",
            "payload_bytes",
            "total_bytes",
            "payload_spans",
            "frame_lengths",
            "sha256",
        ] {
            require(
                result[name] == full["typed"][name],
                "full archive work differs between arms",
            )?;
        }
    }
    let mut stable: [Option<Value>; 3] = std::array::from_fn(|_| None);
    let mut timings: [Vec<Timing>; 3] = std::array::from_fn(|_| Vec::with_capacity(5));
    let mut crosses: BTreeMap<&str, Vec<Crossing>> = PAIRS
        .into_iter()
        .map(|(name, _, _)| (name, Vec::new()))
        .collect();
    for repeat in 0..WARMUP_AND_MEASURED {
        let order = if repeat % 2 == 0 {
            [0, 1, 2]
        } else {
            [2, 1, 0]
        };
        let mut current: [Option<Timing>; 3] = std::array::from_fn(|_| None);
        for index in order {
            let trial = trial(path, expected, frame_size, MODES[index])
                .map_err(|error| invalid(format!("{} trial {repeat}: {error}", LABELS[index])))?;
            if let Some(previous) = &stable[index] {
                require(
                    previous == &trial.data,
                    "receiver trace changed between repetitions",
                )?;
            } else {
                stable[index] = Some(trial.data);
            }
            current[index] = Some(trial.timing);
        }
        if repeat != 0 {
            for (name, left, right) in PAIRS {
                let a = current[left].as_ref().unwrap();
                let b = current[right].as_ref().unwrap();
                crosses.get_mut(name).unwrap().push(crossover(
                    a.setup_ns,
                    b.setup_ns,
                    &a.request_ns,
                    &b.request_ns,
                ));
            }
            for (index, timing) in current.into_iter().enumerate() {
                timings[index].push(timing.unwrap());
            }
        }
        require(
            began.elapsed() <= LIMIT,
            "native receiver elapsed cap exceeded",
        )?;
    }
    let mut arms = BTreeMap::new();
    let stable = stable.map(Option::unwrap);
    for index in 0..3 {
        require(
            without_lookup(&stable[index]["totals"]) == without_lookup(&stable[0]["totals"])
                && common_trace(&stable[index]) == common_trace(&stable[0]),
            format!(
                "{} exact source output, seeks or logical bytes differ",
                LABELS[index]
            ),
        )?;
        let mut result = stable[index].clone();
        result["measurements"] = json!(timings[index]);
        arms.insert(LABELS[index], result);
    }
    let logical: BTreeMap<_, _> = PAIRS
        .into_iter()
        .map(|(name, left, right)| {
            let a = &stable[left];
            let b = &stable[right];
            let reads = |arm: &Value| -> Vec<u64> {
                arm["requests"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|r| r["total_bytes"].as_u64().unwrap())
                    .collect()
            };
            (
                name,
                crossover(
                    a["setup_reads"]["total_bytes"].as_u64().unwrap(),
                    b["setup_reads"]["total_bytes"].as_u64().unwrap(),
                    &reads(a),
                    &reads(b),
                ),
            )
        })
        .collect();
    require(
        identity(&fs::metadata(path)?, directory::MAX_ARCHIVE_BYTES)? == registered_identity,
        "immutable scratch archive changed across trials",
    )?;
    let peak = peak_rss()?;
    require(peak <= RSS_LIMIT, "native receiver peak RSS cap exceeded")?;
    Ok(
        json!({"archive": archive, "full_restores": full, "arms": arms,
              "timing_crossovers": crosses, "logical_crossovers": logical,
              "peak_rss_bytes": peak, "receiver_elapsed_ns": elapsed(began, Instant::now()),
              "frame_size": frame_size, "source_samples": SAMPLES, "input_sha256": sha(expected),
              "reference_raw_read_bytes": expected.len(),
              "zstandard_version": "1.5.7", "failures": []}),
    )
}

fn execute() -> io::Result<Value> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    require(
        args.len() == 3,
        "usage: compress011-native ARCHIVE EXPECTED_RAW FRAME_SAMPLES",
    )?;
    let archive = PathBuf::from(&args[0]);
    let expected = PathBuf::from(&args[1]);
    let size = match args[2].to_str() {
        Some("64") => 64,
        Some("256") => 256,
        _ => return Err(invalid("expected frame size 64 or 256")),
    };
    require(
        zstd_safe::version_number() == ZSTD_VERSION,
        "unexpected Zstandard version",
    )?;
    let input = complete_bytes(&expected, (SAMPLES * WORD_BYTES) as u64)?;
    require(
        input.len() == SAMPLES * WORD_BYTES,
        "expected 4096 complete source words",
    )?;
    measured_run(&archive, &input, size)
}

fn main() -> ExitCode {
    let result = execute();
    let success = result.is_ok();
    let output = result.unwrap_or_else(|error| {
        json!({
            "failures": [{"stage": "native_receiver", "error": error.to_string()}],
            "peak_rss_bytes": peak_rss().ok(),
        })
    });
    let mut stdout = io::stdout().lock();
    if serde_json::to_writer(&mut stdout, &output).is_err() || stdout.write_all(b"\n").is_err() {
        return ExitCode::FAILURE;
    }
    if success {
        ExitCode::SUCCESS
    } else {
        ExitCode::FAILURE
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    fn centered(words: &[u32], tag: u8, minimum_bytes: usize) -> Vec<u8> {
        let min = *words.iter().min().unwrap();
        let max = *words.iter().max().unwrap();
        let width = (u32::BITS - (max - min).leading_zeros()) as usize;
        let mut result = vec![tag];
        result.extend_from_slice(&min.to_le_bytes()[..minimum_bytes]);
        result.push(width as u8);
        let base = result.len();
        result.resize(base + (width * words.len()).div_ceil(8), 0);
        for (index, &word) in words.iter().enumerate() {
            let delta = word - min;
            for bit in 0..width {
                let destination = index * width + bit;
                result[base + destination / 8] |= (((delta >> bit) & 1) as u8) << (destination % 8);
            }
        }
        result
    }

    fn archive(size: usize, wide: bool) -> (Vec<u8>, Vec<u8>) {
        let step = if wide { 3001 } else { 3 };
        let words: Vec<u32> = (0..SAMPLES)
            .map(|i| 0x70000000 + i as u32 * step + (i as u32).wrapping_mul(99991) % 251)
            .collect();
        let raw: Vec<u8> = words.iter().flat_map(|w| w.to_le_bytes()).collect();
        let mut previous = 0u32;
        let residuals: Vec<u8> = words
            .iter()
            .flat_map(|&word| {
                let delta = word.wrapping_sub(previous);
                previous = word;
                delta.to_le_bytes()
            })
            .collect();
        let stride = size * WORD_BYTES;
        let compressed: Vec<Vec<u8>> = residuals
            .chunks(stride)
            .map(|chunk| zstd::bulk::compress(chunk, 3).unwrap())
            .collect();
        let length_deltas: Vec<u32> = compressed[..compressed.len() - 1]
            .iter()
            .map(|frame| frame.len() as u32)
            .collect();
        let restarts: Vec<u32> = (size..words.len())
            .step_by(size)
            .map(|first| words[first - 1])
            .collect();
        let mut result = b"DFR8".to_vec();
        result.push(size.trailing_zeros() as u8);
        result.extend_from_slice(&(SAMPLES as u32).to_le_bytes());
        result.extend_from_slice(&crc32fast::hash(&raw).to_le_bytes());
        result.extend_from_slice(&centered(&length_deltas, 0x03, 2));
        result.extend_from_slice(&centered(&restarts, 0x10, 4));
        for original in raw.chunks(stride) {
            result.extend_from_slice(&crc32fast::hash(original).to_le_bytes());
        }
        for frame in compressed {
            result.extend_from_slice(&frame);
        }
        (result, raw)
    }

    fn directory(bytes: &[u8], mode: Mode) -> io::Result<Directory> {
        directory::validate(
            &mut Cursor::new(bytes),
            bytes.len() as u64,
            &mut ReadAccounting::default(),
        )?
        .build(mode)
    }

    #[test]
    fn real_archive_mixed_width_fallback_and_all_restores() {
        for size in [64, 256] {
            for wide in [false, true] {
                let (archive, raw) = archive(size, wide);
                for mode in MODES {
                    let state = directory(&archive, mode).unwrap();
                    let selection = state.selection();
                    if mode == Mode::Adaptive {
                        let value = json!(selection.unwrap());
                        assert_eq!(value["offset"]["width_bytes"], 2);
                        assert_eq!(value["restart"]["width_bytes"], if wide { 4 } else { 2 });
                    } else {
                        assert!(selection.is_none());
                    }
                    let (full, work, lengths) =
                        restore_full(&mut Cursor::new(&archive), &state).unwrap();
                    assert_eq!(full, raw);
                    assert_eq!(work.bytes + state.payload_base() as usize, archive.len());
                    assert_eq!(lengths.len(), SAMPLES / size);
                    let start = size - 1;
                    let chunk =
                        restore_chunk(&mut Cursor::new(&archive), &state, start, REQUEST_ROWS)
                            .unwrap();
                    assert_eq!(
                        chunk.data,
                        raw[start * WORD_BYTES..(start + REQUEST_ROWS) * WORD_BYTES]
                    );
                    assert_eq!((chunk.first, chunk.last, chunk.rows), (0, 1, 2 * size));
                    assert_eq!(chunk.payload.spans.len(), 2);
                }
            }
        }
    }

    #[test]
    fn rejects_touched_corruption_and_bad_extent_while_skipping_unrelated_damage() {
        let (archive, raw) = archive(64, true);
        for mode in MODES {
            let parsed = directory(&archive, mode).unwrap();
            let selected = parsed.frame(8).unwrap();
            let mut damaged = archive.clone();
            damaged[(parsed.payload_base() + selected.offset) as usize] ^= 0xff;
            let state = directory(&damaged, mode).unwrap();
            let result =
                restore_chunk(&mut Cursor::new(&damaged), &state, 0, REQUEST_ROWS).unwrap();
            assert_eq!(result.data, raw[..REQUEST_ROWS * WORD_BYTES]);
            assert_eq!(result.payload.spans.len(), 1);
            assert!(
                restore_chunk(&mut Cursor::new(&damaged), &state, 8 * 64, REQUEST_ROWS).is_err()
            );
            assert!(restore_full(&mut Cursor::new(&damaged), &state).is_err());
            let mut trailing = archive.clone();
            trailing.push(0);
            let state = directory(&trailing, mode).unwrap();
            assert!(restore_full(&mut Cursor::new(&trailing), &state).is_err());
            assert!(restore_chunk(&mut Cursor::new(&archive), &parsed, 0, 0).is_err());
            assert!(restore_chunk(&mut Cursor::new(&archive), &parsed, SAMPLES - 1, 2).is_err());
            let mut checksum = archive.clone();
            checksum[9] ^= 0xff;
            let state = directory(&checksum, mode).unwrap();
            assert!(restore_full(&mut Cursor::new(&checksum), &state).is_err());
            assert!(restore_chunk(&mut Cursor::new(&checksum), &state, 0, REQUEST_ROWS).is_ok());
        }
    }

    #[test]
    fn paired_prefix_exactness() {
        let pair = crossover(20, 21, &[2, 3, 2, 3], &[2, 1, 2, 2]);
        assert_eq!(pair.first_strict, Some(2));
        assert_eq!(pair.strict_for_suffix, Some(2));
        assert_eq!(pair.left_minus_right, 2);
        let tie = crossover(11, 11, &[7, 3], &[7, 3]);
        assert_eq!(tie.first_strict, None);
        assert_eq!(tie.strict_for_suffix, None);
    }
}
