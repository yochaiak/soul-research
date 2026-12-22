//! Passive bracket certificate and closed native WEAK replay comparison.
use soul_runtime::{Context, STEPS};
use std::collections::BTreeMap;
use std::hint::black_box;
use std::time::Instant;

const Q: i64 = Context::SCALE as i64;
const UNIT: i64 = Q / 8;
const PIECES: usize = 4;
const SOURCE: [u64; 3] = [0xa0e33a12d12489d3, 0x27ced38df527a079, 0x61f89901a472a9af];
const HELD: [u64; 2] = [0x815ed397f12c881b, 0x9172f01caa567331];

type Point = (i64, i64);
type Word = [i8; STEPS];
type Receipt = (i64, i64, i128, i128, i128, i128, usize, usize);

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
struct Line {
    grade: i64,
    offset: i64,
}

impl Line {
    fn through((x, y): Point, (a, b): Point) -> Option<Self> {
        let d = a - x;
        let n = 4 * (b - y);
        if d <= 0 || n % d != 0 {
            return None;
        }
        let grade = n / d;
        // The portable exact-grid compiler specializes only small slopes.
        if grade.abs() > 16 || grade * x % 4 != 0 {
            return None;
        }
        Some(Self {
            grade,
            offset: y - grade * (x / 4),
        })
    }

    fn at(self, x: i64) -> i64 {
        debug_assert_eq!(x & 3, 0);
        self.grade * (x >> 2) + self.offset
    }
}

#[derive(Clone, Copy, Debug, Default)]
struct Model {
    line: [Line; PIECES],
    cut: [i64; PIECES - 1],
    bend: [u8; PIECES],
}

impl Model {
    #[inline]
    fn index(&self, x: i64) -> usize {
        usize::from(x > self.cut[0]) + usize::from(x > self.cut[1]) + usize::from(x > self.cut[2])
    }

    #[inline]
    fn transfer(&self, slip: i64) -> (i64, u8) {
        let x = slip.abs();
        let i = self.index(x);
        let t = self.line[i].at(x);
        (if slip < 0 { -t } else { t }, self.bend[i])
    }

    #[inline(never)]
    fn replay(&self, word: &[i8]) -> Option<Receipt> {
        replay_with(word, |slip| self.transfer(slip))
    }
}

// Adjacent slope changes compile into signed hinges. This specialization
// keeps interval flags monotonic with one threshold and alternating turns.
#[derive(Clone, Copy)]
struct Hinges {
    first: Line,
    delta: [Line; 3],
    flag_cut: i64,
}

impl Hinges {
    fn compile(model: &Model) -> Option<Self> {
        if model.bend != [0, 1, 1, 1] {
            return None;
        }
        let delta = std::array::from_fn(|i| Line {
            grade: model.line[i + 1].grade - model.line[i].grade,
            offset: model.line[i + 1].offset - model.line[i].offset,
        });
        if delta[0].grade >= 0 || delta[1].grade <= 0 || delta[2].grade >= 0 {
            return None;
        }
        Some(Self {
            first: model.line[0],
            delta,
            flag_cut: model.cut[0],
        })
    }

    #[inline]
    fn transfer(&self, slip: i64) -> (i64, u8) {
        let x = slip.abs();
        let t = self.first.at(x)
            + self.delta[0].at(x).min(0)
            + self.delta[1].at(x).max(0)
            + self.delta[2].at(x).min(0);
        (if slip < 0 { -t } else { t }, u8::from(x > self.flag_cut))
    }

    #[inline(never)]
    fn replay(&self, word: &[i8]) -> Option<Receipt> {
        replay_with(word, |slip| self.transfer(slip))
    }
}

// Same generated procedure with known coefficients, i.e. the equivalent
// strongest conventional specialization has no fit or verification startup.
const STATIC_HINGE: Hinges = Hinges {
    first: Line {
        grade: 3,
        offset: 0,
    },
    delta: [
        Line {
            grade: -6,
            offset: 2 * Q,
        },
        Line {
            grade: 7,
            offset: -3 * Q,
        },
        Line {
            grade: -4,
            offset: 2 * Q,
        },
    ],
    flag_cut: 4 * Q / 3,
};

