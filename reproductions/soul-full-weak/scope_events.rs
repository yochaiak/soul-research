//! Report ordinary target nonlinear increments along one selected legal prefix.
use soul_runtime::Scope;

fn main() {
    let mut channel = Scope::default();
    for command in std::env::args().nth(1).unwrap().chars() {
        let count = channel.readout().nonlinear();
        match command {
            '+' => channel.push(true),
            '-' => channel.push(false),
            _ => panic!("unrecognized Boolean command"),
        }
        .expect("selected Scope prefix");
        println!("{}", channel.readout().nonlinear() - count);
    }
}
