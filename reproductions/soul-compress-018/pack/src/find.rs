//! Three ways to find rules between the columns of a table. All receive the
//! same columns, the same sampled rows and the same exception budget.
use crate::cell::{NONE, TIME};
use crate::rule::{Form, Rule, View, ROW};
use soul_runtime::robust::{infer, interpolate, Family, Law, Outcome, Row};
use std::collections::HashSet;

/// Rows of the first look, and the share that may disagree there.
const GLANCE: usize = 200;
const GLANCE_BUDGET: usize = 7;
/// Rows on which a surviving law is acquired, and the share that may disagree.
const ROWS: usize = 10_000;
const BUDGET: usize = 8;
const LEAST: usize = 24;
/// Inputs are taken from the columns nearest to the target.
const PAIRED: usize = 64;
const TRIPLED: usize = 24;
const DRAWS: usize = 2_000;

pub struct Search<'a> {
    pub view: &'a View<'a>,
    /// Columns worth deriving.
    pub targets: Vec<usize>,
    /// Numbers and times that vary and do not repeat an earlier column.
    pub inputs: Vec<usize>,
    /// Number and time columns that repeat an earlier one, with that column.
    pub repeats: Vec<(usize, usize)>,
    order: Vec<u32>,
}

/// Every row once, in steps close to the golden section.
fn spread(n: usize) -> impl Iterator<Item = usize> {
    let gcd = |mut a: usize, mut b: usize| {
        while b != 0 {
            (a, b) = (b, a % b);
        }
        a
    };
    let mut step = (n * 618_033_989 / 1_000_000_000).max(1);
    while gcd(step, n) > 1 {
        step -= 1;
    }
    (0..n).scan(0, move |next, _| {
        let index = *next;
        *next = (*next + step) % n;
        Some(index)
    })
}

struct Draws(u64);
impl Draws {
    fn below(&mut self, bound: usize) -> usize {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        ((u128::from(self.0) * bound as u128) >> 64) as usize
    }
}

/// Acquire laws of one family from rows with at most `budget` exceptions.
type Acquire<'a> = &'a mut dyn FnMut(Family, &[Row], usize) -> Vec<Law>;

impl<'a> Search<'a> {
    pub fn new(view: &'a View<'a>, targets: Vec<usize>) -> Self {
        let mut inputs: Vec<usize> = Vec::new();
        let mut repeats = Vec::new();
        for (j, column) in view.columns.iter().enumerate() {
            if column.kind.is_none() || column.constant {
                continue;
            }
            let same = |&k: &usize| {
                let other = &view.columns[k];
                other.kind == column.kind && other.values == column.values
            };
            match inputs.iter().copied().find(|k| same(k)) {
                Some(k) => repeats.push((j, k)),
                None => inputs.push(j),
            }
        }
        let order = spread(view.table.rows.max(1)).map(|i| i as u32).collect();
        Self {
            view,
            targets,
            inputs,
            repeats,
            order,
        }
    }

    /// The nearest usable input columns of a target, in file order.
    fn near(&self, y: usize, most: usize) -> Vec<usize> {
        let mut near: Vec<usize> = self.inputs.iter().copied().filter(|&j| j != y).collect();
        near.sort_by_key(|&j| (j.abs_diff(y), j));
        near.truncate(most);
        near.sort_unstable();
        near
    }

    fn value(&self, j: usize, i: usize) -> i128 {
        if j == ROW {
            i as i128
        } else {
            self.view.columns[j].values[i]
        }
    }

    fn rows(&self, y: usize, inputs: &[usize], order: &[u32], most: usize) -> Vec<Row> {
        let mut rows = Vec::with_capacity(most.min(order.len()));
        for &i in order {
            let i = i as usize;
            let output = self.value(y, i);
            let mut x = [0; 3];
            let mut complete = output != NONE;
            for (slot, &j) in x.iter_mut().zip(inputs) {
                *slot = self.value(j, i);
                complete &= *slot != NONE;
            }
            if complete {
                rows.push(Row { inputs: x, output });
                if rows.len() == most {
                    break;
                }
            }
        }
        rows
    }

