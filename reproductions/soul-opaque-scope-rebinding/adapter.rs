//! Generated observation binding around the unchanged, published Scope.
use soul_runtime::{Scope, STEPS};

#[derive(Clone, Copy)]
pub struct Binding {
    pub labels: [i64; 2],
    axes: [usize; 2],
    delays: [usize; 2],
    offsets: [i64; 2],
    orientation: i64,
}

impl Binding {
    pub fn generated(mut seed: u64) -> Self {
        fn draw(state: &mut u64) -> u64 {
            *state ^= *state << 13;
            *state ^= *state >> 7;
            *state ^= *state << 17;
            *state
        }
        let mut labels = [0; 2];
        labels[0] = (draw(&mut seed) % 100_000_000) as i64;
        labels[1] = -1 - (draw(&mut seed) % 100_000_000) as i64;
        if draw(&mut seed) % 2 == 1 {
            labels.swap(0, 1);
        }
        let swapped = draw(&mut seed) % 2 == 1;
        let axes = if swapped { [1, 0] } else { [0, 1] };
        let delays = [
            (draw(&mut seed) % 3) as usize,
            (draw(&mut seed) % 3) as usize,
        ];
        let offsets = [draw(&mut seed) as i16 as i64, draw(&mut seed) as i16 as i64];
        let orientation = if draw(&mut seed) % 2 == 1 { 1 } else { -1 };
        Self {
            labels,
            axes,
            delays,
            offsets,
            orientation,
        }
    }

    fn physical_positive(&self, label: i64) -> bool {
        let symbol = self
            .labels
            .iter()
            .position(|x| *x == label)
            .expect("advertised label");
        (if symbol == 0 { -1 } else { 1 }) * self.orientation == 1
    }

    pub fn visible(&self, depth: usize, readings: &[[i64; 2]; STEPS + 1]) -> [i64; 2] {
        std::array::from_fn(|i| {
            readings[depth.saturating_sub(self.delays[i])][self.axes[i]] + self.offsets[i]
        })
    }
}

#[derive(Clone, Copy, Default)]
pub struct NativeAdapter {
    scope: Scope,
    readings: [[i64; 2]; STEPS + 1],
}

impl NativeAdapter {
    pub fn accept(&mut self, binding: Binding, label: i64) -> i128 {
        let before = self.scope.readout().supplied();
        self.scope
            .push(binding.physical_positive(label))
            .expect("legal opaque action");
        let now = self.scope.readout();
        self.readings[now.observations()] = [
            i64::try_from(now.first()).unwrap(),
            i64::try_from(now.second()).unwrap(),
        ];
        now.supplied() - before
    }

    #[cfg(verify_hidden_state)]
    pub fn physical(&self) -> [i64; 2] {
        self.readings[self.scope.readout().observations()]
    }

    pub fn visible(&self, binding: Binding) -> [i64; 2] {
        binding.visible(self.scope.readout().observations(), &self.readings)
    }
}
