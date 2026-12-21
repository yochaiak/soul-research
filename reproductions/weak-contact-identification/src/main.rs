use soul_runtime::{Context, STEPS};
use std::collections::{BTreeMap, BTreeSet, HashSet};

type Int = i128;
type Point = (Int, Int);
type Projection = (Int, Int);
const SOURCE_SEED: u64 = 0x311b_bba7_e371_b9c1;
const HELD_SEED: u64 = 0x64ea_c988_0cc1_3edd;
const REPLICATION_SEED: u64 = 0x3e7e_8e7c_4adc_62f3;

#[derive(Clone, Copy)]
struct Observation {
    input: Point,
    response: Int,
}

fn random(seed: &mut u64) -> u64 {
    let mut value = *seed;
    value ^= value << 13;
    value ^= value >> 7;
    value ^= value << 17;
    *seed = value;
    value
}

fn word(seed: &mut u64) -> [i8; STEPS] {
    std::array::from_fn(|_| {
        let index = (random(seed) % 32) as i8;
        if index >= 16 {
            index - 15
        } else {
            index - 16
        }
    })
}

fn observations(mut seed: u64, count: usize) -> (Vec<Observation>, Vec<Observation>) {
    let mut primary = Vec::with_capacity(count * STEPS);
    let mut secondary = Vec::with_capacity(count * STEPS);
    for _ in 0..count {
        let mut context = Context::default();
        for pulse in word(&mut seed) {
            let first = context.readout().first();
            let second = context.readout().second();
            let drive = Int::from(pulse) * (Context::SCALE / 8);
            context.push(pulse).unwrap();
            let first_change = context.readout().first() - first;
            primary.push(Observation {
                input: (drive, first),
                response: first_change,
            });
            secondary.push(Observation {
                input: (drive - first_change, second),
                response: context.readout().second() - second,
            });
        }
    }
    (primary, secondary)
}

fn gcd(mut a: Int, mut b: Int) -> Int {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a.abs()
}

fn project(w: Projection, x: Point) -> Int {
    w.0 * x.0 + w.1 * x.1
}

#[derive(Clone, Copy)]
struct Segment {
    first: Point,
    last: Point,
}

impl Segment {
    fn extends(self, next: Point) -> bool {
        (next.1 - self.first.1) * (self.last.0 - self.first.0)
            == (self.last.1 - self.first.1) * (next.0 - self.first.0)
    }

    fn value(self, key: Int) -> Option<Int> {
        let span = self.last.0 - self.first.0;
        let product = (self.last.1 - self.first.1) * (key - self.first.0);
        (product % span == 0).then_some(self.first.1 + product / span)
    }
}

#[derive(Clone)]
struct Model {
    projection: Projection,
    knots: usize,
    covered: usize,
    segments: Vec<Segment>,
}

impl Model {
    fn interval_response(&self, input: Point) -> Option<(usize, Int)> {
        let key = project(self.projection, input);
        let index = self.segments.partition_point(|part| part.last.0 < key);
        let response = self
            .segments
            .get(index)
            .filter(|part| part.first.0 <= key)?
            .value(key)?;
        Some((index, response))
    }

    fn response(&self, input: Point) -> Option<Int> {
        Some(self.interval_response(input)?.1)
    }
}

fn train(projection: Projection, source: &[Observation]) -> Option<Model> {
    let mut by_key = BTreeMap::new();
    for row in source {
        let prior = by_key.insert(project(projection, row.input), row.response);
        if prior.is_some_and(|previous| previous != row.response) {
            return None;
        }
    }
    let knots: Vec<_> = by_key.into_iter().collect();
    let mut model = Model {
        projection,
        knots: knots.len(),
        covered: 0,
        segments: vec![],
    };
    let mut start = 0;
    let mut end_seen = 0;
    while start + 2 < knots.len() {
        let mut end = start + 1;
        let segment = Segment {
            first: knots[start],
            last: knots[end],
        };
        while end + 1 < knots.len() && segment.extends(knots[end + 1]) {
            end += 1;
        }
        if end > start + 1 {
            model.segments.push(Segment {
                last: knots[end],
                ..segment
            });
            model.covered += end + 1 - start.max(end_seen);
            end_seen = end + 1;
        }
        start = end;
    }
    Some(model)
}

