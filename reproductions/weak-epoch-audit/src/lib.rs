const Q: i64 = 1 << 37;
const U: i64 = Q / 8;
const ALL: u8 = 0b1111;
const WITNESS: &[i8] = &[16, -16];

pub const PROFILES: u8 = 4;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Receipt {
    first: i64,
    second: i64,
    heat: i128,
    discarded: i128,
    remaining: i128,
    supplied: i128,
    nonlinear: u8,
    observations: u8,
}

fn units_squared(motion: i64) -> i128 {
    let motion = i128::from(motion);
    motion * motion
}

#[inline(always)]
fn contact<const TRACK: bool>(left: i64, right: i64, profile: u8, seen: &mut u8) -> (i64, u8) {
    let slip = left - right;
    let abs = slip.abs();
    let curved = 3 * abs > 4 * Q;
    let magnitude = if abs < 2 * Q {
        if 7 * abs <= 12 * Q {
            let linear = 3 * (abs / 4);
            if curved {
                2 * Q - linear
            } else {
                linear
            }
        } else {
            abs - Q
        }
    } else {
        let bit = if slip > 0 { 1 } else { 2 };
        if TRACK {
            *seen |= bit;
        }
        Q + i64::from(profile & bit != 0) * U
    };
    (
        if slip < 0 { -magnitude } else { magnitude },
        u8::from(curved),
    )
}

/// Run a legal, rest-started frame. Optional dependency tracking records
/// which law parameters the trajectory read, including both contacts.
fn projected<const TRACK: bool>(word: &[i8], profile: u8) -> (Receipt, u8) {
    let mut reply = Receipt::default();
    let mut seen = 0;
    let mut supplied = 0;
    for pulse in word {
        let drive = i64::from(*pulse) * U;
        let (first, bends_a) = contact::<TRACK>(drive, reply.first, profile, &mut seen);
        let (second, bends_b) = contact::<TRACK>(drive - first, reply.second, profile, &mut seen);
        reply.first += first;
        reply.second += second;
        reply.discarded += units_squared(drive - first - second);
        supplied += i64::from(*pulse) * i64::from(*pulse);
        reply.nonlinear += bends_a + bends_b;
    }
    reply.observations = word.len() as u8;
    reply.supplied = i128::from(supplied) * units_squared(U);
    reply.remaining = units_squared(reply.first) + units_squared(reply.second);
    reply.heat = reply.supplied - reply.remaining - reply.discarded;
    (reply, seen)
}

pub fn direct(word: &[i8], profile: u8) -> Receipt {
    projected::<false>(word, profile).0
}

pub fn legal(word: &[i8]) -> bool {
    word.len() <= 16 && word.iter().all(|p| (1..=16).contains(&p.unsigned_abs()))
}

#[derive(Clone, Copy, Debug)]
pub enum Method {
    Opaque,
    CanonicalHistory,
    KnownVersion,
    EagerCanary,
    DemandCanary,
    Enumerate,
    Dependencies,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Costs {
    pub audits: usize,
    pub audit_pulses: usize,
    pub projections: usize,
    pub projection_pulses: usize,
    pub dependency_routes: usize,
    pub cache_hits: usize,
    pub peak_cache_entries: usize,
}

/// A scope names a rest-started immutable epoch and its applicable family.
/// An untrusted identifier must be represented by Contract::Opaque.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Scope {
    pub source: u64,
    pub epoch: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Contract {
    Opaque,
    Scoped(Scope),
    Versioned(Scope, u8),
}

#[derive(Debug)]
pub enum Fault {
    InvalidFrame,
    AuthorityOutOfFamily(Receipt),
}

pub struct Verifier {
    scope: Option<Scope>,
    candidates: u8,
    verdicts: [Receipt; PROFILES as usize],
    history: std::collections::HashMap<u128, Receipt>,
    previous_contract: Contract,
    canary: Option<[Receipt; PROFILES as usize]>,
    method: Method,
    pub cost: Costs,
}

impl Verifier {
    pub fn new(method: Method) -> Self {
        Self {
            scope: None,
            candidates: ALL,
            verdicts: [Receipt::default(); PROFILES as usize],
            history: std::collections::HashMap::new(),
            previous_contract: Contract::Opaque,
            canary: None,
            method,
            cost: Costs::default(),
        }
    }

