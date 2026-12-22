//! Only advertised symbols, ordinary sensors and the public supply delta cross this interface.
use std::io::{self, BufRead, Write};

mod adapter;
use adapter::{Binding, NativeAdapter};

fn main() {
    let seed = std::env::args()
        .nth(1)
        .expect("opaque adapter fixture seed")
        .parse()
        .unwrap();
    let binding = Binding::generated(seed);
    let mut channel = NativeAdapter::default();
    let mut output = io::stdout().lock();
    let idle = channel.visible(binding);
    writeln!(
        output,
        "{},{},{},{}",
        binding.labels[0], binding.labels[1], idle[0], idle[1]
    )
    .unwrap();
    output.flush().unwrap();
    for row in io::stdin().lock().lines() {
        let label = row
            .expect("ordinary command")
            .parse()
            .expect("advertised label");
        let supply = channel.accept(binding, label);
        let visible = channel.visible(binding);
        writeln!(output, "{label},{},{},{supply}", visible[0], visible[1]).unwrap();
        output.flush().unwrap();
    }
}