fn discover(source: &[Observation]) -> (Vec<Model>, usize) {
    let candidates = (0..=2).flat_map(|a| (-2..=2).map(move |b| (a, b)));
    let candidates = candidates.filter(|&(a, b)| (a > 0 || b > 0) && gcd(a, b) == 1);
    let mut viable = Vec::new();
    let mut tested = 0;
    for projection in candidates {
        tested += 1;
        if let Some(model) = train(projection, source) {
            viable.push(model);
        }
    }
    viable.sort_by_key(|m| (m.knots - m.covered, m.segments.len(), m.knots, m.projection));
    (viable, tested)
}

fn propose_from_equal_responses(source: &[Observation]) -> BTreeMap<Projection, usize> {
    let mut levels: BTreeMap<Int, BTreeSet<Point>> = BTreeMap::new();
    for row in source {
        levels.entry(row.response).or_default().insert(row.input);
    }
    let mut support = BTreeMap::new();
    for level in levels.values() {
        let mut points = level.iter();
        let Some(&(origin_a, origin_b)) = points.next() else {
            continue;
        };
        let mut observed = BTreeSet::new();
        for &(a, b) in points {
            let mut direction = (b - origin_b, origin_a - a);
            if direction.0 < 0 || direction.0 == 0 && direction.1 < 0 {
                direction = (-direction.0, -direction.1);
            }
            let divisor = gcd(direction.0, direction.1);
            observed.insert((direction.0 / divisor, direction.1 / divisor));
        }
        for projection in observed {
            *support.entry(projection).or_default() += 1;
        }
    }
    support
}

fn grade_induced_projection(
    name: &str,
    source: &[Observation],
    held: &[Observation],
) -> Option<Model> {
    let proposals = propose_from_equal_responses(source);
    let mut fits = proposals
        .iter()
        .filter(|(_, count)| **count >= 2)
        .filter_map(|(&projection, &support)| {
            train(projection, source).map(|model| (model, support))
        })
        .collect::<Vec<_>>();
    fits.sort_by_key(|(m, support)| {
        (
            m.knots - m.covered,
            m.segments.len(),
            m.knots,
            std::cmp::Reverse(*support),
            m.projection,
        )
    });
    println!(
        "{name},induced-proposals,{},{},{},0,0,0,0",
        proposals.len(),
        fits.len(),
        proposals.values().filter(|&&n| n >= 2).count()
    );
    if let Some((model, support)) = fits.into_iter().next() {
        let known: HashSet<_> = source.iter().map(|row| row.input).collect();
        let held_new = held
            .iter()
            .filter(|row| !known.contains(&row.input))
            .count();
        println!(
            "{name},induced-support,{},{},{support},0,{held_new},0,0",
            model.projection.0, model.projection.1
        );
        grade_model(name, source, held, &model);
        Some(model)
    } else {
        None
    }
}

fn alternate_grid(mut seed: u64, n: usize) -> Vec<Observation> {
    (0..n)
        .map(|_| {
            let a = (Int::from(random(&mut seed) % 65) - 32) * (Context::SCALE / 16);
            let b = (Int::from(random(&mut seed) % 65) - 32) * (Context::SCALE / 16);
            let limit = 5 * Context::SCALE;
            Observation {
                input: (a, b),
                response: (7 * a + 3 * b).clamp(-limit, limit),
            }
        })
        .collect()
}

