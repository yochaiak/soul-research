// Exact integer lowering of acquired coefficients. All fields are produced offline.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Refusal {
    Scope = 1,
    Grid,
    Domain,
    NonIntegral,
    Overflow,
}

#[derive(Debug)]
#[repr(C)]
pub struct Cell {
    pub start: i64,
    pub first: i64,
    pub value: i64,
    pub step: i64,
    pub period: u64,
    pub reciprocal: u64,
}

impl Cell {
    fn evaluate(&self, x: i64) -> Result<i64, Refusal> {
        if self.period == 0 {
            return match self.reciprocal {
                1 => Err(Refusal::Overflow),
                2 if x == self.first => Ok(self.value),
                _ => Err(Refusal::NonIntegral),
            };
        }

        // A nonnegative difference of two i64 coordinates fits u64.
        let offset = u64::try_from(i128::from(x) - i128::from(self.first))
            .map_err(|_| Refusal::NonIntegral)?;
        let period = self.period;
        let steps = if self.reciprocal == 0 {
            if offset & (period - 1) != 0 {
                return Err(Refusal::NonIntegral);
            }
            offset >> period.trailing_zeros()
        } else {
            // floor(2^64/p) gives a quotient at most one too small.
            let lower = ((u128::from(offset) * u128::from(self.reciprocal)) >> 64) as u64;
            let leftover = offset - lower * period;
            match leftover {
                0 => lower,
                n if n == period => lower + 1,
                _ => return Err(Refusal::NonIntegral),
            }
        };

        // Even the full i64 value plus the product of i64 and u64 fits i128.
        let value = i128::from(self.value) + i128::from(self.step) * i128::from(steps);
        i64::try_from(value).map_err(|_| Refusal::Overflow)
    }
}

#[derive(Debug)]
pub struct Program {
    pub low: i64,
    pub high: i64,
    pub input_shift: u32,
    pub scope: u64,
    pub cells: &'static [Cell],
}

impl Program {
    #[inline(never)]
    pub fn evaluate(&self, scope: u64, raw: i64) -> Result<i64, Refusal> {
        if scope != self.scope {
            return Err(Refusal::Scope);
        }
        if raw as u64 & ((1u64 << self.input_shift) - 1) != 0 {
            return Err(Refusal::Grid);
        }
        let x = raw >> self.input_shift;
        if x < self.low || x > self.high {
            return Err(Refusal::Domain);
        }
        let end = self.cells.partition_point(|cell| cell.start <= x);
        self.cells[end - 1].evaluate(x)
    }
}
