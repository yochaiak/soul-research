//! A read-only adapter for ordinary Scope observations, one command at a time.
use soul_runtime::Scope;
use std::io::{self, BufRead, Write};

fn main() {
    let mut channel = Scope::default();
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let command = match line.expect("command line").as_str() {
            "-1" => false,
            "1" => true,
            _ => panic!("expected one signed Boolean symbol"),
        };
        let previous = *channel.readout();
        channel.push(command).expect("legal Scope observation");
        let next = channel.readout();
        writeln!(
            output,
            "{},{},{},{},{},{},{}",
            if command { 1 } else { -1 },
            previous.first(),
            previous.second(),
            previous.observations(),
            next.first() - previous.first(),
            next.second() - previous.second(),
            next.supplied() - previous.supplied()
        )
        .unwrap();
        output.flush().unwrap();
    }
}
