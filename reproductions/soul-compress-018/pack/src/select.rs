//! Verify rules on every row and decide which columns to derive.
use crate::cell::NONE;
use crate::estimate::Estimator;
use crate::rule::{Form, Rule, View, ROW};
use std::collections::HashMap;

/// Rules kept for each column, best first.
const KEPT: usize = 6;
/// Estimated bytes of a rule's description, and the least useful saving.
const DESCRIPTION: f64 = 12.0;
const LEAST_SAVING: f64 = 24.0;

/// Empty inputs as zero, rounding, and zero for a ratio without a denominator.
const VARIANTS: [(bool, u8, bool); 12] = [
    (false, 0, false),
    (false, 1, false),
    (false, 2, false),
    (false, 0, true),
    (false, 1, true),
    (false, 2, true),
    (true, 0, false),
    (true, 1, false),
    (true, 2, false),
    (true, 0, true),
    (true, 1, true),
    (true, 2, true),
];

#[derive(Clone)]
pub struct Candidate {
    pub rule: Rule,
    pub exceptions: usize,
}

/// Best variant of every rule on all rows, at most half of them wrong.
pub fn verify(view: &View, rules: &[Rule]) -> Vec<Candidate> {
    let limit = view.table.rows / 2;
    let mut by_target: HashMap<usize, Vec<Candidate>> = HashMap::new();
    for rule in rules {
        let inputs = rule.form.inputs();
        let blanks = inputs.iter().any(|&j| {
            j != ROW
                && !view.columns[j].values.is_empty()
                && view.columns[j].values.contains(&NONE)
        });
        let mut best: Option<Candidate> = None;
        for (zeros, rounding, zero) in VARIANTS {
            {
                let ratio = matches!(rule.form, Form::Ratio { .. });
                if zeros && (!blanks || rule.form.inputs().len() < 2)
                    || rounding > 0 && !rule.form.fractional()
                    || zero && !ratio
                {
                    continue;
                }
                let mut variant = Rule {
                    zeros,
                    rounding,
                    ..rule.clone()
                };
                if let Form::Ratio { zero: value, .. } = &mut variant.form {
                    *value = zero;
                }
                let bound = best.as_ref().map_or(limit, |b| b.exceptions.saturating_sub(1));
                if let Some(exceptions) = variant.exceptions(view, bound) {
                    if best.as_ref().is_none_or(|b| exceptions < b.exceptions) {
                        best = Some(Candidate {
                            rule: variant,
                            exceptions,
                        });
                    }
                }
            }
        }
        if let Some(best) = best {
            by_target.entry(rule.target).or_default().push(best);
        }
    }
    let mut kept = Vec::new();
    let mut targets: Vec<_> = by_target.into_iter().collect();
    targets.sort_by_key(|t| t.0);
    for (_, mut candidates) in targets {
        // The order is stable, so an earlier finder keeps equal rules.
        candidates.sort_by_key(|c| (c.exceptions, c.rule.form.inputs().len()));
        candidates.dedup_by(|a, b| a.rule == b.rule);
        candidates.truncate(KEPT);
        kept.extend(candidates);
    }
    kept
}

pub struct Selector {
    estimator: Estimator,
    stored: HashMap<usize, f64>,
    residual: HashMap<Rule, f64>,
}

impl Selector {
    pub fn new() -> Self {
        Self {
            estimator: Estimator::new(),
            stored: HashMap::new(),
            residual: HashMap::new(),
        }
    }

    /// Estimated bytes of a column that is stored.
    pub fn stored(&mut self, view: &View, j: usize) -> f64 {
        let estimator = &mut self.estimator;
        *self.stored.entry(j).or_insert_with(|| {
            let strip = view.columns[j].strip;
            estimator.bytes((0..view.table.rows).map(|i| {
                if strip {
                    view.text(i, j)
                } else {
                    view.raw(i, j)
                }
            }))
        })
    }

    fn residual(&mut self, view: &View, rule: &Rule) -> f64 {
        if let Some(&bytes) = self.residual.get(rule) {
            return bytes;
        }
        let bytes = match rule.residual(view, view.columns[rule.target].strip) {
            Some(cells) => self.estimator.bytes(cells.iter().map(|c| &c[..])),
            None => f64::INFINITY,
        };
        self.residual.insert(rule.clone(), bytes);
        bytes
    }

    /// Take rules by falling saving while no column depends on itself.
    pub fn choose(&mut self, view: &View, candidates: &[Candidate]) -> Vec<(Candidate, f64)> {
        let mut ranked: Vec<(Candidate, f64)> = candidates
            .iter()
            .map(|c| {
                let stored = self.stored(view, c.rule.target);
                let saved = stored - self.residual(view, &c.rule) - DESCRIPTION;
                (c.clone(), saved)
            })
            .filter(|(_, saved)| *saved >= LEAST_SAVING)
            .collect();
        ranked.sort_by(|a, b| b.1.total_cmp(&a.1));
        let mut chosen: Vec<(Candidate, f64)> = Vec::new();
        for (candidate, saved) in ranked {
            let y = candidate.rule.target;
            if chosen.iter().any(|(c, _)| c.rule.target == y) {
                continue;
            }
            let mut open = candidate.rule.form.inputs();
            let mut seen = Vec::new();
            while let Some(j) = open.pop() {
                if j != ROW && !seen.contains(&j) {
                    seen.push(j);
                    if let Some((c, _)) = chosen.iter().find(|(c, _)| c.rule.target == j) {
                        open.extend(c.rule.form.inputs());
                    }
                }
            }
            if !seen.contains(&y) {
                chosen.push((candidate, saved));
            }
        }
        chosen.sort_by_key(|(c, _)| c.rule.target);
        chosen
    }
}
