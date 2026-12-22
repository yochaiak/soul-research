//! A live sensor service on the published Scope, with a generated changing adapter.
use soul_runtime::STEPS;
use std::io::{self, BufRead, Write};

mod adapter;
use adapter::{Binding, NativeAdapter};

const ADAPTER_SEED: u64 = 95011232;
const CHANGE: usize = 4;
const RETURN: usize = 11;
const GAP_AFTER: usize = 3;
const LEASE_SPAN: usize = 4;
const NEW_OFFSET: [i64; 2] = [53111, -88005];

struct Device {
    native: NativeAdapter,
    initial: Binding,
    history: [[i64; 2]; STEPS + 1],
    depth: usize,
    supplied: i128,
    until: usize,
    changed: bool,
}

impl Device {
    fn new() -> Self {
        Self {
            native: NativeAdapter::default(),
            initial: Binding::generated(ADAPTER_SEED),
            history: [[0; 2]; STEPS + 1],
            depth: 0,
            supplied: 0,
            until: 0,
            changed: false,
        }
    }

    fn press(&mut self, label: i64) {
        self.supplied += self.native.accept(self.initial, label);
        self.depth += 1;
        self.history[self.depth] = self.native.physical();
        if self.depth > self.until {
            self.changed = (CHANGE..RETURN).contains(&self.depth);
        }
    }

    fn frame(&self) -> [Option<i64>; 2] {
        let raw = if self.changed {
            [
                self.history[self.depth.saturating_sub(1)][0] + NEW_OFFSET[0],
                self.history[self.depth][1] + NEW_OFFSET[1],
            ]
        } else {
            self.native.visible(self.initial)
        };
        [
            if (GAP_AFTER + 2..=GAP_AFTER + 3).contains(&self.depth) {
                None
            } else {
                Some(raw[0])
            },
            Some(raw[1]),
        ]
    }
}

fn text(value: Option<i64>) -> String {
    value.map_or_else(|| "_".to_owned(), |x| x.to_string())
}

fn main() {
    let audit = std::env::args().nth(1).as_deref() == Some("--audit");
    let mut target = Device::new();
    let mut out = io::stdout().lock();
    let cold = target.frame();
    writeln!(
        out,
        "hello,{},{},{},{}",
        target.initial.labels[0],
        target.initial.labels[1],
        text(cold[0]),
        text(cold[1])
    )
    .unwrap();
    out.flush().unwrap();
    for line in io::stdin().lock().lines() {
        let line = line.expect("ordinary request");
        if line == "hold" {
            target.until = (target.depth + LEASE_SPAN).min(STEPS);
            writeln!(out, "lease,{},{}", target.depth, target.until).unwrap();
        } else {
            let label = line.parse().expect("advertised label integer");
            assert!(target.initial.labels.contains(&label));
            if target.depth == GAP_AFTER {
                target.press(target.initial.labels[1]);
                if audit {
                    let x = target.native.physical();
                    eprintln!(
                        "hidden,{},{},{},{}",
                        target.depth, target.initial.labels[1], x[0], x[1]
                    );
                }
            }
            target.press(label);
            let raw = target.frame();
            writeln!(
                out,
                "sample,{},{},{},{},{}",
                label,
                target.depth,
                target.supplied,
                text(raw[0]),
                text(raw[1])
            )
            .unwrap();
            if audit {
                let x = target.native.physical();
                eprintln!(
                    "truth,{},{},{},{}",
                    target.depth,
                    x[0],
                    x[1],
                    u8::from(target.changed)
                );
            }
        }
        out.flush().unwrap();
    }
}
