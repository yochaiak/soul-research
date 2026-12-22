//! Shared native validation and retained representations for global DFR8 archives.

use serde::Serialize;
use std::io::{self, Read, Seek, SeekFrom};
use std::mem::{align_of, size_of};
use std::ops::AddAssign;

pub const MAX_ARCHIVE_BYTES: u64 = 32 * 1024;
const HEADER_BYTES: usize = 13;
const INDEX_HEADER: usize = 4;
const RESTART_HEADER: usize = 6;
const STRIDE: usize = 8;
const MAX_FRAMES: usize = 64;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Typed,
    Packed,
    Adaptive,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
pub struct ReadAccounting {
    pub header_bytes: usize,
    pub index_bytes: usize,
    pub restart_bytes: usize,
    pub checksum_bytes: usize,
}

impl ReadAccounting {
    pub fn total_bytes(self) -> usize {
        self.header_bytes + self.index_bytes + self.restart_bytes + self.checksum_bytes
    }
}

#[derive(Clone, Copy)]
struct Metadata {
    frame_size: u32,
    samples: u32,
    archive_crc: u32,
    payload_base: u32,
    payload_extent: u32,
}

impl Metadata {
    fn frame_count(self) -> usize {
        self.samples.div_ceil(self.frame_size) as usize
    }

    fn frame_rows(self, index: usize) -> usize {
        let size = self.frame_size as usize;
        size.min(self.samples as usize - index * size)
    }
}

pub struct Validated {
    meta: Metadata,
    offsets: Vec<u32>,
    restarts: Vec<u32>,
    offset_wire: Vec<u8>,
    restart_wire: Vec<u8>,
    crcs: Vec<u32>,
}

fn invalid(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, reason)
}

fn require(condition: bool, reason: &'static str) -> io::Result<()> {
    if condition {
        Ok(())
    } else {
        Err(invalid(reason))
    }
}

fn read_counted<R: Read>(
    reader: &mut R,
    mut buffer: &mut [u8],
    count: &mut usize,
) -> io::Result<()> {
    while !buffer.is_empty() {
        match reader.read(buffer) {
            Ok(0) => return Err(io::Error::from(io::ErrorKind::UnexpectedEof)),
            Ok(n) => {
                *count += n;
                buffer = &mut buffer[n..];
            }
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error),
        }
    }
    Ok(())
}

fn le_u16(bytes: &[u8]) -> u16 {
    u16::from_le_bytes(bytes.try_into().expect("two checked bytes"))
}

fn le_u32(bytes: &[u8]) -> u32 {
    u32::from_le_bytes(bytes.try_into().expect("four checked bytes"))
}

fn read_wire<const HEADER: usize, R: Read>(
    reader: &mut R,
    count: usize,
    tag: u8,
    max_width: u8,
    bytes: &mut usize,
) -> io::Result<Vec<u8>> {
    if count == 0 {
        return Ok(Vec::new());
    }
    let mut prefix = [0; HEADER];
    read_counted(reader, &mut prefix, bytes)?;
    require(prefix[0] == tag, "invalid packed directory tag")?;
    let width = prefix[HEADER - 1];
    require(width <= max_width, "invalid packed directory bit width")?;
    let bits = usize::from(width) * count;
    let mut wire = vec![0; HEADER + bits.div_ceil(8)];
    wire[..HEADER].copy_from_slice(&prefix);
    read_counted(reader, &mut wire[HEADER..], bytes)?;
    if !bits.is_multiple_of(8) {
        require(
            wire[wire.len() - 1] >> (bits % 8) == 0,
            "nonzero packed directory padding",
        )?;
    }
    Ok(wire)
}

fn packed_field(body: &[u8], width: u8, index: usize) -> u32 {
    if width == 0 {
        return 0;
    }
    let width = usize::from(width);
    let bit = width * index;
    let byte = bit / 8;
    let skip = bit % 8;
    let size = (skip + width).div_ceil(8);
    let mut window = [0; 8];
    window[..size].copy_from_slice(&body[byte..byte + size]);
    ((u64::from_le_bytes(window) >> skip) & ((1_u64 << width) - 1)) as u32
}

