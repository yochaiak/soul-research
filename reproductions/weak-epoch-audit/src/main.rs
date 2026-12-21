use std::hint::black_box;
use std::time::Instant;
use weak_epoch_audit::{direct, Contract, Costs, Method, Receipt, Scope, Verifier};

const EPOCHS: usize = 48;
const RUNS: usize = 9;
const METHOD_LABELS: [(&str, Method); 7] = [
    ("direct", Method::Opaque),
    ("canonical_history", Method::CanonicalHistory),
    ("known_version", Method::KnownVersion),
    ("eager_canary", Method::EagerCanary),
    ("demand_canary", Method::DemandCanary),
    ("enumeration", Method::Enumerate),
    ("dependencies", Method::Dependencies),
];

#[derive(Clone)]
struct Sample {
    active: Scope,
    hidden_profile: u8,
    word: [i8; 16],
}

#[derive(Clone, Copy)]
enum Panel {
    Narrow,
    WideInsensitive,
    Mixed,
    OneSided,
    Repeated,
}

impl Panel {
    fn name(self) -> &'static str {
        match self {
            Self::Narrow => "narrow",
            Self::WideInsensitive => "wide_insensitive",
            Self::Mixed => "mixed",
            Self::OneSided => "one_sided",
            Self::Repeated => "repeated",
        }
    }
}

struct Bits(u64);

impl Bits {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }

    fn pulse(&mut self, range: i8) -> i8 {
        let bits = self.next();
        let magnitude = 1 + ((bits >> 1) % u64::try_from(range).unwrap()) as i8;
        if bits & 1 != 0 {
            magnitude
        } else {
            -magnitude
        }
    }
}

fn workload(panel: Panel, requests: usize, seed: u64) -> Vec<Sample> {
    let mut rng = Bits(seed);
    let mut stream = Vec::with_capacity(EPOCHS * requests);
    for epoch in 0..EPOCHS {
        let active = Scope {
            source: 1 + (epoch % 2) as u64,
            epoch: epoch as u64,
        };
        let hidden_profile = (rng.next() & 3) as u8;
        let mut repeat_bank = [[0; 16]; 3];
        for candidate in &mut repeat_bank {
            *candidate = std::array::from_fn(|_| rng.pulse(16));
        }
        for index in 0..requests {
            let mut sample = Sample {
                active,
                hidden_profile,
                word: [0; 16],
            };
            match panel {
                Panel::Narrow => sample.word = std::array::from_fn(|_| rng.pulse(4)),
                Panel::WideInsensitive => {
                    // The span bound is inconclusive, but these warm,
                    // gradually drifted trajectories never touch the cap.
                    let levels = [-8, -7, -4, -2, 1, 4, 6, 8];
                    sample.word = std::array::from_fn(|i| {
                        levels[i / 2] + i8::from((rng.next() & 1 != 0) && levels[i / 2] != -2)
                    });
                    if rng.next() & 1 == 0 {
                        sample.word = sample.word.map(|x| -x);
                    }
                }
                Panel::Mixed => {
                    sample.word = std::array::from_fn(|_| rng.pulse(4));
                    match index % 12 {
                        4 => sample.word[0] = 16,
                        8 => sample.word[0] = -16,
                        11 => sample.word = std::array::from_fn(|_| rng.pulse(16)),
                        _ => (),
                    }
                }
                Panel::OneSided => {
                    sample.word = std::array::from_fn(|_| rng.pulse(4));
                    if index % 8 == 0 {
                        sample.word[0] = 16;
                    }
                }
                Panel::Repeated => sample.word = repeat_bank[index % repeat_bank.len()],
            }
            stream.push(sample);
        }
    }
    stream
}

fn run(method: Method, samples: &[Sample], correct: Option<&[Receipt]>) -> (u128, Costs) {
    let started = Instant::now();
    let mut verifier = Verifier::new(method);
    for (i, sample) in samples.iter().enumerate() {
        let sample = black_box(sample);
        let contract = if matches!(method, Method::KnownVersion) {
            Contract::Versioned(sample.active, sample.hidden_profile)
        } else {
            Contract::Scoped(sample.active)
        };
        let result = verifier
            .publish(&sample.word, contract, |word| {
                direct(black_box(word), black_box(sample.hidden_profile))
            })
            .expect("legal and in family");
        if let Some(correct) = correct {
            assert_eq!(result, correct[i], "first mismatched request at {i}");
        }
        black_box(result);
    }
    let cost = verifier.cost;
    // Include history disposal along with acquisition, cache retention and
    // every request. Fixture generation and untimed output grading are shared.
    drop(verifier);
    (started.elapsed().as_nanos(), cost)
}

fn main() {
    let seed = std::env::args()
        .nth(1)
        .map_or(3950019, |arg| arg.parse().unwrap());
    println!(
        "panel,epoch_requests,epochs,seed,method,median_ns,min_ns,max_ns,audits,audit_pulses,projections,projection_pulses,dependency_routes,cache_hits,peak_cache_entries"
    );
    for panel in [
        Panel::Narrow,
        Panel::WideInsensitive,
        Panel::Mixed,
        Panel::OneSided,
        Panel::Repeated,
    ] {
        for requests in [8, 64, 256] {
            let stream = workload(panel, requests, seed);
            let correct: Vec<_> = stream
                .iter()
                .map(|sample| direct(&sample.word, sample.hidden_profile))
                .collect();
            let mut totals = [[0; METHOD_LABELS.len()]; RUNS];
            let mut costs = [Costs::default(); METHOD_LABELS.len()];
            for (index, (_, method)) in METHOD_LABELS.into_iter().enumerate() {
                costs[index] = run(method, &stream, Some(&correct)).1;
            }
            for (round, times) in totals.iter_mut().enumerate() {
                for (offset, _) in METHOD_LABELS.iter().enumerate() {
                    let index = (offset + round) % METHOD_LABELS.len();
                    times[index] = run(METHOD_LABELS[index].1, &stream, None).0;
                }
            }
            for (index, (label, _)) in METHOD_LABELS.into_iter().enumerate() {
                let mut times = totals.map(|round| round[index]);
                times.sort_unstable();
                let [min, _, _, _, median, _, _, _, max] = times;
                let cost = costs[index];
                println!(
                    "{},{requests},{EPOCHS},{seed},{label},{median},{min},{max},{},{},{},{},{},{},{}",
                    panel.name(), cost.audits, cost.audit_pulses, cost.projections,
                    cost.projection_pulses, cost.dependency_routes, cost.cache_hits, cost.peak_cache_entries
                );
            }
        }
    }
}