    fn exact(&self, acquire: Acquire) -> Vec<Rule> {
        let mut rules = HashSet::new();
        let varied: Vec<usize> = self
            .targets
            .iter()
            .copied()
            .filter(|&y| self.view.columns[y].kind.is_some())
            .collect();
        for y in varied {
            // Rows where the target has a value come first.
            let glance: Vec<u32> = self
                .order
                .iter()
                .copied()
                .filter(|&i| self.view.columns[y].values[i as usize] != NONE)
                .take(4 * GLANCE)
                .collect();
            let mut look = |family: Family, inputs: &[usize]| {
                let rows = self.rows(y, inputs, &glance, GLANCE);
                if rows.len() < LEAST {
                    return false;
                }
                let first = acquire(family, &rows, rows.len() / GLANCE_BUDGET);
                if !first.iter().any(|law| form(law, inputs).is_some()) {
                    return false;
                }
                let laws = if rows.len() == GLANCE {
                    let rows = self.rows(y, inputs, &self.order, ROWS);
                    acquire(family, &rows, rows.len() / BUDGET)
                } else {
                    first
                };
                let forms: Vec<Form> = laws.iter().filter_map(|law| form(law, inputs)).collect();
                let found = !forms.is_empty();
                for form in forms {
                    rules.insert(Rule {
                        target: y,
                        form,
                        zeros: false,
                        rounding: 0,
                    });
                }
                found
            };
            let repeated = self.repeats.iter().find(|r| r.0 == y).map(|r| r.1);
            if let Some(x) = repeated {
                look(Family::Polynomial { degree: 1 }, &[x]);
                continue;
            }
            let singles = self.near(y, usize::MAX);
            for x in [ROW].iter().chain(&singles) {
                if !look(Family::Polynomial { degree: 1 }, &[*x]) {
                    look(Family::Polynomial { degree: 2 }, &[*x]);
                }
            }
            let paired = self.near(y, PAIRED);
            for (k, &b) in paired.iter().enumerate() {
                for &a in &paired[..k] {
                    look(Family::Affine { inputs: 2 }, &[a, b]);
                }
            }
            let tripled = self.near(y, TRIPLED);
            for (k, &c) in tripled.iter().enumerate() {
                for (m, &b) in tripled[..k].iter().enumerate() {
                    for &a in &tripled[..m] {
                        look(Family::Affine { inputs: 3 }, &[a, b, c]);
                    }
                }
            }
        }
        let mut rules: Vec<Rule> = rules.into_iter().collect();
        rules.sort_by_key(|rule| format!("{rule:?}"));
        rules
    }

    /// SOUL Engine 0.4.0, module `robust`.
    pub fn engine(&self) -> Vec<Rule> {
        let mut scratch = vec![0; ROWS];
        self.exact(&mut |family, rows, budget| {
            let budget = budget.min(rows.len() - family.features() - 1);
            match infer(family, rows, budget, &mut scratch).map(|i| i.outcome) {
                Ok(Outcome::Unique(fit)) => vec![fit.law],
                Ok(Outcome::Ambiguous { first, second, .. }) => vec![first, second],
                Ok(Outcome::Withheld { law, .. } | Outcome::Unsupported { law, .. }) => vec![law],
                Ok(Outcome::NoLaw | Outcome::Incomplete) | Err(_) => vec![],
            }
        })
    }

    /// Random sample consensus with exact refit, as in the Engine's own study.
    pub fn ransac(&self) -> Vec<Rule> {
        let mut draws = Draws(75);
        self.exact(&mut |family, rows, budget| {
            ransac(family, rows, budget, &mut draws).into_iter().collect()
        })
    }
}

/// Trials continue until a law with the best agreement so far would have been
/// drawn with probability 0.999, or until the limit.
fn ransac(family: Family, rows: &[Row], budget: usize, draws: &mut Draws) -> Option<Law> {
    let (p, n) = (family.features(), rows.len());
    let mut best: Option<(Law, usize)> = None;
    let mut done = 0.0;
    for _ in 0..DRAWS {
        let allowed = best.map_or(budget, |(_, exceptions)| exceptions);
        let clean = (1.0 - allowed as f64 / n as f64).powi(p as i32);
        if done >= 0.001f64.ln() / (1.0 - clean).max(1e-300).ln() {
            break;
        }
        let mut group = [0; 4];
        for k in 0..p {
            loop {
                group[k] = draws.below(n);
                if !group[..k].contains(&group[k]) {
                    break;
                }
            }
        }
        let Ok(Some(law)) = interpolate(family, rows, &group[..p]) else {
            continue;
        };
        done += 1.0;
        let mut exceptions = 0;
        let within = spread(n).all(|i| {
            exceptions += usize::from(law.matches(&rows[i]) != Ok(true));
            exceptions <= allowed
        });
        if within && best.is_none_or(|(_, least)| exceptions < least) {
            best = Some((law, exceptions));
        }
    }
    best.map(|(law, _)| law)
}

