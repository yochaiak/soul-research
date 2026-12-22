use soul_runtime::{Scope, STEPS};
use std::collections::HashSet;
use std::env;
use std::fs;
use std::io::{self, Read, Write};
use std::path::Path;

const MAGIC: &[u8; 4] = b"SCA1";
const HEADER: usize = 9;
const COORDINATE_BYTES: usize = 16;
const TRAJECTORY_BYTES: usize = STEPS * COORDINATE_BYTES;
const WORD_COUNT: usize = 1 << STEPS;
const MAX_BYTES: usize = 64 * 1024 * 1024;

fn coordinates(scope: &Scope) -> (i64, i64) {
    let pair = scope.readout();
    (
        pair.first()
            .try_into()
            .expect("Engine first resident bound"),
        pair.second()
            .try_into()
            .expect("Engine second resident bound"),
    )
}

fn push(scope: &mut Scope, value: bool) {
    scope.push(value).expect("legal bounded Scope history");
}

fn visit_words(scope: Scope, depth: usize, levels: &mut [HashSet<(i64, i64)>]) {
    if depth == levels.len() {
        return;
    }
    for bit in [false, true] {
        let mut next = scope;
        push(&mut next, bit);
        levels[depth].insert(coordinates(&next));
        visit_words(next, depth + 1, levels);
    }
}

fn census() {
    let mut levels: Vec<_> = (0..STEPS).map(|_| HashSet::new()).collect();
    visit_words(Scope::default(), 0, &mut levels);
    let counts: Vec<_> = levels.iter().map(HashSet::len).collect();
    let across: HashSet<_> = levels.into_iter().flatten().collect();
    println!(
        "{{\"by_depth\": {counts:?}, \"across_depths\": {}}}",
        across.len()
    );
}

fn expected_pair(observation: &[u8]) -> (i64, i64) {
    (
        i64::from_le_bytes(observation[..8].try_into().unwrap()),
        i64::from_le_bytes(observation[8..].try_into().unwrap()),
    )
}

fn infer_word(trajectory: &[u8]) -> Option<u16> {
    let mut scope = Scope::default();
    let mut word: u16 = 0;
    for observation in trajectory.chunks_exact(COORDINATE_BYTES) {
        let expected = expected_pair(observation);
        let mut zero = scope;
        let mut one = scope;
        push(&mut zero, false);
        push(&mut one, true);
        let (selected, bit) = match (
            coordinates(&zero) == expected,
            coordinates(&one) == expected,
        ) {
            (true, false) => (zero, 0),
            (false, true) => (one, 1),
            _ => return None,
        };
        scope = selected;
        word = (word << 1) | bit;
    }
    Some(word)
}

fn append_trajectory(word: u16, output: &mut Vec<u8>) {
    let mut scope = Scope::default();
    for shift in (0..STEPS).rev() {
        push(&mut scope, ((word >> shift) & 1) == 1);
        let (first, second) = coordinates(&scope);
        output.extend_from_slice(&first.to_le_bytes());
        output.extend_from_slice(&second.to_le_bytes());
    }
}

fn header(mode: u8, count: usize) -> Vec<u8> {
    let count: u32 = count.try_into().expect("64 MiB research fixture limit");
    let mut bytes = Vec::from(MAGIC.as_slice());
    bytes.push(mode);
    bytes.extend_from_slice(&count.to_le_bytes());
    bytes
}

fn encode(input: &[u8]) -> Vec<u8> {
    if !input.is_empty() && input.len() % TRAJECTORY_BYTES == 0 {
        let mut output = header(16, input.len() / TRAJECTORY_BYTES);
        for trajectory in input.chunks_exact(TRAJECTORY_BYTES) {
            if let Some(word) = infer_word(trajectory) {
                output.extend_from_slice(&word.to_be_bytes());
            } else {
                output.clear();
                break;
            }
        }
        if !output.is_empty() {
            return output;
        }
    }
    let mut output = header(0, input.len());
    output.extend_from_slice(input);
    output
}

fn decode(archive: &[u8]) -> io::Result<Vec<u8>> {
    let invalid = || io::Error::new(io::ErrorKind::InvalidData, "invalid research archive");
    if archive.len() < HEADER || &archive[..4] != MAGIC {
        return Err(invalid());
    }
    let count = u32::from_le_bytes(archive[5..9].try_into().unwrap()) as usize;
    let payload = &archive[HEADER..];
    match archive[4] {
        0 if count <= MAX_BYTES && payload.len() == count => Ok(payload.to_vec()),
        16 if count != 0 && count <= MAX_BYTES / TRAJECTORY_BYTES && payload.len() == 2 * count => {
            let mut output = Vec::with_capacity(count * TRAJECTORY_BYTES);
            for word in payload.chunks_exact(2) {
                append_trajectory(u16::from_be_bytes(word.try_into().unwrap()), &mut output);
            }
            Ok(output)
        }
        255 if count == WORD_COUNT && payload.is_empty() => {
            let mut output = Vec::with_capacity(count * TRAJECTORY_BYTES);
            for word in 0..=u16::MAX {
                append_trajectory(word, &mut output);
            }
            Ok(output)
        }
        _ => Err(invalid()),
    }
}

fn splitmix64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9e3779b97f4a7c15);
    let first = (*state ^ (*state >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    let second = (first ^ (first >> 27)).wrapping_mul(0x94d049bb133111eb);
    second ^ (second >> 31)
}

fn fixtures(directory: &Path) -> io::Result<()> {
    let mut ordered = Vec::with_capacity(WORD_COUNT * TRAJECTORY_BYTES);
    for word in 0..=u16::MAX {
        append_trajectory(word, &mut ordered);
    }
    fs::write(directory.join("ordered.bin"), &ordered)?;
    drop(ordered);

    let mut state = 0xa1ce80c611ead515;
    let mut sampled = Vec::with_capacity(4096 * TRAJECTORY_BYTES);
    for _ in 0..4096 {
        append_trajectory(splitmix64(&mut state) as u16, &mut sampled);
    }
    fs::write(directory.join("sampled.bin"), &sampled)?;
    sampled[0] ^= 1;
    fs::write(directory.join("out-of-law.bin"), &sampled)?;

    state = 0xdd1930d396b4e2a1;
    let mut random = Vec::with_capacity(1 << 20);
    for _ in 0..(1 << 17) {
        random.extend_from_slice(&splitmix64(&mut state).to_le_bytes());
    }
    fs::write(directory.join("pseudorandom.bin"), random)
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let stdin = io::stdin();
    let mut input = Vec::new();
    match args.as_slice() {
        [command, directory] if command == "fixtures" => fixtures(Path::new(directory)),
        [command] if command == "census" => {
            census();
            Ok(())
        }
        [command] if command == "encode" || command == "decode" => {
            let limit = MAX_BYTES + if command == "decode" { HEADER } else { 0 };
            stdin.take((limit + 1) as u64).read_to_end(&mut input)?;
            if input.len() > limit {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "research fixture exceeds limit",
                ));
            }
            let output = if command == "encode" {
                encode(&input)
            } else {
                decode(&input)?
            };
            io::stdout().write_all(&output)
        }
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "use fixtures DIR, census, encode or decode",
        )),
    }
}
