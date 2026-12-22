//! Read only the ordinary published Scope command and readout interface.
use soul_runtime::Scope;

fn main() {
    let commands = std::env::args()
        .nth(1)
        .expect("a legal signed command string");
    let mut scope = Scope::default();
    for character in commands.bytes() {
        let command = match character {
            b'+' => true,
            b'-' => false,
            _ => panic!("expected + or -"),
        };
        let before = *scope.readout();
        scope.push(command).expect("legal Scope command");
        let after = scope.readout();
        let alphabet = if command { 1 } else { -1 };
        println!(
            "{alphabet},{},{},{},{},{},{}",
            before.first(),
            before.second(),
            before.observations(),
            after.first() - before.first(),
            after.second() - before.second(),
            after.supplied() - before.supplied()
        );
    }
}
