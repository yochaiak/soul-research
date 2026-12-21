use std::collections::{HashMap, HashSet};
use std::env;
use std::fs;
use std::hint::black_box;
use std::time::Instant;

type Word = u16;
type Response = (Counts, Vec<Option<usize>>);
const MAX_WIDTH: usize = 12;

struct Panel {
    docs: usize,
    passages: usize,
    doc_postings: Vec<Vec<usize>>,
    passage_postings: Vec<Vec<usize>>,
    plans: Vec<Vec<usize>>,
}

struct Cursor<'a>(&'a [u8]);
impl Cursor<'_> {
    fn int(&mut self) -> usize {
        let (prefix, rest) = self.0.split_at(4);
        self.0 = rest;
        u32::from_le_bytes(prefix.try_into().unwrap()) as usize
    }
    fn lists(&mut self, count: usize, limit: usize, values: usize) -> Vec<Vec<usize>> {
        (0..count)
            .map(|_| {
                let len = self.int();
                assert!(len <= limit && len <= self.0.len() / 4);
                let list: Vec<_> = (0..len).map(|_| self.int()).collect();
                assert!(list.iter().all(|&i| i < values));
                assert_eq!(list.iter().collect::<HashSet<_>>().len(), len);
                list
            })
            .collect()
    }
}

impl Panel {
    fn read(bytes: &[u8]) -> Self {
        assert_eq!(&bytes[..4], b"PRJ1");
        let mut read = Cursor(&bytes[4..]);
        let width = read.int();
        let docs = read.int();
        let passages = read.int();
        let turns = read.int();
        assert!((1..=MAX_WIDTH).contains(&width) && (1..=250_000).contains(&docs));
        assert!((1..=550_000).contains(&passages) && (1..=1024).contains(&turns));
        let doc_postings = read.lists(width, docs, docs);
        let passage_postings = read.lists(width, passages, passages);
        let plans = read.lists(turns, width, width);
        assert!(read.0.is_empty() && plans.iter().all(|p| !p.is_empty()));
        Self {
            docs,
            passages,
            doc_postings,
            passage_postings,
            plans,
        }
    }
}

fn bits(mask: Word) -> impl Iterator<Item = usize> {
    let mut remaining = mask;
    std::iter::from_fn(move || {
        if remaining == 0 {
            return None;
        }
        let bit = remaining.trailing_zeros() as usize;
        remaining &= remaining - 1;
        Some(bit)
    })
}

fn mask(terms: &[usize]) -> Word {
    terms.iter().fold(0, |all, &i| all | (1 << i))
}

fn masks(n: usize, postings: &[Vec<usize>]) -> Vec<Word> {
    let mut output = vec![0; n];
    for (i, posting) in postings.iter().enumerate() {
        for &row in posting {
            output[row] |= 1 << i;
        }
    }
    output
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Counts {
    histogram: Vec<u32>,
    per_term: Vec<Vec<u32>>, // Ascending term id. Bin 0 never contributes.
    matched_passages: u32,
}
impl Counts {
    fn new(width: usize) -> Self {
        Self {
            histogram: vec![0; width + 1],
            per_term: vec![vec![0; width + 1]; width],
            matched_passages: 0,
        }
    }

    fn requested_order(&self, terms: &[usize]) -> Self {
        let selected = mask(terms);
        let per_term = terms
            .iter()
            .map(|&term| {
                let first = (1 << term) - 1;
                self.per_term[(selected & first).count_ones() as usize].clone()
            })
            .collect();
        Self {
            histogram: self.histogram.clone(),
            per_term,
            matched_passages: self.matched_passages,
        }
    }
}

// For each term, select the original witness in the global order of first
// visits through the request-ordered postings.
fn ordered_witnesses(
    terms: &[usize],
    docs: &[Word],
    postings: &[Vec<usize>],
    counts: &Counts,
) -> Vec<Option<usize>> {
    let selected = mask(terms);
    let mut targets = [0; MAX_WIDTH];
    let mut open = 0;
    for (i, row) in bits(selected).zip(&counts.per_term) {
        if let Some(degree) = row.iter().rposition(|&n| n > 0) {
            targets[i] = degree;
            open |= 1 << i;
        }
    }
    let mut chosen = [None; MAX_WIDTH];
    'witnesses: for &i in terms {
        if open == 0 {
            break;
        }
        for &doc in &postings[i] {
            let members = docs[doc] & selected;
            let degree = members.count_ones() as usize;
            for bit in bits(members & open) {
                if targets[bit] == degree {
                    chosen[bit] = Some(doc);
                    open ^= 1 << bit;
                }
            }
            if open == 0 {
                break 'witnesses;
            }
        }
    }
    assert_eq!(open, 0);
    terms.iter().map(|&i| chosen[i]).collect()
}

