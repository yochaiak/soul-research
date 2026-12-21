use soul_native_overlap::{feasible_anchor, solve_and_mask, Cell, Method, Residual};
use std::fmt::Display;
use std::hint::black_box;
use std::io::{self, Read};
use std::str::{FromStr, SplitWhitespace};
use std::time::Instant;

struct Receipt<'a> {
    label: &'a str,
    margins: Vec<i128>,
    cells: Vec<Cell>,
    witness: Vec<u64>,
    expected: Vec<bool>,
}

fn take<'a>(input: &mut SplitWhitespace<'a>) -> Result<&'a str, String> {
    input
        .next()
        .ok_or_else(|| "truncated receipt stream".to_owned())
}

fn parse<T: FromStr>(input: &mut SplitWhitespace<'_>) -> Result<T, String>
where
    T::Err: Display,
{
    take(input)?
        .parse()
        .map_err(|err| format!("invalid receipt field: {err}"))
}

fn receipts(text: &str) -> Result<Vec<Receipt<'_>>, String> {
    let mut tokens = text.split_whitespace();
    let count = parse(&mut tokens)?;
    let mut receipts = Vec::new();
    for _ in 0..count {
        let label = take(&mut tokens)?;
        let vertices = parse(&mut tokens)?;
        let count = parse(&mut tokens)?;
        let margins = (0..vertices)
            .map(|_| parse(&mut tokens))
            .collect::<Result<_, _>>()?;
        let mut cells = Vec::new();
        let mut witness = Vec::new();
        let mut expected = Vec::new();
        for _ in 0..count {
            cells.push(Cell {
                row: parse(&mut tokens)?,
                col: parse(&mut tokens)?,
                lower: parse(&mut tokens)?,
                upper: parse(&mut tokens)?,
            });
            witness.push(parse(&mut tokens)?);
            expected.push(match take(&mut tokens)? {
                "0" => false,
                "1" => true,
                _ => return Err("mask must contain only 0 or 1".into()),
            });
        }
        receipts.push(Receipt {
            label,
            margins,
            cells,
            witness,
            expected,
        });
    }
    if tokens.next().is_some() {
        return Err("trailing fields after receipt stream".into());
    }
    Ok(receipts)
}

fn verify(receipt: &Receipt<'_>) -> Result<(), String> {
    let Receipt {
        cells,
        margins,
        witness,
        expected,
        label,
    } = receipt;
    let checked = Residual::checked(cells, margins, witness)?;
    let obtained = feasible_anchor(cells, margins)?;
    let inferred = Residual::checked(cells, margins, &obtained)?;
    for (name, mask) in [
        ("supplied batch", checked.batch_mask()),
        ("supplied directed", checked.directed_mask()),
        ("inferred batch", inferred.batch_mask()),
        ("inferred directed", inferred.directed_mask()),
    ] {
        if mask != *expected {
            return Err(format!("{label}: {name} disagrees with the reference mask"));
        }
    }
    Ok(())
}

fn ns<T>(f: impl FnOnce() -> T) -> (u128, T) {
    let start = Instant::now();
    let output = black_box(f());
    (start.elapsed().as_nanos(), output)
}

fn bench(receipt: &Receipt<'_>, repeats: usize) -> Result<(), String> {
    let Receipt {
        cells,
        margins,
        expected,
        label,
        ..
    } = receipt;
    let witness = feasible_anchor(cells, margins)?;
    let graph = Residual::checked(cells, margins, &witness)?;
    // Alternate method order within one phase. Keep thread contention out of the
    // measurement by running all paths sequentially in one process.
    for repeat in 0..repeats {
        let (time, solved) = ns(|| feasible_anchor(black_box(cells), black_box(margins)));
        if solved? != witness {
            return Err("feasible witness computation is not repeatable".into());
        }
        println!(
            "{label},{},{},{repeat},witness,{time}",
            margins.len(),
            cells.len()
        );

        for method in if repeat % 2 == 0 {
            [Method::Batch, Method::Directed]
        } else {
            [Method::Directed, Method::Batch]
        } {
            let (classifier_time, mask) = ns(|| match method {
                Method::Batch => black_box(&graph).batch_mask(),
                Method::Directed => black_box(&graph).directed_mask(),
            });
            if mask != *expected {
                return Err(format!("{label}: {method:?} classifier mismatch"));
            }
            println!(
                "{label},{},{},{repeat},classifier_{method:?},{classifier_time}",
                margins.len(),
                cells.len()
            );
        }

        for method in if repeat % 2 == 0 {
            [Method::Directed, Method::Batch]
        } else {
            [Method::Batch, Method::Directed]
        } {
            let (total_time, mask) =
                ns(|| solve_and_mask(black_box(cells), black_box(margins), method));
            if mask? != *expected {
                return Err(format!("{label}: {method:?} full workflow mismatch"));
            }
            println!(
                "{label},{},{},{repeat},full_{method:?},{total_time}",
                margins.len(),
                cells.len()
            );
        }
    }
    Ok(())
}

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let mode = args.next();
    let repeats = match mode.as_deref() {
        Some("verify") => 0,
        Some("bench") => args
            .next()
            .ok_or("bench needs a positive repeat count")?
            .parse::<usize>()
            .map_err(|_| "invalid repeat count")?,
        _ => {
            return Err("usage: overlap verify | overlap bench REPEATS (fixtures on stdin)".into())
        }
    };
    if args.next().is_some() || (mode.as_deref() == Some("bench") && repeats == 0) {
        return Err("usage: overlap verify | overlap bench REPEATS (fixtures on stdin)".into());
    }
    let mut text = String::new();
    io::stdin()
        .read_to_string(&mut text)
        .map_err(|err| err.to_string())?;
    let receipts = receipts(&text)?;
    let mut count = 0;
    let mut cells = 0;
    if repeats != 0 {
        println!("receipt,vertices,cells,repeat,phase,ns");
    }
    for receipt in receipts {
        verify(&receipt)?;
        if repeats != 0 {
            bench(&receipt, repeats)?;
        }
        count += 1;
        cells += receipt.cells.len();
    }
    if repeats == 0 {
        println!("{count} exact receipts; {cells} cell classifications in all four paths");
    }
    Ok(())
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("{err}");
            std::process::ExitCode::FAILURE
        }
    }
}