fn grade(name: &str, source: &[Observation], transfer: &[Observation]) {
    let known: HashSet<_> = source.iter().map(|row| row.input).collect();
    let evaluation: Vec<_> = transfer
        .iter()
        .filter(|row| !known.contains(&row.input))
        .collect();
    let distinct: HashSet<_> = evaluation.iter().map(|row| row.input).collect();
    let (viable, tested) = discover(source);
    println!(
        "{name},input,{tested},{},{},{},{},0,0",
        viable.len(),
        source.len(),
        known.len(),
        evaluation.len()
    );
    println!("{name},distinct,0,0,0,0,{},0,0", distinct.len());
    for candidate in &viable {
        println!(
            "{name},source-fit,{},{},{},{},{},0,0",
            candidate.projection.0,
            candidate.projection.1,
            candidate.knots,
            candidate.covered,
            candidate.segments.len()
        );
    }
    if let Some(model) = viable.first() {
        grade_model(name, source, transfer, model);
    }
}

fn grade_model(name: &str, source: &[Observation], transfer: &[Observation], model: &Model) {
    let known: HashSet<_> = source.iter().map(|row| row.input).collect();
    let observed_keys: HashSet<_> = source
        .iter()
        .map(|row| project(model.projection, row.input))
        .collect();
    let mut exact = 0;
    let mut errors = 0;
    let mut novel = 0;
    let mut novel_exact = 0;
    let mut novel_errors = 0;
    for observation in transfer.iter().filter(|row| !known.contains(&row.input)) {
        let key = project(model.projection, observation.input);
        let unseen = !observed_keys.contains(&key);
        novel += usize::from(unseen);
        if let Some(value) = model.response(observation.input) {
            if value == observation.response {
                exact += 1;
                novel_exact += usize::from(unseen);
            } else {
                errors += 1;
                novel_errors += usize::from(unseen);
            }
        }
    }
    println!(
        "{name},selected,{},{},{},{},{},{exact},{errors}",
        model.projection.0,
        model.projection.1,
        model.knots,
        model.covered,
        model.segments.len()
    );
    println!(
        "{name},unseen-coordinate,{},{},0,0,{novel},{novel_exact},{novel_errors}",
        model.projection.0, model.projection.1
    );
}

fn grade_rollout(name: &str, model: &Model, mut seed: u64, channels: usize, flags: Option<usize>) {
    let mut exact_channels = 0;
    let mut exact_steps = 0;
    let mut wrong_steps = 0;
    for _ in 0..channels {
        let mut grader = Context::default();
        let (mut first, mut second, mut spent, mut supplied) = (0, 0, 0, 0);
        let mut nonlinear = 0;
        let mut accepted = 0;
        for pulse in word(&mut seed) {
            let drive = Int::from(pulse) * (Context::SCALE / 8);
            if flags.is_some() && (drive - first) % 4 != 0 {
                break;
            }
            let Some((first_interval, first_delta)) = model.interval_response((drive, first))
            else {
                break;
            };
            let carrier = drive - first_delta;
            if flags.is_some() && (carrier - second) % 4 != 0 {
                break;
            }
            let Some((second_interval, second_delta)) = model.interval_response((carrier, second))
            else {
                break;
            };
            first += first_delta;
            second += second_delta;
            spent += (carrier - second_delta).pow(2);
            supplied += drive.pow(2);
            let heat = supplied - spent - first.pow(2) - second.pow(2);
            grader.push(pulse).unwrap();
            let expected = grader.readout();
            let events_match = flags.is_none_or(|flags| {
                nonlinear += flag(flags, first_interval) + flag(flags, second_interval);
                nonlinear == expected.nonlinear()
            });
            if [first, second, spent, supplied, heat]
                != [
                    expected.first(),
                    expected.second(),
                    expected.discarded(),
                    expected.supplied(),
                    expected.heat(),
                ]
                || !events_match
            {
                wrong_steps += 1;
                break;
            }
            accepted += 1;
        }
        exact_steps += accepted;
        exact_channels += usize::from(accepted == STEPS);
    }
    println!(
        "{name},rollout,0,0,{channels},{exact_channels},{},{exact_steps},{wrong_steps}",
        channels * STEPS
    );
}

#[derive(Clone, Copy, Eq, Hash, PartialEq)]
struct EventConstraint {
    contacts: [usize; 2],
    observed: usize,
}

fn flag(mask: usize, index: usize) -> usize {
    (mask >> index) & 1
}