/// A law as a rule. Laws that ignore an input are found without that input.
fn form(law: &Law, inputs: &[usize]) -> Option<Form> {
    let (n, d) = law.coefficients().ok()?;
    match law.family() {
        Family::Polynomial { degree: 2 } => (n[2] != 0).then(|| Form::Quadratic {
            input: inputs[0],
            n: [n[0], n[1], n[2]],
            d,
        }),
        family => {
            let n = &n[..family.features()];
            n[1..].iter().all(|&n| n != 0).then(|| Form::Affine {
                inputs: inputs.to_vec(),
                n: n.to_vec(),
                d,
            })
        }
    }
}

/// Factors tried in products and ratios: units, percent and per thousand.
const FACTORS: [(i128, i128); 6] = [(1, 1), (100, 1), (1, 100), (1000, 1), (1, 1000), (100_000, 1)];
const SAMPLE: usize = 200;

impl Search<'_> {
    /// Sums, differences, products and constant ratios on a sample. A form is
    /// kept when at most half of the sample disagrees: a sum of rounded parts
    /// misses its rounded total by one unit in a quarter of the rows or more.
    pub fn simple(&self) -> Vec<Rule> {
        let view = self.view;
        let mut rules = Vec::new();
        for &y in &self.targets {
            self.copies(y, &mut rules);
            let Some(kind) = view.columns[y].kind else {
                continue;
            };
            if self.repeats.iter().any(|r| r.0 == y) {
                continue;
            }
            let sample: Vec<usize> = self
                .order
                .iter()
                .map(|&i| i as usize)
                .filter(|&i| view.columns[y].values[i] != NONE)
                .take(4 * SAMPLE)
                .collect();
            let sy = scale(kind);
            let singles = self.near(y, usize::MAX);
            for &x in [ROW].iter().chain(&singles) {
                self.constant_ratio_or_shift(y, x, &sample, &mut rules);
            }
            let near = self.near(y, 2 * PAIRED);
            for (k, &b) in near.iter().enumerate() {
                for &a in &near[..k] {
                    let (sa, sb) = (self.scale(a), self.scale(b));
                    let (ua, ub, uy, _) = align(&[sa, sb], sy);
                    for (na, nb) in [(1, 1), (1, -1), (-1, 1)] {
                        let form = Form::Affine {
                            inputs: vec![a, b],
                            n: vec![0, na * ua, nb * ub],
                            d: uy,
                        };
                        self.offer(y, form, &sample, &mut rules);
                    }
                    if kind == TIME || self.is_time(a) || self.is_time(b) {
                        continue;
                    }
                    for (num, den) in FACTORS {
                        // y / 10^sy = num/den * a / 10^sa * b / 10^sb
                        let form = Form::Product {
                            a,
                            b,
                            num: num * 10i128.pow(sy),
                            den: den * 10i128.pow(sa + sb),
                        };
                        self.offer(y, form, &sample, &mut rules);
                        for (a, b, sa, sb) in [(a, b, sa, sb), (b, a, sb, sa)] {
                            let top = num * 10i128.pow(sy);
                            let common = sa.max(sb);
                            let (ta, tb) = (10i128.pow(common - sa), 10i128.pow(common - sb));
                            // a / b, (a - b) / b and a / (a + b)
                            for k in [
                                [top * ta, 0, 0, den * tb],
                                [top * ta, -top * tb, 0, den * tb],
                                [top * ta, 0, den * ta, den * tb],
                            ] {
                                let zero = false;
                                self.offer(y, Form::Ratio { a, b, k, zero }, &sample, &mut rules);
                            }
                        }
                    }
                }
            }
            let near = self.near(y, 2 * TRIPLED);
            for (k, &c) in near.iter().enumerate() {
                for (m, &b) in near[..k].iter().enumerate() {
                    for &a in &near[..m] {
                        let scales = [self.scale(a), self.scale(b), self.scale(c)];
                        let (ua, ub, uy, uc) = align(&scales, sy);
                        for signs in 0..7 {
                            let sign = |bit: i32| if signs >> bit & 1 == 1 { -1 } else { 1 };
                            let form = Form::Affine {
                                inputs: vec![a, b, c],
                                n: vec![0, sign(0) * ua, sign(1) * ub, sign(2) * uc],
                                d: uy,
                            };
                            self.offer(y, form, &sample, &mut rules);
                        }
                    }
                }
            }
        }
        rules
    }

    fn scale(&self, j: usize) -> u32 {
        scale(self.view.columns[j].kind.unwrap())
    }
    fn is_time(&self, j: usize) -> bool {
        self.view.columns[j].kind == Some(TIME)
    }

    fn copies(&self, y: usize, rules: &mut Vec<Rule>) {
        let view = self.view;
        let sample: Vec<usize> = self
            .order
            .iter()
            .map(|&i| i as usize)
            .filter(|&i| !view.raw(i, y).is_empty())
            .take(SAMPLE)
            .collect();
        for x in (0..view.table.width).filter(|&x| x != y) {
            let mut wrong = 0;
            let close = sample.iter().all(|&i| {
                wrong += usize::from(view.raw(i, x) != view.raw(i, y));
                wrong * 2 <= sample.len()
            });
            if close {
                rules.push(Rule {
                    target: y,
                    form: Form::Copy(x),
                    zeros: false,
                    rounding: 0,
                });
            }
        }
    }

    /// `y = k x` and `y = x + c`, with the constant read from sampled rows.
    fn constant_ratio_or_shift(&self, y: usize, x: usize, sample: &[usize], rules: &mut Vec<Rule>) {
        let mut tried = HashSet::new();
        let present = || sample.iter().filter(|&&i| self.value(x, i) != NONE);
        let nonzero = present().filter(|&&i| self.value(x, i) != 0 && self.value(y, i) != 0);
        for &i in nonzero.take(5) {
            let (vx, vy) = (self.value(x, i), self.value(y, i));
            let g = gcd(vx, vy) * vx.signum();
            tried.insert((0, vy / g, vx / g));
        }
        for &i in present().take(5) {
            let (vx, vy) = (self.value(x, i), self.value(y, i));
            let (sx, sy) = match x {
                ROW => (0, scale(self.view.columns[y].kind.unwrap())),
                _ => (self.scale(x), scale(self.view.columns[y].kind.unwrap())),
            };
            let (ux, _, uy, _) = align(&[sx, sx], sy);
            if let (Some(a), Some(b)) = (vy.checked_mul(uy), vx.checked_mul(ux)) {
                tried.insert((a - b, ux, uy));
            }
        }
        let mut tried: Vec<_> = tried.into_iter().collect();
        tried.sort_unstable();
        for (n0, n1, d) in tried {
            let form = Form::Affine {
                inputs: vec![x],
                n: vec![n0, n1],
                d,
            };
            self.offer(y, form, sample, rules);
        }
    }

    fn offer(&self, y: usize, form: Form, sample: &[usize], rules: &mut Vec<Rule>) {
        let inputs = form.inputs();
        let column = &self.view.columns[y];
        let (mut used, mut wrong, mut nonzero) = (0, 0, 0);
        let mut x = [0; 4];
        for &i in sample {
            let mut complete = true;
            for (slot, &j) in x.iter_mut().zip(&inputs) {
                *slot = self.value(j, i);
                complete &= *slot != NONE;
            }
            if !complete {
                continue;
            }
            used += 1;
            let right = form.gives(&x[..inputs.len()], column.values[i]);
            wrong += usize::from(!right);
            nonzero += usize::from(right && column.values[i] != 0);
            // A form that fails almost every early row is not tried further.
            if wrong > SAMPLE / 2 || used == 8 && wrong >= 7 {
                return;
            }
            if used == SAMPLE {
                break;
            }
        }
        if used >= LEAST && wrong * 2 <= used && nonzero * 50 >= used {
            rules.push(Rule {
                target: y,
                form,
                zeros: false,
                rounding: 0,
            });
        }
    }
}