#[inline(never)]
fn static_hinge(word: &[i8]) -> Option<Receipt> {
    replay_with(word, |slip| STATIC_HINGE.transfer(slip))
}

#[inline(always)]
fn replay_with(word: &[i8], transfer: impl Fn(i64) -> (i64, u8)) -> Option<Receipt> {
    let (mut first, mut second, mut discarded, mut input, mut bends) = (0, 0, 0, 0_u16, 0);
    for (idx, &pulse) in word.iter().enumerate() {
        let magnitude = pulse.unsigned_abs();
        if magnitude == 0 || magnitude > 16 || idx >= STEPS {
            return None;
        }
        let drive = i64::from(pulse) * UNIT;
        let (a, bend_a) = transfer(drive - first);
        let (b, bend_b) = transfer(drive - a - second);
        first += a;
        second += b;
        let spent = i128::from(drive - a - b);
        discarded += spent * spent;
        input += u16::from(magnitude) * u16::from(magnitude);
        bends += usize::from(bend_a + bend_b);
    }
    let incoming = i128::from(input) * i128::from(UNIT) * i128::from(UNIT);
    let aa = i128::from(first);
    let bb = i128::from(second);
    let remaining = aa * aa + bb * bb;
    let heat = incoming - remaining - discarded;
    if heat < 0 {
        return None;
    }
    Some((
        first,
        second,
        heat,
        discarded,
        incoming,
        remaining,
        word.len(),
        bends,
    ))
}

#[derive(Clone, Copy)]
struct Observation {
    slip: i64,
    transfer: i64,
    other_slip: i64,
    total_flags: usize,
}

fn random(seed: &mut u64) -> u64 {
    let mut x = *seed;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *seed = x;
    x
}

fn word(seed: &mut u64) -> Word {
    std::array::from_fn(|_| {
        let i = (random(seed) % 32) as i8;
        if i < 16 {
            i - 16
        } else {
            i - 15
        }
    })
}

fn source(seed: &mut u64, count: usize) -> Vec<Observation> {
    let mut out = Vec::with_capacity(count * STEPS);
    for _ in 0..count {
        let mut context = Context::default();
        for pulse in word(seed) {
            let first = context.readout().first() as i64;
            let second = context.readout().second() as i64;
            let previous = context.readout().nonlinear();
            let drive = i64::from(pulse) * UNIT;
            context.push(pulse).expect("legal source");
            let transfer = context.readout().first() as i64 - first;
            out.push(Observation {
                slip: drive - first,
                transfer,
                other_slip: drive - transfer - second,
                total_flags: context.readout().nonlinear() - previous,
            });
        }
    }
    out
}

// Conditional certificate with 2K anchors plus K-1 interior witnesses.
fn bracket_certificate(
    anchors: &[[Point; 2]; PIECES],
    interior: &[Point; PIECES - 1],
) -> Option<(Model, [bool; PIECES - 1])> {
    let mut model = Model::default();
    let mut boundary_on_grid = [false; PIECES - 1];
    for (i, pair) in anchors.iter().enumerate() {
        if pair
            .iter()
            .any(|&(x, _)| !(0..=4 * Q).contains(&x) || x & 3 != 0)
        {
            return None;
        }
        model.line[i] = Line::through(pair[0], pair[1])?;
    }
    for i in 0..PIECES - 1 {
        let (lo, y_lo) = anchors[i][1];
        let (hi, y_hi) = anchors[i + 1][0];
        let (mid, y_mid) = interior[i];
        if !(lo < mid && mid < hi) || mid & 3 != 0 {
            return None;
        }
        // Non-collinear triples force one kink strictly inside this open
        // interval. All the intervals are disjoint. Under the piece
        // cap these are all the kinks; the anchor pairs pin the lines.
        if (y_mid - y_lo) as i128 * (hi - lo) as i128 == (y_hi - y_lo) as i128 * (mid - lo) as i128
        {
            return None;
        }
        let (left, right) = (model.line[i], model.line[i + 1]);
        let mut den = left.grade - right.grade;
        let mut num = 4 * (right.offset - left.offset);
        if den < 0 {
            den = -den;
            num = -num;
        }
        if den == 0 || !(lo * den < num && num < hi * den) {
            return None;
        }
        model.cut[i] = num / den;
        boundary_on_grid[i] = num % (4 * den) == 0;
        let witness = if mid <= model.cut[i] {
            left.at(mid)
        } else {
            right.at(mid)
        };
        if witness != y_mid {
            return None;
        }
    }
    Some((model, boundary_on_grid))
}