    fn audit(&mut self, word: &[i8], authority: impl FnOnce(&[i8]) -> Receipt) -> Receipt {
        self.cost.audits += 1;
        self.cost.audit_pulses += word.len();
        authority(word)
    }

    fn covering_profile_set(&mut self, profile: u8, seen: u8) -> u8 {
        self.cost.dependency_routes += 1;
        // Candidate ID bits encode the two read-only parameters.
        let mut cover = ALL;
        if seen & 1 != 0 {
            cover &= if profile & 1 == 0 { 0b0101 } else { 0b1010 };
        }
        if seen & 2 != 0 {
            cover &= if profile & 2 == 0 { 0b0011 } else { 0b1100 };
        }
        cover
    }

    fn project<const TRACK: bool>(&mut self, word: &[i8], profile: u8) -> (Receipt, u8) {
        self.cost.projections += 1;
        self.cost.projection_pulses += word.len();
        projected::<TRACK>(word, profile)
    }

    fn set_contract(&mut self, contract: Contract) {
        if contract != self.previous_contract {
            self.previous_contract = contract;
            self.scope = match contract {
                Contract::Opaque => None,
                Contract::Scoped(id) | Contract::Versioned(id, _) => Some(id),
            };
            self.candidates = match contract {
                Contract::Versioned(_, profile) if profile < PROFILES => 1 << profile,
                _ => ALL,
            };
            self.history.clear();
        }
    }

    fn retain(&mut self, observed: Receipt) -> Result<Receipt, Fault> {
        let mut matching = 0;
        for candidate in 0..PROFILES {
            if self.verdicts[usize::from(candidate)] == observed {
                matching |= 1 << candidate;
            }
        }
        self.candidates &= matching;
        if self.candidates == 0 {
            return Err(Fault::AuthorityOutOfFamily(observed));
        }
        Ok(observed)
    }

