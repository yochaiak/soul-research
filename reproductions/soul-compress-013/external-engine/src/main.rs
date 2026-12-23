//! Batch interface to the exact, released SOUL Engine law learner and composition program.
use soul_runtime::{
    affine::Error,
    polynomial::{CompositionProgram, Law, Learner},
};
use std::io::{self, BufRead, BufWriter, Write};

const MAX_FITS: usize = 80;
const MAX_COMPOSITIONS: usize = 96;

fn law_text(law: Law) -> String {
    law.coefficients().map(|v| v.to_string()).join(" ")
}

fn fit(coordinates: &[&str]) -> Result<Law, &'static str> {
    let mut learner = Learner::default();
    for pair in coordinates.chunks_exact(2) {
        let x = pair[0].parse::<i32>().map_err(|_| "malformed")?;
        let y = pair[1].parse::<i32>().map_err(|_| "malformed")?;
        learner
            .push(i128::from(x), i128::from(y))
            .map_err(refusal)?;
    }
    learner.infer().map_err(refusal)
}

fn refusal(error: Error) -> &'static str {
    match error {
        Error::Insufficient => "insufficient",
        Error::Underdetermined => "underdetermined",
        Error::Inconsistent => "inconsistent",
        Error::Overflow => "overflow",
    }
}

fn run() -> Result<(), &'static str> {
    let mut laws = Vec::with_capacity(MAX_FITS);
    let mut compositions = 0;
    let mut output = BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line.map_err(|_| "input failure")?;
        if line.len() > 100 {
            return Err("request line length exceeds limit");
        }
        let tokens: Vec<_> = line.split_ascii_whitespace().collect();
        let response = match tokens.as_slice() {
            ["F", entries @ ..]
                if entries.len() == 8 && laws.len() < MAX_FITS && compositions == 0 =>
            {
                let acquired = fit(entries);
                let message = match acquired {
                    Ok(law) => format!("law {}", law_text(law)),
                    Err("malformed") => return Err("malformed fit row"),
                    Err(error) => format!("refused {error}"),
                };
                laws.push(acquired.ok());
                message
            }
            ["S", first, second] if compositions < MAX_COMPOSITIONS => {
                compositions += 1;
                let get = |term: &str| {
                    let index = term.parse::<usize>().map_err(|_| "bad law index")?;
                    laws.get(index).copied().ok_or("unknown law index")
                };
                match (get(first)?, get(second)?) {
                    (Some(inner), Some(outer)) => {
                        let process = CompositionProgram::from_law(inner)
                            .followed_by(&CompositionProgram::from_law(outer))
                            .map_err(|_| "composition length refusal")?;
                        format!(
                            "program {}",
                            process
                                .steps()
                                .iter()
                                .copied()
                                .map(law_text)
                                .collect::<Vec<_>>()
                                .join(" ")
                        )
                    }
                    _ => "unavailable".to_owned(),
                }
            }
            _ => return Err("unexpected request or batch budget exceeded"),
        };
        writeln!(output, "{response}").map_err(|_| "output failure")?;
    }
    output.flush().map_err(|_| "output failure")
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            std::process::ExitCode::FAILURE
        }
    }
}
