use soul_runtime::polynomial::{
    ProjectiveError, ProjectiveLearner, ProjectivePlan, ProjectiveProgram, ProjectiveSegment,
    ProjectiveSegmentPlan,
};
use std::{env, fs, hint::black_box, path::Path, time::Instant};

type Point = (i128, i128);
type Answer = Result<Point, ProjectiveError>;
const RECORD_BYTES: usize = 33;

fn learn(samples: impl Iterator<Item = (Point, Point)>) -> soul_runtime::polynomial::ProjectiveLaw {
    let mut learner = ProjectiveLearner::default();
    for (input, output) in samples {
        learner.push(input, output).expect("valid law observation");
    }
    learner.infer().expect("four consistent observations")
}

fn program(family: &str) -> ProjectiveProgram {
    let (first, second) = match family {
        "reciprocal" => {
            let reciprocal = learn((2..6).map(|n| ((n, 1), (1, n))));
            (reciprocal, reciprocal)
        }
        "scale" => (
            learn((2..6).map(|n| ((n, 1), (2 * n, 1)))),
            learn((2..6).map(|n| ((n, 1), (n, 2)))),
        ),
        _ => panic!("unknown fixture law {family}"),
    };
    ProjectiveProgram::from_law(first)
        .followed_by(second)
        .unwrap()
}

fn encoded(answer: Answer) -> [u8; RECORD_BYTES] {
    let mut record = [0; RECORD_BYTES];
    match answer {
        Ok((n, d)) => {
            record[1..17].copy_from_slice(&n.to_le_bytes());
            record[17..].copy_from_slice(&d.to_le_bytes());
        }
        Err(ProjectiveError::Pole) => record[0] = 1,
        Err(ProjectiveError::Overflow) => record[0] = 2,
        Err(ProjectiveError::InvalidCoordinate) => record[0] = 3,
        Err(error) => panic!("unexpected fixture result {error:?}"),
    }
    record
}

fn matches(values: impl Iterator<Item = Answer>, receipt: &[u8], count: usize) -> bool {
    if count * RECORD_BYTES != receipt.len() {
        return false;
    }
    let mut records = receipt.chunks_exact(RECORD_BYTES);
    values
        .map(encoded)
        .all(|value| Some(value.as_slice()) == records.next())
        && records.next().is_none()
}

fn literal(program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) -> bool {
    matches(
        points.iter().map(|&(n, d)| program.evaluate_rational(n, d)),
        receipt,
        points.len(),
    )
}

fn compiled(program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) -> bool {
    match ProjectivePlan::compile(program) {
        Ok(plan) => matches(
            points.iter().map(|&(n, d)| plan.evaluate_rational(n, d)),
            receipt,
            points.len(),
        ),
        Err(_) => literal(program, points, receipt),
    }
}

fn segment(program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) -> bool {
    let plan = ProjectiveSegment::from_points(points)
        .and_then(|segment| ProjectiveSegmentPlan::compile(program, segment));
    match plan {
        Ok(plan) => matches(plan.values(), receipt, points.len()),
        Err(_) => literal(program, points, receipt),
    }
}

fn specialize(program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) -> bool {
    if program.steps().len() != 2
        || !program
            .steps()
            .iter()
            .all(|law| law.coefficients() == [0, 1, 1, 0])
    {
        return compiled(program, points, receipt);
    }
    let normalized = points.iter().map(|&(n, d)| {
        if d <= 0 || n == i128::MIN {
            return program.evaluate_rational(n, d);
        }
        if n == 0 {
            return Err(ProjectiveError::Pole);
        }
        let (mut common, mut remainder) = (d, n.abs() % d);
        while remainder != 0 {
            (common, remainder) = (remainder, common % remainder);
        }
        Ok((n / common, d / common))
    });
    matches(normalized, receipt, points.len())
}

type Verifier = fn(&ProjectiveProgram, &[Point], &[u8]) -> bool;
const ARMS: [Verifier; 4] = [literal, compiled, specialize, segment];