/// Columns of one linear system, and rows beyond their number.
const WINDOW: usize = 24;
const SPARE: usize = 8;
const TRIALS: usize = 12;
const PRIME: i128 = (1 << 61) - 1;

impl Search<'_> {
    /// Sums of any length. Two simple methods: totals over neighbouring columns,
    /// and Gaussian elimination modulo a prime on a few random rows, which shows
    /// every linear relation that those rows share. Empty cells count as zero.
    pub fn linear(&self, cost: &dyn Fn(usize) -> f64) -> Vec<Rule> {
        let view = self.view;
        let columns: Vec<usize> = self
            .inputs
            .iter()
            .copied()
            .filter(|&j| !self.is_time(j))
            .collect();
        let mut rules = HashSet::new();
        if columns.len() < 3 {
            return Vec::new();
        }
        let common = columns.iter().map(|&j| self.scale(j)).max().unwrap();
        let sample: Vec<usize> = self.order.iter().map(|&i| i as usize).take(2_000).collect();
        // Values of the sample in common units, column by column.
        let unit: Vec<i128> = columns.iter().map(|&j| 10i128.pow(common - self.scale(j))).collect();
        let values: Vec<Vec<i128>> = columns
            .iter()
            .zip(&unit)
            .map(|(&j, unit)| {
                sample
                    .iter()
                    .map(|&i| match view.columns[j].values[i] {
                        NONE => 0,
                        value => value.saturating_mul(*unit),
                    })
                    .collect()
            })
            .collect();
        let most = 1i128 << 100;
        if values.iter().flatten().any(|v| v.abs() > most) {
            return Vec::new();
        }
        let mut offer = |y: usize, terms: &[(usize, i128)], constant: i128, d: i128| {
            // y = (constant + sum of terms) / d in common units, on the sample.
            if terms.len() < 2 || terms.len() > 60 || !self.targets.contains(&columns[y]) {
                return;
            }
            let (mut wrong, mut nonzero) = (0, 0);
            for i in 0..sample.len() {
                let mut sum = Some(constant);
                for &(j, n) in terms {
                    sum = sum.and_then(|s| s.checked_add(n.checked_mul(values[j][i])?));
                }
                let right = sum.is_some() && sum == values[y][i].checked_mul(d);
                wrong += usize::from(!right);
                nonzero += usize::from(right && values[y][i] != 0);
                if wrong * 4 > sample.len() {
                    return;
                }
            }
            if nonzero * 50 < sample.len() {
                return;
            }
            let mut terms = terms.to_vec();
            terms.sort_unstable();
            rules.insert(Rule {
                target: columns[y],
                form: Form::Affine {
                    inputs: terms.iter().map(|t| columns[t.0]).collect(),
                    n: [constant]
                        .into_iter()
                        .chain(terms.iter().map(|t| t.1 * unit[t.0]))
                        .collect(),
                    d: d * unit[y],
                },
                zeros: false,
                rounding: 0,
            });
        };
        // Totals over neighbouring columns, tested on early rows first.
        let m = columns.len();
        let early = sample.len().min(24);
        for y in 0..m {
            for first in 0..m {
                let mut sums = vec![0i128; early];
                let mut terms = Vec::new();
                for last in (first..m).take(60).filter(|&j| j != y) {
                    terms.push((last, 1));
                    let mut right = 0;
                    for (i, sum) in sums.iter_mut().enumerate() {
                        *sum += values[last][i];
                        right += usize::from(*sum == values[y][i]);
                    }
                    if terms.len() >= 2 && right * 3 >= early * 2 {
                        offer(y, &terms, 0, 1);
                    }
                }
            }
        }
        // Every linear relation in a window of columns, cheap columns first, so
        // that the expensive ones follow from them.
        let mut draws = Draws(18);
        let mut begin = 0;
        loop {
            let mut window: Vec<usize> = (begin..(begin + WINDOW).min(m)).collect();
            window.sort_by(|&a, &b| cost(columns[a]).total_cmp(&cost(columns[b])));
            for _ in 0..TRIALS {
                let rows: Vec<usize> = (0..window.len() + 1 + SPARE)
                    .map(|_| draws.below(sample.len()))
                    .collect();
                for (y, terms, constant, d) in relations(&window, &rows, &values) {
                    offer(y, &terms, constant, d);
                }
            }
            if begin + WINDOW >= m {
                break;
            }
            begin += WINDOW / 2;
        }
        let mut rules: Vec<Rule> = rules.into_iter().collect();
        rules.sort_by_key(|rule| format!("{rule:?}"));
        rules
    }
}