#[derive(Debug)]
struct Fit {
    model: Model,
    witnesses: [[Point; 4]; PIECES],
    unique_points: usize,
    span: i64,
}

fn fit(observed: &[Observation]) -> Option<Fit> {
    let mut unique = BTreeMap::new();
    for row in observed {
        let x = row.slip.abs();
        let y = if row.slip < 0 {
            -row.transfer
        } else {
            row.transfer
        };
        if x > 4 * Q
            || x & 3 != 0
            || y < 0
            || y > x
            || unique.insert(x, y).is_some_and(|prior| prior != y)
        {
            return None;
        }
    }
    let points: Vec<_> = unique.into_iter().collect();
    let mut i = 0;
    let mut windows = Vec::new();
    while i + 1 < points.len() {
        let Some(line) = Line::through(points[i], points[i + 1]) else {
            i += 1;
            continue;
        };
        let mut j = i + 2;
        while j < points.len() && line.at(points[j].0) == points[j].1 {
            j += 1;
        }
        if j - i >= 4 {
            windows.push([points[i], points[i + 1], points[j - 2], points[j - 1]]);
        }
        i = j - 1;
    }
    let witnesses: [[Point; 4]; PIECES] = windows.try_into().ok()?;
    let anchors = witnesses.map(|w| [w[1], w[2]]);
    let interior = std::array::from_fn(|i| witnesses[i][3]);
    let (mut model, boundary_on_grid) = bracket_certificate(&anchors, &interior)?;
    if points.iter().any(|&(x, y)| model.transfer(x).0 != y) {
        return None;
    }
    let mut flags = (0_u8..(1 << PIECES)).filter(|&mask| {
        observed.iter().all(|r| {
            let a = model.index(r.slip.abs());
            let b = model.index(r.other_slip.abs());
            usize::from(((mask >> a) & 1) + ((mask >> b) & 1)) == r.total_flags
        })
    });
    let mask = flags.next()?;
    if flags.next().is_some() {
        return None;
    }
    model.bend = std::array::from_fn(|i| mask >> i & 1);
    if boundary_on_grid
        .iter()
        .enumerate()
        .any(|(i, &on)| on && model.bend[i] != model.bend[i + 1])
    {
        return None;
    }
    let positive_span: i64 = witnesses.iter().map(|w| (w[3].0 - w[0].0) / 4 + 1).sum();
    let repeated = witnesses
        .windows(2)
        .filter(|w| w[0][3].0 == w[1][0].0)
        .count() as i64;
    let span = 2 * (positive_span - repeated) - i64::from(witnesses[0][0].0 == 0);
    Some(Fit {
        model,
        witnesses,
        unique_points: points.len(),
        span,
    })
}

// Independent documented-law oracle, with no values passed to source fitting.
fn affine(s: i64, scale: i64) -> (i64, u8) {
    let x = s.abs();
    let a = if 3 * x <= 4 * scale {
        3 * (x / 4)
    } else if 7 * x <= 12 * scale {
        2 * scale - 3 * (x / 4)
    } else if x <= 2 * scale {
        x - scale
    } else {
        scale
    };
    (if s < 0 { -a } else { a }, u8::from(3 * x > 4 * scale))
}