// Direct reference separates counting from first-posting-rank adjudication.
fn oracle(panel: &Panel, docs: &[Word], passages: &[Word], plan: &[usize]) -> Response {
    let selected = mask(plan);
    let mut counts = Counts::new(plan.len());
    let mut rank = vec![None; panel.docs];
    let mut grade = [None; MAX_WIDTH];
    for (i, &term) in plan.iter().enumerate() {
        for (j, &doc) in panel.doc_postings[term].iter().enumerate() {
            rank[doc].get_or_insert((i, j));
        }
    }
    for (doc, &membership) in docs.iter().enumerate() {
        let local = membership & selected;
        let degree = local.count_ones() as usize;
        counts.histogram[degree] += 1;
        for (j, &i) in plan.iter().enumerate() {
            if local & (1 << i) != 0 {
                counts.per_term[j][degree] += 1;
                let candidate = (usize::MAX - degree, rank[doc].unwrap(), doc);
                if grade[i].is_none_or(|old| candidate < old) {
                    grade[i] = Some(candidate);
                }
            }
        }
    }
    counts.matched_passages = passages.iter().filter(|&&row| row & selected != 0).count() as u32;
    (
        counts,
        plan.iter()
            .map(|&i| grade[i].map(|entry| entry.2))
            .collect(),
    )
}

struct Shapes {
    doc: Vec<(Word, u32)>,
    pass: Vec<(Word, u32)>,
}
fn frequencies(memberships: &[Word], width: usize) -> Vec<u32> {
    let mut counts = vec![0; 1 << width];
    for &membership in memberships {
        counts[usize::from(membership)] += 1;
    }
    counts
}
fn atoms(memberships: &[Word], width: usize) -> Vec<(Word, u32)> {
    nonempty(frequencies(memberships, width))
}
fn nonempty(counts: Vec<u32>) -> Vec<(Word, u32)> {
    counts
        .into_iter()
        .enumerate()
        .filter_map(|(m, n)| (n > 0).then_some((m as Word, n)))
        .collect()
}

fn choose_transform(width: usize, plans: &[Vec<usize>], docs: &[u32], passages: &[u32]) -> bool {
    // Count visits to realized atoms and compiler cells, not predicted time.
    let mut doc_atoms = 0;
    let mut phrase_atoms = [0; MAX_WIDTH];
    for (shape, &count) in docs.iter().enumerate() {
        if count != 0 {
            doc_atoms += 1;
            for i in bits(shape as Word) {
                phrase_atoms[i] += 1;
            }
        }
    }
    let passage_atoms = passages.iter().filter(|&&n| n != 0).count();
    let mut seen = [false; 1 << MAX_WIDTH];
    let mut sparse_work = 0;
    let mut transform_work = (1 << (width - 1)) * width * (width + 3) / 2;
    for plan in plans {
        let query = usize::from(mask(plan));
        if !seen[query] {
            seen[query] = true;
            sparse_work +=
                doc_atoms + passage_atoms + plan.iter().map(|&i| phrase_atoms[i]).sum::<usize>();
            transform_work += plan.len() * (plan.len() + 1);
        }
    }
    transform_work < sparse_work
}
impl Shapes {
    fn query(&self, selected: Word) -> Counts {
        let mut out = Counts::new(selected.count_ones() as usize);
        let mut slots = [0; MAX_WIDTH];
        for (j, i) in bits(selected).enumerate() {
            slots[i] = j;
        }
        for &(shape, count) in &self.doc {
            let shared = shape & selected;
            let degree = shared.count_ones() as usize;
            out.histogram[degree] += count;
            for i in bits(shared) {
                out.per_term[slots[i]][degree] += count;
            }
        }
        out.matched_passages = self
            .pass
            .iter()
            .filter(|&&(shape, _)| shape & selected != 0)
            .map(|&(_, n)| n)
            .sum();
        out
    }
}