fn event_solutions(intervals: usize, facts: &HashSet<EventConstraint>) -> Vec<usize> {
    assert!(intervals <= 16);
    (0..(1usize << intervals))
        .filter(|&bits| {
            facts.iter().all(|row| {
                flag(bits, row.contacts[0]) + flag(bits, row.contacts[1]) == row.observed
            })
        })
        .collect()
}

fn source_events(
    model: &Model,
    mut seed: u64,
    channels: usize,
) -> (HashSet<EventConstraint>, usize, usize) {
    let mut constraints = HashSet::new();
    let mut covered = 0;
    let mut rejected = 0;
    for _ in 0..channels {
        let mut stock = Context::default();
        for pulse in word(&mut seed) {
            let drive = Int::from(pulse) * (Context::SCALE / 8);
            let first = stock.readout().first();
            let second = stock.readout().second();
            let before = stock.readout().nonlinear();
            stock.push(pulse).unwrap();
            let after = stock.readout();
            let Some((first_interval, first_delta)) = model.interval_response((drive, first))
            else {
                continue;
            };
            let Some((second_interval, second_delta)) =
                model.interval_response((drive - first_delta, second))
            else {
                continue;
            };
            if after.first() - first != first_delta || after.second() - second != second_delta {
                rejected += 1;
                continue;
            }
            constraints.insert(EventConstraint {
                contacts: [first_interval, second_interval],
                observed: after.nonlinear() - before,
            });
            covered += 1;
        }
    }
    (constraints, covered, rejected)
}

fn certify_weak(model: &Model, flags: usize) -> Option<Int> {
    // Independent certification after fitting. In lattice coordinates
    // x = 4k, the known WEAK contact thresholds are k = Q/3, 3Q/7 and Q/2.
    // Engine convexity bounds |x| by 4Q for legal Context channels.
    if model.projection != (1, -1) || model.segments.is_empty() {
        return None;
    }
    let q = Context::SCALE;
    let linear = q / 3;
    let curved = 3 * q / 7;
    let saturated = q / 2;
    let reference = [
        (-q, -saturated, 0, -q, 1),
        (1 - saturated, -curved - 1, 4, q, 1),
        (-curved, -linear - 1, -3, -2 * q, 1),
        (-linear, linear, 3, 0, 0),
        (linear + 1, curved, -3, 2 * q, 1),
        (curved + 1, saturated - 1, 4, -q, 1),
        (saturated, q, 0, q, 1),
    ];
    let mut covered = 0;
    let mut last_counted = -q - 1;
    for (i, segment) in model.segments.iter().enumerate() {
        let low = -(-segment.first.0).div_euclid(4);
        let high = segment.last.0.div_euclid(4);
        if low < -q || high > q || low > high {
            return None;
        }
        for (lo, hi, slope, offset, event) in reference {
            let left = lo.max(low);
            let right = hi.min(high);
            if left > right {
                continue;
            }
            // Both forms are affine throughout this intersection. Two
            // equal endpoints certify every lattice point in between.
            if flag(flags, i) != event
                || [left, right]
                    .into_iter()
                    .any(|k| segment.value(4 * k) != Some(slope * k + offset))
            {
                return None;
            }
            covered += (right - left.max(last_counted + 1) + 1).max(0);
            last_counted = last_counted.max(right);
        }
    }
    Some(covered)
}

fn alternate(data: &[Observation]) -> Vec<Observation> {
    data.iter()
        .map(|row| {
            let key = project((2, 1), row.input);
            let limit = Context::SCALE / 2;
            Observation {
                input: row.input,
                response: key.clamp(-limit, limit),
            }
        })
        .collect()
}

fn drift(data: &[Observation]) -> Vec<Observation> {
    data.iter()
        .map(|row| Observation {
            input: row.input,
            response: row.response
                + row.input.1.signum() * ((row.input.0 / (Context::SCALE / 8)).abs() % 5),
        })
        .collect()
}