fn centered(body: &[u8], base: u32, width: u8, count: usize, limit: u32) -> io::Result<Vec<u32>> {
    let mut minimum = u32::MAX;
    let mut maximum = 0;
    let mut decoded = Vec::with_capacity(count);
    for index in 0..count {
        let delta = packed_field(body, width, index);
        minimum = minimum.min(delta);
        maximum = maximum.max(delta);
        let word = base
            .checked_add(delta)
            .ok_or_else(|| invalid("packed directory word overflows u32"))?;
        require(
            word <= limit,
            "packed directory word exceeds its type bound",
        )?;
        decoded.push(word);
    }
    require(
        minimum == 0 && u32::BITS - maximum.leading_zeros() == u32::from(width),
        "noncanonical packed base or width",
    )?;
    Ok(decoded)
}

pub fn validate<R: Read + Seek>(
    reader: &mut R,
    extent: u64,
    reads: &mut ReadAccounting,
) -> io::Result<Validated> {
    require(
        extent <= MAX_ARCHIVE_BYTES,
        "archive extent exceeds maximum",
    )?;
    reader.seek(SeekFrom::Start(0))?;
    let mut header = [0; HEADER_BYTES];
    read_counted(reader, &mut header, &mut reads.header_bytes)?;
    require(
        &header[..4] == b"DFR8" && matches!(header[4], 6 | 8),
        "invalid DFR8 header",
    )?;
    let samples = le_u32(&header[5..9]);
    require(samples <= 4096, "sample count exceeds maximum")?;
    let frame_size = 1_u32 << header[4];
    let frames = samples.div_ceil(frame_size) as usize;
    require(
        frames <= MAX_FRAMES,
        "directory frame count exceeds maximum",
    )?;
    let later = frames.saturating_sub(1);

    let offset_wire =
        read_wire::<INDEX_HEADER, _>(reader, later, 0x03, 16, &mut reads.index_bytes)?;
    let mut offsets = Vec::new();
    if later > 0 {
        let base = u32::from(le_u16(&offset_wire[1..3]));
        require(base > 0, "packed offset gaps must be positive")?;
        offsets = centered(
            &offset_wire[INDEX_HEADER..],
            base,
            offset_wire[3],
            later,
            u32::from(u16::MAX),
        )?;
        let mut sum = 0_u32;
        for offset in &mut offsets {
            sum = sum
                .checked_add(*offset)
                .ok_or_else(|| invalid("packed offset sum overflows u32"))?;
            *offset = sum;
        }
    }

    let restart_wire =
        read_wire::<RESTART_HEADER, _>(reader, later, 0x10, 32, &mut reads.restart_bytes)?;
    let mut restarts = Vec::new();
    if later > 0 {
        restarts = centered(
            &restart_wire[RESTART_HEADER..],
            le_u32(&restart_wire[1..5]),
            restart_wire[5],
            later,
            u32::MAX,
        )?;
    }

    let mut checksum_wire = vec![0; size_of::<u32>() * frames];
    read_counted(reader, &mut checksum_wire, &mut reads.checksum_bytes)?;
    let crcs = checksum_wire
        .chunks_exact(size_of::<u32>())
        .map(le_u32)
        .collect();
    let payload_base = reader.stream_position()?;
    let payload_extent = extent
        .checked_sub(payload_base)
        .ok_or_else(|| invalid("directory exceeds archive extent"))?;
    require(
        frames > 0 || payload_extent == 0,
        "unexpected empty archive payload",
    )?;
    // Both values are bounded by the checked archive cap.
    let meta = Metadata {
        frame_size,
        samples,
        archive_crc: le_u32(&header[9..13]),
        payload_base: payload_base as u32,
        payload_extent: payload_extent as u32,
    };
    for index in 0..frames {
        let (start, end) = typed_span(&offsets, meta.payload_extent, index, index + 1 == frames);
        require(
            start < end && end <= meta.payload_extent,
            "invalid frame span",
        )?;
        require(
            (end - start) as usize <= zstd_safe::compress_bound(meta.frame_rows(index) * 4),
            "frame span exceeds Zstandard bound",
        )?;
    }
    Ok(Validated {
        meta,
        offsets,
        restarts,
        offset_wire,
        restart_wire,
        crcs,
    })
}