struct Packed {
    docs: Vec<Vec<u64>>,
    passages: Vec<Vec<u64>>,
    n: usize,
}
fn packed(n: usize, postings: &[Vec<usize>]) -> Vec<Vec<u64>> {
    postings
        .iter()
        .map(|slots| {
            let mut values = vec![0; n.div_ceil(64)];
            for &slot in slots {
                values[slot / 64] |= 1 << (slot % 64);
            }
            values
        })
        .collect()
}
impl Packed {
    fn query(&self, selected: Word) -> Counts {
        let terms: Vec<_> = bits(selected).collect();
        let n = terms.len();
        let planes = n.ilog2() as usize + 1;
        let mut out = Counts::new(n);
        let columns: Vec<_> = terms.iter().map(|&i| &self.docs[i]).collect();
        for word in 0..self.n.div_ceil(64) {
            let mut degree_bits = [0u64; 4];
            for c in &columns {
                let mut carry = c[word];
                for x in &mut degree_bits[..planes] {
                    let next = *x & carry;
                    *x ^= carry;
                    carry = next;
                }
            }
            let valid = (self.n - word * 64).min(64);
            let full = u64::MAX >> (64 - valid);
            for degree in 0..=n {
                let mut population = full;
                for (i, &plane) in degree_bits[..planes].iter().enumerate() {
                    population &= if degree & (1 << i) == 0 {
                        !plane
                    } else {
                        plane
                    };
                }
                out.histogram[degree] += population.count_ones();
                if degree > 0 && population != 0 {
                    for (bucket, c) in out.per_term.iter_mut().zip(&columns) {
                        bucket[degree] += (population & c[word]).count_ones();
                    }
                }
            }
        }
        // Per-request bitwise union over the same verified passage incidence.
        let columns: Vec<_> = terms.iter().map(|&i| &self.passages[i]).collect();
        for word in 0..columns[0].len() {
            out.matched_passages += columns.iter().fold(0, |acc, c| acc | c[word]).count_ones();
        }
        out
    }
}

struct Transform {
    width: usize,
    docs: Vec<u32>,
    passages: Vec<u32>,
}
impl Transform {
    fn build(doc_shapes: Vec<u32>, mut passage_shapes: Vec<u32>, width: usize) -> Self {
        let stride = width + 1;
        let mut table = vec![0u32; (1 << width) * stride];
        for (row, n) in table.chunks_exact_mut(stride).zip(doc_shapes) {
            row[0] = n;
        }
        for round in 0..width {
            let step = 1 << round;
            for group in table.chunks_exact_mut(2 * step * stride) {
                let (low, high) = group.split_at_mut(step * stride);
                for (p, q) in low
                    .chunks_exact_mut(stride)
                    .zip(high.chunks_exact_mut(stride))
                {
                    // Descending iteration saves q[d-1] until it has been used.
                    q[round + 1] = q[round];
                    for d in (1..=round).rev() {
                        let old = p[d];
                        p[d] += q[d];
                        q[d] = old + q[d - 1];
                    }
                    p[0] += q[0];
                    q[0] = p[0] - q[0];
                }
            }
            for group in passage_shapes.chunks_exact_mut(2 * step) {
                let (low, high) = group.split_at_mut(step);
                for (&p, q) in low.iter().zip(high) {
                    *q += p;
                }
            }
        }
        Self {
            width,
            docs: table,
            passages: passage_shapes,
        }
    }

    fn row(&self, selected: Word) -> &[u32] {
        let from = usize::from(selected) * (self.width + 1);
        &self.docs[from..from + self.width + 1]
    }

    fn query(&self, selected: Word, total_passages: usize) -> Counts {
        let k = selected.count_ones() as usize;
        let hist = self.row(selected);
        let per_term = bits(selected)
            .map(|i| {
                let without = self.row(selected ^ (1 << i));
                let mut bucket = vec![0; k + 1];
                for degree in 0..k {
                    bucket[degree + 1] = without[degree] + bucket[degree] - hist[degree];
                }
                bucket
            })
            .collect();
        let complement = (1 << self.width) - 1 ^ usize::from(selected);
        Counts {
            histogram: hist[..=k].to_vec(),
            per_term,
            matched_passages: total_passages as u32 - self.passages[complement],
        }
    }
}

fn run<'a>(panel: &Panel, method: &'a str) -> (Vec<Response>, usize, u128, &'a str) {
    // All schemes need the same immutable document rows for the witness pass.
    let start = Instant::now();
    let docs = masks(panel.docs, &panel.doc_postings);
    let width = panel.doc_postings.len();
    let mut retained = docs.len() * 2;
    let mut chosen = method;
    let engine: Box<dyn Fn(Word) -> Counts> = match method {
        "bitplanes" => {
            let storage = Packed {
                n: panel.docs,
                docs: packed(panel.docs, &panel.doc_postings),
                passages: packed(panel.passages, &panel.passage_postings),
            };
            retained += width * (panel.docs.div_ceil(64) + panel.passages.div_ceil(64)) * 8;
            Box::new(move |q| storage.query(q))
        }
        "atoms" | "transform" | "adaptive" => {
            let passages = panel.passages;
            let doc_shapes = frequencies(&docs, width);
            let passage_shapes = frequencies(&masks(passages, &panel.passage_postings), width);
            if method == "transform"
                || (method == "adaptive"
                    && choose_transform(width, &panel.plans, &doc_shapes, &passage_shapes))
            {
                chosen = "transform";
                let table = Transform::build(doc_shapes, passage_shapes, width);
                retained += (table.docs.len() + table.passages.len()) * 4;
                Box::new(move |q| table.query(q, passages))
            } else {
                chosen = "atoms";
                let storage = Shapes {
                    doc: nonempty(doc_shapes),
                    pass: nonempty(passage_shapes),
                };
                retained +=
                    (storage.doc.len() + storage.pass.len()) * std::mem::size_of::<(Word, u32)>();
                Box::new(move |q| storage.query(q))
            }
        }
        _ => unreachable!(),
    };
    let prep_ns = start.elapsed().as_nanos();
    let mut numeric = HashMap::new();
    let mut responses = Vec::new();
    for plan in &panel.plans {
        let query = mask(plan);
        let entry = numeric.entry(query).or_insert_with(|| engine(query));
        let witnesses = ordered_witnesses(plan, &docs, &panel.doc_postings, entry);
        responses.push((entry.requested_order(plan), witnesses));
    }
    (responses, retained, prep_ns, chosen)
}