/// `d y = constant + sum of n x`
type Relation = (usize, Vec<(usize, i128)>, i128, i128);

/// Reduce the chosen rows modulo the prime. Every column without a pivot is a
/// combination of earlier columns, and simple fractions are recovered.
fn relations(window: &[usize], rows: &[usize], values: &[Vec<i128>]) -> Vec<Relation> {
    let width = window.len() + 1;
    let mut matrix: Vec<Vec<i128>> = rows
        .iter()
        .map(|&i| {
            [1].into_iter()
                .chain(window.iter().map(|&j| values[j][i].rem_euclid(PRIME)))
                .collect()
        })
        .collect();
    let mut pivots = Vec::new();
    let mut found = Vec::new();
    for column in 0..width {
        let next = pivots.len();
        let Some(row) = (next..matrix.len()).find(|&r| matrix[r][column] != 0) else {
            // Column = sum over pivots of its entry in the pivot's row.
            let mut parts = Vec::new();
            for (r, &pivot) in pivots.iter().enumerate() {
                let entry: i128 = matrix[r][column];
                if entry != 0 {
                    parts.push((pivot, fraction(entry)));
                }
            }
            if column > 0 && parts.iter().all(|p| p.1.is_some()) {
                let parts: Vec<(usize, i128, i128)> =
                    parts.into_iter().map(|(p, f)| (p, f.unwrap().0, f.unwrap().1)).collect();
                let d = parts.iter().fold(1i128, |d, p| d / gcd(d, p.2) * p.2);
                if d < 1_000_000 {
                    let constant = parts.iter().find(|p| p.0 == 0).map_or(0, |p| p.1 * (d / p.2));
                    let terms = parts
                        .iter()
                        .filter(|p| p.0 > 0)
                        .map(|p| (window[p.0 - 1], p.1 * (d / p.2)))
                        .collect();
                    found.push((window[column - 1], terms, constant, d));
                }
            }
            continue;
        };
        matrix.swap(next, row);
        let inverse = power(matrix[next][column], PRIME - 2);
        for value in &mut matrix[next] {
            *value = *value * inverse % PRIME;
        }
        let lead = matrix[next].clone();
        for (r, line) in matrix.iter_mut().enumerate() {
            let factor = line[column];
            if r != next && factor != 0 {
                for (value, lead) in line.iter_mut().zip(&lead) {
                    *value = (*value - factor * lead % PRIME).rem_euclid(PRIME);
                }
            }
        }
        pivots.push(column);
    }
    found
}