enum Offsets {
    Empty,
    Narrow(Vec<u16>),
    Wide(Vec<u32>),
}

enum Restarts {
    Empty,
    Narrow { minimum: u32, words: Vec<u16> },
    Wide(Vec<u32>),
}

enum Tables {
    Typed {
        offsets: Vec<u32>,
        restarts: Vec<u32>,
    },
    Packed {
        offset_wire: Vec<u8>,
        restart_wire: Vec<u8>,
        checkpoints: Vec<u32>,
    },
    Adaptive {
        offsets: Offsets,
        restarts: Restarts,
    },
}

pub struct Directory {
    meta: Metadata,
    crcs: Vec<u32>,
    tables: Tables,
}

fn adaptive_offsets(words: Vec<u32>) -> io::Result<Offsets> {
    let Some(&maximum) = words.iter().max() else {
        return Ok(Offsets::Empty);
    };
    if u16::try_from(maximum).is_err() {
        return Ok(Offsets::Wide(words));
    }
    let narrow = words
        .into_iter()
        .map(u16::try_from)
        .collect::<Result<_, _>>()
        .map_err(|_| invalid("offset conversion failed its proven bound"))?;
    Ok(Offsets::Narrow(narrow))
}

fn adaptive_restarts(words: Vec<u32>) -> io::Result<Restarts> {
    let Some(&minimum) = words.iter().min() else {
        return Ok(Restarts::Empty);
    };
    let maximum = *words.iter().max().expect("validated nonempty words");
    if u16::try_from(maximum - minimum).is_err() {
        return Ok(Restarts::Wide(words));
    }
    let narrow = words
        .into_iter()
        .map(|word| u16::try_from(word - minimum))
        .collect::<Result<_, _>>()
        .map_err(|_| invalid("restart conversion failed its proven bound"))?;
    Ok(Restarts::Narrow {
        minimum,
        words: narrow,
    })
}