fn main() {
    let (source, _) = observations(SOURCE_SEED, 256);
    let (transfer, secondary) = observations(HELD_SEED, 768);
    println!("environment,record,p0,p1,c0,c1,c2,exact,errors");
    grade("portable-weak-first", &source, &transfer);
    grade("portable-weak-second", &source, &secondary);
    grade(
        "alternate-coordinate",
        &alternate(&source),
        &alternate(&transfer),
    );
    grade("dependence-drift", &drift(&source), &drift(&transfer));
    let (models, _) = discover(&source);
    let model = models.first().expect("source-consistent model");
    grade_model("frozen-model-drift", &source, &drift(&transfer), model);
    grade_rollout("portable-weak-primary-seed", model, HELD_SEED, 768, None);
    grade_rollout(
        "portable-weak-second-seed",
        model,
        REPLICATION_SEED,
        768,
        None,
    );
    if std::env::args().skip(1).any(|arg| arg == "--contact-only") {
        return;
    }
    let induced = grade_induced_projection("induced-weak-projection", &source, &transfer)
        .expect("an exact one-coordinate model for source WEAK observations");
    let model = &induced;
    let (facts, covered, rejected) = source_events(model, SOURCE_SEED, 256);
    let intervals = model.segments.len();
    let solutions = event_solutions(intervals, &facts);
    let ambiguous = event_solutions(intervals, &HashSet::new()).len();
    let odd_facts = facts.iter().copied().filter(|r| r.observed == 1).collect();
    let separate = facts
        .iter()
        .map(|r| EventConstraint {
            contacts: [r.contacts[0], r.contacts[1] + intervals],
            observed: r.observed,
        })
        .collect();
    let separate_solutions = event_solutions(2 * intervals, &separate);
    let mut inconsistent = facts.clone();
    let contradictory = facts
        .iter()
        .filter(|r| r.contacts[0] == r.contacts[1])
        .min_by_key(|r| r.contacts[0])
        .expect("source contains a repeated interval");
    inconsistent.insert(EventConstraint {
        observed: 1,
        ..*contradictory
    });
    println!("unlabeled-source-events,identification,{intervals},{},{covered},{rejected},{},{ambiguous},{}",
        facts.len(),solutions.len(),event_solutions(intervals,&inconsistent).len());
    println!(
        "unlabeled-source-events,ablations,0,0,{},{},0,0,0",
        event_solutions(intervals, &odd_facts).len(),
        separate_solutions.len()
    );
    if let [mask] = &separate_solutions[..] {
        println!("unlabeled-source-events,separate-position-mask,0,0,{mask},0,0,0,0");
    }
    if let ([mask], 0) = (&solutions[..], rejected) {
        println!("unlabeled-source-events,flag-mask,0,0,{mask},0,0,0,0");
        let grid = certify_weak(model, *mask).expect("learned intervals match stock WEAK");
        let mut altered = model.clone();
        altered.segments[0].last.1 += 1;
        let wrong_line = certify_weak(&altered, *mask).is_some();
        let wrong_flag = certify_weak(model, mask ^ 1).is_some();
        assert!(!wrong_line && !wrong_flag);
        println!(
            "unlabeled-source-events,certified-grid,0,0,{grid},{},{},0,0",
            2 * Context::SCALE + 1,
            usize::from(wrong_line || wrong_flag)
        );
        grade_rollout(
            "all-fields-primary-seed",
            model,
            HELD_SEED,
            768,
            Some(*mask),
        );
        grade_rollout(
            "all-fields-second-seed",
            model,
            REPLICATION_SEED,
            768,
            Some(*mask),
        );
        grade_rollout(
            "all-fields-third-seed",
            model,
            0x609f_66d1_7e85_0da3,
            768,
            Some(*mask),
        );
    }
    let grid_source = alternate_grid(SOURCE_SEED, 2048);
    let grid_held = alternate_grid(HELD_SEED, 8192);
    assert!(discover(&grid_source).0.is_empty());
    assert!(grade_induced_projection("induced-alternate-grid", &grid_source, &grid_held).is_some());
    assert!(grade_induced_projection(
        "induced-drift-rejection",
        &drift(&source),
        &drift(&transfer),
    )
    .is_none());
}
