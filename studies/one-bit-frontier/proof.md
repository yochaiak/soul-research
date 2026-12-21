# Stationary information frontier with one stored bit

A fixed conventional stochastic map attains the entire one-bit frontier in this model. The two-contact value-dependent selector of Cycle 76 can earn positive value at a confidence level that no stationary one-bit map reaches. Timing supplies the difference in that example.

## Observation and compute scope

At each tick, a symmetric binary hidden state `S=±1` flips with probability `0<h≤1/2`. The state is stationary and unbiased. The raw observation is `W=±1`, with conditional mean `ρ S`, `0≤ρ≤1`. Contact noise is independent given the hidden signs. Write `k=1−2h`. Both mechanisms receive one `W` each tick. Their rules may apply any fixed deterministic or stochastic first-order update of their single bit from its preceding value and the offered sign. The stochastic rule may use fresh independent randomness. The published decision reads the updated bit alone. There is no extra clock, raw sign available at publication, memory of prior random draws, scheduled reset, evolving learned parameter, or retained counter. A fitted policy can enter this comparison once frozen. Its training and parameter storage costs are separate.

This is a stationary comparison at any interior positive hazard, including the `h=1/2` endpoint. A timed finite-contact experiment supplies extra phase information and is evaluated separately. A completely fixed hidden regime `h=0` can make a hold-only rule inherit arbitrary initial state correlations. That regime is outside the stationary theorem.

## Exact frontier

Let `p=P(Q=1)` and `v=E[S·1{Q=1}]`, where `Q` is the updated bit. It suffices to study `0≤p≤1/2` and `v≥0`. A simultaneous reflection of bit and hidden/raw signs gives the other half of the frontier without changing the available inputs, and reflecting the hidden/raw signs gives the negative side. After the next hidden-state transition, the preceding bit has mass `p` and correlation `k v` with the new hidden state.

At this tick the posterior ordering of the four available input cells ranks `(Q=1,W=+1)` highest and `(Q=0,W=−1)` lowest. Given `Q=1`, the new hidden-sign mean before observing `W` is `k v/p`. Given `Q=0` it is `−k v/(1−p)`. Updating by either emission preserves this ranking against the opposite bit for that same emission. Maximizing next correlation at output mass `p` means filling the four cells in descending posterior order. This is a linear selection on their probability masses. Fractional selection of one cell corresponds to a stochastic update.

If the next cell is `(Q=1,W=−1)`, taking both cells with `Q=1` fills the entire output mass and gives at most next correlation `k v`. For a stationary `v>0` this is impossible. If the middle cells tie, this same choice is optimal and yields the same obstruction. Thus an informative stationary law has the ordering with `(Q=0,W=+1)` second. The highest cell has mass `(p+ρkv)/2`. The next cell has mass `(1−p−ρkv)/2`, which covers the remaining mass `(p−ρkv)/2` because `p≤1/2`. For any stationary map, the positive correlation must therefore satisfy

```text
v ≤ (kv+ρp)/2 + [(p−ρkv)/(1−p−ρkv)]·[ρ(1−p)−kv]/2.
```

Multiply by the positive denominator. The upper frontier is the unique nonnegative root in `[0,p]` of

```text
[2−k+kρ²−2(1−k)p]v − 2ρk v² = 2ρp(1−p).
```

Indeed the derivative of the left side with respect to `v` is at least `1−k+k(1−ρ)²>0` on this interval. At `v=p` the left side minus the right side equals `p(1−ρ)[2−k(1+ρ)−2(1−k)p]≥0`. At `v=0` the difference is nonpositive. To attain the root, reset to zero on every negative sign, preserve one on a positive sign when already one, and enter one on a positive sign from zero with fixed probability `α=(p−ρkv)/(1−p−ρkv)`. This rule lands at exactly the required mass and correlation. The direct probabilistic transition therefore preserves the candidate stationary distribution. The rule needs only the preceding bit, the new raw sign and an independent coin.

Endpoints follow from the same formulas. At `p=0` the only state is zero. At `p=1/2` the attaining map keeps the latest sign and `v=ρ/2`. At `ρ=0` all correlations are zero. At `ρ=1` the upper branch has `v=p`: the raw sign exposes the hidden state and the rule can randomly retain a subset of positive contacts. At `k=0`, `v=ρp`. The denominator in the attaining map remains positive at all endpoints with `k<1` and `p≤1/2`.

## A decision that timing can change

For a controller on the frontier, let `e=α/2`. The posterior mean in the active bit state has the direct form

```text
v/p = ρ / [1−k(1−ρ²)/2 + k(1−ρ²)e].
```

Its supremum is reached in the rare-entry limit `e→0`. Latest-raw selection only reaches confidence `ρ`. For an action that gains `R` in the positive hidden state and loses `L≥R` in the negative hidden state, the stationary value of acting only in the active bit state is `(R+L)(v−θp)/2` with `θ=(L−R)/(L+R)`. The reflected calculation applies to an action favoring the negative hidden state. An action in both bit states has value no greater than abstaining. Thus a positive stationary value requires `θ < ρ/[1−k(1−ρ²)/2]`, and a suitable rare-entry fixed map attains a positive value when the inequality holds and `ρ>0`.

For Cycle 76’s parameters `h=1/8` and `ρ=1/8`, the stationary confidence supremum is `64/323<1/5`. The two-contact selector with reward +2 and penalty −3 gained `21/2048` at its scheduled endpoint, yet every stationary one-bit receiver must abstain at that loss threshold to avoid negative net value. For a nearby threshold `3/16`, with reward +13 and penalty −19, a fixed stochastic map with `α=1/16` attains `p=5357/89629`, `v=1024/89629`, and net `313/89629`. Ordinary latest-raw selection abstains in that same setting. Updating the bit based on values has a measurable mathematical consequence under the stated loss. A conventional stochastic map already accounts for it.

## Reproduce and scope

```sh
python3 -IBS verify.py | diff -u check.txt -
```

The verifier solves the stationary equations, runs each law through the independently enumerated four-state transition and checks the posterior-mass frontier using an exact greedy selector over input cells. It covers 10,000 discrete policies, including every deterministic map at each tested setting, and 96 attaining controls. A separate verifier independently checks the polynomial cap over 3,120 nondegenerate policy/parameter comparisons.

The test fixes the received information and one updated bit. It measures statistical decision value per offered contact, with no energy, wall-time, physical noise or coin-generation accounting. Core costs in a deployed comparison would include input instrumentation, calibration, model selection, retaining the policy, transition overhead and independently verifying correctness. The existing SOULDEX catalog route conditions reuse on exact revision and authorization proofs, so its production correctness and savings do not follow from this binary model. No runtime or frozen D1S/WEAK implementation was changed.