fn power(mut base: i128, mut exponent: i128) -> i128 {
    let mut result = 1;
    while exponent > 0 {
        if exponent & 1 == 1 {
            result = result * base % PRIME;
        }
        base = base * base % PRIME;
        exponent >>= 1;
    }
    result
}

fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a.abs().max(1)
}

/// The fraction with small parts that a residue stands for.
fn fraction(residue: i128) -> Option<(i128, i128)> {
    let (mut r0, mut r1, mut t0, mut t1) = (PRIME, residue, 0i128, 1i128);
    while r1 > 100_000_000 {
        let q = r0 / r1;
        (r0, r1) = (r1, r0 - q * r1);
        (t0, t1) = (t1, t0 - q * t1);
    }
    let (n, d) = if t1 < 0 { (-r1, -t1) } else { (r1, t1) };
    (d != 0 && d <= 10_000).then_some((n, d))
}

fn scale(kind: u8) -> u32 {
    if kind == TIME {
        3
    } else {
        kind.into()
    }
}

/// Factors that bring up to three inputs and the target to common units.
fn align(inputs: &[u32], target: u32) -> (i128, i128, i128, i128) {
    let common = inputs.iter().copied().max().unwrap().max(target);
    let unit = |k: usize| inputs.get(k).map_or(0, |&s| 10i128.pow(common - s));
    (unit(0), unit(1), 10i128.pow(common - target), unit(2))
}