fn certified_grade(model: &Model) -> (usize, i64) {
    let intervals = [
        model.cut[0],
        model.cut[1],
        model.cut[2],
        4 * Q,
        4 * Q / 3,
        12 * Q / 7,
        2 * Q,
    ];
    let mut ends: Vec<_> = intervals
        .into_iter()
        .flat_map(|end| [end & !3, (end & !3) + 4])
        .filter(|x| *x <= 4 * Q)
        .chain([0, 4 * Q])
        .collect();
    ends.sort_unstable();
    ends.dedup();
    // Endpoints of the union partition suffice for all affine interiors
    // and piecewise-constant flags on the admissible quarter grid.
    for &x in &ends {
        for s in [x, -x] {
            assert_eq!(model.transfer(s), affine(s, Q));
        }
    }
    (ends.len() * 2, 2 * Q + 1)
}

// Conventional direct terminal arithmetic from the documented contact law.
#[inline(never)]
fn conventional(word: &[i8]) -> Option<Receipt> {
    replay_with(word, |slip| affine(slip, Q))
}

#[inline(never)]
fn native(word: &[i8]) -> Option<Receipt> {
    let mut c = Context::default();
    for &pulse in word {
        c.push(pulse).ok()?;
    }
    let r = c.readout();
    Some((
        r.first() as i64,
        r.second() as i64,
        r.heat(),
        r.discarded(),
        r.supplied(),
        r.remaining(),
        r.observations(),
        r.nonlinear(),
    ))
}

fn ordinary_contact(slip: i64, table: &[Point]) -> Option<i64> {
    let position = table.binary_search_by_key(&slip, |p| p.0).ok()?;
    Some(table[position].1)
}

