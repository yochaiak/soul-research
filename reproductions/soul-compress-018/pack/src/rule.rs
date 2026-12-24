//! Rules that give a cell from other cells of its row, and their exceptions.
use crate::cell::{content, format, quoted, Column, Style, NONE};
use crate::csv::Table;

/// The row number, counted from zero, in place of a column.
pub const ROW: usize = u16::MAX as usize;
/// A nonempty prediction whose cell is empty.
pub const EMPTY: u8 = 1;
/// A decimal difference from the predicted value follows.
pub const DELTA: u8 = 2;

/// Values are integers in units of the last decimal place of their column.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub enum Form {
    /// The same text.
    Copy(usize),
    /// `(n0 + n1 x1 + .. + nk xk) / d`
    Affine {
        inputs: Vec<usize>,
        n: Vec<i128>,
        d: i128,
    },
    /// `(n0 + n1 x + n2 x^2) / d`
    Quadratic { input: usize, n: [i128; 3], d: i128 },
    /// `num a b / den`
    Product {
        a: usize,
        b: usize,
        num: i128,
        den: i128,
    },
    /// `(p a + q b) / (r a + s b)`. Where that divides by zero, the cell is
    /// empty or, with `zero`, the number zero.
    Ratio {
        a: usize,
        b: usize,
        k: [i128; 4],
        zero: bool,
    },
}

#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub struct Rule {
    pub target: usize,
    pub form: Form,
    /// Empty inputs count as zero unless all are empty.
    pub zeros: bool,
    /// Fractions are rounded half away from zero, half to even or toward zero.
    pub rounding: u8,
}

pub enum Predicted {
    Value(i128),
    /// The text of an input that is not a number.
    Text(usize),
    Empty,
}

pub struct View<'a> {
    pub data: &'a [u8],
    pub table: &'a Table,
    pub columns: &'a [Column],
}

impl View<'_> {
    pub fn raw(&self, i: usize, j: usize) -> &[u8] {
        self.table.raw(self.data, i, j)
    }
    pub fn text(&self, i: usize, j: usize) -> &[u8] {
        content(self.raw(i, j), !self.table.tab).0
    }
    pub fn delimiter(&self) -> u8 {
        if self.table.tab {
            b'\t'
        } else {
            b','
        }
    }
}

pub fn divide(num: i128, den: i128, rounding: u8) -> Option<i128> {
    let (num, den) = if den < 0 {
        (num.checked_neg()?, den.checked_neg()?)
    } else {
        (num, den)
    };
    let (q, r) = (num.div_euclid(den), num.rem_euclid(den));
    let up = match rounding {
        _ if r == 0 => false,
        2 => num < 0,
        _ => match (den - r).cmp(&r) {
            std::cmp::Ordering::Less => true,
            std::cmp::Ordering::Greater => false,
            _ if rounding == 1 => q % 2 != 0,
            _ => num >= 0,
        },
    };
    Some(q + i128::from(up))
}

impl Form {
    pub fn inputs(&self) -> Vec<usize> {
        match self {
            Form::Copy(a) => vec![*a],
            Form::Affine { inputs, .. } => inputs.clone(),
            Form::Quadratic { input, .. } => vec![*input],
            Form::Product { a, b, .. } | Form::Ratio { a, b, .. } => vec![*a, *b],
        }
    }

    pub fn gives(&self, x: &[i128], y: i128) -> bool {
        matches!(self.value(x, 0), Some(Predicted::Value(value)) if value == y)
    }

    /// Whether predictions can need rounding.
    pub fn fractional(&self) -> bool {
        match self {
            Form::Copy(_) => false,
            Form::Affine { d, .. } | Form::Quadratic { d, .. } => *d != 1,
            Form::Product { .. } | Form::Ratio { .. } => true,
        }
    }

    /// The value for one row of inputs. `None` means that it does not fit.
    fn value(&self, x: &[i128], rounding: u8) -> Option<Predicted> {
        let (num, den) = match self {
            Form::Copy(_) => return None,
            Form::Affine { n, d, .. } => {
                let mut sum = n[0];
                for (n, x) in n[1..].iter().zip(x) {
                    sum = sum.checked_add(n.checked_mul(*x)?)?;
                }
                (sum, *d)
            }
            Form::Quadratic { n, d, .. } => {
                let slope = n[2].checked_mul(x[0])?.checked_add(n[1])?;
                (slope.checked_mul(x[0])?.checked_add(n[0])?, *d)
            }
            Form::Product { num, den, .. } => (x[0].checked_mul(x[1])?.checked_mul(*num)?, *den),
            Form::Ratio {
                k: [p, q, r, s],
                zero,
                ..
            } => {
                let sum = |a: &i128, b: &i128| {
                    a.checked_mul(x[0])?.checked_add(b.checked_mul(x[1])?)
                };
                let (top, bottom) = (sum(p, q)?, sum(r, s)?);
                if bottom == 0 && *zero {
                    return Some(Predicted::Value(0));
                }
                (top, bottom)
            }
        };
        if den == 0 {
            return Some(Predicted::Empty);
        }
        num.checked_mul(2)?;
        den.checked_mul(2)?;
        Some(Predicted::Value(divide(num, den, rounding)?))
    }
}

