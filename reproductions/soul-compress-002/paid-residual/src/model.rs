use serde::Serialize;
use soul_runtime::{affine, polynomial};

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub(crate) struct Model {
    pub initial: i64,
    pub first: i64,
    pub second: i64,
}

impl Model {
    fn from_components(initial: i128, first: i128, second: i128) -> Result<Self, &'static str> {
        Ok(Self {
            initial: i64::try_from(initial).map_err(|_| "coefficient-out-of-range")?,
            first: i64::try_from(first).map_err(|_| "coefficient-out-of-range")?,
            second: i64::try_from(second).map_err(|_| "coefficient-out-of-range")?,
        })
    }

    pub fn evaluate(self, index: usize) -> i128 {
        let index = index as i128;
        i128::from(self.initial)
            + index * i128::from(self.first)
            + index * (index - 1) / 2 * i128::from(self.second)
    }
}

fn solver_error(error: affine::Error) -> &'static str {
    match error {
        affine::Error::Insufficient => "insufficient-anchor",
        affine::Error::Underdetermined => "underdetermined-anchor",
        affine::Error::Inconsistent => "inconsistent-anchor",
        affine::Error::Overflow => "solver-overflow",
    }
}

fn integral((numerator, denominator): (i128, i128)) -> Result<i128, &'static str> {
    if denominator == 1 {
        Ok(numerator)
    } else {
        Err("non-integral-model")
    }
}

pub(crate) fn engine(
    anchor: &[i32; 4],
    offset: usize,
    quadratic: bool,
) -> Result<Model, &'static str> {
    if quadratic {
        let mut learner = polynomial::Learner::default();
        for (index, &value) in anchor.iter().enumerate() {
            learner
                .push((offset + index) as i128, i128::from(value))
                .map_err(solver_error)?;
        }
        let law = learner.infer().map_err(solver_error)?;
        let y0 = integral(law.evaluate(0).map_err(solver_error)?)?;
        let y1 = integral(law.evaluate(1).map_err(solver_error)?)?;
        let y2 = integral(law.evaluate(2).map_err(solver_error)?)?;
        Model::from_components(y0, y1 - y0, y2 - 2 * y1 + y0)
    } else {
        let mut moments = affine::Moments::default();
        for (index, &value) in anchor.iter().enumerate() {
            moments
                .push((offset + index) as i128, i128::from(value))
                .map_err(solver_error)?;
        }
        let law = moments.infer().map_err(solver_error)?;
        let y0 = integral(law.evaluate(0).map_err(solver_error)?)?;
        let y1 = integral(law.evaluate(1).map_err(solver_error)?)?;
        Model::from_components(y0, y1 - y0, 0)
    }
}

pub(crate) fn conventional(
    anchor: &[i32; 4],
    offset: usize,
    quadratic: bool,
) -> Result<Model, &'static str> {
    let [y0, y1, y2, y3] = anchor.map(i128::from);
    let first = y1 - y0;
    let second = if quadratic { y2 - y1 - first } else { 0 };
    if y0 + 2 * first + second != y2 || y0 + 3 * first + 3 * second != y3 {
        return Err("inconsistent-anchor");
    }

    // The local Newton form is anchored at offset. Re-express it at the block
    // origin before serializing so decode never depends on the chosen witness.
    let origin = -(offset as i128);
    Model::from_components(
        y0 + origin * first + origin * (origin - 1) / 2 * second,
        first + origin * second,
        second,
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nonzero_anchor_offsets_recover_common_integer_models() {
        for offset in [0, 4, 8, 12] {
            for expected in [
                Model {
                    initial: -97,
                    first: 6,
                    second: 3,
                },
                Model {
                    initial: i64::from(i32::MAX) - 200,
                    first: -11,
                    second: 0,
                },
            ] {
                let anchor = std::array::from_fn(|index| {
                    i32::try_from(expected.evaluate(offset + index)).unwrap()
                });
                assert_eq!(engine(&anchor, offset, true), Ok(expected));
                assert_eq!(conventional(&anchor, offset, true), Ok(expected));
                if expected.second == 0 {
                    assert_eq!(engine(&anchor, offset, false), Ok(expected));
                    assert_eq!(conventional(&anchor, offset, false), Ok(expected));
                } else {
                    assert_eq!(engine(&anchor, offset, false), Err("inconsistent-anchor"));
                    assert_eq!(
                        conventional(&anchor, offset, false),
                        Err("inconsistent-anchor")
                    );
                }
            }
        }
    }

    #[test]
    fn fourth_anchor_is_required_for_quadratic() {
        let anchor = [40, 50, 70, 101];
        assert_eq!(engine(&anchor, 12, true), Err("inconsistent-anchor"));
        assert_eq!(conventional(&anchor, 12, true), Err("inconsistent-anchor"));
    }
}
