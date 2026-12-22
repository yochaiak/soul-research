// The frozen DFA4 source supplies the same parser, frame seek, inverse and CRC
// to both arms. This harness only changes the directory lifetime.
#[allow(dead_code)]
mod study {
    include!("../../soul-compress-004/src/main.rs");

    use std::mem::{size_of, size_of_val};
    use std::time::Instant;

    const ROWS: usize = 64;
    const CROSSING: usize = 1023;

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    enum Mode {
        Reread,
        Reuse,
    }

    impl Mode {
        fn parse(text: &OsStr) -> io::Result<Self> {
            match text.to_str() {
                Some("reread") => Ok(Self::Reread),
                Some("reuse") => Ok(Self::Reuse),
                _ => Err(invalid("expected reread or reuse")),
            }
        }

        fn label(self) -> &'static str {
            match self {
                Self::Reread => "reread",
                Self::Reuse => "reuse",
            }
        }
    }

    struct Meter<T> {
        stream: T,
        read_bytes: usize,
    }

    impl<T: Read> Read for Meter<T> {
        fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
            let count = self.stream.read(buffer)?;
            self.read_bytes += count;
            Ok(count)
        }
    }

    impl<T: Seek> Seek for Meter<T> {
        fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
            self.stream.seek(position)
        }
    }

    #[derive(Debug, Default)]
    struct Retained {
        inline: usize,
        offset_capacity_bytes: usize,
        predecessor_capacity_bytes: usize,
        crc_capacity_bytes: usize,
        semantic_entries_bytes: usize,
        serialized_directory_bytes: usize,
    }

    impl Retained {
        fn directory(dir: &Directory) -> Self {
            Self {
                inline: size_of_val(dir),
                offset_capacity_bytes: dir.offsets.capacity() * size_of::<usize>(),
                predecessor_capacity_bytes: dir.predecessors.capacity() * size_of::<u32>(),
                crc_capacity_bytes: dir.checksums.capacity() * size_of::<u32>(),
                semantic_entries_bytes: dir.offsets.len() * size_of::<usize>()
                    + (dir.predecessors.len() + dir.checksums.len()) * size_of::<u32>(),
                serialized_directory_bytes: dir.payload_start,
            }
        }
    }

    #[derive(Debug)]
    struct RequestTrace {
        start: usize,
        touched_frames: Vec<usize>,
        decoded_rows: usize,
        metadata_bytes: usize,
        payload_bytes: usize,
        restore_ns: u128,
    }

    struct Bench {
        output: Vec<u8>,
        setup_directory_ns: u128,
        setup_metadata_bytes: usize,
        retained: Retained,
        requests: Vec<RequestTrace>,
    }

    fn read_from_start(
        reader: &mut (impl Read + Seek),
        archive_len: usize,
    ) -> io::Result<Directory> {
        reader.seek(SeekFrom::Start(0))?;
        let directory = Directory::read(reader, archive_len)?;
        if directory.sample_count != MAX_SAMPLES
            || ![64, 256].contains(&directory.samples_per_frame)
        {
            return Err(invalid(
                "expected a registered 4096-row, 64/256-frame study archive",
            ));
        }
        Ok(directory)
    }

    fn restore(
        reader: &mut (impl Read + Seek),
        directory: &Directory,
        start: usize,
    ) -> io::Result<(Vec<u8>, Vec<usize>, usize)> {
        let end = start
            .checked_add(ROWS)
            .filter(|&end| end <= directory.sample_count)
            .ok_or_else(|| invalid("study chunk request outside archive"))?;
        let frame_size = directory.samples_per_frame;
        let mut output = Vec::with_capacity(ROWS * SAMPLE_BYTES);
        let mut touched = Vec::new();
        let mut rows = 0;
        let mut decoder = Decompressor::new()?;
        for frame in start / frame_size..=(end - 1) / frame_size {
            let decoded = directory.frame(reader, &mut decoder, frame)?;
            let frame_start = frame * frame_size;
            let first = start.saturating_sub(frame_start);
            let last = (end - frame_start).min(directory.rows_in_frame(frame));
            output.extend_from_slice(&decoded[first * SAMPLE_BYTES..last * SAMPLE_BYTES]);
            touched.push(frame);
            rows += decoded.len() / SAMPLE_BYTES;
        }
        Ok((output, touched, rows))
    }

    fn bench(stream: impl Read + Seek, archive_len: usize, mode: Mode) -> io::Result<Bench> {
        let mut reader = Meter {
            stream,
            read_bytes: 0,
        };
        let (retained_dir, setup_directory_ns) = match mode {
            Mode::Reread => (None, 0),
            Mode::Reuse => {
                let setup = Instant::now();
                let directory = read_from_start(&mut reader, archive_len)?;
                (Some(directory), setup.elapsed().as_nanos())
            }
        };
        let setup_metadata_bytes = reader.read_bytes;
        let retained = retained_dir
            .as_ref()
            .map_or_else(Retained::default, Retained::directory);
        let mut requests = Vec::with_capacity(MAX_SAMPLES / ROWS + 1);
        let mut output = Vec::with_capacity((MAX_SAMPLES + ROWS) * SAMPLE_BYTES);
        for start in (0..MAX_SAMPLES).step_by(ROWS).chain([CROSSING]) {
            let before = reader.read_bytes;
            let time = Instant::now();
            let parsed;
            let directory = if let Some(dir) = &retained_dir {
                dir
            } else {
                parsed = read_from_start(&mut reader, archive_len)?;
                &parsed
            };
            let before_payload = reader.read_bytes;
            let (restored, touched_frames, decoded_rows) = restore(&mut reader, directory, start)?;
            let restore_ns = time.elapsed().as_nanos();
            requests.push(RequestTrace {
                start,
                touched_frames,
                decoded_rows,
                metadata_bytes: before_payload - before,
                payload_bytes: reader.read_bytes - before_payload,
                restore_ns,
            });
            output.extend(restored);
        }
        Ok(Bench {
            output,
            setup_directory_ns,
            setup_metadata_bytes,
            retained,
            requests,
        })
    }

    fn write_trace(
        mut out: impl Write,
        mode: Mode,
        archive_len: usize,
        open_ns: u128,
        bench: &Bench,
    ) -> io::Result<()> {
        writeln!(
            out,
            concat!(
                "{{\"mode\":\"{}\",\"archive_bytes\":{},\"setup_open_ns\":{},",
                "\"setup_directory_ns\":{},\"setup_metadata_bytes\":{},"
            ),
            mode.label(),
            archive_len,
            open_ns,
            bench.setup_directory_ns,
            bench.setup_metadata_bytes,
        )?;
        let retained = &bench.retained;
        writeln!(
            out,
            concat!(
                "\"retained_bytes\":{{\"inline\":{},\"offset_capacity_bytes\":{},",
                "\"predecessor_capacity_bytes\":{},\"crc_capacity_bytes\":{},",
                "\"semantic_entries_bytes\":{},\"serialized_directory_bytes\":{}}},\"requests\":["
            ),
            retained.inline,
            retained.offset_capacity_bytes,
            retained.predecessor_capacity_bytes,
            retained.crc_capacity_bytes,
            retained.semantic_entries_bytes,
            retained.serialized_directory_bytes,
        )?;
        for (index, request) in bench.requests.iter().enumerate() {
            let tail = if index + 1 == bench.requests.len() {
                ""
            } else {
                ","
            };
            writeln!(
                out,
                concat!(
                    "{{\"start\":{},\"rows\":{},\"touched_frames\":{:?},",
                    "\"decoded_rows\":{},\"metadata_bytes\":{},\"payload_bytes\":{},",
                    "\"restore_ns\":{}}}{}"
                ),
                request.start,
                ROWS,
                request.touched_frames,
                request.decoded_rows,
                request.metadata_bytes,
                request.payload_bytes,
                request.restore_ns,
                tail,
            )?;
        }
        writeln!(out, "]}}")
    }

    pub fn entry() -> io::Result<()> {
        if zstd_safe::version_number() != ZSTD_VERSION {
            return Err(invalid("study requires pinned Zstandard 1.5.7"));
        }
        let arguments: Vec<_> = env::args_os().skip(1).collect();
        let [mode, path, trace] = arguments.as_slice() else {
            return Err(invalid(
                "usage: dfa4-directory-bench {reread|reuse} ARCHIVE TRACE_JSON",
            ));
        };
        let mode = Mode::parse(mode)?;
        let open = Instant::now();
        if !fs::metadata(path)?.is_file() {
            return Err(invalid("study requires a regular file"));
        }
        let mut file = File::open(path)?;
        let initial = file.metadata()?;
        if !initial.is_file() {
            return Err(invalid("study requires a regular file"));
        }
        let len = usize::try_from(initial.len()).map_err(|_| invalid("study archive too large"))?;
        let modified = initial.modified()?;
        let open_ns = open.elapsed().as_nanos();
        let result = bench(&mut file, len, mode)?;
        let final_info = file.metadata()?;
        if initial.len() != final_info.len() || modified != final_info.modified()? {
            return Err(invalid("study archive changed during the workload"));
        }
        write_trace(File::create(trace)?, mode, len, open_ns, &result)?;
        io::stdout().lock().write_all(&result.output)
    }

    #[cfg(test)]
    mod reuse_tests {
        use super::*;

        fn fixture() -> Vec<u8> {
            (0..MAX_SAMPLES as u32)
                .flat_map(|i| {
                    i.wrapping_mul(0x9e37_79b9)
                        .wrapping_add(i ^ 0x8000_0000)
                        .to_le_bytes()
                })
                .collect()
        }

        #[test]
        fn preserves_fixed_requests_and_actual_payload_work() {
            let raw = fixture();
            for (log, directory) in [(6, 773), (8, 197)] {
                let archive = encode(&raw, log).unwrap();
                let a = bench(Cursor::new(&archive), archive.len(), Mode::Reread).unwrap();
                let b = bench(Cursor::new(&archive), archive.len(), Mode::Reuse).unwrap();
                let request_count = MAX_SAMPLES / ROWS + 1;
                assert_eq!(a.requests.len(), request_count);
                assert_eq!(b.requests.len(), request_count);
                assert_eq!(a.setup_metadata_bytes, 0);
                assert_eq!(a.retained.inline, 0);
                assert_eq!(b.setup_metadata_bytes, directory);
                assert_eq!(b.retained.serialized_directory_bytes, directory);
                assert_eq!(a.output, b.output);
                for (i, (x, y)) in a.requests.iter().zip(&b.requests).enumerate() {
                    let start = if i + 1 == request_count {
                        CROSSING
                    } else {
                        i * ROWS
                    };
                    assert_eq!(
                        &a.output[i * ROWS * SAMPLE_BYTES..(i + 1) * ROWS * SAMPLE_BYTES],
                        &raw[start * SAMPLE_BYTES..(start + ROWS) * SAMPLE_BYTES]
                    );
                    assert_eq!(x.start, y.start);
                    assert_eq!(x.touched_frames, y.touched_frames);
                    assert_eq!(x.decoded_rows, y.decoded_rows);
                    assert_eq!(x.payload_bytes, y.payload_bytes);
                    assert_eq!(x.metadata_bytes, directory);
                    assert_eq!(y.metadata_bytes, 0);
                }
            }
        }

        #[test]
        fn both_arms_reject_touched_corruption() {
            let mut archive = encode(&fixture(), 6).unwrap();
            let directory = Directory::read(&mut Cursor::new(&archive), archive.len()).unwrap();
            archive[directory.payload_start] ^= 1;
            for mode in [Mode::Reread, Mode::Reuse] {
                assert!(bench(Cursor::new(&archive), archive.len(), mode).is_err());
            }
        }
    }
}

fn main() -> std::io::Result<()> {
    study::entry()
}