impl Rule {
    fn predict(&self, view: &View, inputs: &[usize], i: usize) -> Option<Predicted> {
        let mut x = [0; 64];
        let mut empty = 0;
        for (slot, &j) in x.iter_mut().zip(inputs) {
            if j == ROW {
                *slot = i as i128;
                continue;
            }
            *slot = view.columns[j].values[i];
            if *slot == NONE {
                if !self.zeros || !view.raw(i, j).is_empty() {
                    return Some(Predicted::Text(j));
                }
                *slot = 0;
                empty += 1;
            }
        }
        if empty > 0 && empty == inputs.len() {
            return Some(Predicted::Empty);
        }
        self.form.value(&x[..inputs.len()], self.rounding)
    }

    /// Number of cells that the rule does not restore, up to a limit.
    pub fn exceptions(&self, view: &View, limit: usize) -> Option<usize> {
        let mut wrong = 0;
        self.each(view, |_, _, right| {
            wrong += usize::from(!right);
            wrong <= limit
        })?;
        (wrong <= limit).then_some(wrong)
    }

    fn each(
        &self,
        view: &View,
        mut visit: impl FnMut(usize, &Predicted, bool) -> bool,
    ) -> Option<()> {
        let inputs = self.form.inputs();
        let target = &view.columns[self.target];
        let mut text = Vec::new();
        for i in 0..view.table.rows {
            let predicted = match &self.form {
                Form::Copy(a) => {
                    let right = view.raw(i, *a) == view.raw(i, self.target);
                    if !visit(i, &Predicted::Text(*a), right) {
                        break;
                    }
                    continue;
                }
                _ => self.predict(view, &inputs, i)?,
            };
            let right = match predicted {
                Predicted::Value(value) => target.styled[i] && target.values[i] == value,
                Predicted::Text(j) => {
                    text.clear();
                    quoted(view.text(i, j), target.quotes, view.delimiter(), &mut text);
                    text == view.raw(i, self.target)
                }
                Predicted::Empty => view.raw(i, self.target).is_empty(),
            };
            if !visit(i, &predicted, right) {
                break;
            }
        }
        Some(())
    }

    /// What remains of every cell: nothing where the rule is right. Exceptions
    /// keep their text, without quotes if `bare`, or a difference when shorter.
    pub fn residual(&self, view: &View, bare: bool) -> Option<Vec<Vec<u8>>> {
        let target = &view.columns[self.target];
        let mut cells = vec![Vec::new(); view.table.rows];
        let mut clash = false;
        self.each(view, |i, predicted, right| {
            if right {
                return true;
            }
            let raw = view.raw(i, self.target);
            let literal = if bare { view.text(i, self.target) } else { raw };
            clash |= literal.first().is_some_and(|&b| b == EMPTY || b == DELTA);
            let cell = &mut cells[i];
            if raw.is_empty() {
                cell.push(EMPTY);
                return true;
            }
            cell.extend_from_slice(literal);
            if let (Predicted::Value(value), false) = (predicted, self.is_copy()) {
                if target.styled[i] {
                    let difference = std::format!("{}", target.values[i] - value);
                    let written = format(
                        target.values[i],
                        target.kind.unwrap(),
                        target.style,
                        &mut Vec::new(),
                    );
                    if written.is_some() && difference.len() + 1 < cell.len() {
                        cell.clear();
                        cell.push(DELTA);
                        cell.extend_from_slice(difference.as_bytes());
                    }
                }
            }
            true
        })?;
        (!clash).then_some(cells)
    }

    fn is_copy(&self) -> bool {
        matches!(self.form, Form::Copy(_))
    }

    /// Everything a decoder needs besides the residual cells.
    pub fn write(&self, view: &View, out: &mut Vec<u8>) {
        let target = &view.columns[self.target];
        let Style { places, pad, flags } = target.style;
        let (form, numbers): (u8, Vec<i128>) = match &self.form {
            Form::Copy(_) => (0, vec![]),
            Form::Affine { n, d, .. } => (1, [&n[..], &[*d]].concat()),
            Form::Quadratic { n, d, .. } => (2, [&n[..], &[*d]].concat()),
            Form::Product { num, den, .. } => (3, vec![*num, *den]),
            Form::Ratio { k, zero, .. } => (4 + u8::from(*zero), k.to_vec()),
        };
        let quotes = target.quotes as u8;
        out.push(form | u8::from(self.zeros) << 3 | self.rounding << 4 | quotes << 6);
        if form != 0 {
            out.extend([target.kind.unwrap(), places, pad, flags]);
        }
        let inputs = self.form.inputs();
        varint(inputs.len() as u128, out);
        for j in inputs {
            varint(j as u128, out);
            if form != 0 && j != ROW {
                out.push(view.columns[j].kind.unwrap());
            }
        }
        for number in numbers {
            varint((number << 1 ^ number >> 127) as u128, out);
        }
    }

