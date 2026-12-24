//! A small adaptive model that predicts how many bytes a stream of cells will
//! cost. It only ranks choices. Every reported size comes from a real archive.

const SLOTS: usize = 1 << 20;
const CONTEXTS: usize = 5;
/// Longer streams are measured on their beginning and scaled.
const LIMIT: usize = 1 << 21;

pub struct Estimator {
    slots: Vec<u32>,
    stretch: Vec<f32>,
}

impl Estimator {
    pub fn new() -> Self {
        let stretch = (0..4096)
            .map(|p| {
                let p = (p as f32 + 0.5) / 4096.0;
                (p / (1.0 - p)).ln()
            })
            .collect();
        Self {
            slots: vec![0; SLOTS * CONTEXTS],
            stretch,
        }
    }

    pub fn bytes<'a>(&mut self, cells: impl Iterator<Item = &'a [u8]>) -> f64 {
        self.slots.fill(1 << 31);
        let mut weights = [0.35f32; CONTEXTS];
        let (mut line, mut above): (Vec<u8>, Vec<u8>) = (Vec::new(), Vec::new());
        let mut recent = 0u32;
        let (mut bits, mut seen, mut total) = (0f64, 0usize, 0usize);
        for cell in cells {
            total += cell.len() + 1;
            if seen > LIMIT {
                continue;
            }
            line.clear();
            let mut prefix = 0u32;
            for &byte in cell.iter().chain(b"\n") {
                seen += 1;
                let up = above.get(line.len()).copied().unwrap_or(0);
                let contexts = [
                    recent & 0xff,
                    recent & 0xffff | 1 << 24,
                    recent & 0xff_ffff | 2 << 24,
                    prefix ^ 3 << 24,
                    (prefix ^ u32::from(up) << 8).wrapping_add(4 << 24),
                ]
                .map(|c| c.wrapping_mul(0x9E37_79B1) ^ c >> 15);
                let mut node = 1u32;
                for k in (0..8).rev() {
                    let bit = byte >> k & 1;
                    let mut inputs = [0f32; CONTEXTS];
                    let mut places = [0usize; CONTEXTS];
                    let mut sum = 0f32;
                    for c in 0..CONTEXTS {
                        let h = contexts[c].wrapping_add(node.wrapping_mul(0x2F0B_4C47));
                        places[c] = c * SLOTS + (h ^ h >> 13) as usize % SLOTS;
                        inputs[c] = self.stretch[(self.slots[places[c]] >> 20) as usize];
                        sum += weights[c] * inputs[c];
                    }
                    let p = (1.0 / (1.0 + (-sum).exp())).clamp(0.0002, 0.9998);
                    let error = f32::from(bit) - p;
                    bits -= f64::from(if bit == 1 { p } else { 1.0 - p }).log2();
                    for c in 0..CONTEXTS {
                        weights[c] += 0.004 * error * inputs[c];
                        let slot = &mut self.slots[places[c]];
                        let count = *slot & 0x3f;
                        let chance = (*slot >> 10) as i64;
                        let goal = if bit == 1 { (1 << 22) - 1 } else { 0 };
                        let chance = chance + (goal - chance) * 2 / (2 * i64::from(count) + 3);
                        *slot = (chance as u32) << 10 | (count + 1).min(60);
                    }
                    node = node << 1 | u32::from(bit);
                }
                recent = recent << 8 | u32::from(byte);
                prefix = (prefix ^ u32::from(byte)).wrapping_mul(0x0100_0193).wrapping_add(1);
                line.push(byte);
            }
            std::mem::swap(&mut line, &mut above);
        }
        bits / 8.0 * total as f64 / seen.max(1) as f64
    }
}
