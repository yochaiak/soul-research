// Reuse the pinned released Engine and its previously checked finite-difference
// witness implementation. Only the fixed scope schedule changes here.
#[allow(dead_code)]
mod witness {
    include!("../../../soul-compress-006/engine_probe/src/main.rs");

    const RESTART_WORDS: usize = 63;
    const GROUP_WORDS: usize = 8;
    const RESTART_ATTEMPTS: usize = 16;

    fn groups(values: &[u32], fit: Fit) -> Arm {
        let mut result = Arm::default();
        for (index, group) in values.chunks(GROUP_WORDS).enumerate() {
            probe_scope(&mut result, "group", index * GROUP_WORDS, group, fit);
        }
        debug_assert!(result.attempted <= RESTART_ATTEMPTS);
        result
    }

    pub fn run() -> Result<(), Box<dyn std::error::Error>> {
        let mut input = Vec::new();
        io::stdin()
            .lock()
            .take((4 * RESTART_WORDS + 1) as u64)
            .read_to_end(&mut input)?;
        if !input.len().is_multiple_of(4) || input.len() > 4 * RESTART_WORDS {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid restart words").into());
        }
        let words: Vec<_> = input
            .chunks_exact(4)
            .map(|chunk| u32::from_le_bytes(chunk.try_into().unwrap()))
            .collect();
        let begin = Instant::now();
        let engine = groups(&words, engine_fit);
        let engine_ns = begin.elapsed().as_nanos();
        let begin = Instant::now();
        let conventional = groups(&words, conventional_fit);
        let conventional_ns = begin.elapsed().as_nanos();
        serde_json::to_writer(
            io::stdout().lock(),
            &Receipt {
                words: words.len(),
                engine,
                conventional,
                engine_ns,
                conventional_ns,
            },
        )?;
        Ok(())
    }

    #[cfg(test)]
    mod restart_tests {
        use super::*;

        #[test]
        fn fixed_groups_and_tail_have_bounded_matching_witnesses() {
            let mut data: Vec<u32> = (0..63).map(|x| 100 + x * x).collect();
            let known = groups(&data, engine_fit);
            assert_eq!(known.attempted, RESTART_ATTEMPTS);
            assert_eq!(known.refused, 8);
            assert_eq!(known, groups(&data, conventional_fit));
            data[6] += 1;
            let corrupted_law = groups(&data, engine_fit);
            assert_eq!(corrupted_law.refused, 9);
            assert_eq!(corrupted_law, groups(&data, conventional_fit));

            let short = groups(&[400, 399], engine_fit);
            let affine_tail = groups(&[400, 399, 398], conventional_fit);
            assert_eq!(short.attempted, 0);
            assert_eq!(affine_tail.attempted, 1);
            assert_eq!(affine_tail.proposals[0].coefficients, [400, -1]);
        }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    witness::run()
}