impl Validated {
    pub fn build(self, mode: Mode) -> io::Result<Directory> {
        let Self {
            meta,
            offsets,
            restarts,
            offset_wire,
            restart_wire,
            crcs,
        } = self;
        let tables = match mode {
            Mode::Typed => Tables::Typed { offsets, restarts },
            Mode::Packed => Tables::Packed {
                offset_wire,
                restart_wire,
                checkpoints: offsets
                    .iter()
                    .skip(STRIDE - 1)
                    .step_by(STRIDE)
                    .copied()
                    .collect(),
            },
            Mode::Adaptive => Tables::Adaptive {
                offsets: adaptive_offsets(offsets)?,
                restarts: adaptive_restarts(restarts)?,
            },
        };
        Ok(Directory { meta, crcs, tables })
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Frame {
    pub offset: u64,
    pub length: usize,
    pub predecessor: u32,
    pub checksum: u32,
}

fn typed_span<T: Copy + Into<u32>>(
    offsets: &[T],
    extent: u32,
    index: usize,
    last: bool,
) -> (u32, u32) {
    let start = if index > 0 {
        offsets[index - 1].into()
    } else {
        0
    };
    let end = if last { extent } else { offsets[index].into() };
    (start, end)
}

fn packed_span(
    wire: &[u8],
    checkpoints: &[u32],
    extent: u32,
    index: usize,
    last: bool,
) -> (u32, u32) {
    let block = index / STRIDE;
    let mut start = if block > 0 { checkpoints[block - 1] } else { 0 };
    let first = block * STRIDE;
    if first == index && last {
        return (start, extent);
    }
    let minimum = u32::from(le_u16(&wire[1..3]));
    let width = wire[3];
    let body = &wire[INDEX_HEADER..];
    for field in first..index {
        start += minimum + packed_field(body, width, field);
    }
    let end = if last {
        extent
    } else {
        start + minimum + packed_field(body, width, index)
    };
    (start, end)
}

impl Directory {
    pub fn frame_count(&self) -> usize {
        self.meta.frame_count()
    }
    pub fn frame_size(&self) -> usize {
        self.meta.frame_size as usize
    }
    pub fn samples(&self) -> usize {
        self.meta.samples as usize
    }
    pub fn archive_crc(&self) -> u32 {
        self.meta.archive_crc
    }
    pub fn payload_base(&self) -> u64 {
        u64::from(self.meta.payload_base)
    }

    fn last(&self, index: usize) -> io::Result<bool> {
        require(index < self.frame_count(), "frame is outside directory")?;
        Ok(index + 1 == self.frame_count())
    }

    pub fn frame(&self, index: usize) -> io::Result<Frame> {
        let last = self.last(index)?;
        let extent = self.meta.payload_extent;
        let (start, end, predecessor) = match &self.tables {
            Tables::Typed { offsets, restarts } => {
                let (start, end) = typed_span(offsets, extent, index, last);
                let previous = if index > 0 { restarts[index - 1] } else { 0 };
                (start, end, previous)
            }
            Tables::Packed {
                offset_wire,
                restart_wire,
                checkpoints,
            } => {
                let (start, end) = packed_span(offset_wire, checkpoints, extent, index, last);
                let previous = if index > 0 {
                    le_u32(&restart_wire[1..5])
                        + packed_field(&restart_wire[RESTART_HEADER..], restart_wire[5], index - 1)
                } else {
                    0
                };
                (start, end, previous)
            }
            Tables::Adaptive { offsets, restarts } => {
                let (start, end) = if index == 0 && last {
                    (0, extent)
                } else {
                    match offsets {
                        Offsets::Empty => return Err(invalid("missing explicit offset slab")),
                        Offsets::Narrow(words) => typed_span(words, extent, index, last),
                        Offsets::Wide(words) => typed_span(words, extent, index, last),
                    }
                };
                let previous = if index == 0 {
                    0
                } else {
                    match restarts {
                        Restarts::Empty => return Err(invalid("missing explicit restart slab")),
                        Restarts::Narrow { minimum, words } => {
                            minimum + u32::from(words[index - 1])
                        }
                        Restarts::Wide(words) => words[index - 1],
                    }
                };
                (start, end, previous)
            }
        };
        Ok(Frame {
            offset: u64::from(start),
            length: (end - start) as usize,
            predecessor,
            checksum: self.crcs[index],
        })
    }

    pub fn lookup_work(&self, index: usize) -> io::Result<LookupWork> {
        let last = self.last(index)?;
        let explicit_start = usize::from(index > 0);
        let explicit_end = usize::from(!last);
        let mut work = LookupWork {
            checksum_words: 1,
            payload_extent_fields: usize::from(last),
            ..LookupWork::default()
        };
        match &self.tables {
            Tables::Typed { .. } => {
                work.offset_words = explicit_start + explicit_end;
                work.restart_words = explicit_start;
            }
            Tables::Packed { .. } => {
                work.checkpoint_words = usize::from(index >= STRIDE);
                work.prefix_gap_fields = index % STRIDE;
                work.end_gap_fields = explicit_end;
                work.restart_fields = explicit_start;
            }
            Tables::Adaptive { restarts, .. } => {
                work.offset_words = explicit_start + explicit_end;
                work.restart_words = explicit_start;
                work.selector_fields = usize::from(index > 0 || !last) + explicit_start;
                work.restart_minimum_words =
                    usize::from(index > 0 && matches!(restarts, Restarts::Narrow { .. }));
            }
        }
        Ok(work)
    }

    pub fn selection(&self) -> Option<Selection> {
        let Tables::Adaptive { offsets, restarts } = &self.tables else {
            return None;
        };
        let (offset_mode, offset_width, offset_fallback) = match offsets {
            Offsets::Empty => ("implicit", 0, None),
            Offsets::Narrow(_) => ("u16_absolute", 2, None),
            Offsets::Wide(_) => ("u32_absolute", 4, Some("offset_exceeds_u16")),
        };
        let (restart_mode, restart_width, minimum, restart_fallback) = match restarts {
            Restarts::Empty => ("implicit", 0, None, None),
            Restarts::Narrow { minimum, .. } => ("u16_centered", 2, Some(*minimum), None),
            Restarts::Wide(_) => ("u32_absolute", 4, None, Some("restart_range_exceeds_u16")),
        };
        Some(Selection {
            offset: OffsetSelection {
                mode: offset_mode,
                width_bytes: offset_width,
                fallback_reason: offset_fallback,
            },
            restart: RestartSelection {
                mode: restart_mode,
                width_bytes: restart_width,
                minimum,
                fallback_reason: restart_fallback,
            },
        })
    }

    pub fn memory(&self) -> Memory {
        let absent = Slab::empty::<u32>();
        let (offsets, restarts, checkpoints) = match &self.tables {
            Tables::Typed { offsets, restarts } => {
                (Slab::from_vec(offsets), Slab::from_vec(restarts), absent)
            }
            Tables::Packed {
                offset_wire,
                restart_wire,
                checkpoints,
            } => (
                Slab::from_vec(offset_wire),
                Slab::from_vec(restart_wire),
                Slab::from_vec(checkpoints),
            ),
            Tables::Adaptive { offsets, restarts } => {
                let offsets = match offsets {
                    Offsets::Empty => Slab::empty::<u16>(),
                    Offsets::Narrow(words) => Slab::from_vec(words),
                    Offsets::Wide(words) => Slab::from_vec(words),
                };
                let restarts = match restarts {
                    Restarts::Empty => Slab::empty::<u16>(),
                    Restarts::Narrow { words, .. } => Slab::from_vec(words),
                    Restarts::Wide(words) => Slab::from_vec(words),
                };
                (offsets, restarts, absent)
            }
        };
        let checksums = Slab::from_vec(&self.crcs);
        let slabs = Slabs {
            offsets,
            restarts,
            checksums,
            checkpoints,
        };
        let allocated_bytes = offsets.allocated_bytes
            + restarts.allocated_bytes
            + checksums.allocated_bytes
            + checkpoints.allocated_bytes;
        let inline_bytes = size_of::<Self>();
        let metadata_bytes = size_of::<Metadata>();
        let table_enum_bytes = size_of::<Tables>();
        let checksum_vec_header_bytes = size_of::<Vec<u32>>();
        let inline_accounting = InlineAccounting {
            metadata_bytes,
            table_enum_bytes,
            checksum_vec_header_bytes,
            padding_bytes: inline_bytes
                - metadata_bytes
                - table_enum_bytes
                - checksum_vec_header_bytes,
        };
        Memory {
            inline_bytes,
            inline_align: align_of::<Self>(),
            inline_accounting,
            slabs,
            allocated_bytes,
            retained_bytes: inline_bytes + allocated_bytes,
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
pub struct LookupWork {
    pub offset_words: usize,
    pub length_words: usize,
    pub checkpoint_words: usize,
    pub prefix_gap_fields: usize,
    pub end_gap_fields: usize,
    pub restart_words: usize,
    pub restart_fields: usize,
    pub checksum_words: usize,
    pub payload_extent_fields: usize,
    pub selector_fields: usize,
    pub restart_minimum_words: usize,
}

impl AddAssign for LookupWork {
    fn add_assign(&mut self, rhs: Self) {
        self.offset_words += rhs.offset_words;
        self.length_words += rhs.length_words;
        self.checkpoint_words += rhs.checkpoint_words;
        self.prefix_gap_fields += rhs.prefix_gap_fields;
        self.end_gap_fields += rhs.end_gap_fields;
        self.restart_words += rhs.restart_words;
        self.restart_fields += rhs.restart_fields;
        self.checksum_words += rhs.checksum_words;
        self.payload_extent_fields += rhs.payload_extent_fields;
        self.selector_fields += rhs.selector_fields;
        self.restart_minimum_words += rhs.restart_minimum_words;
    }
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct OffsetSelection {
    pub mode: &'static str,
    pub width_bytes: usize,
    pub fallback_reason: Option<&'static str>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct RestartSelection {
    pub mode: &'static str,
    pub width_bytes: usize,
    pub minimum: Option<u32>,
    pub fallback_reason: Option<&'static str>,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Selection {
    pub offset: OffsetSelection,
    pub restart: RestartSelection,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
pub struct Slab {
    pub len: usize,
    pub capacity: usize,
    pub element_bytes: usize,
    pub allocated_bytes: usize,
}

impl Slab {
    fn empty<T>() -> Self {
        Self {
            len: 0,
            capacity: 0,
            element_bytes: size_of::<T>(),
            allocated_bytes: 0,
        }
    }

    fn from_vec<T>(values: &Vec<T>) -> Self {
        let element_bytes = size_of::<T>();
        Self {
            len: values.len(),
            capacity: values.capacity(),
            element_bytes,
            allocated_bytes: values.capacity() * element_bytes,
        }
    }
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Slabs {
    pub offsets: Slab,
    pub restarts: Slab,
    pub checksums: Slab,
    pub checkpoints: Slab,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct InlineAccounting {
    pub metadata_bytes: usize,
    pub table_enum_bytes: usize,
    pub checksum_vec_header_bytes: usize,
    pub padding_bytes: usize,
}

#[derive(Debug, PartialEq, Eq, Serialize)]
pub struct Memory {
    pub inline_bytes: usize,
    pub inline_align: usize,
    pub inline_accounting: InlineAccounting,
    pub slabs: Slabs,
    pub allocated_bytes: usize,
    pub retained_bytes: usize,
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    fn fixture(samples: u32, offset: &[u8], restart: &[u8], payload: usize) -> Vec<u8> {
        let mut bytes = b"DFR8\x06".to_vec();
        bytes.extend_from_slice(&samples.to_le_bytes());
        bytes.extend_from_slice(&0x1234_5678_u32.to_le_bytes());
        bytes.extend_from_slice(offset);
        bytes.extend_from_slice(restart);
        for frame in 0..samples.div_ceil(64) {
            bytes.extend_from_slice(&(0x8000_0000 + frame).to_le_bytes());
        }
        bytes.resize(bytes.len() + payload, 0);
        bytes
    }

    fn parse(bytes: &[u8]) -> (io::Result<Validated>, ReadAccounting) {
        let mut counts = ReadAccounting::default();
        let parsed = validate(&mut Cursor::new(bytes), bytes.len() as u64, &mut counts);
        (parsed, counts)
    }

    #[test]
    fn exact_frames_allocations_and_stride_eight() {
        let wire = fixture(4096, &[3, 10, 0, 0], &[16, 255, 255, 255, 255, 0], 640);
        for mode in [Mode::Typed, Mode::Packed, Mode::Adaptive] {
            let (source, counts) = parse(&wire);
            let directory = source.unwrap().build(mode).unwrap();
            assert_eq!(counts.total_bytes(), 13 + 4 + 6 + 256);
            assert_eq!(directory.payload_base(), counts.total_bytes() as u64);
            assert_eq!(directory.samples(), 4096);
            assert_eq!(directory.frame_count(), 64);
            for index in 0..64 {
                let frame = directory.frame(index).unwrap();
                assert_eq!(
                    frame,
                    Frame {
                        offset: (10 * index) as u64,
                        length: 10,
                        predecessor: if index == 0 { 0 } else { u32::MAX },
                        checksum: 0x8000_0000 + index as u32
                    }
                );
                let work = directory.lookup_work(index).unwrap();
                if mode == Mode::Packed {
                    assert_eq!(work.prefix_gap_fields, index % 8);
                    assert_eq!(work.end_gap_fields, usize::from(index < 63));
                    assert_eq!(work.checkpoint_words, usize::from(index >= 8));
                } else {
                    assert_eq!(
                        work.offset_words,
                        usize::from(index > 0) + usize::from(index < 63)
                    );
                    assert_eq!(work.prefix_gap_fields, 0);
                }
            }
            assert!(directory.frame(64).is_err());
            let memory = directory.memory();
            assert_eq!(memory.inline_bytes, size_of::<Directory>());
            assert_eq!(memory.inline_align, align_of::<Directory>());
            let inline = memory.inline_accounting;
            assert_eq!(
                inline.metadata_bytes
                    + inline.table_enum_bytes
                    + inline.checksum_vec_header_bytes
                    + inline.padding_bytes,
                memory.inline_bytes
            );
            let slabs = memory.slabs;
            let mut allocated = 0;
            for slab in [
                slabs.offsets,
                slabs.restarts,
                slabs.checksums,
                slabs.checkpoints,
            ] {
                assert!(slab.len <= slab.capacity);
                assert_eq!(slab.allocated_bytes, slab.capacity * slab.element_bytes);
                allocated += slab.allocated_bytes;
            }
            assert_eq!(allocated, memory.allocated_bytes);
            assert_eq!(memory.retained_bytes, memory.inline_bytes + allocated);
            if mode == Mode::Packed {
                assert_eq!(slabs.checkpoints.len, 7);
                assert_eq!(slabs.offsets.len, counts.index_bytes);
                assert_eq!(slabs.restarts.len, counts.restart_bytes);
            }
        }
    }

    #[test]
    fn skipped_or_partial_directory_reads_are_counted() {
        for samples in [0, 1, 64] {
            let payload = usize::from(samples > 0);
            let (source, reads) = parse(&fixture(samples, &[], &[], payload));
            assert_eq!((reads.index_bytes, reads.restart_bytes), (0, 0));
            let state = source.unwrap().build(Mode::Adaptive).unwrap();
            assert_eq!(state.memory().slabs.offsets.allocated_bytes, 0);
            assert_eq!(state.memory().slabs.restarts.allocated_bytes, 0);
            if samples > 0 {
                assert_eq!(state.frame(0).unwrap().length, 1);
                assert_eq!(state.lookup_work(0).unwrap().selector_fields, 0);
            }
        }
        let mut wire = fixture(65, &[3, 9, 0, 0], &[16, 91, 0, 0, 0, 0], 21);
        let (_, counts) = parse(&wire);
        wire.truncate(counts.total_bytes() - 1);
        let (truncated, reads) = parse(&wire);
        assert_eq!(
            truncated.err().unwrap().kind(),
            io::ErrorKind::UnexpectedEof
        );
        assert_eq!(reads.checksum_bytes, 7);
        assert_eq!(reads.total_bytes(), wire.len());
    }

    #[test]
    fn rejects_malformed_width_padding_noncanonical_and_overflow() {
        let index = [3, 12, 0, 1, 2];
        let mut restart = [16, 0, 0, 0, 0, 32, 0, 0, 0, 0, 255, 255, 255, 255];
        assert!(parse(&fixture(129, &index, &restart, 32)).0.is_ok());
        for (offset, error) in [
            ([4, 12, 0, 1, 2], "invalid packed directory tag"),
            ([3, 12, 0, 17, 2], "invalid packed directory bit width"),
            ([3, 12, 0, 1, 130], "nonzero packed directory padding"),
            ([3, 12, 0, 2, 4], "noncanonical packed base or width"),
            (
                [3, 255, 255, 1, 2],
                "packed directory word exceeds its type bound",
            ),
        ] {
            assert_eq!(
                parse(&fixture(129, &offset, &restart, 32))
                    .0
                    .err()
                    .unwrap()
                    .to_string(),
                error
            );
        }
        restart[1] = 1;
        assert_eq!(
            parse(&fixture(129, &index, &restart, 32))
                .0
                .err()
                .unwrap()
                .to_string(),
            "packed directory word overflows u32"
        );
        let long = fixture(
            65,
            &[3, 9, 0, 0],
            &[16, 91, 0, 0, 0, 0],
            10 + zstd_safe::compress_bound(4),
        );
        assert_eq!(
            parse(&long).0.err().unwrap().to_string(),
            "frame span exceeds Zstandard bound"
        );
    }

    #[test]
    fn mixed_u16_u32_endpoints_without_expanding_archive_limits() {
        for maximum in [65_535, 65_536, u32::MAX - 1] {
            for range in [65_535, 65_536, u32::MAX] {
                let base = u32::MAX - range;
                let source = Validated {
                    meta: Metadata {
                        frame_size: 64,
                        samples: 129,
                        archive_crc: 0,
                        payload_base: 13,
                        payload_extent: maximum + 1,
                    },
                    offsets: vec![31_000, maximum],
                    restarts: vec![base, u32::MAX],
                    offset_wire: Vec::new(),
                    restart_wire: Vec::new(),
                    crcs: vec![0; 3],
                };
                let state = source.build(Mode::Adaptive).unwrap();
                let selection = state.selection().unwrap();
                let offsets_narrow = maximum <= 65_535;
                let restarts_narrow = range <= 65_535;
                assert_eq!(
                    selection.offset.width_bytes,
                    if offsets_narrow { 2 } else { 4 }
                );
                assert_eq!(
                    selection.restart.width_bytes,
                    if restarts_narrow { 2 } else { 4 }
                );
                assert_eq!(selection.restart.minimum, restarts_narrow.then_some(base));
                assert_eq!(
                    selection.offset.fallback_reason,
                    (!offsets_narrow).then_some("offset_exceeds_u16")
                );
                assert_eq!(
                    selection.restart.fallback_reason,
                    (!restarts_narrow).then_some("restart_range_exceeds_u16")
                );
                assert_eq!(
                    state.frame(0).unwrap(),
                    Frame {
                        offset: 0,
                        length: 31_000,
                        predecessor: 0,
                        checksum: 0
                    }
                );
                assert_eq!(
                    state.frame(1).unwrap(),
                    Frame {
                        offset: 31_000,
                        length: (maximum - 31_000) as usize,
                        predecessor: base,
                        checksum: 0
                    }
                );
                assert_eq!(
                    state.frame(2).unwrap(),
                    Frame {
                        offset: u64::from(maximum),
                        length: 1,
                        predecessor: u32::MAX,
                        checksum: 0
                    }
                );
                assert_eq!(state.lookup_work(0).unwrap().selector_fields, 1);
                let work = state.lookup_work(2).unwrap();
                assert_eq!(work.offset_words, 1);
                assert_eq!(work.selector_fields, 2);
                assert_eq!(work.restart_minimum_words, usize::from(restarts_narrow));
                assert_eq!(work.prefix_gap_fields, 0);
            }
        }
        let mut reads = ReadAccounting::default();
        assert!(validate(&mut Cursor::new([]), MAX_ARCHIVE_BYTES + 1, &mut reads).is_err());
        assert_eq!(reads.total_bytes(), 0);
    }
}