    pub fn publish(
        &mut self,
        word: &[i8],
        contract: Contract,
        mut authority: impl FnMut(&[i8]) -> Receipt,
    ) -> Result<Receipt, Fault> {
        if !legal(word) {
            return Err(Fault::InvalidFrame);
        }
        self.set_contract(contract);
        if self.scope.is_none()
            || matches!(self.method, Method::Opaque)
            || matches!(contract, Contract::Versioned(_, version) if version >= PROFILES)
        {
            return Ok(self.audit(word, authority));
        }
        if self.candidates == 0 {
            return Ok(self.audit(word, authority));
        }
        match self.method {
            Method::KnownVersion => {
                if matches!(contract, Contract::Versioned(_, version) if version < PROFILES) {
                    let profile = self.candidates.trailing_zeros() as u8;
                    Ok(self.project::<false>(word, profile).0)
                } else {
                    Ok(self.audit(word, authority))
                }
            }
            Method::CanonicalHistory => {
                let mut bytes = [0u8; 16];
                for (out, pulse) in bytes.iter_mut().zip(word) {
                    *out = (*pulse + 17) as u8;
                }
                let key = u128::from_le_bytes(bytes);
                if let Some(receipt) = self.history.get(&key) {
                    self.cost.cache_hits += 1;
                    return Ok(*receipt);
                }
                let receipt = self.audit(word, authority);
                self.history.insert(key, receipt);
                self.cost.peak_cache_entries = self.cost.peak_cache_entries.max(self.history.len());
                Ok(receipt)
            }
            Method::EagerCanary | Method::DemandCanary => {
                if matches!(self.method, Method::DemandCanary) && self.candidates == ALL {
                    // Conventional interval guard: the inputs and rest
                    // bound all motion, so no contact can hit either cap
                    // when their entire span is less than 2Q.
                    let (lo, hi) = word
                        .iter()
                        .fold((0, 0), |(lo, hi), &pulse| (lo.min(pulse), hi.max(pulse)));
                    if hi - lo < 16 {
                        return Ok(self.project::<false>(word, 0).0);
                    }
                }
                if self.candidates.count_ones() > 1 {
                    if self.canary.is_none() {
                        self.canary = Some(std::array::from_fn(|p| {
                            self.project::<false>(WITNESS, p as u8).0
                        }));
                    }
                    self.verdicts = self.canary.expect("canary is initialized");
                    let observed = self.audit(WITNESS, &mut authority);
                    self.retain(observed)?;
                }
                let profile = self.candidates.trailing_zeros() as u8;
                Ok(self.project::<false>(word, profile).0)
            }
            Method::Enumerate | Method::Dependencies => {
                if self.candidates.count_ones() == 1 {
                    let profile = self.candidates.trailing_zeros() as u8;
                    return Ok(self.project::<false>(word, profile).0);
                }
                let mut unchecked = self.candidates;
                let mut expected = None;
                let mut differs = false;
                while unchecked != 0 {
                    let profile = unchecked.trailing_zeros() as u8;
                    let (receipt, cover) = if matches!(self.method, Method::Dependencies) {
                        let (receipt, seen) = self.project::<true>(word, profile);
                        (
                            receipt,
                            unchecked & self.covering_profile_set(profile, seen),
                        )
                    } else {
                        (self.project::<false>(word, profile).0, 1 << profile)
                    };
                    if cover == self.candidates {
                        return Ok(receipt);
                    }
                    let mut positions = cover;
                    while positions != 0 {
                        self.verdicts[positions.trailing_zeros() as usize] = receipt;
                        positions &= positions - 1;
                    }
                    differs |= expected.is_some_and(|first| first != receipt);
                    expected = Some(receipt);
                    unchecked ^= cover;
                }
                if differs {
                    let observed = self.audit(word, authority);
                    self.retain(observed)
                } else {
                    Ok(expected.expect("the candidate set is nonempty"))
                }
            }
            Method::Opaque => unreachable!("opaque is handled before routing"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use soul_runtime::Context;

    /// A distinct reference implementation updates the carrier one contact
    /// at a time and sums local, rather than terminal, heat.
    fn independent(word: &[i8], profile: u8) -> Receipt {
        let mut target = [0; 2];
        let mut result = Receipt::default();
        for pulse in word {
            let mut carrier = i64::from(*pulse) * U;
            result.supplied += units_squared(carrier);
            for point in &mut target {
                let slip = carrier - *point;
                let magnitude = slip.abs();
                let capped = if slip > 0 { profile & 1 } else { profile >> 1 };
                let (moved, nonlinear) = match magnitude {
                    m if m * 3 <= 4 * Q => (m * 3 / 4, false),
                    m if m * 7 <= 12 * Q => (2 * Q - m * 3 / 4, true),
                    m if m < 2 * Q => (m - Q, true),
                    _ => (Q + i64::from(capped) * U, true),
                };
                let moved = moved * slip.signum();
                assert!(moved.abs() <= magnitude);
                result.heat += 2 * i128::from(moved) * i128::from(slip - moved);
                result.nonlinear += u8::from(nonlinear);
                carrier -= moved;
                *point += moved;
            }
            result.discarded += units_squared(carrier);
        }
        [result.first, result.second] = target;
        result.remaining = target.into_iter().map(units_squared).sum();
        result.observations = word.len() as u8;
        result
    }

    #[test]
    fn exact_physics_and_dependency_certificate() {
        let mut rng = 0x7ac84f0be761d345u64;
        let mut word = [0; 16];
        for index in 0..5_000 {
            for pulse in &mut word {
                rng ^= rng << 13;
                rng ^= rng >> 7;
                rng ^= rng << 17;
                let magnitude = 1 + (rng & 15) as i8;
                *pulse = if rng & 16 == 0 { magnitude } else { -magnitude };
            }
            let slice = &word[..index % 17];
            let pushed = slice.iter().fold(Context::default(), |mut state, pulse| {
                state.push(*pulse).unwrap();
                state
            });
            let actual = pushed.readout();
            let baseline = direct(slice, 0);
            assert_eq!(actual.first(), i128::from(baseline.first));
            assert_eq!(actual.second(), i128::from(baseline.second));
            assert_eq!(actual.heat(), baseline.heat);
            assert_eq!(actual.discarded(), baseline.discarded);
            assert_eq!(actual.supplied(), baseline.supplied);
            assert_eq!(actual.remaining(), baseline.remaining);
            assert_eq!(actual.nonlinear(), usize::from(baseline.nonlinear));
            assert_eq!(actual.observations(), usize::from(baseline.observations));
            for profile in 0..PROFILES {
                let (receipt, seen) = projected::<true>(slice, profile);
                assert_eq!(receipt, independent(slice, profile));
                assert!(receipt.heat >= 0);
                for other in 0..PROFILES {
                    if (profile ^ other) & seen == 0 {
                        assert_eq!((receipt, seen), projected::<true>(slice, other));
                    }
                }
            }
        }
    }

    #[test]
    fn eager_probe_distinguishes_all_profiles() {
        let replies: [Receipt; PROFILES as usize] =
            std::array::from_fn(|profile| direct(WITNESS, profile as u8));
        for (index, receipt) in replies.iter().enumerate() {
            assert!(!replies[..index].contains(receipt));
        }
        for pulse in (-16..=16).filter(|&p| p != 0) {
            let unread_polarity = if pulse > 0 { 2 } else { 1 };
            assert_eq!(
                independent(&[pulse], 0),
                independent(&[pulse], unread_polarity)
            );
        }
    }

    #[test]
    fn real_scope_rotation_relearns_without_carrying_stale_knowledge() {
        const WORD: &[i8] = &[16, -16, 3, -11, 7, -9, -16, 8];
        for method in [
            Method::Dependencies,
            Method::Enumerate,
            Method::CanonicalHistory,
        ] {
            let mut verifier = Verifier::new(method);
            for (source, epoch, profile) in [(9, 1, 0), (9, 2, 1), (7, 2, 3), (7, 3, 2)] {
                let scope = Contract::Scoped(Scope { source, epoch });
                for request in [&[1, -4, 4, 2][..], WORD, WORD] {
                    assert_eq!(
                        verifier
                            .publish(request, scope, |p| independent(p, profile))
                            .unwrap(),
                        independent(request, profile),
                    );
                }
            }
            assert_eq!(
                verifier.cost.audits,
                match method {
                    Method::CanonicalHistory => 8,
                    _ => 4,
                }
            );
        }
    }

    #[test]
    fn unknown_scope_uses_authority_and_keeps_out_of_family_observations_unlearned() {
        let mut verifier = Verifier::new(Method::Dependencies);
        let scope = Contract::Scoped(Scope {
            source: 1,
            epoch: 1,
        });
        let mut out_of_family = direct(WITNESS, 0);
        out_of_family.nonlinear += 1;
        assert!(matches!(
            verifier.publish(WITNESS, scope, |_| out_of_family),
            Err(Fault::AuthorityOutOfFamily(observed)) if observed == out_of_family
        ));
        assert_eq!(
            verifier.publish(WITNESS, scope, |_| out_of_family).unwrap(),
            out_of_family
        );
        assert_eq!(
            verifier
                .publish(WITNESS, Contract::Opaque, |p| direct(p, 3))
                .unwrap(),
            direct(WITNESS, 3)
        );
        assert_eq!(
            verifier
                .publish(
                    WITNESS,
                    Contract::Versioned(
                        Scope {
                            source: 1,
                            epoch: 2
                        },
                        42
                    ),
                    |p| direct(p, 2)
                )
                .unwrap(),
            direct(WITNESS, 2)
        );
        assert_eq!(verifier.cost.audits, 4);
        assert!(matches!(
            verifier.publish(&[0, 1], Contract::Opaque, |_| panic!("invalid frame sent")),
            Err(Fault::InvalidFrame)
        ));
    }

    #[test]
    fn periodic_canaries_cannot_certify_relationships_they_do_not_exercise() {
        for narrow in [[4, -4, 3, 2], [-1, 2, -2, 2], [1, 2, 2, 2]] {
            assert_eq!(direct(&narrow, 0), direct(&narrow, 3));
        }
        assert_ne!(direct(WITNESS, 0), direct(WITNESS, 3));
        // Even a complete canary only bounds an immutable epoch. If the
        // claimed contract lies about stability, the same trusted scope
        // can lead to publishing a stale receipt after the final canary.
        let mut verifier = Verifier::new(Method::Dependencies);
        let scope = Contract::Scoped(Scope {
            source: 1,
            epoch: 1,
        });
        assert_eq!(
            verifier.publish(WITNESS, scope, |p| direct(p, 0)).unwrap(),
            direct(WITNESS, 0)
        );
        assert_ne!(
            verifier.publish(WITNESS, scope, |p| direct(p, 3)).unwrap(),
            direct(WITNESS, 3)
        );
        assert_eq!(
            verifier
                .publish(WITNESS, Contract::Opaque, |p| direct(p, 3))
                .unwrap(),
            direct(WITNESS, 3)
        );
    }
}