fn check_malformed(program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) -> usize {
    let mut status = receipt.to_vec();
    status[0] ^= 1;
    let mut payload = receipt.to_vec();
    payload[1] ^= 1;
    let mut swapped = receipt.to_vec();
    let (first, after) = swapped.split_at_mut(RECORD_BYTES);
    first.swap_with_slice(&mut after[..RECORD_BYTES]);
    assert_ne!(swapped, receipt, "the order control must change output");
    let mut trailing = receipt.to_vec();
    trailing.push(0);
    let mut invalid = vec![
        status,
        payload,
        swapped,
        trailing,
        receipt[..receipt.len() - 1].to_vec(),
    ];

    let first = &receipt[..RECORD_BYTES];
    assert_eq!(first[0], 0);
    let n = i128::from_le_bytes(first[1..17].try_into().unwrap());
    let d = i128::from_le_bytes(first[17..].try_into().unwrap());
    let mut noncanonical = receipt.to_vec();
    noncanonical[..RECORD_BYTES].copy_from_slice(&encoded(Ok((2 * n, 2 * d))));
    invalid.push(noncanonical);

    if let Some(index) = receipt
        .chunks_exact(RECORD_BYTES)
        .position(|record| record[0] != 0)
    {
        let mut false_finite = receipt.to_vec();
        let start = index * RECORD_BYTES;
        false_finite[start..start + RECORD_BYTES].copy_from_slice(&encoded(Ok((0, 1))));
        invalid.push(false_finite);
    }
    for check in ARMS {
        for corrupt in &invalid {
            assert!(
                !check(program, points, corrupt),
                "accepted a malformed receipt"
            );
        }
    }
    ARMS.len() * invalid.len()
}

fn measure(name: &str, program: &ProjectiveProgram, points: &[Point], receipt: &[u8]) {
    let arms: [Verifier; 3] = [compiled, specialize, segment];
    let orders = [
        [0, 1, 2],
        [1, 2, 0],
        [2, 0, 1],
        [2, 1, 0],
        [0, 2, 1],
        [1, 0, 2],
    ];
    for repeat in 0..12 {
        let mut elapsed = [0; 3];
        for arm in orders[repeat % orders.len()] {
            let start = Instant::now();
            let passed = arms[arm](black_box(program), black_box(points), black_box(receipt));
            elapsed[arm] = start.elapsed().as_nanos();
            assert!(passed);
        }
        println!(
            "timing {name} {repeat} {} {} {}",
            elapsed[0], elapsed[1], elapsed[2]
        );
    }
}

fn main() {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let workloads = fs::read_to_string(&args[0]).unwrap();
    let receipt_dir = Path::new(&args[1]);
    let bench = args.get(2).is_some_and(|value| value == "--bench");
    for row in workloads
        .lines()
        .filter(|row| !row.is_empty() && !row.starts_with('#'))
    {
        let fields: Vec<_> = row.split_whitespace().collect();
        let [name, family, count, first, step, denom, change @ ..] = fields.as_slice() else {
            panic!("invalid workload row");
        };
        let count: usize = count.parse().unwrap();
        let first: i128 = first.parse().unwrap();
        let step: i128 = step.parse().unwrap();
        let denom: i128 = denom.parse().unwrap();
        let mut points: Vec<_> = (0..count)
            .map(|i| (first + i as i128 * step, denom))
            .collect();
        if let [edit] = change {
            let fields: Vec<_> = edit.split(':').collect();
            points[fields[0].parse::<usize>().unwrap()] =
                (fields[1].parse().unwrap(), fields[2].parse().unwrap());
        }
        let program = program(family);
        let receipt = fs::read(receipt_dir.join(name)).unwrap();
        for check in ARMS {
            assert!(
                check(&program, &points, &receipt),
                "{name}: independently graded receipt differs"
            );
        }
        if *name == "example" {
            let compact = ProjectiveSegment::from_step((first, denom), (step, 0), count)
                .and_then(|segment| ProjectiveSegmentPlan::compile(&program, segment))
                .expect("the explicitly supplied progression must certify");
            assert!(matches(compact.values(), &receipt, count));
        }
        let rejected = check_malformed(&program, &points, &receipt);
        let certificate = ProjectiveSegment::from_points(&points)
            .and_then(|segment| ProjectiveSegmentPlan::compile(&program, segment))
            .map(|_| ());
        let first_refusal = receipt
            .chunks_exact(RECORD_BYTES)
            .position(|record| record[0] != 0)
            .map(|i| {
                (
                    i,
                    program
                        .evaluate_rational(points[i].0, points[i].1)
                        .unwrap_err(),
                )
            });
        println!("{name}: {count} records, certificate {certificate:?}, first typed refusal {first_refusal:?}, malformed comparisons {rejected}");
        if count <= 5 {
            let values: Vec<_> = points
                .iter()
                .map(|&(n, d)| program.evaluate_rational(n, d))
                .collect();
            println!("  {values:?}");
        }
        if bench {
            measure(name, &program, &points, &receipt);
        }
    }
}