    /// One line of text for the search cache, and back.
    pub fn save(&self) -> String {
        let (form, numbers): (u8, Vec<i128>) = match &self.form {
            Form::Copy(_) => (0, vec![]),
            Form::Affine { n, d, .. } => (1, [&n[..], &[*d]].concat()),
            Form::Quadratic { n, d, .. } => (2, [&n[..], &[*d]].concat()),
            Form::Product { num, den, .. } => (3, vec![*num, *den]),
            Form::Ratio { k, zero, .. } => (4 + u8::from(*zero), k.to_vec()),
        };
        let list = |v: Vec<String>| v.join(",");
        std::format!(
            "{} {form} {} {}",
            self.target,
            list(self.form.inputs().iter().map(|j| j.to_string()).collect()),
            list(numbers.iter().map(|n| n.to_string()).collect())
        )
    }

    pub fn load(line: &str) -> Option<Rule> {
        let mut parts = line.split(' ');
        let target = parts.next()?.parse().ok()?;
        let form = parts.next()?;
        let inputs: Vec<usize> = parts.next()?.split(',').filter_map(|j| j.parse().ok()).collect();
        let n: Vec<i128> = parts.next()?.split(',').filter_map(|n| n.parse().ok()).collect();
        let form = match form {
            "0" => Form::Copy(inputs[0]),
            "1" => Form::Affine {
                inputs,
                d: *n.last()?,
                n: n[..n.len() - 1].to_vec(),
            },
            "2" => Form::Quadratic {
                input: inputs[0],
                n: [n[0], n[1], n[2]],
                d: n[3],
            },
            "3" => Form::Product {
                a: inputs[0],
                b: inputs[1],
                num: n[0],
                den: n[1],
            },
            "4" | "5" => Form::Ratio {
                a: inputs[0],
                b: inputs[1],
                k: [n[0], n[1], n[2], n[3]],
                zero: form == "5",
            },
            _ => return None,
        };
        Some(Rule {
            target,
            form,
            zeros: false,
            rounding: 0,
        })
    }

    pub fn describe(&self, names: &[String]) -> String {
        let name = |j: usize| match j {
            ROW => "row number".to_string(),
            _ => names[j].clone(),
        };
        let y = name(self.target);
        match &self.form {
            Form::Copy(a) => std::format!("{y} = {}", name(*a)),
            Form::Affine { inputs, n, d } => {
                let terms: Vec<String> = inputs
                    .iter()
                    .zip(&n[1..])
                    .map(|(&j, n)| std::format!("{n:+}*{}", name(j)))
                    .collect();
                std::format!("{d}*{y} = {} {:+}", terms.join(" "), n[0])
            }
            Form::Quadratic { input, n, d } => {
                let x = name(*input);
                std::format!("{d}*{y} = {}*{x}^2 {:+}*{x} {:+}", n[2], n[1], n[0])
            }
            Form::Product { a, b, num, den } => {
                std::format!("{y} = round({num}/{den} * {} * {})", name(*a), name(*b))
            }
            Form::Ratio { a, b, k, zero } => {
                let (a, b) = (name(*a), name(*b));
                let [p, q, r, s] = k;
                let or = if *zero { " or 0" } else { "" };
                std::format!("{y} = round(({p}*{a} {q:+}*{b}) / ({r}*{a} {s:+}*{b})){or}")
            }
        }
    }
}

pub fn varint(mut value: u128, out: &mut Vec<u8>) {
    while value >= 128 {
        out.push(value as u8 | 128);
        value >>= 7;
    }
    out.push(value as u8);
}

#[cfg(test)]
mod tests {
    use super::divide;

    #[test]
    fn rounding_modes_agree_with_their_definition() {
        for (num, den, away, even, cut) in [
            (5, 2, 3, 2, 2),
            (-5, 2, -3, -2, -2),
            (7, 2, 4, 4, 3),
            (-7, 2, -4, -4, -3),
            (7, 3, 2, 2, 2),
            (-7, 3, -2, -2, -2),
            (8, 3, 3, 3, 2),
            (-8, -3, 3, 3, 2),
            (6, 3, 2, 2, 2),
        ] {
            let all = [0, 1, 2].map(|mode| divide(num, den, mode).unwrap());
            assert_eq!(all, [away, even, cut], "{num}/{den}");
        }
    }
}
