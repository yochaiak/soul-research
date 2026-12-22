use soul_runtime::{Scope, STEPS};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Binding {
    axes: [usize; 2],
    delays: [usize; 2],
    offset: [i128; 2],
}

impl Binding {
    fn frame(self, history: &[[i128; 2]; STEPS + 1], depth: usize) -> [i128; 2] {
        std::array::from_fn(|slot| {
            history[depth.saturating_sub(self.delays[slot])][self.axes[slot]] + self.offset[slot]
        })
    }
}

fn main() {
    let mut args = std::env::args().skip(1);
    let panel = args.next().unwrap();
    assert!(matches!(panel.as_str(), "recurring" | "changed" | "masked"));
    let word = args.next().unwrap();
    assert_eq!(word.len(), STEPS);
    let parse = |v: String| v.split(',').map(|part| part.parse::<i128>().unwrap()).collect::<Vec<_>>();
    let basis = parse(args.next().unwrap());
    let original = Binding {
        axes: [basis[0].try_into().unwrap(), basis[1].try_into().unwrap()],
        delays: [basis[2].try_into().unwrap(), basis[3].try_into().unwrap()],
        offset: [basis[4], basis[5]],
    };
    let orientation = basis[6];
    assert!(orientation == -1 || orientation == 1);
    let audit = args.next().is_some_and(|arg| arg == "--audit");
    let mut motion = Scope::default();
    let mut history = [[0; 2]; STEPS + 1];
    let mut current = original;
    for (step, bit) in word.bytes().enumerate() {
        let depth = step + 1;
        let nominal_sign = match bit {
            b'0' => -1,
            b'1' => 1,
            _ => panic!("expected a binary command"),
        };
        motion.push(nominal_sign * orientation == 1).unwrap();
        let readout = motion.readout();
        history[depth] = [readout.first(), readout.second()];
        if depth == 4 && panel != "recurring" {
            let anchor = original.frame(&history, depth);
            current = Binding {
                axes: [original.axes[1], original.axes[0]],
                delays: original.delays.map(|lag| (lag + 1) % 3),
                offset: [0; 2],
            };
            let prediction = current.frame(&history, depth);
            current.offset = [anchor[0] - prediction[0], anchor[1] - prediction[1]];
            assert_ne!(current, original);
            assert_eq!(current.frame(&history, depth), anchor);
        }
        let raw = current.frame(&history, depth);
        let first = if panel == "masked" && (4..=12).contains(&depth) {
            "_".to_owned()
        } else {
            raw[0].to_string()
        };
        println!("{depth},{},{first},{}", readout.supplied(), raw[1]);
        if audit {
            eprintln!(
                "{},{},{},{},{},{},{},{},{},{},{},{}",
                depth, history[depth][0], history[depth][1], raw[0], raw[1],
                current.axes[0], current.axes[1], current.delays[0], current.delays[1],
                current.offset[0], current.offset[1], u8::from(current == original)
            );
        }
    }
}