fn run() {
    let mut learned = Vec::new();
    for seed in SOURCE {
        let mut input = seed;
        let mut corpus = Vec::new();
        let start = Instant::now();
        for count in [2, 2, 4, 8, 16, 32, 64, 128] {
            corpus.extend(source(&mut input, count));
            if let Some(proof) = fit(&corpus) {
                let fit_ns = start.elapsed().as_nanos();
                let grade_at = Instant::now();
                let (checks, domain) = certified_grade(&proof.model);
                let grade_ns = grade_at.elapsed().as_nanos();
                let drift_mismatch = proof
                    .witnesses
                    .iter()
                    .flatten()
                    .filter(|&&(x, y)| y != affine(x, Q / 2).0)
                    .count();
                assert!(drift_mismatch > 0);
                println!(
                    "source,{seed},{},{},{fit_ns},{grade_ns},{checks},{domain},{},{drift_mismatch}",
                    corpus.len(),
                    proof.unique_points,
                    proof.span
                );
                for (i, &w) in proof.witnesses.iter().enumerate() {
                    println!(
                        "segment,{seed},{i},{},{},{},{},{:?}",
                        proof.model.line[i].grade,
                        proof.model.line[i].offset,
                        proof.model.cut.get(i).copied().unwrap_or(4 * Q),
                        proof.model.bend[i],
                        w
                    );
                }
                let mut exact_keys: Vec<_> = corpus.iter().map(|r| (r.slip, r.transfer)).collect();
                exact_keys.sort_unstable();
                exact_keys.dedup();
                let hinges_at = Instant::now();
                let hinges = Hinges::compile(&proof.model).expect("known alternating material");
                println!("compile,{seed},{}", hinges_at.elapsed().as_nanos());
                learned.push((proof.model, exact_keys, hinges));
                break;
            }
        }
    }
    assert_eq!(learned.len(), SOURCE.len());
    for seed in HELD {
        let mut rng = seed;
        let cohort: Vec<_> = (0..8192).map(|_| word(&mut rng)).collect();
        let mut old_exact_matches = 0;
        let mut changed_drift = 0;
        for sample in &cohort {
            for size in 0..=STEPS {
                let reference = native(&sample[..size]);
                assert!(reference.is_some());
                for (model, _, hinges) in &learned {
                    assert_eq!(model.replay(&sample[..size]), reference);
                    assert_eq!(hinges.replay(&sample[..size]), reference);
                }
                assert_eq!(static_hinge(&sample[..size]), reference);
                assert_eq!(conventional(&sample[..size]), reference);
            }
            let mut step = Context::default();
            for &pulse in sample {
                let slip = i64::from(pulse) * UNIT - step.readout().first() as i64;
                step.push(pulse).unwrap();
                old_exact_matches += usize::from(ordinary_contact(slip, &learned[0].1).is_some());
                changed_drift += usize::from(affine(slip, Q) != affine(slip, Q / 2));
            }
        }
        for bad in [
            &[0_i8][..],
            &[17_i8][..],
            &[-17_i8][..],
            &[1_i8; STEPS + 1][..],
        ] {
            assert_eq!(native(bad), None);
            assert_eq!(learned[0].0.replay(bad), None);
        }
        println!(
            "held,{seed},{},{},{},{},{}",
            cohort.len(),
            cohort.len() * (STEPS + 1),
            cohort.len() * STEPS,
            old_exact_matches,
            changed_drift
        );
        let words: Vec<&[i8]> = cohort.iter().map(|p| &p[..]).collect();
        time_panel(&seed.to_string(), &words, 1, &learned[0].0, &learned[0].2);
    }

    let mut rng = 0x771a9e2fb8d5c103;
    let panel: Vec<_> = (0..8192)
        .map(|i| {
            let mut sample = word(&mut rng);
            for p in &mut sample {
                *p = [-8, -4, 4, 8][usize::from(p.unsigned_abs()) % 4];
            }
            let lengths = [1, 1, 2, 2, 2, 2, 3, 3, 4, 6, 7, 8, 9, 9, 9, 10];
            sample[..lengths[i % lengths.len()]].to_vec()
        })
        .collect();
    let words: Vec<&[i8]> = panel.iter().map(Vec::as_slice).collect();
    verify_panel(&words, &learned[0].0, &learned[0].2);
    time_panel(
        "narrow-policy-shapes",
        &words,
        2,
        &learned[0].0,
        &learned[0].2,
    );
}

fn verify_panel(words: &[&[i8]], model: &Model, operator: &Hinges) {
    for &word in words {
        let checked = native(word);
        assert!(checked.is_some());
        assert_eq!(checked, model.replay(word));
        assert_eq!(checked, operator.replay(word));
        assert_eq!(checked, static_hinge(word));
        assert_eq!(checked, conventional(word));
    }
}

fn time_panel(identifier: &str, words: &[&[i8]], loops: usize, model: &Model, operator: &Hinges) {
    let pulse_count: usize = words.iter().map(|word| word.len()).sum();
    println!("panel,{identifier},{},{pulse_count},{loops}", words.len());
    let time = |run: &dyn Fn(&[i8]) -> Option<Receipt>| -> u128 {
        let start = Instant::now();
        for _ in 0..loops {
            for &packet in words {
                black_box(run(black_box(packet)));
            }
        }
        start.elapsed().as_nanos()
    };
    for repeat in 0..20 {
        let interval = |p: &[i8]| model.replay(p);
        let hinge = |p: &[i8]| operator.replay(p);
        let mut elapsed = [0; 4];
        let implementations: [&dyn Fn(&[i8]) -> Option<Receipt>; 4] =
            [&conventional, &interval, &hinge, &static_hinge];
        for i in 0..4 {
            let method = (i + repeat) % 4;
            elapsed[method] = time(implementations[method]);
        }
        let [direct, interval, hinge, static_hinge] = elapsed;
        println!("paired,{identifier},{repeat},{direct},{interval},{hinge},{static_hinge}");
    }
}

fn main() {
    run();
}