fn main() {
    let args: Vec<_> = env::args().collect();
    assert!(
        args.len() == 3,
        "usage: projection-bench fixture.bin repeats"
    );
    let panel = Panel::read(&fs::read(&args[1]).unwrap());
    let repeats: usize = args[2].parse().unwrap();
    assert!((1..=120).contains(&repeats));
    let docs = masks(panel.docs, &panel.doc_postings);
    let passages = masks(panel.passages, &panel.passage_postings);
    let expected: Vec<_> = panel
        .plans
        .iter()
        .map(|p| oracle(&panel, &docs, &passages, p))
        .collect();
    let width = panel.doc_postings.len();
    println!(
        "docs,passages,width,doc_atoms,passage_atoms,requests,unique_requests,repeat,method,chosen,wall_ns,prep_ns,logical_bytes"
    );
    let orders = [
        [0, 1, 2, 3],
        [1, 2, 3, 0],
        [2, 3, 0, 1],
        [3, 0, 1, 2],
        [3, 2, 1, 0],
        [2, 1, 0, 3],
        [1, 0, 3, 2],
        [0, 3, 2, 1],
    ];
    let methods = ["bitplanes", "atoms", "transform", "adaptive"];
    let a = atoms(&docs, width).len();
    let b = atoms(&passages, width).len();
    let unique = panel
        .plans
        .iter()
        .map(|q| mask(q))
        .collect::<HashSet<_>>()
        .len();
    for repeat in 0..repeats {
        for i in orders[repeat % orders.len()] {
            let method = methods[i];
            let started = Instant::now();
            let (responses, retained, prep, chosen) = black_box(run(black_box(&panel), method));
            let wall = started.elapsed().as_nanos();
            assert_eq!(
                responses, expected,
                "{method} failed its independent oracle"
            );
            println!(
                "{},{},{width},{a},{b},{},{unique},{repeat},{method},{chosen},{wall},{prep},{retained}",
                panel.docs,
                panel.passages,
                panel.plans.len()
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exhaustive_coefficients_match_direct_projection() {
        const WIDTH: usize = 4;
        for first in 0..16 {
            for second in 0..16 {
                let docs = [first, second];
                let passages = [0, first, first, second, second & 3];
                let result = Transform::build(
                    frequencies(&docs, WIDTH),
                    frequencies(&passages, WIDTH),
                    WIDTH,
                );
                for query in 1..16 {
                    let terms: Vec<_> = bits(query).collect();
                    let mut want = Counts::new(terms.len());
                    for members in docs {
                        let degree = (members & query).count_ones() as usize;
                        want.histogram[degree] += 1;
                        for (i, &term) in terms.iter().enumerate() {
                            if members & (1 << term) != 0 {
                                want.per_term[i][degree] += 1;
                            }
                        }
                    }
                    want.matched_passages = passages
                        .iter()
                        .filter(|&&members| members & query != 0)
                        .count() as u32;
                    assert_eq!(result.query(query, passages.len()), want);
                }
            }
        }
    }

    #[test]
    fn requested_order_changes_witness_even_with_identical_counts() {
        let panel = Panel {
            docs: 3,
            passages: 3,
            doc_postings: vec![vec![2, 0, 1], vec![1, 2]],
            passage_postings: vec![vec![0, 1, 2], vec![1, 2]],
            plans: vec![vec![0, 1], vec![1, 0]],
        };
        for method in ["bitplanes", "atoms", "transform", "adaptive"] {
            let (receipts, _, _, _) = run(&panel, method);
            assert_eq!(receipts[0].1, vec![Some(2), Some(2)]);
            assert_eq!(receipts[1].1, vec![Some(1), Some(1)]);
            assert_eq!(receipts[0].0.histogram, vec![0, 1, 2]);
            assert_eq!(receipts[1].0.histogram, vec![0, 1, 2]);
            assert_eq!(receipts[0].0.per_term[0], receipts[1].0.per_term[1]);
        }
    }
}
